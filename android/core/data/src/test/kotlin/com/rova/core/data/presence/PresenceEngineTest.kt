package com.rova.core.data.presence

import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.error
import com.rova.core.data.testing.json
import com.rova.core.location.device.RawFix
import com.rova.core.network.RovaJson
import com.rova.core.network.service.CrowdService
import com.rova.core.network.service.GeofenceService
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.jsonObject
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import okio.Buffer
import okio.GzipSink
import okio.buffer
import okhttp3.Headers
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

private const val VERSION = "0123456789abcdef"
private const val BEACH_LAT = 15.5575
private const val BEACH_LON = 73.7510
private const val MUMBAI_LAT = 18.9270
private const val MUMBAI_LON = 72.8327

internal class FakeGeofencing : PresenceGeofencing {
    val fences = linkedMapOf<String, Fence>()
    var peak = 0

    val venueIds get() = fences.keys.mapNotNull(Fence::venueIdOf).toSet()

    override suspend fun addVenues(fences: List<Fence>) = add(fences)
    override suspend fun addRegion(fence: Fence) = add(listOf(fence))

    private fun add(added: List<Fence>): Boolean {
        added.forEach { fences[it.requestId] = it }
        peak = maxOf(peak, fences.size)
        return true
    }

    override suspend fun remove(requestIds: List<String>): Boolean {
        requestIds.forEach(fences::remove)
        return true
    }

    override suspend fun removeAll() = fences.clear()
}

internal class FakeScheduler : PresenceScheduler {
    /** Pending unique work: job to delay in seconds. */
    val jobs = linkedMapOf<PresenceJob, Long>()

    override fun schedule(job: PresenceJob, delaySeconds: Long, policy: JobPolicy) {
        if (policy == JobPolicy.KEEP && job in jobs) return
        jobs[job] = delaySeconds
    }

    override fun cancel(job: PresenceJob) {
        jobs.remove(job)
    }

    override fun cancelAll() = jobs.clear()
}

/** A square venue of [half] degrees around a point, with a covering monitoring circle. */
internal data class TestVenue(val id: String, val lat: Double, val lon: Double, val half: Double = 0.001, val eligible: Boolean = true,
    val radius: Int = (half * 160_000 + 50).toInt(),
    /** GeoJSON geometry; default: a square of [half] degrees. */
    val geometry: String? = null) {
    private fun square() = """{"type":"Polygon","coordinates":[[[${lon - half},${lat - half}],[${lon + half},${lat - half}],
        [${lon + half},${lat + half}],[${lon - half},${lat + half}],[${lon - half},${lat - half}]]]}"""

    fun json() = """{"venue_id":"$id","category":"beach","location":{"lat":$lat,"lon":$lon},
        "geometry":${geometry ?: square()},
        "boundary_type":"mapped","boundary_confidence":"high","boundary_version":"$VERSION",
        "contribution_eligible":$eligible,"monitoring":{"center":{"lat":$lat,"lon":$lon},"radius_m":$radius}}"""
}

internal class Backend : Dispatcher() {
    val venues = mutableListOf<TestVenue>()
    val cellRequests = mutableListOf<String>()
    val events = mutableListOf<String>()
    var cellHeaders: Map<String, String> = emptyMap()
    var cellOverride: MockResponse? = null
    var presenceOverride: MockResponse? = null
    var presenceStatus = "accepted"
    var serverTime = "2026-12-17T10:00:00Z"
    var statusFor: ((String) -> String)? = null
    var generation = 1
    var gzipCells = false
    val cellConditions = mutableListOf<Pair<String?, String?>>()

