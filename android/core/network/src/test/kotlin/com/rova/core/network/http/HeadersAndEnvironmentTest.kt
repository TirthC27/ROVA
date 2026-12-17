package com.rova.core.network.http

import com.rova.core.common.result.DataResult
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.call.safeApiCallNoContent
import com.rova.core.network.dto.SupportCategoryDto
import com.rova.core.network.dto.SupportCreateDto
import com.rova.core.network.service.NotificationsService
import com.rova.core.network.service.SupportService
import com.rova.core.network.service.WishlistService
import com.rova.core.network.testing.FakeTokenSource
import com.rova.core.network.testing.TestApi
import com.rova.core.network.testing.TestApi.Companion.api
import com.rova.core.network.testing.errorBody
import com.rova.core.network.testing.json
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
import okhttp3.Headers
import okhttp3.Interceptor
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.util.Collections

/** Idempotency-Key stability, header order, and environment (DEMO) interceptors after auth. */
class HeadersAndEnvironmentTest {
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

    private val supportCreated = """{"id":"t1","status":"open","created_at":"2026-12-17T10:24:00Z"}"""
    private val supportBody = SupportCreateDto(SupportCategoryDto.MAPS, "Download stuck", "The download stops at 40 percent.")

    @Test
    fun idempotencyKeyIsStableAcrossTheAuthRetry() = runTest {
        val service = server.api(FakeTokenSource("old-access-token")).service<SupportService>()
        server.enqueue(json(401, errorBody("token_expired")))
        server.enqueue(json(201, supportCreated))

        val result = safeApiCall({ service.createSupportRequest(supportBody) })

        assertTrue("$result", result is DataResult.Success)
        val first = server.takeRequest()
        val retry = server.takeRequest()
        val key = first.headers[RovaHeaders.IDEMPOTENCY_KEY]
        assertNotNull("an Idempotency-Key is added", key)
        assertTrue("8-128 ASCII characters", key!!.length in 8..128 && key.all { it.code in 33..126 })
        assertEquals("the retry reuses the key", key, retry.headers[RovaHeaders.IDEMPOTENCY_KEY])
        assertEquals("the retry reuses the request id", first.headers[RovaHeaders.REQUEST_ID], retry.headers[RovaHeaders.REQUEST_ID])
        assertEquals("Bearer new-access-token", retry.headers[RovaHeaders.AUTHORIZATION])
    }

    @Test
    fun explicitIdempotencyKeyFromAQueuedMutationIsKept() = runTest {
        val service = server.api().service<SupportService>()
        server.enqueue(json(201, supportCreated))
        safeApiCall({ service.createSupportRequest(supportBody, idempotencyKey = "queued-mutation-0001") })
        assertEquals("queued-mutation-0001", server.takeRequest().headers[RovaHeaders.IDEMPOTENCY_KEY])
    }

    @Test
    fun separateCallsGetSeparateKeys() = runTest {
        val service = server.api().service<SupportService>()
        server.enqueue(json(201, supportCreated))
        server.enqueue(json(201, supportCreated))
        safeApiCall({ service.createSupportRequest(supportBody) })
        safeApiCall({ service.createSupportRequest(supportBody) })
        val a = server.takeRequest().headers[RovaHeaders.IDEMPOTENCY_KEY]
        val b = server.takeRequest().headers[RovaHeaders.IDEMPOTENCY_KEY]
        assertTrue(a != null && b != null && a != b)
    }

    @Test
    fun operationsWithoutIdempotencyInTheContractGetNoKey() = runTest {
        val service = server.api(FakeTokenSource("tok-123")).service<WishlistService>()
        server.enqueue(json(200, """{"destination_id":"d1","saved":true,"updated_at":"2026-12-17T10:24:00Z","destination":null}"""))
        safeApiCall({ service.saveToWishlist("d1") })
        assertNull(server.takeRequest().headers[RovaHeaders.IDEMPOTENCY_KEY])
    }

    @Test
    fun userAgentIsSetWithoutDeviceDetails() = runTest {
        server.enqueue(json(201, supportCreated))
        safeApiCall({ server.api().service<SupportService>().createSupportRequest(supportBody) })
        assertEquals("ROVA-Android/0.1.0-test (Android 16)", server.takeRequest().headers[RovaHeaders.USER_AGENT])
    }

    /** Records the headers it sees and answers like the DEMO backend (no network). */
    private class RecordingEnvironmentInterceptor(
        private val answer: (Request) -> Pair<Int, String> = { 201 to """{"id":"t1","status":"open","created_at":"2026-12-17T10:24:00Z"}""" },
    ) : Interceptor {
        val seen: MutableList<Headers> = Collections.synchronizedList(mutableListOf())

        override fun intercept(chain: Interceptor.Chain): Response {
            val request = chain.request()
            seen += request.headers
            val (code, body) = answer(request)
            return Response.Builder()
                .request(request)
                .protocol(Protocol.HTTP_1_1)
                .code(code)
                .message("demo")
                .body(body.toResponseBody(TestApi.JSON))
                .build()
        }
    }

    @Test
    fun environmentInterceptorsRunAfterAuthAndIdempotency() = runTest {
        val demo = RecordingEnvironmentInterceptor()
        val api = TestApi("https://demo.rova.invalid/", FakeTokenSource("tok-abc"), listOf(demo))

        val result = safeApiCall({ api.service<SupportService>().createSupportRequest(supportBody) })

        assertTrue("$result", result is DataResult.Success)
        val headers = demo.seen.single()
        assertEquals("Bearer tok-abc", headers[RovaHeaders.AUTHORIZATION])
        assertNotNull(headers[RovaHeaders.IDEMPOTENCY_KEY])
        assertNotNull(headers[RovaHeaders.REQUEST_ID])
        assertEquals("ROVA-Android/0.1.0-test (Android 16)", headers[RovaHeaders.USER_AGENT])
        assertEquals("the environment interceptor is the last application interceptor", demo, api.api.interceptors.last())
        assertEquals(0, server.requestCount)
    }

    @Test
    fun environment401IsRefreshedLikeANetwork401() = runTest {
        val demo = RecordingEnvironmentInterceptor { request ->
            if (request.header(RovaHeaders.AUTHORIZATION) == "Bearer new-access-token") 204 to "" else 401 to errorBody("token_expired")
        }
        val tokens = FakeTokenSource("old-access-token")
        val api = TestApi("https://demo.rova.invalid/", tokens, listOf(demo))

        val result = safeApiCallNoContent { api.service<NotificationsService>().markAllNotificationsRead() }

        assertEquals(DataResult.Success(Unit), result)
        assertEquals(1, tokens.refreshCount.get())
        assertEquals(listOf("Bearer old-access-token", "Bearer new-access-token"), demo.seen.map { it[RovaHeaders.AUTHORIZATION] })
        val keys = demo.seen.map { it[RovaHeaders.REQUEST_ID] }
        assertEquals("one request id for the call and its retry", 1, keys.toSet().size)
    }

    @Test
    fun baseClientCarriesNoBearerToken() {
        val demo = RecordingEnvironmentInterceptor()
        val api = TestApi("https://demo.rova.invalid/", FakeTokenSource("tok-abc"), listOf(demo))
        api.base.newCall(Request.Builder().url("https://demo.rova.invalid/demo-assets/maps/style.json").build()).execute().close()
        val headers = demo.seen.single()
        assertNull(headers[RovaHeaders.AUTHORIZATION])
        assertNotNull(headers[RovaHeaders.USER_AGENT])
        assertEquals(demo, api.base.interceptors.last())
    }
}
