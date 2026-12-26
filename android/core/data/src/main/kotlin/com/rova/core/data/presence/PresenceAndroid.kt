package com.rova.core.data.presence

import android.Manifest
import android.annotation.SuppressLint
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.google.android.gms.location.Geofence
import com.google.android.gms.location.GeofencingRequest
import com.google.android.gms.location.LocationServices
import com.google.android.gms.tasks.Task
import com.rova.core.location.device.FusedSource
import com.rova.core.location.device.LocationFixSource
import com.rova.core.location.device.PlatformSource
import com.rova.core.location.device.RawFix
import dagger.hilt.EntryPoint
import dagger.hilt.InstallIn
import dagger.hilt.android.EntryPointAccessors
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import kotlin.coroutines.resume

/** Native circular geofences: coarse wake-up signals only. */
internal class PlayServicesGeofencing @Inject constructor(
    @ApplicationContext private val context: Context,
) : PresenceGeofencing {
    private val client by lazy { LocationServices.getGeofencingClient(context) }

    // Play services fills the transition extras into the intent, so it must be mutable.
    private val pendingIntent: PendingIntent by lazy {
        val mutable = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) PendingIntent.FLAG_MUTABLE else 0
        PendingIntent.getBroadcast(
            context,
            0,
            Intent(context, PresenceGeofenceReceiver::class.java),
            PendingIntent.FLAG_UPDATE_CURRENT or mutable,
        )
    }

    override suspend fun addVenues(fences: List<Fence>): Boolean = add(
        fences,
        Geofence.GEOFENCE_TRANSITION_ENTER or Geofence.GEOFENCE_TRANSITION_EXIT,
        GeofencingRequest.INITIAL_TRIGGER_ENTER,
    )

    override suspend fun addRegion(fence: Fence): Boolean = add(listOf(fence), Geofence.GEOFENCE_TRANSITION_EXIT, 0)

    @SuppressLint("MissingPermission") // The engine checks the permissions; a revocation race is caught.
    private suspend fun add(fences: List<Fence>, transitions: Int, initialTrigger: Int): Boolean = call {
        val geofences = fences.map {
            Geofence.Builder()
                .setRequestId(it.requestId)
                .setCircularRegion(it.lat, it.lon, it.radiusMeters)
                .setTransitionTypes(transitions)
                .setExpirationDuration(Geofence.NEVER_EXPIRE)
                .build()
        }
        val request = GeofencingRequest.Builder().setInitialTrigger(initialTrigger).addGeofences(geofences).build()
        client.addGeofences(request, pendingIntent)
    }

    override suspend fun remove(requestIds: List<String>): Boolean = call { client.removeGeofences(requestIds) }

    override suspend fun removeAll() {
        call { client.removeGeofences(pendingIntent) }
    }

    private suspend fun call(start: () -> Task<Void>): Boolean = try {
        withTimeoutOrNull(TIMEOUT_MILLIS) {
            suspendCancellableCoroutine { continuation ->
                start().addOnCompleteListener { continuation.resume(it.isSuccessful) }
            }
        } == true
    } catch (cancellation: CancellationException) {
        throw cancellation
    } catch (_: Exception) {
        false
    }

    private companion object {
        const val TIMEOUT_MILLIS = 5_000L
    }
}

/** One bounded high-accuracy fix from the existing location backends. */
internal class DevicePresenceFixes @Inject constructor(
    @FusedSource private val fused: LocationFixSource,
    @PlatformSource private val platform: LocationFixSource,
) : PresenceFixes {
    override suspend fun current(): RawFix? {
        val source = if (fused.isAvailable()) fused else platform
        return try {
            withTimeoutOrNull(TIMEOUT_MILLIS) { source.currentFix(precise = true, timeoutMillis = TIMEOUT_MILLIS) }
        } catch (cancellation: CancellationException) {
            throw cancellation
        } catch (_: Exception) {
            null
        }
    }

    private companion object {
        const val TIMEOUT_MILLIS = 7_000L
    }
}

internal class AndroidPresencePermissions @Inject constructor(
    @ApplicationContext private val context: Context,
) : PresencePermissions {
    override fun canMonitor(): Boolean = granted(Manifest.permission.ACCESS_FINE_LOCATION) &&
        (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q || granted(Manifest.permission.ACCESS_BACKGROUND_LOCATION))

    private fun granted(permission: String) =
        ContextCompat.checkSelfPermission(context, permission) == PackageManager.PERMISSION_GRANTED
}

internal class WorkManagerPresenceScheduler @Inject constructor(
    @ApplicationContext private val context: Context,
) : PresenceScheduler {
    override fun schedule(job: PresenceJob, delaySeconds: Long, policy: JobPolicy) {
        val request = OneTimeWorkRequestBuilder<PresenceWorker>()
            .setInputData(workDataOf(PresenceWorker.KEY_JOB to job.name))
            .setInitialDelay(delaySeconds, TimeUnit.SECONDS)
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, BACKOFF_SECONDS, TimeUnit.SECONDS)
            .addTag(TAG)
            .apply {
                if (job.needsNetwork) {
                    setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                }
            }
            .build()
        val existing = when (policy) {
            JobPolicy.REPLACE -> ExistingWorkPolicy.REPLACE
            JobPolicy.KEEP -> ExistingWorkPolicy.KEEP
            JobPolicy.APPEND -> ExistingWorkPolicy.APPEND_OR_REPLACE
        }
        WorkManager.getInstance(context).enqueueUniqueWork(job.workName, existing, request)
    }

    override fun cancel(job: PresenceJob) {
        WorkManager.getInstance(context).cancelUniqueWork(job.workName)
    }

    override fun cancelAll() {
        WorkManager.getInstance(context).cancelAllWorkByTag(TAG)
    }

    companion object {
        const val TAG = "rova-presence"
        private const val BACKOFF_SECONDS = 30L
    }
}

/** Runs one [PresenceJob]. Built by WorkManager's default factory, as `UserDataSyncWorker` is. */
class PresenceWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {

    @EntryPoint
    @InstallIn(SingletonComponent::class)
    interface PresenceEntryPoint {
        fun venuePresence(): VenuePresenceController
    }

    override suspend fun doWork(): Result {
        val job = PresenceJob.entries.firstOrNull { it.name == inputData.getString(KEY_JOB) } ?: return Result.success()
        val controller = EntryPointAccessors.fromApplication(applicationContext, PresenceEntryPoint::class.java).venuePresence()
        return if (controller.run(job) && runAttemptCount + 1 < MAX_ATTEMPTS) Result.retry() else Result.success()
    }

    internal companion object {
        const val KEY_JOB = "job"
        private const val MAX_ATTEMPTS = 8
    }
}
