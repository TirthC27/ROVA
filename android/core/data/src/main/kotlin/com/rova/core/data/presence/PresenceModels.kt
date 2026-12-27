package com.rova.core.data.presence

import kotlinx.serialization.Serializable

/** Local visit state machine (spec 13). One per device. */
@Serializable
internal enum class VisitPhase { OUTSIDE, CANDIDATE, CONFIRMED_INSIDE, ACTIVE_PRESENCE, OUTSIDE_OR_UNCERTAIN }

/** Server presence policy (`PresencePolicy`), with the contract's initial values until a cell is loaded. */
@Serializable
internal data class Policy(
    val minDwellSeconds: Long = 240,
    val heartbeatSeconds: Long = 1800,
    val freshSeconds: Long = 1800,
    val graceSeconds: Long = 900,
    val queueExpirySeconds: Long = 1800,
    val bucketSeconds: Long = 300,
    val maxAccuracyM: Int = 50,
)

/** A minimized contribution waiting for upload. It has no coordinates. */
@Serializable
internal data class QueuedEvent(
    val eventId: String,
    val venueId: String,
    val boundaryVersion: String,
    val eventType: String,
    val observationWindowSeconds: Long,
    val accuracyBand: String,
    /** Consent generation at observation time. Entries stored before 0.12.0 count as the first one. */
    val consentGeneration: Int = 1,
)

@Serializable
internal data class CellMeta(val etag: String? = null, val fetchedAt: Long = 0, val venues: Int = 0)

/**
 * Everything the presence feature persists besides the cell files. Deliberately holds no
 * coordinates. Times are local epoch milliseconds unless named otherwise.
 */
@Serializable
internal data class PresenceState(
    /** Last known server authorization: `granted` with `adult_confirmed`. Nothing runs while false. */
    var authorized: Boolean = false,
    /** Server consent generation that new observations are made under. */
    var consentGeneration: Int = 1,
    var phase: VisitPhase = VisitPhase.OUTSIDE,
    var venueId: String? = null,
    var boundaryVersion: String? = null,
    var candidateSince: Long = 0,
    var lastConfirmedAt: Long = 0,
    var uncertainRetried: Boolean = false,
    /** Request ids of the native geofences currently registered. */
    var registered: Set<String> = emptySet(),
    var queue: List<QueuedEvent> = emptyList(),
    var uploadNotBefore: Long = 0,
    // Bounded rechecks (one device-wide sequence).
    var pending: Set<String> = emptySet(),
    var sequenceStart: Long = 0,
    var sequenceIndex: Int = 0,
    var sequenceAt: Map<String, Long> = emptyMap(),
    var enterCheckedAt: Map<String, Long> = emptyMap(),
    // Daily budgets.
    var day: Long = 0,
    var enterChecks: Int = 0,
    var recheckFixes: Int = 0,
    var cellRequests: Int = 0,
    // Server clock.
    var offsetMillis: Long? = null,
    var offsetFromServerTime: Boolean = false,
    // Regional boundary data.
    var cells: Map<String, CellMeta> = emptyMap(),
    var refreshCells: List<String> = emptyList(),
    var removedVenues: Set<String> = emptySet(),
    var lastDownloadAt: Long = 0,
    var downloadNotBefore: Long = 0,
    var coverageUnavailable: Boolean = false,
    var fastRechecks: Int = 0,
    var noFixRetries: Int = 0,
    var policy: Policy = Policy(),
    /** Local diagnostic count of events the server rejected as malformed. */
    var rejectedEvents: Int = 0,
)

/** Contract §10 Android parameters. */
internal object PresenceLimits {
    const val REGION_RADIUS_M = 5_000.0
    const val MIN_REGION_RADIUS_M = 2_000.0
    const val CELL_MARGIN_M = 2_500.0
    const val MAX_CELLS_PER_REFRESH = 20
    const val VENUE_SLOTS = 80
    const val MAX_VENUE_GEOFENCES = 90
    const val MAX_FIX_AGE_MS = 60_000L
    const val MAX_PRESENCE_SPEED_MPS = 5f
    const val FAST_SPEED_MPS = 20f
    const val REGION_ACCURACY_M = 100f
    const val HIGH_ACCURACY_M = 20f
    const val REGION_DEBOUNCE_S = 60L
    const val FAST_RECHECK_S = 15 * 60L
    const val MAX_FAST_RECHECKS = 12
    val NO_FIX_RETRY_S = listOf(15 * 60L, 30 * 60L, 60 * 60L)
    const val DOWNLOAD_COOLDOWN_MS = 15 * 60_000L
    const val MAX_CELL_REQUESTS_PER_DAY = 100
    const val CELL_REVALIDATE_MS = 7 * 86_400_000L
    const val CELL_MAX_AGE_MS = 30 * 86_400_000L
    const val MAX_CACHED_VENUES = 5_000
    const val ENTER_CHECK_INTERVAL_MS = 30 * 60_000L
    const val MAX_ENTER_CHECKS_PER_DAY = 48
    const val SEQUENCE_INTERVAL_MS = 6 * 3_600_000L
    const val MAX_RECHECK_FIXES_PER_DAY = 24
    const val MIN_RECHECK_DELAY_S = 240L
    val LATER_RECHECKS_S = listOf(15 * 60L, 30 * 60L, 60 * 60L)
    const val CANDIDATE_TIMEOUT_MS = 30 * 60_000L
    const val UNCERTAIN_RETRY_S = 120L
    const val MAX_QUEUE = 5
}
