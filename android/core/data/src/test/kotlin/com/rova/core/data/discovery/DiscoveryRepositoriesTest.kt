package com.rova.core.data.discovery

import app.cash.turbine.test
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.cache.CacheKeys
import com.rova.core.data.repository.RefreshPolicy
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.Fixtures
import com.rova.core.data.testing.error
import com.rova.core.data.testing.json
import com.rova.core.database.cache.CacheKey
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdClassification
import com.rova.core.model.SearchType
import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.dto.ExploreResponseDto
import com.rova.core.network.service.ExploreService
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import retrofit2.Response
import java.time.Instant

@RunWith(RobolectricTestRunner::class)
class DiscoveryRepositoriesTest {
    private lateinit var server: MockWebServer
    private lateinit var harness: DataTestHarness

    private val southGoa = AreaSelection.Manual(Area("place-south-goa", "South Goa", "Goa", center = Coordinates(15.2, 74.1), bounds = null))
    private val device = AreaSelection.DeviceLocation(Coordinates(15.299_412, 74.123_996), accuracyMeters = 12f)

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

    private fun DataTestHarness.snapshots() = DestinationSnapshots(cache)

    // ---- explore ----

    @Test
    fun exploreWithoutLocationSendsNothing() = runTest {
        val h = newHarness()
        val repository = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())

        val result = repository.explore(AreaSelection.None)

