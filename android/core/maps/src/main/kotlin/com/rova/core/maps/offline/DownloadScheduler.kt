package com.rova.core.maps.offline

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import dagger.hilt.android.qualifiers.ApplicationContext
import java.util.concurrent.TimeUnit
import javax.inject.Inject

/** Schedules package downloads. One unique job per region prevents duplicate transfers. */
interface DownloadScheduler {
    fun enqueue(regionId: String, packageKey: String)

    fun cancel(regionId: String)
}

class WorkManagerDownloadScheduler @Inject constructor(
    @ApplicationContext private val context: Context,
) : DownloadScheduler {

    override fun enqueue(regionId: String, packageKey: String) {
        val request = OneTimeWorkRequestBuilder<OfflineDownloadWorker>()
            .setInputData(workDataOf(OfflineDownloadWorker.KEY_PACKAGE to packageKey))
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .setRequiresStorageNotLow(true)
                    .build(),
            )
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, BACKOFF_SECONDS, TimeUnit.SECONDS)
            .addTag(TAG)
            .build()
        // KEEP: a second request for a region whose download is enqueued or running is ignored.
        WorkManager.getInstance(context).enqueueUniqueWork(uniqueName(regionId), ExistingWorkPolicy.KEEP, request)
    }

    override fun cancel(regionId: String) {
        WorkManager.getInstance(context).cancelUniqueWork(uniqueName(regionId))
    }

    companion object {
        const val TAG = "rova-offline-maps"
        private const val BACKOFF_SECONDS = 30L

        fun uniqueName(regionId: String): String = "offline-map-$regionId"
    }
}
