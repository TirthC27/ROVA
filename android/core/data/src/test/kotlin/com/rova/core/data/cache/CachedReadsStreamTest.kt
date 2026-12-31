package com.rova.core.data.cache

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.discovery.earliestUsableCrowdValidUntil
import com.rova.core.data.repository.RefreshPolicy
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.Fixtures
import com.rova.core.data.testing.error
import com.rova.core.data.testing.json
import com.rova.core.database.cache.CacheKey
import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.dto.ExploreResponseDto
import com.rova.core.network.service.ExploreService
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.Headers.Companion.headersOf
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.time.Instant
import java.util.Collections
import java.util.concurrent.Executors

/**
 * `CachedReads.stream` (P1-03, C1 decisions, C2). Every case asserts the emission count, so a flow
 * that ends without an emission fails. The harness clock starts at 10:00:00; the default fixture is
 * valid until 10:15 (envelope `stale_after`) with an embedded crowd valid until 10:20.
 */
@RunWith(RobolectricTestRunner::class)
class CachedReadsStreamTest {
    private lateinit var server: MockWebServer
    private lateinit var harness: DataTestHarness
    private val key = CacheKey(CacheKeys.EXPLORE, "place/place-south-goa")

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

    private fun body(staleAfter: String = Fixtures.STALE_AFTER, crowdValidUntil: String = "2026-12-17T10:20:00Z") =
        Fixtures.explore("d1")
            .replace(Fixtures.freshness(), Fixtures.freshness(staleAfter = staleAfter))
            .replace("\"valid_until\":\"2026-12-17T10:20:00Z\"", "\"valid_until\":\"$crowdValidUntil\"")

    private fun DataTestHarness.stream(
        refresh: RefreshPolicy = RefreshPolicy.IfStale,
        reads: CachedReads = cache,
        transform: (ExploreResponseDto) -> List<String> = { dto -> dto.sections.flatMap { it.items }.map { it.id } },
    ) = reads.stream(
        key = key,
        serializer = ExploreResponseDto.serializer(),
        refresh = refresh,
        contentValidUntil = ::earliestUsableCrowdValidUntil,
        call = { service<ExploreService>().getExplore(placeId = "place-south-goa") },
        transform = transform,
    )

    private suspend fun DataTestHarness.read() = cache.read(
        key = key,
        serializer = ExploreResponseDto.serializer(),
        call = { service<ExploreService>().getExplore(placeId = "place-south-goa") },
        transform = { dto -> dto.sections.flatMap { it.items }.map { it.id } },
    )

    /** Stores a copy fetched at 10:00 (one request). */
    private suspend fun DataTestHarness.seed(response: String = body()) {
        server.enqueue(json(200, response))
        assertTrue(read() is DataResult.Success)
        assertEquals(1, server.requestCount)
    }

    // ---- IfStale ----

    @Test
    fun freshCopyIsEmittedOnceWithoutARequest() = runTest {
        val h = newHarness()
        h.seed()

        val emissions = h.stream().toList()

        assertEquals(1, emissions.size)
        assertTrue(emissions[0].fromCache)
        assertEquals(Instant.parse(Fixtures.STALE_AFTER), emissions[0].revalidateAt)
        assertEquals(listOf("d1"), (emissions[0].result as DataResult.Success).data)
        assertEquals(1, server.requestCount)
    }

    @Test
    fun expiredEnvelopeEmitsTheCopyThenTheNetworkResult() = runTest {
        val h = newHarness()
        h.seed()
        h.clock.advanceSeconds(16 * 60)
        server.enqueue(json(200, Fixtures.explore("d2")))

        val emissions = h.stream().toList()

        assertEquals(2, emissions.size)
        assertTrue(emissions[0].fromCache)
        assertNull(emissions[0].refreshError)
        val network = emissions[1]
        assertFalse(network.fromCache)
        assertNull(network.refreshError)
        assertEquals(listOf("d2"), (network.result as DataResult.Success).data)
        assertEquals(2, server.requestCount)
    }

    @Test
    fun embeddedCrowdValidityEarlierThanTheEnvelopeTriggersARevalidation() = runTest {
        // An authorized-source reading with a short validity: valid until 2 minutes after the fetch,
        // envelope 300 s, copy aged 3 minutes.
        val h = newHarness()
        h.seed(body(staleAfter = "2026-12-17T10:05:00Z", crowdValidUntil = "2026-12-17T10:02:00Z"))
        h.clock.advanceSeconds(3 * 60)
        server.enqueue(json(200, Fixtures.explore("d1")))

        val emissions = h.stream().toList()

        assertEquals(2, emissions.size)
        assertEquals(Instant.parse("2026-12-17T10:02:00Z"), emissions[0].revalidateAt)
        assertFalse(emissions[1].fromCache)
        assertEquals(2, server.requestCount)
    }

    @Test
    fun staleCopyOfflineEmitsTheCopyThenTheServedOfflineCopyWithItsError() = runTest {
        val h = newHarness()
        h.seed()
        h.clock.advanceSeconds(16 * 60)
        h.offline = true

        val emissions = h.stream().toList()

        assertEquals(2, emissions.size)
        assertTrue(emissions[0].fromCache)
        assertNull(emissions[0].refreshError)
        val served = emissions[1]
        assertFalse(served.fromCache)
        assertEquals(RovaError.Offline, served.refreshError)
        assertNull(served.revalidateAt)
        assertTrue((served.result as DataResult.Success).freshness.isStaleAt(h.clock.now))
        // read() still returns exactly what it returned before (the served-offline copy).
        assertEquals(served.result, h.read())
    }

