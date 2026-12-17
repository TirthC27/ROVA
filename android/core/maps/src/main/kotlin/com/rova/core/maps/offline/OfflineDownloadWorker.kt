package com.rova.core.maps.offline

import android.content.Context
import android.os.SystemClock
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import dagger.hilt.EntryPoint
import dagger.hilt.InstallIn
import dagger.hilt.android.EntryPointAccessors
import dagger.hilt.components.SingletonComponent

/**
 * Runs one offline package download as a foreground (dataSync) job. WorkManager persists the job,
 * so a download continues after process death; [PackageDownloader] resumes from the bytes on disk.
 *
 * Built by WorkManager's default factory (no app-level WorkerFactory needed): dependencies come
 * from a Hilt entry point. Tests pass [Dependencies] directly.
 */
class OfflineDownloadWorker internal constructor(
    appContext: Context,
    params: WorkerParameters,
    private val injected: Dependencies?,
) : CoroutineWorker(appContext, params) {

    constructor(appContext: Context, params: WorkerParameters) : this(appContext, params, null)

    class Dependencies(val downloader: PackageDownloader, val notifications: DownloadNotifications?)

    @EntryPoint
    @InstallIn(SingletonComponent::class)
    interface WorkerEntryPoint {
        fun packageDownloader(): PackageDownloader
        fun downloadNotifications(): DownloadNotifications
    }

    override suspend fun doWork(): Result {
        val key = inputData.getString(KEY_PACKAGE) ?: return Result.failure()
        val deps = injected ?: EntryPointAccessors.fromApplication(applicationContext, WorkerEntryPoint::class.java).let {
            Dependencies(it.packageDownloader(), it.downloadNotifications())
        }
        val name = deps.downloader.regionName(key)
        promote(deps, key, name, 0, 0)
        var lastNotified = 0L
        val outcome = deps.downloader.run(key) { downloaded, total ->
            setProgress(workDataOf(PROGRESS_BYTES to downloaded, PROGRESS_TOTAL to total))
            val now = SystemClock.elapsedRealtime()
            if (now - lastNotified >= NOTIFICATION_INTERVAL_MILLIS) {
                lastNotified = now
                promote(deps, key, name, downloaded, total)
            }
        }
        return when (outcome) {
            DownloadOutcome.Installed, DownloadOutcome.Stopped -> Result.success()
            is DownloadOutcome.Failed -> Result.failure(workDataOf(KEY_REASON to outcome.reason))
            is DownloadOutcome.Retryable -> if (runAttemptCount + 1 < MAX_ATTEMPTS) {
                Result.retry()
            } else {
                deps.downloader.giveUp(key, outcome.reason)
                Result.failure(workDataOf(KEY_REASON to outcome.reason))
            }
        }
    }

    private suspend fun promote(deps: Dependencies, key: String, name: String?, downloaded: Long, total: Long) {
        val notifications = deps.notifications ?: return
        try {
            setForeground(notifications.foregroundInfo(key, name, downloaded, total))
        } catch (e: IllegalStateException) {
            // Android 12+ refuses to start a foreground service from the background
            // (ForegroundServiceStartNotAllowedException). The download continues as normal work.
        } catch (e: SecurityException) {
            // Missing foreground service permission on an unexpected device build: keep downloading.
        }
    }

    companion object {
        const val KEY_PACKAGE = "package_key"
        const val KEY_REASON = "reason"
        const val PROGRESS_BYTES = "bytes"
        const val PROGRESS_TOTAL = "total"
        const val MAX_ATTEMPTS = 6
        private const val NOTIFICATION_INTERVAL_MILLIS = 1_000L
    }
}
