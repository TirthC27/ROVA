package com.rova.core.demo.backend.core

import com.rova.core.demo.backend.wire.CrowdCondition
import com.rova.core.demo.data.DestinationRow
import java.time.DayOfWeek
import java.time.Instant
import java.time.LocalDate
import java.time.ZonedDateTime
import java.time.temporal.ChronoUnit

/**
 * Deterministic crowd simulation for the Goa demo dataset (ADR-A404). NOT real data.
 *
 * score = popularity x hourCurve(profile, IST hour) x dayFactor(weekday/weekend) x season(month)
 *         x holiday(20 Dec - 2 Jan) + noise(destination, date, hour) in [-0.04, 0.04]
 *
 * The level follows the contract classification: score <= 0.30 low, <= 0.58 moderate, else
 * high. When popularity x hourCurve x season < 0.06 the simulated contributor sample would be
 * below the k-anonymity threshold, so the condition is `unavailable` (`insufficient_sample`):
 * missing data is never reported as quiet. Conditions are published per completed 15-minute
 * window and are valid for 60 minutes, like the backend. Every condition is labelled with
 * `reason = demo_simulation`.
 */
class CrowdSimulator {
    data class Sample(val level: String?, val confidence: String?, val score: Double)

    fun sample(d: DestinationRow, at: ZonedDateTime): Sample {
        if (d.crowdCoverage == "none") return Sample(null, null, 0.0)
        val local = at.withZoneSameInstant(IST)
        val hourly = hourCurve(d.crowdProfile, local.hour, local.dayOfWeek)
        val season = season(local.toLocalDate())
        val support = d.popularity * hourly * season
        if (support < MIN_SUPPORT) return Sample(null, null, 0.0)
        val noise = (unitHash("${d.id}|${local.toLocalDate()}|${local.hour}") - 0.5) * 0.08
        val score = (support * dayFactor(local.dayOfWeek) + noise).coerceIn(0.0, 1.5)
        val level = when {
            score <= 0.30 -> "low"
            score <= 0.58 -> "moderate"
            else -> "high"
        }
        val confidence = when {
            support >= 0.45 -> "high"
            support >= 0.20 -> "medium"
            else -> "low"
        }
        return Sample(level, confidence, score)
    }

    /** Current condition, evaluated at the end of the latest completed 15-minute window. */
    fun condition(d: DestinationRow, nowMillis: Long): CrowdCondition {
        val now = Instant.ofEpochMilli(nowMillis)
        val windowEnd = now.truncatedTo(ChronoUnit.MINUTES).let { it.minusSeconds((it.epochSecond / 60 % 15) * 60) }
        val s = sample(d, windowEnd.atZone(IST))
        val validUntil = windowEnd.plusSeconds(VALIDITY_SECONDS)
        return if (s.level == null) {
            CrowdCondition(
                destinationId = d.id,
                status = "unavailable",
                level = null,
                basis = null,
                estimatedVisitors = null,
                confidence = null,
                reason = "insufficient_sample",
                asOf = windowEnd.iso(),
                validUntil = validUntil.iso(),
            )
        } else {
            CrowdCondition(
                destinationId = d.id,
                status = "estimated",
                level = s.level,
                basis = "rova_contributor_sample",
                estimatedVisitors = null,
                confidence = s.confidence,
                reason = DEMO_REASON,
                asOf = windowEnd.iso(),
                validUntil = validUntil.iso(),
            )
        }
    }

    /** Hourly forecast windows (06:00-22:00 IST) for a local date; hours without support are omitted. */
    fun forecast(d: DestinationRow, date: LocalDate): List<Pair<ZonedDateTime, Sample>> =
        (FORECAST_FIRST_HOUR until FORECAST_END_HOUR).mapNotNull { h ->
            val start = date.atTime(h, 0).atZone(IST)
            val s = sample(d, start.plusMinutes(30))
            if (s.level == null) null else start to s.copy(confidence = if (s.confidence == "high") "medium" else s.confidence)
        }

    companion object {
        const val DEMO_REASON = "demo_simulation"
        const val VALIDITY_SECONDS = 3_600L
        const val MIN_SUPPORT = 0.06
        const val FORECAST_FIRST_HOUR = 6
        const val FORECAST_END_HOUR = 22
        val LEVEL_RANK = mapOf("low" to 0, "moderate" to 1, "high" to 2)

        private val BEACH = doubleArrayOf(0.05, 0.03, 0.02, 0.02, 0.03, 0.08, 0.20, 0.32, 0.42, 0.50, 0.58, 0.62, 0.60, 0.58, 0.62, 0.72, 0.86, 0.98, 1.00, 0.80, 0.55, 0.35, 0.20, 0.10)
        private val NIGHTLIFE = doubleArrayOf(0.40, 0.30, 0.18, 0.08, 0.04, 0.06, 0.15, 0.25, 0.35, 0.45, 0.55, 0.60, 0.60, 0.58, 0.62, 0.72, 0.86, 0.98, 1.00, 0.95, 0.90, 0.85, 0.75, 0.55)
        private val HERITAGE = doubleArrayOf(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.02, 0.08, 0.25, 0.60, 0.88, 1.00, 0.95, 0.80, 0.75, 0.70, 0.62, 0.45, 0.25, 0.15, 0.10, 0.05, 0.02, 0.0)
        private val NATURE = doubleArrayOf(0.0, 0.0, 0.0, 0.0, 0.0, 0.02, 0.15, 0.35, 0.55, 0.80, 1.00, 0.95, 0.85, 0.75, 0.65, 0.55, 0.40, 0.25, 0.08, 0.02, 0.0, 0.0, 0.0, 0.0)
        /** January..December. */
        private val SEASON = doubleArrayOf(1.0, 0.9, 0.75, 0.6, 0.55, 0.3, 0.25, 0.3, 0.35, 0.6, 0.85, 1.0)
        private val MARKET_DAY = doubleArrayOf(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.05, 0.25, 0.55, 0.80, 0.95, 1.00, 0.95, 0.90, 0.92, 0.95, 0.85, 0.55, 0.25, 0.08, 0.0, 0.0, 0.0)

        fun hourCurve(profile: String, hour: Int, day: DayOfWeek): Double = when (profile) {
            "nightlife" -> NIGHTLIFE[hour]
            "heritage" -> HERITAGE[hour]
            "nature" -> NATURE[hour]
            // The Anjuna flea market is a Wednesday market; other days have too few visitors to report.
            "market" -> if (day == DayOfWeek.WEDNESDAY) MARKET_DAY[hour] else 0.0
            else -> BEACH[hour]
        }

        fun dayFactor(day: DayOfWeek): Double = when (day) {
            DayOfWeek.SATURDAY -> 1.30
            DayOfWeek.SUNDAY -> 1.25
            DayOfWeek.FRIDAY -> 1.10
            else -> 1.0
        }

        /** Goa tourist season: peak December-January, monsoon low June-September. */
        fun season(date: LocalDate): Double {
            val base = SEASON[date.monthValue - 1]
            val holiday = (date.monthValue == 12 && date.dayOfMonth >= 20) || (date.monthValue == 1 && date.dayOfMonth <= 2)
            return if (holiday) base * 1.15 else base
        }
    }
}
