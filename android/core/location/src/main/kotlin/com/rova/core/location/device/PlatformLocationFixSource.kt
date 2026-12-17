package com.rova.core.location.device

import android.annotation.SuppressLint
import android.content.Context
import android.location.LocationManager
import android.os.Build
import android.os.CancellationSignal
import android.os.SystemClock
import androidx.core.content.ContextCompat
import androidx.core.location.LocationListenerCompat
import androidx.core.location.LocationManagerCompat
import androidx.core.location.LocationRequestCompat
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.suspendCancellableCoroutine
import javax.inject.Inject
import kotlin.coroutines.resume

/**
 * Platform [LocationManager] fallback for devices without Google Play services. The GPS provider
 * needs no network, so this also works in airplane mode.
 */
class PlatformLocationFixSource @Inject constructor(
    @ApplicationContext private val context: Context,
) : LocationFixSource {

    private val manager: LocationManager? by lazy { context.getSystemService(LocationManager::class.java) }

    override fun isAvailable(): Boolean = manager != null

    @SuppressLint("MissingPermission") // DeviceLocationProvider checks the grant before every call.
    override suspend fun currentFix(precise: Boolean, timeoutMillis: Long): RawFix? {
        val locationManager = manager ?: return null
        val provider = provider(locationManager, precise) ?: return null
        locationManager.getLastKnownLocation(provider)
            ?.takeIf { ageMillis(it.elapsedRealtimeNanos) <= MAX_CACHED_AGE_MILLIS }
            ?.let { return it.toRawFix() }
        return suspendCancellableCoroutine { continuation ->
            val signal = CancellationSignal()
            continuation.invokeOnCancellation { signal.cancel() }
            LocationManagerCompat.getCurrentLocation(
                locationManager,
                provider,
                signal,
                ContextCompat.getMainExecutor(context),
            ) { location -> if (continuation.isActive) continuation.resume(location?.toRawFix()) }
        }
    }

    @SuppressLint("MissingPermission")
    override fun fixes(precise: Boolean, intervalMillis: Long): Flow<RawFix> = callbackFlow {
        val locationManager = manager
        val provider = locationManager?.let { provider(it, precise) }
        if (locationManager == null || provider == null) {
            close(IllegalStateException("No enabled location provider"))
            return@callbackFlow
        }
        val request = LocationRequestCompat.Builder(intervalMillis)
            .setQuality(if (precise) LocationRequestCompat.QUALITY_HIGH_ACCURACY else LocationRequestCompat.QUALITY_BALANCED_POWER_ACCURACY)
            .setMinUpdateIntervalMillis(intervalMillis / 2)
            .build()
        val listener = LocationListenerCompat { location -> trySend(location.toRawFix()) }
        LocationManagerCompat.requestLocationUpdates(
            locationManager,
            provider,
            request,
            ContextCompat.getMainExecutor(context),
            listener,
        )
        awaitClose { LocationManagerCompat.removeUpdates(locationManager, listener) }
    }

    private fun provider(locationManager: LocationManager, precise: Boolean): String? {
        // Approximate-only apps may use the GPS provider from Android 12 (the platform coarsens it).
        val candidates = when {
            precise -> listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> listOf(LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER)
            else -> listOf(LocationManager.NETWORK_PROVIDER)
        }
        return candidates.firstOrNull { name ->
            runCatching { locationManager.allProviders.contains(name) && locationManager.isProviderEnabled(name) }
                .getOrDefault(false)
        }
    }

    private fun ageMillis(elapsedRealtimeNanos: Long): Long =
        (SystemClock.elapsedRealtimeNanos() - elapsedRealtimeNanos) / 1_000_000

    private companion object {
        const val MAX_CACHED_AGE_MILLIS = 60_000L
    }
}
