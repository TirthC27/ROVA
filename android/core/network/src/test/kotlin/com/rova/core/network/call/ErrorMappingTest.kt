package com.rova.core.network.call

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.network.service.ExploreService
import com.rova.core.network.testing.TestApi.Companion.api
import com.rova.core.network.testing.errorBody
import com.rova.core.network.testing.json
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** safeApiCall error mapping for every code in the API_ROUTES.md error catalogue. */
class ErrorMappingTest {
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

    private data class Case(val status: Int, val code: String, val expected: (String) -> RovaError)

    private fun validation(status: Int) = { code: String ->
        RovaError.Validation(message = "msg", code = code, requestId = "req-12345678", httpStatus = status)
    }

    private val forbidden = { code: String -> RovaError.Forbidden(code, "msg", "req-12345678") }
    private val sessionExpired = { _: String -> RovaError.SessionExpired }
    private val notFound = { _: String -> RovaError.NotFound }
    private fun server(status: Int) = { code: String -> RovaError.Server(status, code, "msg", "req-12345678") }
    private fun notConfigured(what: String) = { _: String -> RovaError.NotConfigured(what) }

    private val cases: List<Case> = buildList {
        listOf("invalid_cursor", "invalid_idempotency_key").forEach { add(Case(400, it, validation(400))) }
        listOf(
            "unauthorized", "invalid_token", "token_expired", "session_revoked", "invalid_refresh_token",
            "refresh_token_reused", "invalid_service_key", "service_key_required", "invalid_webhook_signature",
        ).forEach { add(Case(401, it, sessionExpired)) }
        listOf("invalid_id_token", "id_token_expired", "id_token_replayed").forEach { add(Case(401, it, forbidden)) }
        listOf(
            "plus_required", "consent_required", "admin_required", "reviewer_required", "scope_required",
            "account_suspended", "purchase_account_mismatch", "cannot_vote_own", "cannot_react_own", "not_a_creator",
            "invalid_download_token", "download_link_expired",
        ).forEach { add(Case(403, it, forbidden)) }
        listOf("not_found", "package_not_available", "invalid_referral_code").forEach { add(Case(404, it, notFound)) }
        listOf(
            "purchase_belongs_to_another_account", "creator_capacity_reached", "application_exists",
            "application_not_pending", "already_creator", "already_reviewed", "referral_already_applied",
            "alert_limit_reached", "idempotency_in_progress",
        ).forEach { add(Case(409, it, validation(409))) }
        listOf(
            "validation_failed", "location_required", "location_not_verified", "unknown_category", "unknown_product",
            "product_kind_mismatch", "product_mismatch", "trip_pass_duration_invalid", "self_referral",
            "creators_cannot_be_referred", "referral_window_closed", "already_subscribed", "terms_version_mismatch",
            "idempotency_key_reused", "purchase_not_found",
        ).forEach { add(Case(422, it, validation(422))) }
        add(Case(503, "google_sign_in_not_configured", notConfigured("google_sign_in")))
        add(Case(503, "billing_not_configured", notConfigured("billing")))
        add(Case(503, "push_not_configured", notConfigured("push")))
        add(Case(503, "storage_not_configured", notConfigured("storage")))
        add(Case(503, "creator_terms_not_published", notConfigured("creator_terms")))
        add(Case(503, "identity_provider_unavailable", server(503)))
        add(Case(503, "billing_provider_unavailable", server(503)))
        add(Case(500, "internal_error", server(500)))
    }

    @Test
    fun everyDocumentedErrorCodeMapsToRovaError() = runTest {
        val service = server.api().service<ExploreService>()
        val problems = mutableListOf<String>()
        cases.forEach { case ->
            server.enqueue(json(case.status, errorBody(case.code)))
            val result = safeApiCall({ service.getDestination("d1") })
            val expected = DataResult.Failure(case.expected(case.code))
            if (result != expected) problems += "${case.status} ${case.code}: expected $expected, got $result"
        }
        assertTrue("Error mapping problems:\n" + problems.joinToString("\n"), problems.isEmpty())
        assertEquals(cases.size, server.requestCount)
    }

    @Test
    fun rateLimitedReadsRetryAfter() = runTest {
        val service = server.api().service<ExploreService>()
        server.enqueue(json(429, errorBody("rate_limited"), "Retry-After" to "30"))
        assertEquals(DataResult.Failure(RovaError.RateLimited(30)), safeApiCall({ service.getDestination("d1") }))
    }

    @Test
    fun fieldErrorsAreMappedByField() = runTest {
        val service = server.api().service<ExploreService>()
        val fieldErrors = """[{"field":"q","code":"too_short","message":"At least 2 characters"}]"""
        server.enqueue(json(422, errorBody("validation_failed", fieldErrors = fieldErrors)))
        val result = safeApiCall({ service.search("a") }) as DataResult.Failure
        val error = result.error as RovaError.Validation
        assertEquals(mapOf("q" to "At least 2 characters"), error.fieldErrors)
        assertEquals("validation_failed", error.code)
    }

    @Test
    fun fastApiValidationBodyIsMapped() = runTest {
        val service = server.api().service<ExploreService>()
        server.enqueue(json(422, """{"detail":[{"loc":["body","id_token"],"msg":"too short","type":"string_too_short"}]}"""))
        val error = (safeApiCall({ service.getDestination("d1") }) as DataResult.Failure).error as RovaError.Validation
        assertEquals("validation_failed", error.code)
        assertEquals(mapOf("id_token" to "too short"), error.fieldErrors)
    }

    @Test
    fun requestIdFallsBackToTheResponseHeader() = runTest {
        val service = server.api().service<ExploreService>()
        server.enqueue(json(502, "Bad gateway", "X-Request-ID" to "hdr-req-1"))
        assertEquals(
            DataResult.Failure(RovaError.Server(502, null, null, "hdr-req-1")),
            safeApiCall({ service.getDestination("d1") }),
        )
    }

    @Test
    fun clientSendsARequestIdAndTracksTheEcho() = runTest {
        val api = server.api()
        server.enqueue(json(404, errorBody("not_found"), "X-Request-ID" to "echoed-id-1"))
        safeApiCall({ api.service<ExploreService>().getDestination("d1") })
        val sent = server.takeRequest().headers["X-Request-ID"]
        assertTrue("client request id: $sent", sent != null && sent.length in 8..64)
        assertEquals("echoed-id-1", api.requestIdTracker.lastRequestId)
    }

    @Test
    fun unreachableServerIsOffline() = runTest {
        val service = server.api().service<ExploreService>()
        server.close()
        assertEquals(DataResult.Failure(RovaError.Offline), safeApiCall({ service.getDestination("d1") }))
    }

    @Test
    fun undecodableSuccessBodyIsUnknownNotACrash() = runTest {
        val service = server.api().service<ExploreService>()
        server.enqueue(json(200, """{"id":"d1"}"""))
        val result = safeApiCall({ service.getDestination("d1") })
        assertTrue("$result", result is DataResult.Failure && result.error is RovaError.Unknown)
    }
}
