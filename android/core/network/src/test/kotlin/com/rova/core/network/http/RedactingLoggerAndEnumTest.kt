package com.rova.core.network.http

import com.rova.core.network.RovaJson
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.dto.CrowdLevelDto
import com.rova.core.network.dto.FootprintCreateDto
import com.rova.core.network.dto.TravelThemeDto
import com.rova.core.network.service.ExploreService
import com.rova.core.network.service.FootprintsService
import com.rova.core.network.testing.FakeTokenSource
import com.rova.core.network.testing.TestApi.Companion.api
import com.rova.core.network.testing.json
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.SerializationException
import kotlinx.serialization.builtins.ListSerializer
import mockwebserver3.MockWebServer
import okhttp3.HttpUrl.Companion.toHttpUrl
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class RedactingLoggerAndEnumTest {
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
    fun debugLogNeverContainsTokensCoordinatesOrEmails() = runTest {
        val lines = mutableListOf<String>()
        val api = server.api(FakeTokenSource("secret-access-token-123"), logLines = lines)
        server.enqueue(json(200, """{"query":"x","items":[],"next_cursor":null}""", "X-Request-ID" to "rid-1234567"))
        server.enqueue(json(201, "{}"))

        safeApiCall({ api.service<ExploreService>().search(q = "traveller@example.com", lat = 15.29871, lon = 74.12345, limit = 5) })
        safeApiCall({
            api.service<FootprintsService>().createFootprint(
                FootprintCreateDto("d1", 15.29871, 74.12345, 12.0, "2026-12-17T10:00:00Z", review = "met traveller@example.com"),
            )
        })

        val log = lines.joinToString("\n")
        assertTrue("something was logged", lines.size >= 4)
        listOf("secret-access-token-123", "Bearer", "15.298", "74.123", "traveller@example.com", "met ").forEach {
            assertFalse("log must not contain '$it':\n$log", log.contains(it))
        }
        assertTrue(log.contains("limit=5"))
        assertTrue(log.contains("q=<redacted>"))
        assertTrue(log.contains("rid-1234567"))
    }

    @Test
    fun signedDownloadTokensAreRedactedFromPaths() {
        val redacted = RedactingHttpLogger.redact("https://api.example.org/api/v1/maps/files/abc.def.sig?X-Sig=1".toHttpUrl())
        assertEquals("api.example.org/api/v1/maps/files/<redacted>?X-Sig=<redacted>", redacted)
    }

    @Test
    fun unknownEnumValuesDecodeToUnknownAndAreNeverSent() {
        val levels = RovaJson.instance.decodeFromString(ListSerializer(CrowdLevelDto.serializer()), """["low","extreme","high"]""")
        assertEquals(listOf(CrowdLevelDto.LOW, CrowdLevelDto.UNKNOWN, CrowdLevelDto.HIGH), levels)
        assertEquals("\"mountain\"", RovaJson.instance.encodeToString(TravelThemeDto.serializer(), TravelThemeDto.MOUNTAIN))
        val failure = runCatching { RovaJson.instance.encodeToString(TravelThemeDto.serializer(), TravelThemeDto.UNKNOWN) }
        assertTrue(failure.exceptionOrNull() is SerializationException)
    }
}
