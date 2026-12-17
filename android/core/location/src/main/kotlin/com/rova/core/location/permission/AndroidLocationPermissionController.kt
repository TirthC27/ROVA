package com.rova.core.location.permission

import com.rova.core.location.LocationPermissionController
import com.rova.core.location.LocationPermissionState
import com.rova.core.location.device.LocationAccess
import com.rova.core.location.device.LocationGrant
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Foreground location permission state machine (ADR-A307). Environment independent: it reports
 * the real system grant in DEMO and LIVE alike.
 *
 * Transitions:
 * - any → [LocationPermissionState.Granted] whenever the system reports a grant
 *   (precise = fine location; approximate-only grants are honoured).
 * - prompt denied with rationale → [LocationPermissionState.Denied].
 * - prompt denied without rationale → [LocationPermissionState.PermanentlyDenied], except for the
 *   first ever denial, which is kept as Denied. Android also reports "no rationale" when the user
 *   dismisses the very first dialog, so only a repeated denial (Android blocks the prompt after
 *   two) is treated as final.
 * - granted earlier, not granted on [refresh] → [LocationPermissionState.Revoked] (Settings,
 *   one-time permission expiry, or unused-app auto-reset). The system prompt can be shown again.
 */
@Singleton
class AndroidLocationPermissionController @Inject constructor(
    private val access: LocationAccess,
    private val store: PermissionStateStore,
) : LocationPermissionController {

    private val mutableState = MutableStateFlow(computeOnRefresh())

    override val state: StateFlow<LocationPermissionState> = mutableState.asStateFlow()

    override fun refresh() {
        mutableState.value = computeOnRefresh()
    }

    override fun onPermissionResult(granted: Boolean, precise: Boolean, shouldShowRationale: Boolean) {
        val memory = store.read()
        // The result can lag the real grant (for example, a quick toggle in Settings); trust the system.
        val grant = access.grant()
        val next: LocationPermissionState
        val updated: PermissionMemory
        if (granted || grant != LocationGrant.NONE) {
            next = LocationPermissionState.Granted(precise = if (grant == LocationGrant.NONE) precise else grant == LocationGrant.PRECISE)
            updated = PermissionMemory(asked = true, lastGranted = true)
        } else {
            val denials = memory.denials + 1
            val permanent = !shouldShowRationale && denials >= 2
            next = if (permanent) LocationPermissionState.PermanentlyDenied else LocationPermissionState.Denied
            updated = PermissionMemory(asked = true, lastGranted = false, denials = denials, permanentlyDenied = permanent)
        }
        store.write(updated)
        mutableState.value = next
    }

    private fun computeOnRefresh(): LocationPermissionState {
        val memory = store.read()
        return when (val grant = access.grant()) {
            LocationGrant.PRECISE, LocationGrant.APPROXIMATE -> {
                if (!memory.lastGranted || memory.revoked || memory.permanentlyDenied || memory.denials != 0) {
                    // Granted from Settings or a prompt: start a fresh history.
                    store.write(PermissionMemory(asked = true, lastGranted = true))
                }
                LocationPermissionState.Granted(precise = grant == LocationGrant.PRECISE)
            }
            LocationGrant.NONE -> when {
                memory.lastGranted -> {
                    // Revoking in Settings resets the system's "don't ask again" state.
                    store.write(PermissionMemory(asked = memory.asked, lastGranted = false, revoked = true))
                    LocationPermissionState.Revoked
                }
                memory.revoked -> LocationPermissionState.Revoked
                memory.permanentlyDenied -> LocationPermissionState.PermanentlyDenied
                memory.asked -> LocationPermissionState.Denied
                else -> LocationPermissionState.NotAsked
            }
        }
    }
}
