package com.rova.core.network.call

import com.rova.core.common.config.AppMode
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.DemoEnvironment
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.model.CrowdClassification
import com.rova.core.model.DestinationSummary
import com.rova.core.network.ApiBaseUrl
import com.rova.core.network.dto.ConsentPurposeDto
import com.rova.core.network.dto.ConsentUpdateDto
import com.rova.core.network.dto.MarketDto
import com.rova.core.network.dto.ReactionKindDto
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.service.AuthService
import com.rova.core.network.service.BillingService
import com.rova.core.network.service.ExploreService
import com.rova.core.network.service.FootprintsService
import com.rova.core.network.service.ProfileService
import com.rova.core.network.testing.TestApi
import com.rova.core.network.testing.TestApi.Companion.api
import com.rova.core.network.testing.json
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.time.Instant

class BaseUrlAndPaginationTest {
    private lateinit var server: MockWebServer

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
    fun missingBaseUrlFailsWithoutSendingARequest() = runTest {
        val api = TestApi(baseUrl = null)
        val explore = safeApiCall({ api.service<ExploreService>().getDestination("d1") })
        val auth = safeApiCall({ api.service<AuthService>().refreshSession(com.rova.core.network.dto.RefreshRequestDto("r".repeat(32))) })
        assertEquals(DataResult.Failure(RovaError.NotConfigured("api")), explore)
        assertEquals(DataResult.Failure(RovaError.NotConfigured("api")), auth)
        assertEquals(0, server.requestCount)
    }

    @Test
    fun baseUrlIsTheHostRoot() {
        assertEquals("https://api.example.org/", ApiBaseUrl.resolve("https://api.example.org", BuildEnvironment.RELEASE).toString())
        assertEquals("https://api.example.org/", ApiBaseUrl.resolve("https://api.example.org/api/v1/", BuildEnvironment.RELEASE).toString())
        assertEquals("https://api.example.org:8443/", ApiBaseUrl.resolve("https://api.example.org:8443/", BuildEnvironment.STAGING).toString())
        assertNull("other paths are rejected", ApiBaseUrl.resolve("https://api.example.org/rova", BuildEnvironment.RELEASE))
        assertNull("cleartext only in DEBUG and PERF", ApiBaseUrl.resolve("http://10.0.2.2:8000", BuildEnvironment.RELEASE))
        assertNull("cleartext only in DEBUG and PERF", ApiBaseUrl.resolve("http://10.0.2.2:8000", BuildEnvironment.STAGING))
        assertEquals("http://10.0.2.2:8000/", ApiBaseUrl.resolve("http://10.0.2.2:8000", BuildEnvironment.DEBUG).toString())
        assertEquals("http://10.0.2.2:8000/", ApiBaseUrl.resolve("http://10.0.2.2:8000", BuildEnvironment.PERF).toString())
        assertEquals("https://api.example.org/", ApiBaseUrl.resolve("https://api.example.org", BuildEnvironment.PERF).toString())
        assertNull(ApiBaseUrl.resolve("http://10.0.2.2:8000/rova", BuildEnvironment.PERF))
        assertNull(ApiBaseUrl.resolve("https://user:pw@api.example.org", BuildEnvironment.RELEASE))
        assertNull(ApiBaseUrl.resolve("https://api.example.org/?x=1", BuildEnvironment.RELEASE))
        assertNull(ApiBaseUrl.resolve("  ", BuildEnvironment.DEBUG))
    }

    @Test
    fun demoModeUsesTheConfiguredDemoBackend() {
        val demo = TestApi.testConfig("http://127.0.0.1:8000", AppMode.DEMO)
        assertEquals("http://127.0.0.1:8000/", ApiBaseUrl.resolve(demo).toString())
        assertNotEquals(DemoEnvironment.BASE_URL, ApiBaseUrl.resolve(demo).toString())
        val live = TestApi.testConfig("https://live.example.org/", AppMode.LIVE)
        assertEquals("https://live.example.org/", ApiBaseUrl.resolve(live).toString())
    }

