package com.rova.core.data.maps

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.Fixtures
import com.rova.core.data.testing.error
import com.rova.core.data.testing.json
import com.rova.core.maps.manifest.AssetRole
import com.rova.core.maps.manifest.ManifestValidation
import com.rova.core.maps.manifest.PackageEntitlement
import com.rova.core.maps.manifest.PackageKind
import com.rova.core.model.GeoBounds
import com.rova.core.model.TerrainAvailability
import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.service.MapsService
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.time.Instant

@RunWith(RobolectricTestRunner::class)
class MapRepositoriesTest {
    private lateinit var server: MockWebServer
    private lateinit var harness: DataTestHarness

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        if (::harness.isInitialized) harness.close()
        server.close()
    }

    private fun TestScope.newHarness() = DataTestHarness(server, backgroundScope).also { harness = it }

    @Test
    fun manifestSourceMapsTheContractManifestAndRequestsAFreshOneEveryTime() = runTest {
        val h = newHarness()
        val source = ApiOfflineManifestSource(h.service<MapsService>())
        server.enqueue(json(200, Fixtures.manifest("https://files.example/v1/tiles?sig=old", expiresAt = "2026-12-17T10:05:00Z")))
        server.enqueue(json(200, Fixtures.manifest("https://files.example/v1/tiles?sig=new", expiresAt = "2026-12-17T11:05:00Z")))

        val first = (source.fetchManifest("r-south-goa") as DataResult.Success).data
        assertEquals("/api/v1/maps/regions/r-south-goa/manifest", h.takeRequest().url.encodedPath)
        assertEquals("r-south-goa", first.regionId)
        assertEquals("South Goa", first.regionName)
        assertEquals(GeoBounds(south = 14.9, west = 73.9, north = 15.4, east = 74.3), first.regionBounds)
        assertEquals(PackageKind.BASEMAP_2D, first.kind)
        assertEquals(PackageEntitlement.FREE, first.entitlement)
        assertEquals("20261217", first.version)
        assertEquals("mvt", first.tileType)
        assertNull(first.tileEncoding)
        assertEquals("none", first.entitlementCheck)
        // The unknown asset role is skipped; the glyph path comes from details.path.
        assertEquals(listOf(AssetRole.TILES, AssetRole.GLYPHS), first.assets.map { it.role })
        assertEquals("Noto Sans Regular/0-255.pbf", first.assets[1].detailsPath)
        assertEquals("a".repeat(64), first.tilesAsset!!.sha256)
        assertEquals(Instant.parse("2026-12-17T10:05:00Z"), first.tilesAsset!!.urlExpiresAt)

        // Signed URL expired mid-download: the downloader asks again and gets the new URLs.
        val refreshed = (source.fetchManifest("r-south-goa") as DataResult.Success).data
        h.takeRequest()
        assertEquals("https://files.example/v1/tiles?sig=new", refreshed.tilesAsset!!.url)
        assertEquals(Instant.parse("2026-12-17T11:05:00Z"), refreshed.tilesAsset!!.urlExpiresAt)
    }

    @Test
    fun manifestSourceMapsErrorsAndNeverServesACache() = runTest {
        val h = newHarness()
        val source = ApiOfflineManifestSource(h.service<MapsService>())
        server.enqueue(json(200, Fixtures.manifest("https://files.example/t", entitlement = "plus")))
        assertEquals(PackageEntitlement.PLUS, (source.fetchManifest("r1") as DataResult.Success).data.entitlement)

        server.enqueue(error(403, ApiErrorCodes.PLUS_REQUIRED))
        assertEquals(ApiErrorCodes.PLUS_REQUIRED, ((source.fetchManifest("r1") as DataResult.Failure).error as RovaError.Forbidden).code)

        server.enqueue(json(200, Fixtures.manifest("https://files.example/t", kind = "vector_4d")))
        assertTrue((source.fetchManifest("r1") as DataResult.Failure).error is RovaError.Unknown)

        h.offline = true
        assertEquals(DataResult.Failure(RovaError.Offline), source.fetchManifest("r1"))
    }

    @Test
    fun mappedManifestPassesTheMapsValidation() = runTest {
        val h = newHarness()
        val source = ApiOfflineManifestSource(h.service<MapsService>())
        server.enqueue(json(200, Fixtures.manifest("https://files.example/t")))
        val manifest = (source.fetchManifest("r1") as DataResult.Success).data
        // tiles (4000) + glyphs (1000) = total_size_bytes 5000, as `:core:maps` checks before downloading.
        assertEquals(emptyList<Any>(), ManifestValidation.problems(manifest))
    }

    @Test
    fun regionsAreCachedWithoutBboxAndRegionDetailsOffline() = runTest {
        val h = newHarness()
        val repository = NetworkMapRegionRepository(h.service<MapsService>(), h.cache)
        server.enqueue(json(200, Fixtures.regionPage("r1", "r2", next = "c2")))
        val page = repository.regions(" Goa ", cursor = null, bounds = null) as DataResult.Success
        assertEquals(listOf("r1", "r2"), page.data.items.map { it.id })
        assertEquals("c2", page.data.nextCursor)
        assertEquals("Goa", h.takeRequest().url.queryParameter("q"))
        assertEquals(5000L, page.data.items.first().estimatedSizeBytes)

        server.enqueue(json(200, Fixtures.regionPage("r3")))
        repository.regions(null, cursor = null, bounds = GeoBounds(14.9, 73.9, 15.4, 74.3))
        assertEquals("73.9,14.9,74.3,15.4", h.takeRequest().url.queryParameter("bbox"))

        h.offline = true
        assertEquals(listOf("r1", "r2"), (repository.regions("goa", null, null) as DataResult.Success).data.items.map { it.id })
        assertEquals(DataResult.Failure(RovaError.Offline), repository.regions(null, null, GeoBounds(14.9, 73.9, 15.4, 74.3)))
        assertEquals(DataResult.Failure(RovaError.Offline), repository.manifest("r1"))
    }

    @Test
    fun terrainManifestUnavailableAndPlusRequired() = runTest {
        val h = newHarness()
        val repository = NetworkMapRegionRepository(h.service<MapsService>(), h.cache)
        server.enqueue(json(200, """{"availability":"unavailable","reason":"no_terrain_package_for_region","manifest":null}"""))
        assertEquals(TerrainAvailability.Unavailable("no_terrain_package_for_region"), (repository.terrainManifest("r1") as DataResult.Success).data)
        assertEquals("r1", h.takeRequest().url.queryParameter("region_id"))

        server.enqueue(error(403, ApiErrorCodes.PLUS_REQUIRED))
        assertTrue((repository.terrainManifest("r1") as DataResult.Failure).error is RovaError.Forbidden)
    }
}