    override fun dispatch(request: RecordedRequest): MockResponse {
        val path = request.url.encodedPath
        if (path.endsWith("/geofences")) {
            val cell = request.url.queryParameter("cell")!!
            cellRequests += cell
            cellConditions += request.headers["If-None-Match"] to request.headers["Accept-Encoding"]
            cellOverride?.let { return it }
            val inCell = venues.filter {
                "g1:${Math.floor((it.lat + 90) * 10).toInt()}:${Math.floor((it.lon + 180) * 10).toInt()}" == cell
            }
            val body = """{"cell":"$cell","venues":[${inCell.joinToString(",") { it.json() }}],"truncated":false,
                "policy":{"min_dwell_seconds":240,"heartbeat_interval_seconds":1800,"fresh_window_seconds":1800,
                "expiry_grace_seconds":900,"queue_expiry_seconds":1800,"observation_bucket_seconds":300,"max_accuracy_m":50},
                "attributions":[]}"""
            val headers = Headers.Builder().add("Content-Type", "application/json").add("ETag", "\"v1\"")
            cellHeaders.forEach { (name, value) -> headers.add(name, value) }
            if (gzipCells) {
                val zipped = Buffer().also { sink -> GzipSink(sink).buffer().use { it.writeUtf8(body) } }
                return MockResponse.Builder().code(200).headers(headers.add("Content-Encoding", "gzip").build()).body(zipped).build()
            }
            return MockResponse(code = 200, headers = headers.build(), body = body)
        }
        val sent = request.body!!.utf8()
        events += sent
        presenceOverride?.let { return it }
        val eventId = Regex("\"event_id\":\"([^\"]+)\"").find(sent)!!.groupValues[1]
        return json(
            200,
            """{"event_id":"$eventId","status":"${statusFor?.invoke(sent) ?: presenceStatus}","expires_at":null,"next_heartbeat_seconds":1800,"server_time":"$serverTime","consent_generation":$generation}""",
        )
    }
}