    @Test
    fun servicePathsAreTheContractPaths() = runTest {
        server.enqueue(json(200, page(listOf("d1"), next = null)))
        safeApiCall({ server.api().service<ExploreService>().listDestinations(lat = 15.0, lon = 74.0, category = listOf("beach", "falls")) })
        val url = server.takeRequest().url
        assertEquals("/api/v1/destinations", url.encodedPath)
        assertEquals(listOf("beach", "falls"), url.queryParameterValues("category"))
        assertNull("unset optional parameters are omitted", url.queryParameter("cursor"))

        // Enum path and query parameters are sent as their contract values.
        val api = server.api()
        server.enqueue(json(200, """{"same_experience_count":1,"helpful_count":0,"my_reactions":["same_experience"]}"""))
        safeApiCall({ api.service<FootprintsService>().addFootprintReaction("f1", ReactionKindDto.SAME_EXPERIENCE) })
        assertEquals("/api/v1/footprints/f1/reactions/same_experience", server.takeRequest().url.encodedPath)
        server.enqueue(json(200, """{"market":"INTL","plans":[],"billing_account_id":null}"""))
        safeApiCall({ api.service<BillingService>().listPlans(MarketDto.INTL) })
        assertEquals("INTL", server.takeRequest().url.queryParameter("market"))
        server.enqueue(json(200, "{}"))
        safeApiCall({ api.service<ProfileService>().setConsent(ConsentPurposeDto.COMMUNITY_SHARING, ConsentUpdateDto(true, "2026-12")) })
        val consent = server.takeRequest()
        assertEquals("/api/v1/me/consents/community_sharing", consent.url.encodedPath)
        assertEquals("""{"granted":true,"policy_version":"2026-12"}""", consent.body?.utf8())
    }

    @Test
    fun collectAllPagesFollowsOpaqueCursors() = runTest {
        val service = server.api().service<ExploreService>()
        server.enqueue(json(200, page(listOf("d1", "d2"), next = "c%2F1==")))
        server.enqueue(json(200, page(listOf("d3"), next = "opaque-2")))
        server.enqueue(json(200, page(listOf("d4"), next = null)))

        val result = collectAllPages { cursor ->
            safeApiCall({ service.listDestinations(lat = 15.0, lon = 74.0, cursor = cursor) }) { dto -> dto.toPage { it.toDomain() } }
        }

        val items = (result as DataResult.Success<List<DestinationSummary>>).data
        assertEquals(listOf("d1", "d2", "d3", "d4"), items.map { it.id })
        assertTrue("missing crowd data is unavailable", items.all { it.crowd?.classification == CrowdClassification.UNAVAILABLE })
        assertEquals(Instant.parse("2026-12-17T11:00:00Z"), result.freshness.validUntil)
        assertEquals(300L, result.freshness.maxAgeSeconds)
        assertNull(server.takeRequest().url.queryParameter("cursor"))
        assertEquals("c%2F1==", server.takeRequest().url.queryParameter("cursor"))
        assertEquals("opaque-2", server.takeRequest().url.queryParameter("cursor"))
    }

    @Test
    fun repeatedCursorEndsPaginationAndFailuresStopIt() = runTest {
        val service = server.api().service<ExploreService>()
        server.enqueue(json(200, page(listOf("d1"), next = "same")))
        server.enqueue(json(200, page(listOf("d2"), next = "same")))
        val looped = collectAllPages { cursor ->
            safeApiCall({ service.listDestinations(lat = 1.0, lon = 1.0, cursor = cursor) }) { dto -> dto.toPage { it.toDomain() } }
        }
        assertEquals(2, (looped as DataResult.Success).data.size)

        server.enqueue(json(200, page(listOf("d1"), next = "next")))
        server.enqueue(json(503, """{"code":"internal_error","message":"m","request_id":"r-12345678"}"""))
        val failed = collectAllPages { cursor ->
            safeApiCall({ service.listDestinations(lat = 1.0, lon = 1.0, cursor = cursor) }) { dto -> dto.toPage { it.toDomain() } }
        }
        assertTrue(failed is DataResult.Failure && failed.error is RovaError.Server)
    }

    private fun page(ids: List<String>, next: String?): String {
        val items = ids.joinToString(",") { id ->
            """{"id":"$id","name":"Place $id","category":"beach","category_label":"Beach","location":{"lat":15.05,"lon":74.0},
               "place":null,"country_code":"IN","distance_m":null,"primary_photo":null,"is_hidden_gem":false,"crowd":null}"""
        }
        val cursor = next?.let { "\"$it\"" } ?: "null"
        return """{"items":[$items],"next_cursor":$cursor,
            "freshness":{"generated_at":"2026-12-17T10:55:00Z","as_of":null,"stale_after":"2026-12-17T11:00:00Z","max_age_seconds":300}}"""
    }
}
