package com.rova.core.network.call

import com.rova.core.common.result.DataResult
import com.rova.core.model.BoundaryType
import com.rova.core.model.GeoBounds
import com.rova.core.network.RovaJson
import com.rova.core.network.dto.BoundaryDetailDto
import com.rova.core.network.dto.BoundaryTypeDto
import com.rova.core.network.dto.ConfidenceDto
import com.rova.core.network.dto.DestinationDetailDto
import com.rova.core.network.dto.DestinationPageDto
import com.rova.core.network.dto.OsmRoleDto
import com.rova.core.network.dto.OsmTypeDto
import com.rova.core.network.dto.QuietNearbyResponseDto
import com.rova.core.network.mapper.toBboxQuery
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.mapper.withAttributions
import com.rova.core.network.service.ExploreService
import com.rova.core.network.testing.TestApi.Companion.api
import com.rova.core.network.testing.json
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/**
 * Contract 0.5.0 (venues, boundaries, `bbox`), 0.6.0 (`attributions`) and 0.7.0 (Quiet Nearby
 * `attributions`) on the wire and in the mappers.
 */
class VenuesAndAttributionsTest {
    private lateinit var server: MockWebServer
    private val json = RovaJson.instance

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.close()
    }

    @Test
    fun listDestinationsSendsTheViewportAsBbox() = runTest {
        server.enqueue(json(200, page(attributions = "")))
        val viewport = GeoBounds(south = 15.2, west = 73.9, north = 15.6, east = 74.25)
        safeApiCall({ server.api().service<ExploreService>().listDestinations(bbox = viewport.toBboxQuery()) })
        val url = server.takeRequest().url
        assertEquals("/api/v1/destinations", url.encodedPath)
        assertEquals("73.9,15.2,74.25,15.6", url.queryParameter("bbox"))
        assertNull(url.queryParameter("lat"))
        assertNull(url.queryParameter("radius_m"))
    }

    @Test
    fun boundaryRequestUsesTheContractPathAndDetailValue() = runTest {
        server.enqueue(
            json(
                200,
                """{"destination_id":"d1","boundary":{"type":"mapped","confidence":"high","source_ref":"way/123",
                   "source_url":"https://www.openstreetmap.org/way/123","area_m2":5120.5,"flags":["repaired"],
                   "updated_at":"2026-12-20T08:00:00Z"},
                   "geometry":{"type":"Polygon","coordinates":[[[73.9,15.2],[73.91,15.2],[73.91,15.21],[73.9,15.2]]]},
                   "detail":"simplified","tolerance_m":5.0,"vertex_count":4,"attribution":$OSM}""",
            ),
        )
        val result = safeApiCall({
            server.api().service<ExploreService>().getDestinationBoundary("d1", detail = BoundaryDetailDto.SIMPLIFIED, toleranceM = 5.0)
        })
        val url = server.takeRequest().url
        assertEquals("/api/v1/destinations/d1/boundary", url.encodedPath)
        assertEquals("simplified", url.queryParameter("detail"))
        assertEquals("5.0", url.queryParameter("tolerance_m"))
        val dto = (result as DataResult.Success).data
        assertEquals(BoundaryTypeDto.MAPPED, dto.boundary.type)
        assertEquals(ConfidenceDto.HIGH, dto.boundary.confidence)
        assertEquals("Polygon", dto.geometry?.get("type")?.toString()?.trim('"'))
        assertEquals("https://www.openstreetmap.org/copyright", dto.attribution.toDomain().attributionUrl)
    }

    @Test
    fun pointOnlyBoundaryHasNoGeometry() {
        val dto = json.decodeFromString(
            com.rova.core.network.dto.DestinationBoundaryDto.serializer(),
            """{"destination_id":"d1","boundary":{"type":"none","confidence":null,"source_ref":null,"source_url":null,
               "area_m2":null,"flags":[],"updated_at":null},"geometry":null,"detail":"simplified","tolerance_m":null,
               "vertex_count":null,"attribution":$OSM}""",
        )
        assertEquals(BoundaryTypeDto.NONE, dto.boundary.type)
        assertNull(dto.geometry)
    }

    @Test
    fun pageAttributionsAreMappedForTheListCredit() {
        val dto = json.decodeFromString(DestinationPageDto.serializer(), page(attributions = ""","attributions":[$OSM,$WIKIDATA]"""))
        val page = dto.toPage { it.toDomain() }.withAttributions(dto.attributions)
        assertEquals(listOf("OpenStreetMap", "Wikidata"), page.attributions.map { it.sourceName })
        val osm = page.attributions.first()
        assertEquals("https://www.openstreetmap.org/copyright", osm.attributionUrl)
        assertTrue(osm.licenseNotice!!.contains("Open Database License"))
        assertNull("ROVA-OpenData is not published yet", osm.databaseUrl)
        assertNull(page.attributions[1].licenseNotice)
        assertEquals(BoundaryType.ASSOCIATED, page.items.single().boundaryType)
    }

    @Test
    fun responsesWithoutTheNewFieldsStillDecode() {
        // A 0.4.0-shaped page: no attributions, no subcategory, no boundary_type.
        val dto = json.decodeFromString(DestinationPageDto.serializer(), page(attributions = "", boundary = ""))
        assertEquals(emptyList<Any>(), dto.attributions)
        assertEquals(BoundaryTypeDto.NONE, dto.items.single().boundaryType)
        assertEquals(BoundaryType.NONE, dto.items.single().toDomain().boundaryType)
        assertEquals(emptyList<Any>(), dto.toPage { it.toDomain() }.withAttributions(dto.attributions).attributions)
    }

    @Test
    fun quietNearbyAttributionsAreMappedAndOptional() {
        val body = """{"origin":{"lat":15.0,"lon":74.0},"origin_destination_id":null,"origin_crowd":null,"alternatives":[],
            "availability":"no_candidates","freshness":{"generated_at":"2026-12-25T08:00:00Z","as_of":null,"stale_after":null,
            "max_age_seconds":300}"""
        val with = json.decodeFromString(QuietNearbyResponseDto.serializer(), "$body,\"attributions\":[$OSM,$WIKIDATA]}")
        assertEquals(listOf("OpenStreetMap", "Wikidata"), with.toDomain().attributions.map { it.sourceName })
        assertEquals("https://www.openstreetmap.org/copyright", with.toDomain().attributions.first().attributionUrl)
        // A 0.6.0-shaped response has no attributions: the screen keeps the static OSM credit.
        val without = json.decodeFromString(QuietNearbyResponseDto.serializer(), "$body}")
        assertEquals(emptyList<Any>(), without.toDomain().attributions)
    }

    @Test
    fun unknownBoundaryTypeClaimsNoShape() {
        val dto = json.decodeFromString(DestinationPageDto.serializer(), page(attributions = "", boundary = ""","boundary_type":"surveyed""""))
        assertEquals(BoundaryTypeDto.UNKNOWN, dto.items.single().boundaryType)
        assertEquals(BoundaryType.NONE, dto.items.single().toDomain().boundaryType)
    }

    @Test
    fun destinationDetailCarriesVenueAndAttributions() {
        val dto = json.decodeFromString(DestinationDetailDto.serializer(), detail())
        assertEquals(OsmTypeDto.WAY, dto.venue?.osm?.single()?.osmType)
        assertEquals(OsmRoleDto.PRIMARY, dto.venue?.osm?.single()?.role)
        assertEquals(12_345_678_901L, dto.venue?.osm?.single()?.osmId)
        assertEquals("मंदिर", dto.venue?.localizedNames?.get("hi"))
        val destination = dto.toDomain()
        assertEquals(BoundaryType.MAPPED, destination.boundaryType)
        assertEquals(listOf("OpenStreetMap"), destination.attributions.map { it.sourceName })
        assertEquals("https://github.com/TirthC27/ROVA-OpenData", destination.attributions.single().databaseUrl)
    }

    private fun page(attributions: String, boundary: String = ""","subcategory":"beach","boundary_type":"associated""""): String =
        """{"items":[{"id":"d1","name":"Cola Beach","category":"beach","category_label":"Beach"$boundary,
           "location":{"lat":15.05,"lon":74.0},"place":null,"country_code":"IN","distance_m":null,"primary_photo":null,
           "is_hidden_gem":false,"crowd":null}],"next_cursor":null,
           "freshness":{"generated_at":"2026-12-17T10:55:00Z","as_of":null,"stale_after":null,"max_age_seconds":300}$attributions}"""

    private fun detail(): String {
        val osmWithDatabase = OSM.replace(""""database_url":null""", """"database_url":"https://github.com/TirthC27/ROVA-OpenData"""")
        return """{"id":"d1","name":"Shri Mangesh Temple","category":"temple","category_label":"Temple","subcategory":"hindu_temple",
           "boundary_type":"mapped","location":{"lat":15.4,"lon":74.0},"place":null,"country_code":"IN","distance_m":null,
           "primary_photo":null,"is_hidden_gem":false,"crowd":null,"description":null,"description_attribution":null,"photos":[],
           "opening_hours":{"status":"unknown","timezone":"Asia/Kolkata","weekly":[],"open_now":null,"verified_at":null,"source_name":null},
           "provenance":$OSM,"related":[],
           "navigation":{"destination":{"lat":15.4,"lon":74.0},"geo_uri":"geo:15.4,74.0","offline_routing_available":false},
           "in_wishlist":null,"updated_at":"2026-12-20T08:00:00Z",
           "venue":{"subcategory":"hindu_temple","alt_names":[],"localized_names":{"hi":"मंदिर"},"admin_region":"Goa",
             "locality":"Ponda","website":null,"opening_hours_raw":null,
             "osm":[{"osm_type":"way","osm_id":12345678901,"role":"primary","url":"https://www.openstreetmap.org/way/12345678901"}],
             "boundary":{"type":"mapped","confidence":"medium","source_ref":"way/12345678901","source_url":null,"area_m2":900.0,
               "flags":["multi_component"],"updated_at":null},
             "source_updated_at":null,"last_synced_at":"2026-12-24T00:00:00Z"},
           "attributions":[$osmWithDatabase]}"""
    }

    private companion object {
        const val OSM = """{"source_name":"OpenStreetMap","license_name":"ODbL 1.0",
            "license_url":"https://opendatacommons.org/licenses/odbl/1-0/","text":"© OpenStreetMap contributors","source_url":null,
            "attribution_url":"https://www.openstreetmap.org/copyright",
            "license_notice":"Contains information from OpenStreetMap, which is made available here under the Open Database License (ODbL).",
            "database_url":null}"""
        const val WIKIDATA = """{"source_name":"Wikidata","license_name":"CC0 1.0",
            "license_url":"https://creativecommons.org/publicdomain/zero/1.0/","text":"Data from Wikidata","source_url":null}"""
    }
}
