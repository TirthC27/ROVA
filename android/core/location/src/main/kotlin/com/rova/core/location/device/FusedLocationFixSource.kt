package com.rova.core.location.device

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import android.os.Looper
import androidx.core.location.LocationCompat
import com.google.android.gms.common.ConnectionResult
import com.google.android.gms.common.GoogleApiAvailability
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.LocationCallback
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationResult
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import com.google.android.gms.tasks.Task
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.suspendCancellableCoroutine
import javax.inject.Inject
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/**
 * Google Play services fused location. Works offline: with location services on, the fused
 * provider uses GNSS without any network. Callers check permission first; a revocation between
 * the check and the call surfaces as [SecurityException].
 */
class FusedLocationFixSource @Inject constructor(
    @ApplicationContext private val context: Context,
) : LocationFixSource {

    private val client: FusedLocationProviderClient by lazy {
        LocationServices.getFusedLocationProviderClient(context)
    }

    override fun isAvailable(): Boolean = runCatching {
        GoogleApiAvailability.getInstance().isGooglePlayServicesAvailable(context) == ConnectionResult.SUCCESS
    }.getOrDefault(false)

    @SuppressLint("MissingPermission") // DeviceLocationProvider checks the grant before every call.
    override suspend fun currentFix(precise: Boolean, timeoutMillis: Long): RawFix? {
        val request = CurrentLocationRequest.Builder()
            .setPriority(priority(precise))
            .setDurationMillis(timeoutMillis.coerceAtLeast(MIN_DURATION_MILLIS))
            .setMaxUpdateAgeMillis(MAX_CACHED_AGE_MILLIS)
            .build()
        val cancellation = CancellationTokenSource()
        return try {
            client.getCurrentLocation(request, cancellation.token).awaitNullable()?.toRawFix()
        } finally {
            cancellation.cancel()
        }
    }

    @SuppressLint("MissingPermission")
    override fun fixes(precise: Boolean, intervalMillis: Long): Flow<RawFix> = callbackFlow {
        val request = LocationRequest.Builder(priority(precise), intervalMillis)
            .setMinUpdateIntervalMillis(intervalMillis / 2)
            .build()
        val callback = object : LocationCallback() {
            override fun onLocationResult(result: LocationResult) {
                result.lastLocation?.let { trySend(it.toRawFix()) }
            }
        }
        client.requestLocationUpdates(request, callback, Looper.getMainLooper())
            .addOnFailureListener { error -> close(error) }
        awaitClose { client.removeLocationUpdates(callback) }
    }

    private fun priority(precise: Boolean): Int =
        if (precise) Priority.PRIORITY_HIGH_ACCURACY else Priority.PRIORITY_BALANCED_POWER_ACCURACY

    private companion object {
        const val MIN_DURATION_MILLIS = 1_000L
        const val MAX_CACHED_AGE_MILLIS = 60_000L
    }
}

fun Location.toRawFix(): RawFix = RawFix(
    latitude = latitude,
    longitude = longitude,
    accuracyMeters = if (hasAccuracy()) accuracy else null,
    timeMillis = time,
    speedMps = if (hasSpeed()) speed else null,
    isMock = LocationCompat.isMock(this),
)

/** Awaits a Play services task without the kotlinx-coroutines-play-services dependency. */
internal suspend fun <T> Task<T>.awaitNullable(): T? = suspendCancellableCoroutine { continuation ->
    addOnCompleteListener { task ->
        val error = task.exception
        when {
            task.isCanceled -> continuation.cancel()
            error != null -> continuation.resumeWithException(error)
            else -> continuation.resume(task.result)
        }
    }
}
