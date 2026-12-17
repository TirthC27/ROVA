package com.rova.core.demo

import com.rova.core.demo.DemoTestEnv.Companion.BUTTERFLY
import com.rova.core.demo.DemoTestEnv.Companion.COLA
import com.rova.core.demo.DemoTestEnv.Companion.GALGIBAGA
import com.rova.core.demo.DemoTestEnv.Companion.NETRAVALI
import com.rova.core.demo.DemoTestEnv.Companion.PALOLEM
import com.rova.core.demo.DemoTestEnv.Companion.PLUS
import com.rova.core.demo.DemoTestEnv.Companion.TALPONA
import com.rova.core.demo.backend.core.CrowdSimulator
import com.rova.core.demo.backend.core.IST
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime

/** The deterministic crowd simulation is stable and coherent with Quiet Nearby (ADR-A404). */
@RunWith(RobolectricTestRunner::class)
class CrowdSimulationTest {
    private val env = DemoTestEnv()

    @After
    fun tearDown() = env.close()

    private val rank = CrowdSimulator.LEVEL_RANK

    private fun quiet(origin: String): JsonObject = env.call("GET", "/api/v1/quiet-nearby?destination_id=$origin").json

    private fun conditions(): String = env.call("GET", "/api/v1/crowds/conditions?bbox=73.6,14.9,74.4,15.8").json["items"].toString()

    @Test
    fun simulationIsDeterministic() {
        val a = conditions()
        val other = DemoTestEnv(MutableClock(BUSY_SATURDAY))
        val b = other.call("GET", "/api/v1/crowds/conditions?bbox=73.6,14.9,74.4,15.8").json["items"].toString()
        other.close()
        assertEquals(a, b)
        // Stable within a 15-minute window, and labelled as simulated.
        env.clock.advance(Duration.ofMinutes(10))
        assertEquals(a, conditions())
        val items = env.call("GET", "/api/v1/crowds/conditions?destination_id=$PALOLEM").json["items"]!!.jsonArray
        val palolem = items.single().jsonObject
        assertEquals("estimated", palolem["status"]!!.jsonPrimitive.content)
        assertEquals("rova_contributor_sample", palolem["basis"]!!.jsonPrimitive.content)
        assertEquals("demo_simulation", palolem["reason"]!!.jsonPrimitive.content)
        assertEquals("null", palolem["estimated_visitors"].toString())
    }

    @Test
    fun busyPalolemLeadsToQuieterCanaconaBeaches() {
        val res = quiet(PALOLEM)
        assertEquals("high", res["origin_crowd"]!!.jsonObject["level"]!!.jsonPrimitive.content)
        assertEquals("available", res["availability"]!!.jsonPrimitive.content)
        val alternatives = res["alternatives"]!!.jsonArray.map { it.jsonObject }
        val top = alternatives.take(3).map { it["destination_id"]!!.jsonPrimitive.content }
        assertTrue("top alternatives $top include Cola, Butterfly or Talpona", top.any { it in setOf(COLA, BUTTERFLY, TALPONA) })
        val quieter = alternatives.filter { it["verification"]!!.jsonPrimitive.content == "verified_quieter" }.map { it["destination_id"]!!.jsonPrimitive.content }
        assertTrue("Cola, Butterfly, Talpona and Galgibaga are verified quieter: $quieter", quieter.containsAll(listOf(COLA, BUTTERFLY, TALPONA, GALGIBAGA)))
        alternatives.filter { it["verification"]!!.jsonPrimitive.content == "verified_quieter" }.forEach { alt ->
            val level = alt["crowd"]!!.jsonObject["level"]!!.jsonPrimitive.content
            assertTrue("quieter than high", rank.getValue(level) < 2)
            val codes = alt["reasons"]!!.jsonArray.map { it.jsonObject["code"]!!.jsonPrimitive.content }
            assertTrue(codes.contains("less_crowded"))
            assertTrue(codes.contains("similar_category") || alt["category"]!!.jsonPrimitive.content != "beach")
        }
        assertTrue(alternatives.none { it["crowd"]!!.jsonObject["level"]?.toString() == "\"high\"" })
    }

