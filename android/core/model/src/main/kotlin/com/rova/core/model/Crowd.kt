package com.rova.core.model

import java.time.Instant

/**
 * How a crowd value was obtained (contract `CrowdCondition.status`).
 * Missing data is [UNAVAILABLE] and must never be shown as "low crowd" or zero visitors.
 */
enum class CrowdClassification { OBSERVED, ESTIMATED, PREDICTED, UNAVAILABLE }

/**
 * Semantic crowd category. Levels are relative to each place's own recent history
 * (CROWD_METHODOLOGY.md), not visitor counts or a share of capacity.
 * [UNKNOWN] is used whenever the server sent no level.
 */
enum class CrowdLevel { LOW, MODERATE, HIGH, UNKNOWN }

enum class ConfidenceLevel { LOW, MEDIUM, HIGH }

/** Evidence behind a crowd value (contract `CrowdCondition.basis`). */
/** [SIMULATED] only on a demo backend (0.3.0); the UI labels it as simulated, never as measured. */
enum class CrowdBasis { AUTHORIZED_SOURCE, ROVA_CONTRIBUTOR_SAMPLE, HISTORICAL_MODEL, SIMULATED }

/**
 * Crowd condition for a place at a point in time.
 *
 * [occupancyPercent] is only present when the server supplies a meaningful denominator
 * (for example, a known capacity). Contract 0.2.0 has no percentage or capacity field, so the
 * network mappers always set it to null. The client never computes or invents percentages.
 */
data class CrowdCondition(
    val classification: CrowdClassification,
    val level: CrowdLevel,
    val confidence: ConfidenceLevel?,
    val occupancyPercent: Int?,
    val asOf: Instant?,
    val validUntil: Instant?,
    val destinationId: EntityId? = null,
    val basis: CrowdBasis? = null,
    /** Only for `observed` data from an authorized source with a real count. Never estimated. */
    val estimatedVisitors: Int? = null,
    /** Why data is unavailable, e.g. `insufficient_sample`, `no_recent_data`, `stale`. */
    val unavailableReason: String? = null,
) {
    val isUsable: Boolean
        get() = classification != CrowdClassification.UNAVAILABLE && level != CrowdLevel.UNKNOWN

    fun isStaleAt(now: Instant): Boolean = validUntil != null && now.isAfter(validUntil)

    /**
     * The level to show as current at [now], or null. A level is current only when the condition is
     * usable and the server's `valid_until` has not passed. A null [validUntil] is never current:
     * the backend sends one with every usable condition, so a missing value means an old cached
     * copy or an incomplete response, and the level is shown as unavailable instead.
     */
    fun currentLevelAt(now: Instant): CrowdLevel? =
        if (isUsable && validUntil != null && !now.isAfter(validUntil)) level else null

    companion object {
        val Unavailable = CrowdCondition(
            classification = CrowdClassification.UNAVAILABLE,
            level = CrowdLevel.UNKNOWN,
            confidence = null,
            occupancyPercent = null,
            asOf = null,
            validUntil = null,
        )

        /** An unavailable condition that keeps the server's [reason] and the destination it belongs to. */
        fun unavailable(destinationId: EntityId?, reason: String?): CrowdCondition =
            Unavailable.copy(destinationId = destinationId, unavailableReason = reason)
    }
}

/** How a quieter alternative was verified (contract `QuietAlternative.verification`). */
enum class QuietVerification {
    /** Both places have current evidence and this one is lower. */
    VERIFIED_QUIETER,

    /** No comparable origin evidence, but this place has current evidence of a low crowd. */
    VERIFIED_LOW,

    /** No current crowd evidence: a nearby alternative only, never "less crowded". */
    UNVERIFIED,
}

enum class QuietReasonCode { LESS_CROWDED, NEARBY, SIMILAR_CATEGORY, MATCHES_THEME, OPEN_NOW, UNVERIFIED_CROWD, UNKNOWN }

/** A server-supplied, data-backed reason for suggesting an alternative. */
data class QuietReason(val code: QuietReasonCode, val text: String)

