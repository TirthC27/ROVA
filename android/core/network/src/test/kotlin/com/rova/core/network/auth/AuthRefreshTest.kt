package com.rova.core.network.auth

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.network.call.safeApiCallNoContent
import com.rova.core.network.service.NotificationsService
import com.rova.core.network.testing.FakeTokenSource
import com.rova.core.network.testing.TestApi.Companion.api
import com.rova.core.network.testing.errorBody
import com.rova.core.network.testing.json
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.withContext
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** 401 -> single-flight refresh -> retry, and session revocation (AUTHENTICATION.md client rules). */
class AuthRefreshTest {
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

    private fun noContent() = MockResponse(code = 204)

    @Test
    fun expiredTokenIsRefreshedOnceAndTheRequestRetried() = runTest {
        val tokens = FakeTokenSource(initialToken = "old-access-token")
        val service = server.api(tokens).service<NotificationsService>()
        server.enqueue(json(401, errorBody("token_expired")))
        server.enqueue(noContent())

        val result = safeApiCallNoContent { service.markAllNotificationsRead() }

        assertEquals(DataResult.Success(Unit), result)
        assertEquals(1, tokens.refreshCount.get())
        assertEquals(0, tokens.revokeCount.get())
        assertEquals("Bearer old-access-token", server.takeRequest().headers["Authorization"])
        assertEquals("Bearer new-access-token", server.takeRequest().headers["Authorization"])
    }

    @Test
    fun concurrent401sCauseExactlyOneRefresh() = runTest {
        val tokens = FakeTokenSource(initialToken = "old-access-token", refreshDelayMillis = 300)
        val service = server.api(tokens).service<NotificationsService>()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse =
                if (request.headers["Authorization"] == "Bearer new-access-token") {
                    noContent()
                } else {
                    json(401, errorBody("token_expired"))
                }
        }

        val results = withContext(Dispatchers.IO) {
            (1..8).map { async { safeApiCallNoContent { service.markAllNotificationsRead() } } }.awaitAll()
        }

        assertTrue("all calls succeed after one refresh: $results", results.all { it == DataResult.Success(Unit) })
        assertEquals("refresh calls", 1, tokens.refreshCount.get())
        assertEquals(0, tokens.revokeCount.get())
    }

    @Test
    fun failedRefreshRevokesTheSession() = runTest {
        val tokens = FakeTokenSource(initialToken = "old-access-token", refreshTo = null)
        val service = server.api(tokens).service<NotificationsService>()
        server.enqueue(json(401, errorBody("token_expired")))

        val result = safeApiCallNoContent { service.markAllNotificationsRead() }

        assertEquals(DataResult.Failure(RovaError.SessionExpired), result)
        assertEquals(1, tokens.refreshCount.get())
        assertEquals(1, tokens.revokeCount.get())
        assertEquals("no retry without a new token", 1, server.requestCount)
    }

    @Test
    fun revokedSessionIsNotRefreshed() = runTest {
        val tokens = FakeTokenSource(initialToken = "old-access-token")
        val service = server.api(tokens).service<NotificationsService>()
        server.enqueue(json(401, errorBody("session_revoked")))

        val result = safeApiCallNoContent { service.markAllNotificationsRead() }

        assertEquals(DataResult.Failure(RovaError.SessionExpired), result)
        assertEquals(0, tokens.refreshCount.get())
        assertEquals(1, tokens.revokeCount.get())
    }

    @Test
    fun rejectedRetryRevokesTheSession() = runTest {
        val tokens = FakeTokenSource(initialToken = "old-access-token")
        val service = server.api(tokens).service<NotificationsService>()
        server.enqueue(json(401, errorBody("token_expired")))
        server.enqueue(json(401, errorBody("token_expired")))

        val result = safeApiCallNoContent { service.markAllNotificationsRead() }

        assertEquals(DataResult.Failure(RovaError.SessionExpired), result)
        assertEquals(1, tokens.refreshCount.get())
        assertEquals(1, tokens.revokeCount.get())
        assertEquals(2, server.requestCount)
    }

    @Test
    fun signedOutRequestsAreNotRetried() = runTest {
        val tokens = FakeTokenSource(initialToken = null)
        val service = server.api(tokens).service<NotificationsService>()
        server.enqueue(json(401, errorBody("unauthorized")))

        assertEquals(DataResult.Failure(RovaError.SessionExpired), safeApiCallNoContent { service.markAllNotificationsRead() })
        assertEquals(null, server.takeRequest().headers["Authorization"])
        assertEquals(0, tokens.refreshCount.get())
        assertEquals(0, tokens.revokeCount.get())
    }
}
