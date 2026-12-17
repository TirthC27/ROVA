package com.rova.core.location

import com.rova.core.model.Coordinates
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.StateFlow

/** Foreground location permission state. ROVA never requests background location. */
sealed interface LocationPermissionState {
    data object NotAsked : LocationPermissionState

    data class Granted(val precise: Boolean) : LocationPermissionState

    /** Denied once; the system may still show the prompt again in context. */
    data object Denied : LocationPermissionState

    /** Denied with "don't ask again" (or policy); only Settings can change it. */
    data object PermanentlyDenied : LocationPermissionState

    /** Previously granted, now revoked from system settings. */
    data object Revoked : LocationPermissionState
}

/**
 * Published permission state machine (Task 2; Lane D implements). The Activity reports
 * permission results; ViewModels observe [state] and request prompts just in time.
 */
interface LocationPermissionController {
    val state: StateFlow<LocationPermissionState>

    /** Re-reads the current grant from the system (call on resume). */
    fun refresh()

    /** Records the result of a system permission prompt. */
    fun onPermissionResult(granted: Boolean, precise: Boolean, shouldShowRationale: Boolean)
}

sealed interface LocationFix {
    data class Available(val coordinates: Coordinates, val accuracyMeters: Float?, val timeMillis: Long) : LocationFix

    data object PermissionMissing : LocationFix

    /** Location services are switched off on the device. */
    data object ServicesDisabled : LocationFix

    /** No fix within the timeout (for example, indoors without GPS signal). */
    data object Unavailable : LocationFix
}

/**
 * Foreground location provider (Task 2; Lane D implements). Works offline via the platform
 * GPS provider. Never logs coordinates and never scans nearby devices.
 */
interface LocationProvider {
    suspend fun currentLocation(timeoutMillis: Long = 10_000): LocationFix

    /** Foreground-only updates; collection must stop when the UI is not visible. */
    fun locationUpdates(intervalMillis: Long = 5_000): Flow<LocationFix>
}