/** A quieter alternative to a busier place. Comparisons are server-computed only. */
data class QuietAlternative(
    val destination: DestinationSummary,
    /** Relative crowd reduction vs. the reference place, only when the server provides it (never in 0.2.0). */
    val relativeReductionPercent: Int?,
    /** Extra travel time vs. the reference place, only when the server provides it (never in 0.2.0). */
    val extraTravelMinutes: Int?,
    val verification: QuietVerification = QuietVerification.UNVERIFIED,
    val reasons: List<QuietReason> = emptyList(),
    val score: Double? = null,
    /** Distance from the search origin (lat/lon), when one was supplied. */
    val distanceFromOriginMeters: Double? = null,
)

/** Contract `QuietNearbyResponse.availability`. */
enum class QuietNearbyAvailability { AVAILABLE, UNVERIFIED_ONLY, NO_CANDIDATES }

data class QuietNearbyResult(
    /** Contract 0.2.0 returns only the origin id and crowd, not a destination summary, so this is null. */
    val reference: DestinationSummary?,
    val alternatives: List<QuietAlternative>,
    /** True when the server could only offer unverified alternatives. */
    val insufficientEvidence: Boolean,
    val origin: Coordinates? = null,
    val originDestinationId: EntityId? = null,
    val originCrowd: CrowdCondition? = null,
    val availability: QuietNearbyAvailability = QuietNearbyAvailability.NO_CANDIDATES,
)

/** Plus-only crowd prediction for a future time window. */
data class CrowdPrediction(
    val destinationId: EntityId,
    val windowStart: Instant,
    val windowEnd: Instant,
    val level: CrowdLevel,
    val confidence: ConfidenceLevel?,
)

/** Day selector for `GET /crowds/predictions?day=`. */
enum class PredictionDay { TODAY, TOMORROW }

/** Best time to visit (contract `BestTime`). */
data class BestTimeWindow(val start: Instant, val end: Instant, val level: CrowdLevel)

/**
 * Plus crowd forecast (contract `PredictionResponse`). When [available] is false the model did not
 * pass validation or lacks history ([unavailableReason]); the UI shows that, never a guess.
 */
data class CrowdForecast(
    val destinationId: EntityId,
    val available: Boolean,
    val unavailableReason: String?,
    val windows: List<CrowdPrediction>,
    val bestTime: BestTimeWindow?,
    val method: String?,
    /** Share of held-out historical windows predicted correctly (0..1). */
    val holdoutAccuracy: Double?,
    val trainedAt: Instant?,
    val disclaimer: String,
)

/**
 * A single aggregated heatmap cell (contract `HeatCell`). Anonymous venue-level aggregate only;
 * never individual coordinates. The contract has no radius: cells are venue points and
 * [radiusMeters] is [VENUE_POINT_RADIUS_METERS]; renderers choose a display radius.
 */
data class CrowdHeatCell(
    val center: Coordinates,
    val radiusMeters: Double,
    val level: CrowdLevel,
    val classification: CrowdClassification,
    val destinationId: EntityId? = null,
    val confidence: ConfidenceLevel? = null,
) {
    companion object {
        const val VENUE_POINT_RADIUS_METERS: Double = 0.0
    }
}

/**
 * Crowd alert subscription (contract `AlertSubscription`). [threshold] is [CrowdLevel.LOW]
 * ("tell me when it becomes quiet") or [CrowdLevel.HIGH] ("warn me when it becomes busy").
 * Subscriptions are either present or deleted, so [enabled] is always true for server data.
 */
data class CrowdAlertSubscription(
    val id: EntityId,
    val destinationId: EntityId,
    val destinationName: String,
    val threshold: CrowdLevel,
    val enabled: Boolean,
    val createdAt: Instant? = null,
    val lastNotifiedAt: Instant? = null,
)

/** One opted-in location fix for `POST /crowds/observations`. Never logged. */
data class CrowdObservation(val coordinates: Coordinates, val accuracyMeters: Double, val observedAt: Instant) {
    override fun toString(): String = "CrowdObservation(<redacted>)"
}

/** Contract `ObservationResult`. Discarded fixes are not stored by the server. */
data class CrowdObservationReceipt(val accepted: Int, val discarded: Int)
