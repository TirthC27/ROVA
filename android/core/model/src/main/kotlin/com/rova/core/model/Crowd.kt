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
enum class CrowdBasis { AUTHORIZED_SOURCE, ROVA_CONTRIBUTOR_SAMPLE, HISTORICAL_MODEL, SIMULATED, PROVIDER_LIVE }

/** Where a crowd value comes from (contract `CrowdCondition.source`). */
enum class CrowdSource { ROVA, BESTTIME }

/** The usual pattern for the current venue-local hour (contract `TypicalNow`, 0.10.0). Never current. */
data class TypicalNow(
    val level: CrowdLevel,
    /** 1-100, relative to this venue. Not a visitor count. */
    val relativeBusyness: Int,
    val hourStart: Instant,
    val validUntil: Instant,
    val retrievedAt: Instant,
)

/** `GET /crowds/conditions` and `/quiet-nearby` `fetch`: only [DEMAND] may make the server call its provider. */
enum class CrowdFetch { CACHE, DEMAND }

/** Banded number of participating ROVA users (contract `CommunityPresence`). Never a total crowd. */
enum class CommunityBand { FROM_10, FROM_25, FROM_100 }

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
    val source: CrowdSource? = null,
    /** 1-100, relative to this venue. Not a visitor count. */
    val relativeBusyness: Int? = null,
    val retrievedAt: Instant? = null,
    /** Only when unavailable; never a current value. */
    val typical: TypicalNow? = null,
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

/** What a surface may say about a place's crowd at one moment. Every surface renders from this. */
sealed interface CrowdDisplayState {
    /** Fresh provider live reading. */
    data class Live(val level: CrowdLevel) : CrowdDisplayState

    /** Usual pattern for this hour. [liveTemporarilyUnavailable] adds that note. */
    data class Typical(val level: CrowdLevel, val liveTemporarilyUnavailable: Boolean = false) : CrowdDisplayState

    /** A current ROVA value (observed, estimated, predicted or simulated). */
    data class Rova(val level: CrowdLevel) : CrowdDisplayState

    /** The provider says the place is closed now. */
    data object Closed : CrowdDisplayState

    /** Derived from the typical week: not a current state. */
    data object TypicallyClosed : CrowdDisplayState
    data object TemporarilyUnavailable : CrowdDisplayState
    data object Unavailable : CrowdDisplayState

    /** The only level that may colour a pin or meter as current. */
    val currentLevel: CrowdLevel?
        get() = when (this) {
            is Live -> level
            is Rova -> level
            else -> null
        }
}

private val TEMPORARY_REASONS = setOf("provider_outage", "budget_limited", "request_limited", "pending", "provider_error")

/** An expired condition never reads as current; its typical pattern lasts until its own `valid_until`. */
fun CrowdCondition?.displayState(now: Instant = Instant.now()): CrowdDisplayState {
    if (this == null) return CrowdDisplayState.Unavailable
    val expired = validUntil != null && !validUntil.isAfter(now)
    if (!expired && isUsable) {
        return if (basis == CrowdBasis.PROVIDER_LIVE) CrowdDisplayState.Live(level) else CrowdDisplayState.Rova(level)
    }
    if (classification != CrowdClassification.UNAVAILABLE) return CrowdDisplayState.Unavailable
    val temporary = !expired && unavailableReason in TEMPORARY_REASONS
    val usual = typical?.takeIf { it.validUntil.isAfter(now) && it.level != CrowdLevel.UNKNOWN }
    return when {
        usual != null -> CrowdDisplayState.Typical(usual.level, temporary)
        expired -> CrowdDisplayState.Unavailable
        temporary -> CrowdDisplayState.TemporarilyUnavailable
        unavailableReason == "closed" -> CrowdDisplayState.Closed
        unavailableReason == "typically_closed" -> CrowdDisplayState.TypicallyClosed
        else -> CrowdDisplayState.Unavailable
    }
}

/** Whether "BestTime.app" must be credited next to [displayState]. */
fun CrowdCondition?.creditsBestTime(now: Instant = Instant.now()): Boolean = when (displayState(now)) {
    is CrowdDisplayState.Live, is CrowdDisplayState.Typical -> true
    CrowdDisplayState.Closed, CrowdDisplayState.TypicallyClosed -> this?.source == CrowdSource.BESTTIME
    else -> false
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
    /** Distinct data sources of the origin and the alternatives (contract 0.7.0 `attributions`). */
    val attributions: List<Attribution> = emptyList(),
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
