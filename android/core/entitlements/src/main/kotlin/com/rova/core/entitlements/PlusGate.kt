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

    /** Cached entitlement expired while offline (offline policy pending Kiro Cloud). */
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
