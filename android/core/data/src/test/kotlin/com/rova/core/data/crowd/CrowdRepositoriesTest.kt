package com.rova.core.data.crowd

import app.cash.turbine.test
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.preferences.hostPreferencesDataStore
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.Fixtures
import com.rova.core.data.testing.error
import com.rova.core.data.testing.json
import com.rova.core.data.testing.noContent
import com.rova.core.datastore.RovaPreferencesDataSource
import com.rova.core.model.AreaSelection
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdLevel
import com.rova.core.model.CrowdObservation
import com.rova.core.model.GeoBounds
import com.rova.core.model.PredictionDay
import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.service.CrowdService
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File

@RunWith(RobolectricTestRunner::class)
class CrowdRepositoriesTest {
    @get:Rule
    val tmp = TemporaryFolder()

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
    fun conditionsSplitIntoBatchesOfOneHundredAndMissingIdsAreUnavailable() = runTest {
        val h = newHarness()
        val repository = NetworkCrowdRepository(h.service<CrowdService>(), h.cache)
        val ids = (1..150).map { "d$it" }
        server.enqueue(json(200, Fixtures.conditions(*ids.take(100).toTypedArray())))
        server.enqueue(json(200, Fixtures.conditions("d101")))

        val result = (repository.conditions(ids + "d1") as DataResult.Success).data
        assertEquals(100, h.takeRequest().url.queryParameterValues("destination_id").size)
        assertEquals(50, h.takeRequest().url.queryParameterValues("destination_id").size)
        assertEquals(150, result.size)
        assertEquals(CrowdClassification.ESTIMATED, result.getValue("d101").classification)
        // Not returned by the server: unavailable, never low.
        assertEquals(CrowdClassification.UNAVAILABLE, result.getValue("d150").classification)
        assertEquals(CrowdLevel.UNKNOWN, result.getValue("d150").level)

        assertEquals(DataResult.Success(emptyMap<String, Any>()), repository.conditions(emptyList()))
        h.offline = true
        // Crowd data is live and never served from a cache.
        assertEquals(DataResult.Failure(RovaError.Offline), repository.conditions(listOf("d1")))
    }

    @Test
    fun heatmapQuietNearbyAndForecastRequests() = runTest {
        val h = newHarness()
        val repository = NetworkCrowdRepository(h.service<CrowdService>(), h.cache)
        server.enqueue(json(200, """{"cells":[],"freshness":${Fixtures.freshness()}}"""))
        repository.heatmap(GeoBounds(south = 14.9, west = 73.9, north = 15.4, east = 74.3))
        assertEquals("73.9,14.9,74.3,15.4", h.takeRequest().url.queryParameter("bbox"))

        server.enqueue(
            json(
                200,
                """{"origin":{"lat":15.0,"lon":74.0},"origin_destination_id":"d1","origin_crowd":null,"alternatives":[],""" +
                    """"availability":"no_candidates","freshness":${Fixtures.freshness()}}""",
            ),
        )
        assertTrue(repository.quietNearby(AreaSelection.None, referenceDestinationId = "d1") is DataResult.Success)
        assertEquals("d1", h.takeRequest().url.queryParameter("destination_id"))
        assertTrue(repository.quietNearby(AreaSelection.None) is DataResult.Failure)
        assertEquals(2, server.requestCount)

        server.enqueue(error(403, ApiErrorCodes.PLUS_REQUIRED))
        val forecast = repository.forecast("d1", PredictionDay.TOMORROW) as DataResult.Failure
        assertEquals(ApiErrorCodes.PLUS_REQUIRED, (forecast.error as RovaError.Forbidden).code)
        assertEquals("tomorrow", h.takeRequest().url.queryParameter("day"))
    }

    @Test
    fun alertSubscriptionsAreCachedAndKeptInSyncWithChanges() = runTest {
        val h = newHarness()
        val repository = NetworkCrowdRepository(h.service<CrowdService>(), h.cache)
        assertTrue((repository.subscribeAlert("d1", CrowdLevel.MODERATE) as DataResult.Failure).error is RovaError.Validation)
        assertEquals(0, server.requestCount)

        server.enqueue(json(200, "[${Fixtures.alert("a1")}]"))
        repository.observeAlertSubscriptions().test {
            assertEquals(listOf("a1"), (awaitItem() as DataResult.Success).data.map { it.id })

            server.enqueue(json(201, Fixtures.alert("a2", destinationId = "d2", trigger = "high")))
            assertEquals(CrowdLevel.HIGH, (repository.subscribeAlert("d2", CrowdLevel.HIGH) as DataResult.Success).data.threshold)
            assertEquals(listOf("a1", "a2"), (awaitItem() as DataResult.Success).data.map { it.id })

            server.enqueue(noContent())
            repository.unsubscribeAlert("a1")
            assertEquals(listOf("a2"), (awaitItem() as DataResult.Success).data.map { it.id })
            cancelAndIgnoreRemainingEvents()
        }

        h.offline = true
        repository.observeAlertSubscriptions().test {
            assertEquals(listOf("a2"), (awaitItem() as DataResult.Success).data.map { it.id })
            val offline = awaitItem() as DataResult.Success
            assertTrue(offline.freshness.isStaleAt(h.clock.now.plusMillis(1)))
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun contributionNeedsLocalConsentAndDropsOldFixes() = runTest {
        val h = newHarness()
        val preferences = RovaPreferencesDataSource(hostPreferencesDataStore(backgroundScope, File(tmp.root, "prefs.preferences_pb")))
        val repository = NetworkCrowdContributionRepository(h.service<CrowdService>(), preferences, h.account, h.dataClock)
        val fresh = CrowdObservation(Coordinates(15.0451, 74.0234), accuracyMeters = 20.0, observedAt = h.clock.now.minusSeconds(60))
        val old = fresh.copy(observedAt = h.clock.now.minusSeconds(3600))

        val noConsent = repository.submit(listOf(fresh)) as DataResult.Failure
        assertEquals(ApiErrorCodes.CONSENT_REQUIRED, (noConsent.error as RovaError.Forbidden).code)
        assertEquals(0, server.requestCount)

        preferences.setCrowdContributionConsent(true)
        assertTrue((repository.submit(listOf(old)) as DataResult.Failure).error is RovaError.Validation)
        assertEquals(0, server.requestCount)

        server.enqueue(json(200, """{"accepted":20,"discarded":0}"""))
        server.enqueue(json(200, """{"accepted":4,"discarded":1}"""))
        val receipt = (repository.submit(List(25) { fresh } + old) as DataResult.Success).data
        assertEquals(20, h.takeRequest().body!!.utf8().split("\"accuracy_m\"").size - 1)
        assertEquals(5, h.takeRequest().body!!.utf8().split("\"accuracy_m\"").size - 1)
        assertEquals(24, receipt.accepted)
        // 1 dropped on the device (too old) + 1 discarded by the server.
        assertEquals(2, receipt.discarded)
    }
}