        assertEquals(ApiErrorCodes.LOCATION_REQUIRED, ((result as DataResult.Failure).error as RovaError.Validation).code)
        assertEquals(0, server.requestCount)
    }

    @Test
    fun exploreForManualAreaSendsPlaceIdReturnsServerFreshnessAndServesCacheOffline() = runTest {
        val h = newHarness()
        val repository = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())
        server.enqueue(json(200, Fixtures.explore("d1", "d2")))

        val online = repository.explore(southGoa) as DataResult.Success
        val request = h.takeRequest()
        assertEquals("/api/v1/explore", request.url.encodedPath)
        assertEquals("place-south-goa", request.url.queryParameter("place_id"))
        assertNull(request.url.queryParameter("lat"))
        assertEquals(listOf("d1", "d2"), online.data.nearbyFavourites.map { it.id })
        assertEquals(Instant.parse(Fixtures.AS_OF), online.freshness.asOf)
        assertEquals(Instant.parse(Fixtures.STALE_AFTER), online.freshness.validUntil)
        assertEquals("South Goa", online.data.area?.name)

        h.clock.advanceSeconds(120)
        h.offline = true
        val offline = repository.explore(southGoa) as DataResult.Success
        assertEquals(listOf("d1", "d2"), offline.data.nearbyFavourites.map { it.id })
        // Served offline: shown as of the server as_of and always stale.
        assertEquals(Instant.parse(Fixtures.AS_OF), offline.freshness.asOf)
        assertTrue(offline.freshness.validUntil!! <= Instant.parse("2026-12-17T10:00:00Z"))
        assertTrue(offline.freshness.isStaleAt(h.clock.now))
    }

    @Test
    fun exploreOfflineWithoutCacheIsOffline() = runTest {
        val h = newHarness()
        val repository = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())
        h.offline = true
        assertEquals(DataResult.Failure(RovaError.Offline), repository.explore(southGoa))
    }

    @Test
    fun exploreForDeviceLocationRoundsCoordinatesAndCachesWithoutThePosition() = runTest {
        val h = newHarness()
        val repository = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())
        server.enqueue(json(200, Fixtures.explore("d1")))

        val online = repository.explore(device) as DataResult.Success
        val url = h.takeRequest().url
        assertEquals("15.299", url.queryParameter("lat"))
        assertEquals("74.124", url.queryParameter("lon"))
        assertNotNull(online.data.origin)
        assertEquals(1234.5, online.data.nearbyFavourites.single().distanceMeters!!, 0.0)

        val stored = checkNotNull(h.cacheStore.get(CacheKey(CacheKeys.EXPLORE, "device")))
        assertFalse(stored.payloadJson.contains("15.299"))
        assertFalse(stored.payloadJson.contains("1234.5"))

        h.offline = true
        val offline = repository.explore(device) as DataResult.Success
        assertNull(offline.data.origin)
        assertNull(offline.data.nearbyFavourites.single().distanceMeters)
    }

    @Test
    fun exploreServerErrorServesCacheButNotFoundDoesNot() = runTest {
        val h = newHarness()
        val repository = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())
        server.enqueue(json(200, Fixtures.explore("d1")))
        repository.explore(southGoa)

        server.enqueue(error(503, "internal_error"))
        assertTrue(repository.explore(southGoa) is DataResult.Success)

        server.enqueue(error(429, "rate_limited"))
        assertTrue(repository.explore(southGoa) is DataResult.Success)

        server.enqueue(error(422, ApiErrorCodes.VALIDATION_FAILED))
        assertTrue((repository.explore(southGoa) as DataResult.Failure).error is RovaError.Validation)
    }

    // ---- cache-first explore (P1-03) ----

    /** A summary whose embedded crowd is valid until [validUntil]; [unavailable] makes it an `unavailable` marker. */
    private fun summaryWithCrowd(id: String, validUntil: String, unavailable: Boolean = false): String {
        val summary = Fixtures.summary(id).replace("\"valid_until\":\"2026-12-17T10:20:00Z\"", "\"valid_until\":\"$validUntil\"")
        return if (unavailable) summary.replace("\"status\":\"estimated\",\"level\":\"low\"", "\"status\":\"unavailable\",\"level\":null") else summary
    }

    private fun exploreWith(items: List<String>, asOf: String? = Fixtures.AS_OF, staleAfter: String = Fixtures.STALE_AFTER): String =
        Fixtures.explore("x")
            .replace(Fixtures.summary("x"), items.joinToString(","))
            .replace(Fixtures.freshness(), Fixtures.freshness(asOf = asOf, staleAfter = staleAfter))

    @Test
    fun revalidateAtIsTheEarliestUsableCrowdValidityAndIgnoresUnavailableMarkers() = runTest {
        val h = newHarness()
        val repository = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())
        server.enqueue(json(200, exploreWith(listOf(
            summaryWithCrowd("d1", "2026-12-17T10:10:01Z"),
            summaryWithCrowd("d2", "2026-12-17T10:10:00Z"),
            summaryWithCrowd("d3", "2026-12-17T10:10:02Z"),
            summaryWithCrowd("d4", "2026-12-17T10:05:00Z", unavailable = true),
        ))))

        val withLevels = repository.observeExplore(southGoa).toList()
        assertEquals(1, withLevels.size)
        assertFalse(withLevels[0].fromCache)
        assertEquals(Instant.parse("2026-12-17T10:10:00Z"), withLevels[0].revalidateAt)

        server.enqueue(json(200, exploreWith(listOf(summaryWithCrowd("d4", "2026-12-17T10:05:00Z", unavailable = true)))))
        val withoutLevels = repository.observeExplore(southGoa, RefreshPolicy.Always).toList()
        assertEquals(1, withoutLevels.size)
        assertEquals(Instant.parse(Fixtures.STALE_AFTER), withoutLevels[0].revalidateAt)
        assertEquals(2, server.requestCount)
    }

    @Test
    fun savedCopyIsEmittedFromCacheThenTheNetworkResult() = runTest {
        val h = newHarness()
        val repository = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())
        server.enqueue(json(200, Fixtures.explore("d1")))
        assertTrue(repository.explore(southGoa) is DataResult.Success)
        h.clock.advanceSeconds(16 * 60)
        server.enqueue(json(200, Fixtures.explore("d2")))

        val emissions = repository.observeExplore(southGoa).toList()

        assertEquals(2, emissions.size)
        assertTrue(emissions[0].fromCache)
        assertEquals(listOf("d1"), (emissions[0].result as DataResult.Success).data.nearbyFavourites.map { it.id })
        assertFalse(emissions[1].fromCache)
        assertEquals(listOf("d2"), (emissions[1].result as DataResult.Success).data.nearbyFavourites.map { it.id })
        assertEquals(2, server.requestCount)
    }

    @Test
    fun manualAreaObserveAfterExploreWithinValiditySendsNothing() = runTest {
        val h = newHarness()
        val repository = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())
        server.enqueue(json(200, Fixtures.explore("d1")))
        repository.explore(southGoa)

        val emissions = repository.observeExplore(southGoa).toList()

        assertEquals(1, emissions.size)
        assertTrue(emissions[0].fromCache)
        assertEquals(1, server.requestCount)
    }

    @Test
    fun deviceAreaWithinValidityIsServedFromTheMemoWithItsStoreTime() = runTest {
        val h = newHarness()
        val repository = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())
        server.enqueue(json(200, exploreWith(listOf(Fixtures.summary("d1")), asOf = null)))
        val storedAt = h.clock.now

        val first = repository.observeExplore(device).toList()
        assertEquals(1, first.size)
        assertFalse(first[0].fromCache)

        h.clock.advanceSeconds(60)
        val second = repository.observeExplore(device).toList()

        assertEquals(1, second.size)
        assertTrue(second[0].fromCache)
        val memo = second[0].result as DataResult.Success
        assertEquals(storedAt, memo.freshness.asOf)
        assertEquals(Instant.parse(Fixtures.STALE_AFTER), memo.freshness.validUntil)
        assertEquals(Instant.parse(Fixtures.STALE_AFTER), second[0].revalidateAt)
        assertEquals(1, server.requestCount)
    }

    @Test
    fun deviceAreaWithAlwaysIgnoresAValidMemoEntry() = runTest {
        val h = newHarness()
        val repository = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())
        server.enqueue(json(200, Fixtures.explore("d1")))
        server.enqueue(json(200, Fixtures.explore("d2")))
        repository.observeExplore(device).toList()

        val emissions = repository.observeExplore(device, RefreshPolicy.Always).toList()

        assertEquals(1, emissions.size)
        assertFalse(emissions[0].fromCache)
        assertEquals(listOf("d2"), (emissions[0].result as DataResult.Success).data.nearbyFavourites.map { it.id })
        assertEquals(2, server.requestCount)
    }

    @Test
    fun deviceFixesFiveKilometresApartAreSeparateMemoEntries() = runTest {
        val h = newHarness()
        val repository = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())
        val elsewhere = AreaSelection.DeviceLocation(Coordinates(15.299_412 + 0.045, 74.123_996), accuracyMeters = 12f)
        server.enqueue(json(200, Fixtures.explore("d1")))
        server.enqueue(json(200, Fixtures.explore("d2")))

        assertEquals(1, repository.observeExplore(device).toList().size)
        val other = repository.observeExplore(elsewhere).toList()

        assertEquals(1, other.size)
        assertFalse(other[0].fromCache)
        assertEquals(2, server.requestCount)
    }

    @Test
    fun memoClearedWhileARequestIsInFlightDoesNotStoreTheResult() = runTest {
        val h = newHarness()
        val memo = DeviceAreaMemo()
        val real = h.service<ExploreService>()
        var clearOnce = true
        val clearing = object : ExploreService by real {
            override suspend fun getExplore(lat: Double?, lon: Double?, placeId: String?, radiusM: Int?, limit: Int?): Response<ExploreResponseDto> {
                if (clearOnce) {
                    clearOnce = false
                    memo.clear() // sign-out while the response is on its way
                }
                return real.getExplore(lat, lon, placeId, radiusM, limit)
            }
        }
        val repository = NetworkExploreRepository(clearing, h.cache, h.snapshots(), memo)
        server.enqueue(json(200, Fixtures.explore("d1")))
        server.enqueue(json(200, Fixtures.explore("d1")))

        assertEquals(1, repository.observeExplore(device).toList().size)
        val next = repository.observeExplore(device).toList()

        assertEquals(1, next.size)
        assertFalse(next[0].fromCache)
        assertEquals(2, server.requestCount)
    }

    // ---- search ----

    @Test
    fun searchPaginatesAndCachesOnlyTheFirstPage() = runTest {
        val h = newHarness()
        val repository = NetworkSearchRepository(h.service<ExploreService>(), h.cache, h.snapshots())
        server.enqueue(json(200, Fixtures.searchPage("d1", next = "cursor-2")))
        server.enqueue(json(200, Fixtures.searchPage("d2", next = null)))

        val first = repository.search("  cola ", near = null, type = SearchType.DESTINATION) as DataResult.Success
        assertEquals("cursor-2", first.data.nextCursor)
        val firstUrl = h.takeRequest().url
        assertEquals("cola", firstUrl.queryParameter("q"))
        assertEquals("destination", firstUrl.queryParameter("type"))
        assertNull(firstUrl.queryParameter("cursor"))

        val second = repository.search("cola", near = null, cursor = "cursor-2", type = SearchType.DESTINATION) as DataResult.Success
        assertEquals(listOf("d2"), second.data.items.map { it.id })
        assertNull(second.data.nextCursor)
        assertEquals("cursor-2", h.takeRequest().url.queryParameter("cursor"))

        h.offline = true
        val cached = repository.search("Cola", near = null, type = SearchType.DESTINATION) as DataResult.Success
        assertEquals(listOf("d1"), cached.data.items.map { it.id })
        assertEquals(DataResult.Failure(RovaError.Offline), repository.search("cola", null, cursor = "cursor-2", type = SearchType.DESTINATION))
    }

    // ---- destination ----

    @Test
    fun observeDestinationEmitsCachedCopyThenRefreshAndOfflineCopy() = runTest {
        val h = newHarness()
        val repository = NetworkDestinationRepository(h.service<ExploreService>(), h.cache, h.snapshots())
        server.enqueue(json(200, Fixtures.destinationDetail("d1", name = "Cola Beach")))
        assertTrue(repository.refresh("d1") is DataResult.Success)

        server.enqueue(json(200, Fixtures.destinationDetail("d1", name = "Cola Beach (renamed)")))
        repository.observeDestination("d1").test {
            assertEquals("Cola Beach", (awaitItem() as DataResult.Success).data.name)
            assertEquals("Cola Beach (renamed)", (awaitItem() as DataResult.Success).data.name)
            cancelAndIgnoreRemainingEvents()
        }

        h.offline = true
        repository.observeDestination("d1").test {
            val cached = awaitItem() as DataResult.Success
            assertEquals("Cola Beach (renamed)", cached.data.name)
            val offline = awaitItem() as DataResult.Success
            assertTrue(offline.freshness.isStaleAt(h.clock.now.plusMillis(1)))
            assertEquals(CrowdClassification.ESTIMATED, offline.data.crowd?.classification)
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun destinationNotFoundDeletesTheCachedCopy() = runTest {
        val h = newHarness()
        val repository = NetworkDestinationRepository(h.service<ExploreService>(), h.cache, h.snapshots())
        server.enqueue(json(200, Fixtures.destinationDetail("d1")))
        repository.refresh("d1")
        server.enqueue(error(404, "not_found"))

        assertEquals(DataResult.Failure(RovaError.NotFound), repository.refresh("d1"))
        assertNull(h.cacheStore.get(CacheKey(CacheKeys.DESTINATION, "d1")))
        h.offline = true
        assertEquals(DataResult.Failure(RovaError.Offline), repository.refresh("d1"))
    }

    @Test
    fun nearbySendsRoundedCenterAndCategoriesAndIsNeverCached() = runTest {
        val h = newHarness()
        val repository = NetworkDestinationRepository(h.service<ExploreService>(), h.cache, h.snapshots())
        server.enqueue(json(200, Fixtures.destinationPage("d1", "d2", next = "c2")))

        val page = repository.nearby(Coordinates(15.123_456, 74.987_654), radiusMeters = 5000, categories = setOf("falls", "beach")) as DataResult.Success
        val url = h.takeRequest().url
        assertEquals("15.123", url.queryParameter("lat"))
        assertEquals("74.988", url.queryParameter("lon"))
        assertEquals("5000", url.queryParameter("radius_m"))
        assertEquals(listOf("beach", "falls"), url.queryParameterValues("category"))
        assertEquals("c2", page.data.nextCursor)

        h.offline = true
        assertEquals(DataResult.Failure(RovaError.Offline), repository.nearby(Coordinates(15.123_456, 74.987_654)))
    }

    // ---- hidden gems ----

    @Test
    fun hiddenGemsNeedACentreAndPlusRequiredDropsTheCache() = runTest {
        val h = newHarness()
        val repository = NetworkHiddenGemsRepository(h.service<ExploreService>(), h.cache, h.snapshots())
        val noCentre = AreaSelection.Manual(Area("a1", "Somewhere", null, center = null, bounds = null))
        assertTrue(repository.hiddenGems(noCentre) is DataResult.Failure)
        assertEquals(0, server.requestCount)

        server.enqueue(json(200, Fixtures.destinationPage("g1", distance = null)))
        val gems = repository.hiddenGems(southGoa) as DataResult.Success
        assertEquals("g1", gems.data.items.single().id)

        server.enqueue(error(403, ApiErrorCodes.PLUS_REQUIRED))
        assertEquals(ApiErrorCodes.PLUS_REQUIRED, ((repository.hiddenGems(southGoa) as DataResult.Failure).error as RovaError.Forbidden).code)
        h.offline = true
        assertEquals(DataResult.Failure(RovaError.Offline), repository.hiddenGems(southGoa))
    }

    @Test
    fun hiddenGemIsNotFoundUnlessTheServerMarksIt() = runTest {
        val h = newHarness()
        val repository = NetworkHiddenGemsRepository(h.service<ExploreService>(), h.cache, h.snapshots())
        server.enqueue(json(200, Fixtures.destinationDetail("d1", hiddenGem = false)))
        assertEquals(DataResult.Failure(RovaError.NotFound), repository.hiddenGem("d1"))

        server.enqueue(json(200, Fixtures.destinationDetail("g1", hiddenGem = true)))
        assertEquals("g1", (repository.hiddenGem("g1") as DataResult.Success).data.id)
    }

    @Test
    fun undecodableCacheIsTreatedAsMissAndDeleted() = runTest {
        val h = newHarness()
        val repository = NetworkDestinationRepository(h.service<ExploreService>(), h.cache, h.snapshots())
        val key = CacheKey(CacheKeys.DESTINATION, "d1")
        h.cacheStore.put(key, """{"unexpected":true}""", asOf = null, validUntil = null)
        h.offline = true

        assertEquals(DataResult.Failure(RovaError.Offline), repository.refresh("d1"))
        assertNull(h.cacheStore.get(key))
    }

    // ---- data attributions (contract 0.6.0) ----

    private val osmAttribution = """{"source_name":"OpenStreetMap","license_name":"ODbL 1.0","license_url":null,
        "text":"© OpenStreetMap contributors","source_url":null,"attribution_url":"https://www.openstreetmap.org/copyright",
        "license_notice":"Contains information from OpenStreetMap (ODbL).","database_url":null}"""

    private fun String.withAttributions(): String = dropLast(1) + ""","attributions":[$osmAttribution]}"""

    @Test
    fun attributionsReachTheDomainAndSurviveTheOfflineCopy() = runTest {
        val h = newHarness()
        val explore = NetworkExploreRepository(h.service<ExploreService>(), h.cache, h.snapshots(), DeviceAreaMemo())
        val search = NetworkSearchRepository(h.service<ExploreService>(), h.cache, h.snapshots())
        val destinations = NetworkDestinationRepository(h.service<ExploreService>(), h.cache, h.snapshots())
        val gems = NetworkHiddenGemsRepository(h.service<ExploreService>(), h.cache, h.snapshots())
        server.enqueue(json(200, Fixtures.explore("d1").withAttributions()))
        server.enqueue(json(200, Fixtures.searchPage("d1").withAttributions()))
        server.enqueue(json(200, Fixtures.destinationPage("d1").withAttributions()))
        server.enqueue(json(200, Fixtures.destinationPage("d1").withAttributions()))
        server.enqueue(json(200, Fixtures.destinationDetail("d1").dropLast(1) + ""","boundary_type":"mapped","attributions":[$osmAttribution]}"""))

        val sources = listOf("OpenStreetMap")
        assertEquals(sources, (explore.explore(southGoa) as DataResult.Success).data.attributions.map { it.sourceName })
        val page = (search.search("cola", near = null, type = SearchType.DESTINATION) as DataResult.Success).data
        assertEquals("https://www.openstreetmap.org/copyright", page.attributions.single().attributionUrl)
        assertEquals("Contains information from OpenStreetMap (ODbL).", page.attributions.single().licenseNotice)
        assertEquals(sources, (destinations.nearby(Coordinates(15.1, 74.1)) as DataResult.Success).data.attributions.map { it.sourceName })
        assertEquals(sources, (gems.hiddenGems(southGoa) as DataResult.Success).data.attributions.map { it.sourceName })
        val detail = (destinations.refresh("d1") as DataResult.Success).data
        assertEquals(sources, detail.attributions.map { it.sourceName })
        assertEquals(com.rova.core.model.BoundaryType.MAPPED, detail.boundaryType)

        // Cached copies keep their attributions (OSM_LICENSING.md section 5).
        h.offline = true
        assertEquals(sources, (explore.explore(southGoa) as DataResult.Success).data.attributions.map { it.sourceName })
        assertEquals(sources, (search.search("cola", near = null, type = SearchType.DESTINATION) as DataResult.Success).data.attributions.map { it.sourceName })
        assertEquals(sources, (gems.hiddenGems(southGoa) as DataResult.Success).data.attributions.map { it.sourceName })
        assertEquals(sources, (destinations.refresh("d1") as DataResult.Success).data.attributions.map { it.sourceName })
    }
}