    @Test
    fun quietNearbyIsCoherentAcrossAWholeWeek() {
        val start = LocalDate.of(2026, 12, 14).atTime(LocalTime.MIDNIGHT).atZone(IST).toInstant()
        var verifiedCount = 0
        for (h in 0 until 7 * 24) {
            env.clock.instant = start.plus(Duration.ofHours(h.toLong()))
            val res = quiet(PALOLEM)
            val origin = res["origin_crowd"]!!.jsonObject
            val originLevel = origin["level"]?.jsonPrimitive?.content?.takeIf { it != "null" }
            res["alternatives"]!!.jsonArray.map { it.jsonObject }.forEach { alt ->
                val crowd = alt["crowd"]!!.jsonObject
                when (alt["verification"]!!.jsonPrimitive.content) {
                    "verified_quieter" -> {
                        verifiedCount++
                        assertTrue(originLevel != null && rank.getValue(crowd["level"]!!.jsonPrimitive.content) < rank.getValue(originLevel))
                    }
                    "verified_low" -> assertEquals("low", crowd["level"]!!.jsonPrimitive.content)
                    "unverified" -> {
                        assertEquals("unavailable", crowd["status"]!!.jsonPrimitive.content)
                        assertEquals("null", crowd["level"].toString())
                    }
                }
            }
        }
        assertTrue("busy hours produce verified quieter alternatives", verifiedCount > 50)
    }

    @Test
    fun missingDataIsUnavailableNeverQuiet() {
        // 03:00 IST: quiet places have too few simulated contributors to report.
        env.clock.instant = Instant.parse("2026-12-18T21:30:00Z")
        val items = env.call("GET", "/api/v1/crowds/conditions?destination_id=$COLA&destination_id=$NETRAVALI&destination_id=$TALPONA").json["items"]!!.jsonArray.map { it.jsonObject }
        items.forEach { c ->
            assertEquals("unavailable", c["status"]!!.jsonPrimitive.content)
            assertEquals("insufficient_sample", c["reason"]!!.jsonPrimitive.content)
            assertEquals("null", c["level"].toString())
        }
        env.clock.instant = BUSY_SATURDAY
        val netravali = env.call("GET", "/api/v1/crowds/conditions?destination_id=$NETRAVALI").json["items"]!!.jsonArray.single().jsonObject
        assertEquals("unavailable", netravali["status"]!!.jsonPrimitive.content)
    }

    @Test
    fun predictionsArePlausibleAndLabelled() {
        val token = env.signIn(PLUS)
        val p = env.call("GET", "/api/v1/crowds/predictions?destination_id=$PALOLEM", token).json
        assertEquals("predicted", p["status"]!!.jsonPrimitive.content)
        assertEquals("demo_simulation_v1", p["method"]!!.jsonPrimitive.content)
        assertTrue(p["disclaimer"]!!.jsonPrimitive.content.contains("Simulated demo forecast"))
        val windows = p["windows"]!!.jsonArray.map { it.jsonObject }
        assertTrue(windows.size in 10..16)
        val levels = windows.map { it["level"]!!.jsonPrimitive.content }
        assertNotEquals("a curve, not a flat line", 1, levels.toSet().size)
        val hours = windows.map { Instant.parse(it["window_start"]!!.jsonPrimitive.content).atZone(IST).hour }
        assertTrue(hours.all { it in 6..21 })
        val best = p["best_time"]!!.jsonObject
        assertEquals(levels.minBy { rank.getValue(it) }, best["level"]!!.jsonPrimitive.content)
        val heat = env.call("GET", "/api/v1/crowds/heatmap?bbox=73.85,14.85,74.25,15.35").json["cells"]!!.jsonArray.map { it.jsonObject }
        assertTrue(heat.isNotEmpty())
        assertTrue("aggregated venue cells only", heat.all { it.keys == setOf("destination_id", "location", "level", "status", "confidence") })
    }
}
