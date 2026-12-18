package com.rova.core.entitlements

import com.rova.core.common.result.DataResult
import com.rova.core.model.Entitlements
import com.rova.core.model.PlusFeature
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.StateFlow

/** Access decision for a Plus feature. */
sealed interface FeatureAccess {
    /** Entitlements are being fetched. Show loading, not a paywall. */
    data object Checking : FeatureAccess

    data object Granted : FeatureAccess

    /** Not entitled: show the approved compact Plus upgrade popup. */
    data object Locked : FeatureAccess

    /** Signed out: Plus requires an account. */
    data object SignInRequired : FeatureAccess

    /**
     * The server could not confirm access (offline, 5xx, 429) and there is no valid signed offline
     * proof for this Plus account: it expired (`exp` + 5 min, at most 7 days and never beyond
     * paid access), does not verify, or belongs to another user (ADR-B009). Hide Plus-only
     * offline content (keep downloaded files) and ask the user to go online; no paywall.
     */
    data object OfflineExpired : FeatureAccess

    /** Entitlements could not be determined (server error). */
    data class Unknown(val reason: String?) : FeatureAccess
}

/**
 * Single gating API for ROVA Plus (Task 2 published interface; Lane C implements).
 *
 * Entitlements are server-authoritative (GET /entitlements). There is deliberately no API to
 * set or override entitlements locally; the server still enforces every Plus endpoint, so a
 * client-side Granted state is a UX hint and never authorization.
 */
interface PlusGate {
    val entitlements: StateFlow<Entitlements?>

    fun access(feature: PlusFeature): Flow<FeatureAccess>

    /** Re-fetches entitlements (after purchase verification, restore, or app resume). */
    suspend fun refresh(): DataResult<Entitlements>
}