@RunWith(RobolectricTestRunner::class)
class PresenceEngineTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private val server = MockWebServer()
    private val backend = Backend()
    private val geofencing = FakeGeofencing()
    private val scheduler = FakeScheduler()
    private lateinit var h: DataTestHarness
    private lateinit var store: PresenceStore
    private var fix: RawFix? = null
    private var canMonitor = true
    private var authorized: Boolean? = true
    private var fixRequests = 0
    private var ids = 0

    private val beach = TestVenue("beach", BEACH_LAT, BEACH_LON)

    @Before
    fun setUp() {
        server.dispatcher = backend
        server.start()
        h = DataTestHarness(server, scope)
        store = PresenceStore(
            PreferenceDataStoreFactory.create(scope = scope) { File(tmp.root, "state.preferences_pb") },
            File(tmp.root, "cells"),
        )
        backend.venues += beach
        at(BEACH_LAT, BEACH_LON)
    }

    @After
    fun tearDown() {
        server.close()
        h.close()
        scope.cancel()
    }

    private fun engine() = PresenceEngine(
        store = store,
        geofencing = geofencing,
        fixes = object : PresenceFixes {
            override suspend fun current(): RawFix? {
                fixRequests++
                // A current fix is stamped with the test clock.
                return fix?.copy(timeMillis = h.clock.now.toEpochMilli() - fixAge)
            }
        },
        permissions = { canMonitor },
        authorization = { authorized?.let { PresenceAuthorization(it, backend.generation) } },
        scheduler = scheduler,
        crowds = h.service<CrowdService>(),
        boundaries = h.service<GeofenceService>(),
        account = h.account,
        clock = h.dataClock,
        eventIds = { "00000000-0000-0000-0000-%012d".format(++ids) },
        revokedOnDevice = { revoked },
    )

    private var revoked = false

    private var fixAge = 0L
    private val engine by lazy { engine() }

    private fun at(lat: Double, lon: Double, accuracy: Float = 10f, speed: Float? = null) {
        fix = RawFix(lat, lon, accuracy, 0, speed)
    }

    private fun triggering() = fix!!.copy(timeMillis = h.clock.now.toEpochMilli())

    private fun advance(seconds: Long) = h.clock.advanceSeconds(seconds)

    private suspend fun state() = store.load()

    private suspend fun monitoring() {
        engine.enable()
        engine.runRegion(PresenceJob.REGION)
    }

    private suspend fun enter(id: String = "beach") = engine.onVenueEnter(listOf(Fence.venueRequestId(id, VERSION)), triggering())

    private suspend fun exit(id: String = "beach") = engine.onVenueExit(listOf(Fence.venueRequestId(id, VERSION)), triggering())

    /** Drives the beach visit to ACTIVE_PRESENCE and uploads the first event. */
    private suspend fun confirmed() {
        monitoring()
        enter()
        advance(240)
        engine.runDwell()
        engine.runUpload()
    }

    private suspend fun heartbeat(afterSeconds: Long = 1800) {
        advance(afterSeconds)
        engine.runHeartbeat()
        engine.runUpload()
    }

    private fun test(block: suspend () -> Unit) = runBlocking { block() }

    // ---- Withdrawal ----

    @Test
    fun aWithdrawalTheServerNeverReceivedIsNotUndone() = test {
        monitoring()
        revoked = true
        engine.withdraw()
        geofencing.fences.clear()
        scheduler.jobs.clear()

        // The PUT failed, so the server still reports granted and adult.
        engine.onAppStart()
        engine.onResume()

        assertFalse(state().authorized)
        assertTrue(geofencing.fences.isEmpty())
        assertTrue(scheduler.jobs.isEmpty())
    }

    @Test
    fun aWithdrawalRecordedBeforeAProcessDeathStopsMonitoringOnTheNextRun() = test {
        confirmed()
        // The process died after the withdrawal was persisted and before monitoring stopped.
        revoked = true
        heartbeat()
        assertEquals(1, backend.events.size)
        assertTrue(geofencing.fences.isEmpty())
        assertTrue(scheduler.jobs.isEmpty())
        assertFalse(state().authorized)
    }

    @Test
    fun withdrawalDropsAQueuedEventSoItIsNeverUploaded() = test {
        monitoring()
        enter()
        advance(240)
        h.offline = true
        engine.runDwell()
        assertEquals(1, state().queue.size)

        revoked = true
        engine.withdraw()
        h.offline = false
        engine.runUpload()

        assertTrue(state().queue.isEmpty())
        assertTrue(scheduler.jobs.isEmpty())
        assertTrue(backend.events.isEmpty())
    }

    // ---- Consent generation ----

    private fun sentGenerations() = backend.events.map {
        RovaJson.instance.parseToJsonElement(it).jsonObject.getValue("consent_generation").toString()
    }

    @Test
    fun aQueuedEventFromAnEarlierGenerationIsDroppedUnsent() = test {
        monitoring()
        enter()
        advance(240)
        h.offline = true
        engine.runDwell()
        assertEquals(1, state().queue.single().consentGeneration)

        // Withdrawn and granted again elsewhere while this device was offline.
        h.offline = false
        backend.generation = 2
        engine.onAppStart()
        engine.runUpload()

        assertTrue(state().queue.isEmpty())
        assertTrue(backend.events.isEmpty())
        assertEquals(2, state().consentGeneration)
        heartbeat()
        assertEquals(listOf("2"), sentGenerations())
    }

    @Test
    fun anOfflineEventOfTheCurrentGenerationStillSynchronises() = test {
        monitoring()
        enter()
        advance(240)
        h.offline = true
        engine.runDwell()

        h.offline = false
        engine.onAppStart()
        engine.runUpload()

        assertEquals(listOf("1"), sentGenerations())
    }

    @Test
    fun aStaleAnswerTeachesTheDeviceTheCurrentGeneration() = test {
        backend.generation = 3
        backend.presenceStatus = "stale"
        engine.enable()
        engine.runRegion(PresenceJob.CELLS)
        enter()
        advance(240)
        engine.runDwell()
        assertEquals(3, state().consentGeneration)

        backend.generation = 4
        engine.runUpload()

        assertTrue(state().queue.isEmpty())
        assertEquals(4, state().consentGeneration)
    }

    @Test
    fun heartbeatSubmissionsCarryNoRawCoordinates() = test {
        confirmed()
        repeat(3) { heartbeat() }
        val allowed = setOf("venue_id", "event_id", "boundary_version", "event_type", "observation_window", "accuracy_band", "consent_generation")
        assertEquals(4, backend.events.size)
        backend.events.forEach { body ->
            assertEquals(allowed, RovaJson.instance.parseToJsonElement(body).jsonObject.keys)
            listOf("15.55", "73.75").forEach { assertFalse(body, body.contains(it)) }
        }
    }

    @Test
    fun cachedCellsAreRevalidatedConditionallyAndGzipIsAccepted() = test {
        backend.gzipCells = true
        monitoring()
        assertTrue("beach" in geofencing.venueIds)
        assertTrue(backend.cellConditions.all { it.first == null && it.second == "gzip" })

        // Within the revalidation period nothing is fetched again.
        val downloaded = backend.cellRequests.size
        engine.runRegion(PresenceJob.REGION)
        assertEquals(downloaded, backend.cellRequests.size)

        backend.cellOverride = MockResponse(code = 304)
        advance(8 * 86_400)
        engine.runRegion(PresenceJob.REGION)
        val conditional = backend.cellConditions.drop(downloaded)
        assertEquals(downloaded, conditional.size)
        assertTrue(conditional.all { it.first == "\"v1\"" })
        assertTrue("beach" in geofencing.venueIds)
    }

    // ---- Visit, dwell and heartbeat ----

    @Test
    fun confirmsOnlyAfterDwellAndSendsAMinimizedEvent() = test {
        monitoring()
        enter()
        assertEquals(VisitPhase.CANDIDATE, state().phase)
        assertEquals(240L, scheduler.jobs[PresenceJob.DWELL])
        advance(100)
        engine.runDwell()
        assertEquals(VisitPhase.CANDIDATE, state().phase)
        assertTrue(backend.events.isEmpty())

        advance(140)
        engine.runDwell()
        engine.runUpload()

        assertEquals(VisitPhase.ACTIVE_PRESENCE, state().phase)
        assertEquals(1800L, scheduler.jobs[PresenceJob.HEARTBEAT])
        val event = backend.events.single()
        assertTrue(event.contains("\"event_type\":\"confirmed_presence\""))
        assertTrue(event.contains("\"observation_window\":\"2026-12-17T10:00:00Z\""))
        assertTrue(event.contains("\"accuracy_band\":\"high\""))
        listOf("lat", "lon", "15.55", "73.75", "device").forEach { assertFalse(it, event.contains(it)) }
        assertFalse(File(tmp.root, "state.preferences_pb").readText().contains("15.55"))
    }

    @Test
    fun heartbeatsReconfirmForHoursForTheSameVenue() = test {
        confirmed()
        repeat(8) { heartbeat() }
        assertEquals(9, backend.events.size)
        assertEquals(8, backend.events.count { it.contains("presence_heartbeat") })
        assertEquals(1, backend.events.map { Regex("\"venue_id\":\"([^\"]+)\"").find(it)!!.groupValues[1] }.distinct().size)
        assertEquals(VisitPhase.ACTIVE_PRESENCE, state().phase)
    }

    @Test
    fun aDelayedHeartbeatStillReconfirms() = test {
        confirmed()
        heartbeat(afterSeconds = 3 * 3600)
        assertEquals(2, backend.events.size)
    }

    @Test
    fun leavingBeforeTheHeartbeatSendsNothing() = test {
        confirmed()
        at(15.60, 73.80)
        heartbeat()
        assertEquals(1, backend.events.size)
        assertEquals(VisitPhase.OUTSIDE_OR_UNCERTAIN, state().phase)
        assertNull(scheduler.jobs[PresenceJob.HEARTBEAT]?.takeIf { it == 1800L && state().venueId != null })
    }

    @Test
    fun aStaleReadingIsRetriedOnceThenStops() = test {
        confirmed()
        fixAge = 120_000
        heartbeat()
        assertEquals(120L, scheduler.jobs[PresenceJob.HEARTBEAT])
        assertEquals(VisitPhase.ACTIVE_PRESENCE, state().phase)
        scheduler.jobs.clear()
        heartbeat(afterSeconds = 120)
        assertEquals(VisitPhase.OUTSIDE_OR_UNCERTAIN, state().phase)
        assertNull(scheduler.jobs[PresenceJob.HEARTBEAT])
        assertEquals(1, backend.events.size)
    }

    @Test
    fun aPassingVehicleAMockOrAPoorFixNeverStartsACandidate() = test {
        monitoring()
        listOf<() -> Unit>(
            { at(BEACH_LAT, BEACH_LON, speed = 12f) },
            { at(BEACH_LAT, BEACH_LON, accuracy = 80f) },
            { fix = RawFix(BEACH_LAT, BEACH_LON, 10f, 0, isMock = true) },
        ).forEach { set ->
            set()
            advance(1900)
            enter()
            assertEquals(VisitPhase.OUTSIDE, state().phase)
        }
        assertTrue(backend.events.isEmpty())
    }

    @Test
    fun theSameVisitResumesAfterAProcessRestart() = test {
        confirmed()
        advance(1800)
        engine().apply {
            runHeartbeat()
            runUpload()
        }
        assertEquals(2, backend.events.size)
    }

    @Test
    fun appStartDropsAVisitOlderThanTheExpiry() = test {
        confirmed()
        advance(2701)
        engine().onAppStart()
        assertEquals(VisitPhase.OUTSIDE_OR_UNCERTAIN, state().phase)
    }

    @Test
    fun anOfflineEventKeepsItsWindowAndIsSentWithinTheExpiry() = test {
        monitoring()
        enter()
        advance(240)
        h.offline = true
        engine.runDwell()
        assertTrue(engine.runUpload())
        assertEquals(1, state().queue.size)
        advance(1500)
        h.offline = false
        engine.runUpload()
        assertTrue(backend.events.single().contains("2026-12-17T10:00:00Z"))
        assertTrue(state().queue.isEmpty())
    }

    @Test
    fun anExpiredQueuedEventIsDroppedNotSent() = test {
        monitoring()
        enter()
        advance(240)
        engine.runDwell()
        advance(2200)
        engine.runUpload()
        assertTrue(backend.events.isEmpty())
        assertTrue(state().queue.isEmpty())
    }

    @Test
    fun retriesReuseTheEventId() = test {
        monitoring()
        enter()
        advance(240)
        engine.runDwell()
        backend.presenceOverride = error(500, "internal_error")
        assertTrue(engine.runUpload())
        backend.presenceOverride = null
        engine.runUpload()
        assertEquals(2, backend.events.size)
        assertEquals(backend.events[0], backend.events[1])
    }

    @Test
    fun supersededAndOutdatedBoundaryResponses() = test {
        confirmed()
        backend.presenceOverride = error(409, "boundary_version_mismatch")
        heartbeat()
        assertTrue(state().queue.isEmpty())
        assertTrue(PresenceJob.CELLS in scheduler.jobs)

        backend.presenceOverride = null
        backend.presenceStatus = "superseded"
        heartbeat()
        assertEquals(VisitPhase.OUTSIDE_OR_UNCERTAIN, state().phase)
        assertNull(scheduler.jobs[PresenceJob.HEARTBEAT])
    }

    @Test
    fun anIneligibleVenueIsRemovedAndForbiddenStopsMonitoring() = test {
        confirmed()
        backend.presenceOverride = error(422, "venue_not_eligible")
        heartbeat()
        assertFalse("beach" in geofencing.venueIds)
        assertEquals(VisitPhase.OUTSIDE_OR_UNCERTAIN, state().phase)

        backend.presenceOverride = null
        backend.venues += TestVenue("fort", BEACH_LAT + 0.01, BEACH_LON)
        advance(8 * 86_400)
        at(BEACH_LAT + 0.01, BEACH_LON)
        engine.runRegion(PresenceJob.REGION)
        enter("fort")
        advance(240)
        engine.runDwell()
        backend.presenceOverride = error(403, "location_authorization_required")
        engine.runUpload()
        assertTrue(geofencing.fences.isEmpty())
        assertTrue(scheduler.jobs.isEmpty())
        assertFalse(state().authorized)
    }

    @Test
    fun revokedPermissionOrConsentStopsEverything() = test {
        confirmed()
        canMonitor = false
        heartbeat()
        assertEquals(1, backend.events.size)
        assertTrue(geofencing.fences.isEmpty())
        assertTrue(scheduler.jobs.isEmpty())
        assertEquals(PresenceState(), state())
        assertFalse(File(tmp.root, "cells").exists())

        canMonitor = true
        monitoring()
        authorized = false
        engine.runRegion(PresenceJob.REGION)
        assertTrue(geofencing.fences.isEmpty())
        assertFalse(state().authorized)
    }

    @Test
    fun nothingRunsWithoutAuthorization() = test {
        engine.runRegion(PresenceJob.REGION)
        enter()
        engine.runHeartbeat()
        assertTrue(backend.cellRequests.isEmpty())
        assertTrue(geofencing.fences.isEmpty())
        assertEquals(0, fixRequests)
    }

    // ---- Regional switching ----

    private fun city(prefix: String, lat: Double, lon: Double, count: Int) =
        (0 until count).map { TestVenue("$prefix$it", lat + (it % 15) * 0.002, lon + (it / 15) * 0.002, half = 0.0005) }

    @Test
    fun travellingFromMumbaiToGoaReplacesTheWholeSetWithinTheLimit() = test {
        backend.venues.clear()
        backend.venues += city("mumbai-", MUMBAI_LAT, MUMBAI_LON, 150)
        backend.venues += city("goa-", BEACH_LAT, BEACH_LON, 120)
        at(MUMBAI_LAT, MUMBAI_LON)
        monitoring()
        assertEquals(80, geofencing.venueIds.size)
        assertEquals(81, geofencing.fences.size)
        assertTrue(geofencing.venueIds.all { it.startsWith("mumbai-") })
        // Crowded: the regional circle shrinks towards the 80th venue, not below 2 km.
        assertTrue(geofencing.fences.getValue(Fence.REGION_ID).radiusMeters in 2000f..5000f)

        advance(6 * 3600)
        at(BEACH_LAT, BEACH_LON)
        scheduler.jobs.clear() // The start-up region job has run.
        engine.onRegionExit()
        engine.onRegionExit()
        assertEquals(60L, scheduler.jobs[PresenceJob.REGION])
        engine.runRegion(PresenceJob.REGION)

        assertTrue(geofencing.venueIds.all { it.startsWith("goa-") })
        assertTrue(geofencing.peak <= 81)
    }

    @Test
    fun theSameCityAndACachedRegionNeedNoDownload() = test {
        monitoring()
        val requests = backend.cellRequests.size
        val registered = geofencing.fences.keys.toList()
        advance(3600)
        engine.runRegion(PresenceJob.REGION)
        assertEquals(requests, backend.cellRequests.size)
        assertEquals(registered, geofencing.fences.keys.toList())
        assertEquals(backend.cellRequests.size, backend.cellRequests.distinct().size)
    }

    @Test
    fun offlineRegistersFromCacheAndRetriesOnce() = test {
        monitoring()
        geofencing.fences.clear()
        engine.onGeofencesLost()
        h.offline = true
        advance(8 * 86_400)
        engine.runRegion(PresenceJob.REGION)
        assertTrue("beach" in geofencing.venueIds)
        assertTrue(PresenceJob.CELLS in scheduler.jobs)
        scheduler.jobs.clear()
        advance(3600)
        engine.runRegion(PresenceJob.CELLS)
        assertNull(scheduler.jobs[PresenceJob.CELLS])
    }

    @Test
    fun anUncachedRegionWhileOfflineIsUnavailableNotGuessed() = test {
        monitoring()
        h.offline = true
        at(MUMBAI_LAT, MUMBAI_LON)
        advance(3600)
        engine.runRegion(PresenceJob.REGION)
        assertTrue(geofencing.venueIds.isEmpty())
        assertTrue(state().coverageUnavailable)
    }

    @Test
    fun fastTravelDefersVenuesAndDownloads() = test {
        monitoring()
        val requests = backend.cellRequests.size
        at(MUMBAI_LAT, MUMBAI_LON, speed = 30f)
        repeat(12) {
            advance(900)
            engine.runRegion(PresenceJob.REGION_RECHECK)
        }
        assertEquals(requests, backend.cellRequests.size)
        assertEquals(setOf(Fence.REGION_ID), geofencing.fences.keys)
        assertEquals(900L, scheduler.jobs[PresenceJob.REGION_RECHECK])
        advance(900)
        engine.runRegion(PresenceJob.REGION_RECHECK)
        assertTrue(backend.cellRequests.size > requests)
    }

    @Test
    fun noFixKeepsRegistrationsAndRetriesThreeTimes() = test {
        monitoring()
        val before = geofencing.fences.keys.toList()
        fix = null
        listOf(900L, 1800L, 3600L).forEach { delay ->
            engine.runRegion(PresenceJob.REGION_RECHECK)
            assertEquals(delay, scheduler.jobs.remove(PresenceJob.REGION_RECHECK))
        }
        engine.runRegion(PresenceJob.REGION_RECHECK)
        assertNull(scheduler.jobs[PresenceJob.REGION_RECHECK])
        assertEquals(before, geofencing.fences.keys.toList())
    }

    @Test
    fun rateLimitedDownloadsHonourRetryAfter() = test {
        backend.cellOverride = MockResponse(code = 429, headers = Headers.headersOf("Retry-After", "7200"), body = "")
        monitoring()
        assertEquals(1, backend.cellRequests.size)
        advance(3600)
        engine.runRegion(PresenceJob.REGION)
        assertEquals(1, backend.cellRequests.size)
    }

    @Test
    fun ineligibleVenuesAreNeverRegistered() = test {
        backend.venues += TestVenue("private", BEACH_LAT + 0.01, BEACH_LON, eligible = false)
        monitoring()
        assertEquals(setOf("beach"), geofencing.venueIds)
    }

    // ---- Clock (finding 18) ----

    private fun httpDate(value: String) =
        DateTimeFormatter.RFC_1123_DATE_TIME.format(Instant.parse(value).atZone(ZoneOffset.UTC))

    @Test
    fun cachedCellResponsesNeverSetTheClockOffset() = test {
        backend.cellHeaders = mapOf("Date" to httpDate("2026-12-16T10:00:00Z"), "Age" to "86400")
        monitoring()
        assertNull(state().offsetMillis)

        // A network response without Age may seed it.
        backend.cellHeaders = mapOf("Date" to httpDate("2026-12-25T10:05:00Z"))
        advance(8 * 86_400)
        engine.runRegion(PresenceJob.REGION)
        assertEquals(300_000L, state().offsetMillis)

        // server_time takes precedence and is not replaced by a later Date header.
        advance(-8 * 86_400)
        backend.serverTime = "2026-12-17T10:14:00Z"
        enter()
        advance(240)
        engine.runDwell()
        engine.runUpload()
        assertEquals(600_000L, state().offsetMillis)
        advance(8 * 86_400)
        engine.runRegion(PresenceJob.REGION)
        assertEquals(600_000L, state().offsetMillis)
    }

    @Test
    fun aRejectedObservationTimeDiscardsTheOffset() = test {
        confirmed()
        backend.presenceOverride = error(422, "observation_time_invalid")
        heartbeat()
        assertNull(state().offsetMillis)
        assertEquals(VisitPhase.ACTIVE_PRESENCE, state().phase)
    }

    // ---- Rechecks and their cancellation (finding 19) ----

    private val neighbour = TestVenue("fort", BEACH_LAT, BEACH_LON + 0.0025)

    /** ENTER while still outside every polygon but inside the circles. */
    private suspend fun pendingRecheck(vararg venues: String = arrayOf("beach")) {
        backend.venues += neighbour
        monitoring()
        at(BEACH_LAT, BEACH_LON + 0.00125)
        venues.forEach { enter(it) }
        assertEquals(240L, scheduler.jobs[PresenceJob.RECHECK])
    }

    @Test
    fun recheckRunsAtTheContractTimesAndFindsALaterEntry() = test {
        pendingRecheck()
        val delays = mutableListOf<Long>()
        listOf(240L, 660L).forEach {
            advance(it)
            engine.runRecheck()
            delays += scheduler.jobs.getValue(PresenceJob.RECHECK)
        }
        assertEquals(listOf(660L, 900L), delays)
        at(BEACH_LAT, BEACH_LON)
        advance(900)
        engine.runRecheck()
        assertEquals(VisitPhase.CANDIDATE, state().phase)
        assertNull(scheduler.jobs[PresenceJob.RECHECK])
    }

    @Test
    fun aCandidateCancelsTheRecheck() = test {
        pendingRecheck()
        at(BEACH_LAT, BEACH_LON)
        advance(1800)
        enter()
        assertNull(scheduler.jobs[PresenceJob.RECHECK])
        assertTrue(PresenceJob.DWELL in scheduler.jobs)
    }

    @Test
    fun anExitThatLeavesNoContainingCircleCancelsTheRecheck() = test {
        pendingRecheck("beach", "fort")
        at(15.60, 73.80)
        exit("beach")
        assertNull(scheduler.jobs[PresenceJob.RECHECK])
    }

    @Test
    fun anExitKeepsTheRecheckForAnotherContainingCircle() = test {
        pendingRecheck("beach", "fort")
        at(BEACH_LAT, BEACH_LON + 0.003)
        exit("beach")
        assertTrue(PresenceJob.RECHECK in scheduler.jobs)
        assertEquals(setOf("fort"), state().pending)
    }

    @Test
    fun aFailedCandidateLeavesOtherPendingVenuesRechecked() = test {
        pendingRecheck("beach", "fort")
        at(BEACH_LAT, BEACH_LON)
        advance(1800)
        enter("beach")
        assertNull(scheduler.jobs[PresenceJob.RECHECK])
        at(BEACH_LAT, BEACH_LON + 0.0018)
        advance(240)
        engine.runDwell()
        assertEquals(VisitPhase.OUTSIDE, state().phase)
        assertTrue(PresenceJob.RECHECK in scheduler.jobs)
        assertEquals(setOf("fort"), state().pending)
    }

    @Test
    fun withdrawalSignOutDeletionAndRevokedPermissionCancelTheRecheck() = test {
        // In-app withdrawal, sign-out and account deletion all call withdraw().
        pendingRecheck()
        engine.withdraw()
        assertTrue(scheduler.jobs.isEmpty())
        assertTrue(geofencing.fences.isEmpty())

        advance(7 * 3600)
        at(BEACH_LAT, BEACH_LON + 0.00125)
        monitoring()
        enter()
        assertTrue(PresenceJob.RECHECK in scheduler.jobs)
        canMonitor = false
        engine.runRecheck()
        assertTrue(scheduler.jobs.isEmpty())
    }

    @Test
    fun recheckCancellationLeavesDwellAndUploadAlone() = test {
        backend.venues += neighbour
        monitoring()
        enter()
        advance(1)
        exit("fort")
        assertTrue(PresenceJob.DWELL in scheduler.jobs)
        assertEquals(VisitPhase.CANDIDATE, state().phase)
    }

    @Test
    fun enterChecksAreBounded() = test {
        monitoring()
        at(15.60, 73.80)
        val before = fixRequests
        repeat(5) { engine.onVenueEnter(listOf(Fence.venueRequestId("beach", VERSION)), null) }
        assertEquals(before + 1, fixRequests)
    }
}
