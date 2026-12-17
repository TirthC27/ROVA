package com.rova.core.maps.network

import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.Interceptor
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/** ADR-A304: environment interceptors are the last application interceptors of the maps client. */
class MapsHttpTest {

    private val server = MockWebServer()

    @Before
    fun setUp() = server.start()

    @After
    fun tearDown() = server.close()

    @Test
    fun `environment interceptors run last and see the final request`() {
        val seenUserAgents = mutableListOf<String?>()
        val recording = Interceptor { chain ->
            seenUserAgents += chain.request().header("User-Agent")
            chain.proceed(chain.request())
        }
        server.enqueue(MockResponse.Builder().code(200).body("ok").build())
        val client = MapsHttp.build(setOf(recording), MapsHttp.userAgent("1.2.3"))

        client.newCall(Request.Builder().url(server.url("/style.json")).build()).execute().use { assertEquals(200, it.code) }

        assertTrue(client.interceptors.last() === recording)
        assertEquals(listOf<String?>("ROVA-Android/1.2.3"), seenUserAgents)
    }

    @Test
    fun `a demo-style interceptor can answer without the network`() {
        val demo = Interceptor { chain ->
            Response.Builder()
                .request(chain.request())
                .protocol(Protocol.HTTP_1_1)
                .code(200)
                .message("OK")
                .body("{\"version\":8}".toResponseBody())
                .build()
        }
        val client = MapsHttp.build(setOf(demo), "test")
        val body = client.newCall(Request.Builder().url("https://demo.rova.invalid/demo-assets/maps/style.json").build())
            .execute().use { it.body.string() }
        assertEquals("{\"version\":8}", body)
        assertEquals(0, server.requestCount)
    }
}
