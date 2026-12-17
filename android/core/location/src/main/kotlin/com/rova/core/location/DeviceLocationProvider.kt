package com.rova.core.location

import com.rova.core.location.device.FusedSource
import com.rova.core.location.device.LocationAccess
import com.rova.core.location.device.LocationFixSource
import com.rova.core.location.device.LocationGrant
import com.rova.core.location.device.PlatformSource
import com.rova.core.location.device.RawFix
import com.rova.core.model.Coordinates
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.emitAll
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.mapNotNull
import kotlinx.coroutines.withTimeoutOrNull
import javax.inject.Inject
import javax.inject.Singleton

/**
 * The real device location (ADR-A307), bound only as `@DeviceLocation LocationProvider`.
 *
 * Order: Google Play services fused location first; if it is missing, fails or has no fix, the
 * platform LocationManager (GPS, then network) is used within the same timeout. Both work
 * without network when location services are on, so the GPS dot keeps working in airplane mode.
 *
 * Privacy: foreground only, never background location, never device scanning, and coordinates
 * are never logged ([Coordinates.toString] and [RawFix.toString] are redacted).
 */
@Singleton
class DeviceLocationProvider @Inject constructor(
    private val access: LocationAccess,
    @FusedSource private val fused: LocationFixSource,
    @PlatformSource private val platform: LocationFixSource,
) : LocationProvider {

    override suspend fun currentLocation(timeoutMillis: Long): LocationFix {
        val grant = access.grant()
        if (grant == LocationGrant.NONE) return LocationFix.PermissionMissing
        if (!access.servicesEnabled()) return LocationFix.ServicesDisabled
        val precise = grant == LocationGrant.PRECISE
        return try {
            val raw = withTimeoutOrNull(timeoutMillis) {
                // Fused gets most of the budget; a slow or hanging fused request still leaves the
                // platform GPS the rest of the time instead of ending in Unavailable.
                val fusedBudget = (timeoutMillis * FUSED_SHARE).toLong().coerceAtLeast(1)
                withTimeoutOrNull(fusedBudget) { single(fused, precise, fusedBudget) }
                    ?: single(platform, precise, timeoutMillis)
            }
            raw?.toLocationFix() ?: LocationFix.Unavailable
        } catch (revoked: SecurityException) {
            LocationFix.PermissionMissing
        }
    }

    override fun locationUpdates(intervalMillis: Long): Flow<LocationFix> = flow {
        val grant = access.grant()
        if (grant == LocationGrant.NONE) {
            emit(LocationFix.PermissionMissing)
            return@flow
        }
        if (!access.servicesEnabled()) {
            emit(LocationFix.ServicesDisabled)
            return@flow
        }
        val precise = grant == LocationGrant.PRECISE
        val useFused = fused.isAvailable()
        val primary = if (useFused) fused.fixes(precise, intervalMillis) else platform.fixes(precise, intervalMillis)
        val withFallback = if (useFused && platform.isAvailable()) {
            primary.catch { error ->
                if (error is SecurityException) throw error
                emitAll(platform.fixes(precise, intervalMillis))
            }
        } else {
            primary
        }
        emitAll(
            withFallback
                .mapNotNull<RawFix, LocationFix> { it.toLocationFix() }
                .catch { error ->
                    emit(if (error is SecurityException) LocationFix.PermissionMissing else LocationFix.Unavailable)
                },
        )
    }

    private suspend fun single(source: LocationFixSource, precise: Boolean, timeoutMillis: Long): RawFix? {
        if (!source.isAvailable()) return null
        return try {
            source.currentFix(precise, timeoutMillis)
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (revoked: SecurityException) {
            throw revoked
        } catch (failure: Exception) {
            null // Backend error (for example, Play services update in progress): try the next one.
        }
    }

    private companion object {
        const val FUSED_SHARE = 0.6
    }

    private fun RawFix.toLocationFix(): LocationFix.Available? = runCatching {
        LocationFix.Available(
            coordinates = Coordinates(latitude, longitude),
            accuracyMeters = accuracyMeters,
            timeMillis = timeMillis,
        )
    }.getOrNull()
}
