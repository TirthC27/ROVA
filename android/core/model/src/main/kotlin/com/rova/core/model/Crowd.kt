package com.rova.core.model

import java.time.Instant

/**
 * How a crowd value was obtained (contract crowd classification).
 * Missing data is [UNAVAILABLE] and must never be shown as "low crowd" or zero visitors.
 */
enum class CrowdClassification { OBSERVED, ESTIMATED, PREDICTED, UNAVAILABLE }

/** Semantic crowd category. Colours are theme-independent semantic tokens. */
enum class CrowdLevel { LOW, MODERATE, HIGH, UNKNOWN }

enum class ConfidenceLevel { LOW, MEDIUM, HIGH }

/**
 * Crowd condition for a place at a point in time.
 *
 * [occupancyPercent] is only present when the server supplies a meaningful denominator
 * (for example, a known capacity). The client never computes or invents percentages.
 */
data class CrowdCondition(
    val classification: CrowdClassification,
    val level: CrowdLevel,
    val confidence: ConfidenceLevel?,
    val occupancyPercent: Int?,
    val asOf: Instant?,
    val validUntil: Instant?,
) {
    val isUsable: Boolean
        get() = classification != CrowdClassification.UNAVAILABLE && level != CrowdLevel.UNKNOWN

    fun isStaleAt(now: Instant): Boolean = validUntil != null && now.isAfter(validUntil)

    companion object {
        val Unavailable = CrowdCondition(
            classification = CrowdClassification.UNAVAILABLE,
            level = CrowdLevel.UNKNOWN,
            confidence = null,
            occupancyPercent = null,
            asOf = null,
            validUntil = null,
        )
    }
}

/** A quieter alternative to a busier place. Comparisons are server-computed only. */
data class QuietAlternative(
    val destination: DestinationSummary,
    /** Relative crowd reduction vs. the reference place, only when the server provides it. */
    val relativeReductionPercent: Int?,
    /** Extra travel time vs. the reference place, only when the server provides it. */
    val extraTravelMinutes: Int?,
)

data class QuietNearbyResult(
    val reference: DestinationSummary?,
    val alternatives: List<QuietAlternative>,
    /** Server says evidence is insufficient to recommend alternatives reliably. */
    val insufficientEvidence: Boolean,
)

/** Plus-only crowd prediction for a future time window. */
data class CrowdPrediction(
    val destinationId: EntityId,
    val windowStart: Instant,
    val windowEnd: Instant,
    val level: CrowdLevel,
    val confidence: ConfidenceLevel?,
)

/** A single aggregated heatmap cell. Anonymous aggregate only; never individual coordinates. */
data class CrowdHeatCell(
    val center: Coordinates,
    val radiusMeters: Double,
    val level: CrowdLevel,
    val classification: CrowdClassification,
)

data class CrowdAlertSubscription(
    val id: EntityId,
    val destinationId: EntityId,
    val destinationName: String,
    val threshold: CrowdLevel,
    val enabled: Boolean,
)