    @Test
    fun staleCopyAndServerErrorServesTheCopyWithTheServerError() = runTest {
        val h = newHarness()
        h.seed()
        h.clock.advanceSeconds(16 * 60)
        server.enqueue(error(500, "internal_error"))

        val emissions = h.stream().toList()

        assertEquals(2, emissions.size)
        val error = emissions[1].refreshError as RovaError.Server
        assertEquals(500, error.httpStatus)
        assertTrue(emissions[1].result is DataResult.Success)
    }

    @Test
    fun staleCopyAndRateLimitKeepsRetryAfter() = runTest {
        val h = newHarness()
        h.seed()
        h.clock.advanceSeconds(16 * 60)
        server.enqueue(
            MockResponse(
                code = 429,
                headers = headersOf("Content-Type", "application/json", "Retry-After", "30"),
                body = """{"code":"rate_limited","message":"m","request_id":"req-12345678","field_errors":null}""",
            ),
        )

        val emissions = h.stream().toList()

        assertEquals(2, emissions.size)
        assertTrue(emissions[1].result is DataResult.Success)
        assertEquals(RovaError.RateLimited(30), emissions[1].refreshError)
    }

    @Test
    fun staleCopyAndForbiddenEmitsTheFailureAndDeletesTheCopy() = runTest {
        val h = newHarness()
        h.seed()
        h.clock.advanceSeconds(16 * 60)
        server.enqueue(error(403, ApiErrorCodes.PLUS_REQUIRED))

        val emissions = h.stream().toList()

        assertEquals(2, emissions.size)
        assertTrue(emissions[0].fromCache)
        assertTrue((emissions[1].result as DataResult.Failure).error is RovaError.Forbidden)
        assertNull(emissions[1].refreshError)
        assertNull(h.cacheStore.get(key))
    }

    @Test
    fun staleCopyAndValidationFailureEmitsTheFailure() = runTest {
        val h = newHarness()
        h.seed()
        h.clock.advanceSeconds(16 * 60)
        server.enqueue(error(422, ApiErrorCodes.VALIDATION_FAILED))

        val emissions = h.stream().toList()

        assertEquals(2, emissions.size)
        assertTrue((emissions[1].result as DataResult.Failure).error is RovaError.Validation)
    }

    // ---- Always (C2) ----

    @Test
    fun alwaysWithAFreshCopyOnlineEmitsOnlyTheNetworkResult() = runTest {
        val h = newHarness()
        h.seed()
        server.enqueue(json(200, Fixtures.explore("d2")))

        val emissions = h.stream(RefreshPolicy.Always).toList()

        assertEquals(1, emissions.size)
        assertFalse(emissions[0].fromCache)
        assertEquals(listOf("d2"), (emissions[0].result as DataResult.Success).data)
        assertEquals(2, server.requestCount)
    }

    @Test
    fun alwaysWithAFreshCopyOfflineEmitsOnlyTheServedOfflineCopy() = runTest {
        val h = newHarness()
        h.seed()
        h.offline = true

        val emissions = h.stream(RefreshPolicy.Always).toList()

        assertEquals(1, emissions.size)
        assertFalse(emissions[0].fromCache)
        assertEquals(RovaError.Offline, emissions[0].refreshError)
        assertTrue(emissions[0].result is DataResult.Success)
    }

    @Test
    fun alwaysWithoutACopyOfflineEmitsOneFailure() = runTest {
        val h = newHarness()
        h.offline = true

        val emissions = h.stream(RefreshPolicy.Always).toList()

        assertEquals(1, emissions.size)
        assertEquals(DataResult.Failure(RovaError.Offline), emissions[0].result)
        assertNull(emissions[0].refreshError)
    }

    // ---- off-main mapping (NET-05) ----

    @Test
    fun transformRunsOnTheInjectedDispatcher() = runTest {
        val h = newHarness()
        val executor = Executors.newSingleThreadExecutor { runnable -> Thread(runnable, "cached-reads-default") }
        val dispatcher = executor.asCoroutineDispatcher()
        try {
            val reads = CachedReads(h.cacheStore, h.dataClock, dispatcher)
            val threads = Collections.synchronizedList(mutableListOf<String>())
            val transform: (ExploreResponseDto) -> List<String> = { dto ->
                threads += Thread.currentThread().name
                dto.sections.flatMap { it.items }.map { it.id }
            }

            server.enqueue(json(200, body()))
            assertEquals(1, h.stream(reads = reads, transform = transform).toList().size) // no copy: network
            assertEquals(1, h.stream(reads = reads, transform = transform).toList().size) // fresh copy
            server.enqueue(json(200, body()))
            assertEquals(1, h.stream(RefreshPolicy.Always, reads, transform).toList().size)

            // Debug mode appends " @coroutine#n" to the thread name.
            assertEquals(3, threads.size)
            assertTrue(threads.toList().toString(), threads.all { it.startsWith("cached-reads-default") })
        } finally {
            dispatcher.close()
        }
    }
}
