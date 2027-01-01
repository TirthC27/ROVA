package com.rova.core.data.presence

import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.error
import com.rova.core.location.device.RawFix
import com.rova.core.network.service.CrowdService
import com.rova.core.network.service.GeofenceService
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.double
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import mockwebserver3.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File
import java.time.Instant
import kotlin.math.cos
import kotlin.math.hypot

/**
 * Replays the shared Sprint 3 fixtures (the backend tests replay the same files) on the device side:
 * geometry cases end to end, heartbeat timelines' local states and the regional scenarios.
 */
@RunWith(RobolectricTestRunner::class)
class PresenceFixtureTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private fun load(name: String): JsonObject = Json.parseToJsonElement(
        javaClass.classLoader!!.getResourceAsStream("geofencing/$name")!!.bufferedReader().readText(),
    ).jsonObject

    private fun JsonElement.obj(key: String) = jsonObject.getValue(key).jsonObject
    private fun JsonElement.list(key: String) = jsonObject.getValue(key).jsonArray.map { it.jsonObject }
    private fun JsonElement.str(key: String) = jsonObject.getValue(key).jsonPrimitive.content
    private fun JsonElement.num(key: String) = jsonObject.getValue(key).jsonPrimitive.double
    private fun JsonElement.long(key: String) = jsonObject.getValue(key).jsonPrimitive.long
    private fun JsonElement.strings(key: String) =
        jsonObject[key]?.jsonArray?.map { it.jsonPrimitive.content }.orEmpty()

    /** One device with its own server, store and fakes. */
    private inner class Device : AutoCloseable {
        private val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
        private val server = MockWebServer()
        val backend = Backend()
        val geofencing = FakeGeofencing()
        val scheduler = FakeScheduler()
        val h: DataTestHarness
        private val directory = tmp.newFolder()
        private val store: PresenceStore
        var fix: RawFix? = null
        var fixAgeMillis = 0L
        var canMonitor = true
        var authorized = true
        private var ids = 0
        var engine: PresenceEngine

        init {
            server.dispatcher = backend
            server.start()
            h = DataTestHarness(server, scope)
            store = PresenceStore(
                PreferenceDataStoreFactory.create(scope = scope) { File(directory, "state.preferences_pb") },
                File(directory, "cells"),
            )
            engine = newEngine()
        }

        /** A new engine over the same store is a process restart. */
        fun newEngine() = PresenceEngine(
            store = store,
            geofencing = geofencing,
            fixes = object : PresenceFixes {
                override suspend fun current(): RawFix? =
                    fix?.copy(timeMillis = h.clock.now.toEpochMilli() - fixAgeMillis)
            },
            permissions = { canMonitor },
            authorization = { PresenceAuthorization(authorized, 1) },
            scheduler = scheduler,
            crowds = h.service<CrowdService>(),
            boundaries = h.service<GeofenceService>(),
            account = h.account,
            clock = h.dataClock,
            eventIds = { "00000000-0000-0000-0000-%012d".format(++ids) },
        )

        fun at(lat: Double, lon: Double, accuracy: Double = 10.0, speed: Double = 0.0, mock: Boolean = false) {
            fix = RawFix(lat, lon, accuracy.toFloat(), 0, speed.toFloat(), mock)
        }

        fun triggering() = fix!!.copy(timeMillis = h.clock.now.toEpochMilli() - fixAgeMillis)

        suspend fun state() = store.load()

        /** Puts [cells] in the device cache, as earlier visits would have. */
        suspend fun cache(cells: List<String>) {
            val state = store.load()
            for (cell in cells) {
                val body = h.service<GeofenceService>().getGeofenceCell(cell).body()!!
                store.writeCell(cell, body)
                state.cells = state.cells + (cell to CellMeta("\"v1\"", h.clock.now.toEpochMilli(), body.venues.size))
            }
            store.save(state)
        }

        suspend fun monitoring() {
            engine.enable()
            engine.runRegion(PresenceJob.REGION)
        }

        suspend fun enter(vararg venueIds: String) = engine.onVenueEnter(
            geofencing.fences.keys.filter { Fence.venueIdOf(it) in venueIds },
            triggering(),
        )

        override fun close() {
            server.close()
            h.close()
            scope.cancel()
        }
    }

    // ---- venue_geometry.json ----------------------------------------------------------------

    private fun points(element: JsonElement): List<Pair<Double, Double>> {
        val array = element as JsonArray
        return if (array.first() is JsonArray) {
            array.flatMap { points(it) }
        } else {
            listOf(array[1].jsonPrimitive.double to array[0].jsonPrimitive.double)
        }
    }

    /** A delivered venue with a monitoring circle covering every vertex, as the server builds it. */
    private fun delivered(venue: JsonObject): TestVenue {
        val geometry = venue.obj("geometry")
        val vertices = points(geometry.getValue("coordinates"))
        val lat = (vertices.minOf { it.first } + vertices.maxOf { it.first }) / 2
        val lon = (vertices.minOf { it.second } + vertices.maxOf { it.second }) / 2
        val radius = vertices.maxOf {
            hypot((it.first - lat) * 111_195.0, (it.second - lon) * 111_195.0 * cos(Math.toRadians(lat)))
        }
        return TestVenue(
            venue.str("venue_id"), lat, lon,
            radius = maxOf(100, radius.toInt() + 50),
            geometry = geometry.toString(),
        )
    }

    @Test
    fun geometryCasesContributeOnlyWhenLabelled() = runBlocking {
        for (case in load("venue_geometry.json").list("cases")) {
            val id = case.str("id")
            Device().use { device ->
                val venues = case.list("venues").associateBy { it.str("key") }
                // Ineligible venues are never delivered (the backend test asserts that side).
                device.backend.venues += venues.values
                    .filter { it.getValue("expected_eligible").jsonPrimitive.boolean }
                    .map(::delivered)
                val fixes = case.list("fixes")
                fun use(fix: JsonObject) {
                    device.at(
                        fix.num("lat"), fix.num("lon"), fix.num("accuracy_m"), fix.num("speed_mps"),
                        fix.getValue("mock").jsonPrimitive.boolean,
                    )
                    device.fixAgeMillis = fix.long("age_s") * 1000
                }
                use(fixes.first())
                device.monitoring()
                var time = 0L
                for (fix in fixes) {
                    device.h.clock.advanceSeconds(fix.long("t_s") - time)
                    time = fix.long("t_s")
                    use(fix)
                    val state = device.state()
                    when {
                        state.phase == VisitPhase.ACTIVE_PRESENCE -> break
                        state.phase == VisitPhase.CANDIDATE -> device.engine.runDwell()
                        state.pending.isNotEmpty() -> device.engine.runRecheck()
                        else -> device.enter(*device.geofencing.venueIds.toTypedArray())
                    }
                }
                device.engine.runUpload()

                val expect = case.obj("expect")
                val confirmed = expect.getValue("confirmed").jsonPrimitive.boolean
                assertEquals(id, confirmed, device.state().phase == VisitPhase.ACTIVE_PRESENCE)
                assertEquals(id, if (expect.getValue("contributes").jsonPrimitive.boolean) 1 else 0, device.backend.events.size)
                if (confirmed) {
                    val venueId = venues.getValue(expect.str("confirmed_venue_key")).str("venue_id")
                    assertTrue(id, device.backend.events.single().contains("\"venue_id\":\"$venueId\""))
                    assertTrue(id, device.backend.events.single().contains("\"accuracy_band\":\"${expect.str("accuracy_band")}\""))
                }
            }
        }
    }

    // ---- presence_heartbeat.json ------------------------------------------------------------

    @Test
    fun heartbeatTimelinesReachTheLabelledDeviceStates() = runBlocking {
        val doc = load("presence_heartbeat.json")
        val origin = Instant.parse("2026-12-17T10:00:00Z")
        val venueIds = doc.obj("venues").mapValues { it.value.str("venue_id") }
        val lats = mapOf("syn-beach" to 15.5550, "syn-museum" to 15.5650)
        val lon = 73.7500
        for (case in doc.list("cases")) {
            Device().use { device ->
                device.backend.venues += lats.map { (key, lat) -> TestVenue(venueIds.getValue(key), lat, lon) }
                device.at(lats.getValue("syn-beach"), lon)
                device.monitoring()
                var time = 0L
                // Only the first phone: a second device is a server-side matter (backend test).
                for (step in case.list("steps").filter { it["device"]?.jsonPrimitive?.content != "phone-2" }) {
                    val label = "${case.str("id")} t=${step.long("t_s")} ${step.str("action")}"
                    device.h.clock.advanceSeconds(step.long("t_s") - time)
                    time = step.long("t_s")
                    device.backend.serverTime = origin.plusSeconds(time).toString()
                    val expect = step["expect"]?.jsonObject ?: JsonObject(emptyMap())
                    val requests = device.backend.events.size
                    val event = step["event"]?.jsonObject
                    val phase = device.state().phase
                    when (step.str("action")) {
                        "fix" -> {
                            val key = step.str("venue")
                            val inside = step["inside"]?.takeIf { it !is JsonNull }?.jsonPrimitive?.boolean
                            // A null `inside` is a stale reading.
                            device.fixAgeMillis = if (inside == null) 90_000 else 0
                            device.at(if (inside == false) 15.60 else lats.getValue(key), lon)
                            when {
                                phase == VisitPhase.CANDIDATE -> device.engine.runDwell()
                                phase == VisitPhase.ACTIVE_PRESENCE && inside == false ->
                                    device.engine.onVenueExit(
                                        device.geofencing.fences.keys.filter { Fence.venueIdOf(it) == venueIds.getValue(key) },
                                        device.triggering(),
                                    )
                                phase == VisitPhase.ACTIVE_PRESENCE -> device.engine.runHeartbeat()
                                else -> device.enter(venueIds.getValue(key))
                            }
                        }
                        "send", "flush" -> {
                            device.h.offline = false
                            val status = expect["server_status"]?.jsonPrimitive?.content.orEmpty()
                            if (status.startsWith("http_")) {
                                val (code, name) = status.removePrefix("http_").split(":")
                                device.backend.presenceOverride = error(code.toInt(), name)
                            } else {
                                device.backend.presenceOverride = null
                                val venueId = venueIds.getValue(event!!.str("venue"))
                                device.backend.statusFor = { body -> if (venueId in body) status else "accepted" }
                            }
                            device.engine.runUpload()
                        }
                        "queue" -> {
                            device.h.offline = true
                            // Some timelines leave the heartbeat fix implicit.
                            if (device.state().queue.isEmpty()) device.engine.runHeartbeat()
                        }
                        "drop" -> {
                            device.h.offline = false
                            device.engine.runUpload()
                        }
                        "network" -> device.h.offline = step.str("state") == "down"
                        "restart" -> device.engine = device.newEngine()
                        "permission" -> {
                            device.canMonitor = false
                            device.engine.onAppStart()
                        }
                        "consent" -> device.engine.withdraw()
                        "refetch" -> device.engine.runRegion(PresenceJob.CELLS)
                        "observe", "job" -> Unit
                        else -> error("Unknown action: $label")
                    }
                    expect["local_state"]?.jsonPrimitive?.content?.let {
                        // The device queues the event as soon as it confirms, so it is already active.
                        val wanted = if (it == "CONFIRMED_INSIDE") "ACTIVE_PRESENCE" else it
                        assertEquals(label, wanted, device.state().phase.name)
                    }
                    expect["queue_size"]?.jsonPrimitive?.int?.let { assertEquals(label, it, device.state().queue.size) }
                    expect["server_requests"]?.jsonPrimitive?.int?.let {
                        assertEquals(label, it, device.backend.events.size - requests)
                    }
                    if (step.str("action") == "queue") {
                        assertEquals(
                            label,
                            origin.epochSecond + event!!.long("observation_window_s"),
                            device.state().queue.last().observationWindowSeconds,
                        )
                    }
                }
            }
        }
    }

    // ---- regional_switching.json ------------------------------------------------------------

    private val named = mapOf(
        "baga_beach" to (15.55737 to 73.75098),
        "calangute_beach" to (15.54249 to 73.75556),
        "csmvs_museum" to (18.92693 to 72.83265),
    )

    @Test
    fun regionalScenariosStayWithinTheLabelledBounds() = runBlocking {
        val doc = load("regional_switching.json")
        val ids = doc.obj("named_venue_ids").mapValues { it.value.jsonPrimitive.content }
        for (scenario in doc.list("scenarios")) {
            val id = scenario.str("id")
            Device().use { device ->
                device.backend.venues += named.map { (key, p) -> TestVenue(ids.getValue(key), p.first, p.second) }
                // More Goa venues than slots, all farther from the Baga fixes than the named beaches.
                device.backend.venues += (0 until 120).map {
                    TestVenue("goa-$it", 15.575 + (it % 12) * 0.002, 73.765 + (it / 12) * 0.002, half = 0.0005)
                }
                val initial = scenario.obj("initial")
                val centre = initial.obj("region_centre")
                val events = scenario.list("events")
                val expect = scenario.obj("expect")

                device.cache(initial.obj("cached_cells").strings("cells"))
                device.at(centre.num("lat"), centre.num("lon"))
                device.monitoring()
                device.h.clock.advanceSeconds(initial.obj("cached_cells").long("age_days") * 86_400)
                device.backend.cellRequests.clear()
                device.scheduler.jobs.clear()
                device.h.offline = scenario.str("network") == "down"
                device.authorized = scenario.str("authorization") == "granted"

                var workRuns = 0
                var time = 0L
                val rechecks = mutableListOf<Long>()
                var fastVenueFences = 0
                for (event in events) {
                    val at = event.long("at_s")
                    device.h.clock.advanceSeconds(at - time)
                    time = at
                    if (event.str("type") == "region_exit") {
                        device.engine.onRegionExit()
                        continue
                    }
                    device.at(event.num("lat"), event.num("lon"), event.num("accuracy_m"), event.num("speed_mps"))
                    if (device.scheduler.jobs.remove(PresenceJob.REGION) != null) {
                        device.engine.runRegion(PresenceJob.REGION)
                        workRuns++
                        if (event.num("speed_mps") > 20) {
                            fastVenueFences = maxOf(fastVenueFences, device.geofencing.venueIds.size)
                            device.scheduler.jobs[PresenceJob.REGION_RECHECK]?.let(rechecks::add)
                        }
                    }
                }

                fun number(key: String) = expect[key]?.jsonPrimitive?.int
                fun registered(key: String) = ids.getValue(key) in device.geofencing.venueIds
                number("cell_requests_total")?.let { assertEquals("$id requests", it, device.backend.cellRequests.size) }
                number("work_runs")?.let { assertEquals("$id runs", it, workRuns) }
                assertEquals(
                    "$id region",
                    expect.getValue("regional_registered").jsonPrimitive.boolean,
                    Fence.REGION_ID in device.geofencing.fences,
                )
                assertTrue("$id peak", device.geofencing.peak <= 81)
                number("venue_registrations_max")?.let { assertTrue("$id max", device.geofencing.venueIds.size <= it) }
                number("venue_registrations_exact")?.let { assertEquals("$id exact", it, device.geofencing.venueIds.size) }
                expect.strings("named_registered_at_end").forEach { assertTrue("$id has $it", registered(it)) }
                expect.strings("named_absent_at_end").forEach { assertTrue("$id lacks $it", !registered(it)) }
                number("venue_geofences_max_during_fast")?.let { assertEquals("$id fast", it, fastVenueFences) }
                expect["recheck_after_s"]?.jsonArray?.map { it.jsonPrimitive.long }?.let {
                    assertEquals("$id recheck", it, rechecks.distinct())
                }
                expect["deferred_work"]?.let {
                    assertTrue("$id deferred", device.scheduler.jobs.keys.any { job -> job.workName == it.jsonPrimitive.content })
                }
                number("coverage_unavailable_cells")?.let {
                    val state = device.state()
                    assertEquals("$id coverage", it, state.refreshCells.count { cell -> cell !in state.cells })
                }
            }
        }
    }
}
