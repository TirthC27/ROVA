package com.rova.core.maps.offline

import android.app.Notification
import android.content.Context
import android.content.pm.ServiceInfo
import android.os.Build
import android.text.format.Formatter
import androidx.core.app.NotificationChannelCompat
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.work.ForegroundInfo
import com.rova.core.maps.R
import dagger.hilt.android.qualifiers.ApplicationContext
import javax.inject.Inject

/**
 * Foreground notification for offline map downloads (foreground service type dataSync).
 * Shows the region name and real byte counts only.
 */
class DownloadNotifications @Inject constructor(
    @ApplicationContext private val context: Context,
) {
    fun foregroundInfo(regionKey: String, regionName: String?, downloaded: Long, total: Long): ForegroundInfo {
        ensureChannel()
        val name = regionName ?: context.getString(R.string.rova_maps_download_region_fallback)
        val text = if (total > 0) {
            context.getString(
                R.string.rova_maps_download_progress,
                Formatter.formatShortFileSize(context, downloaded),
                Formatter.formatShortFileSize(context, total),
            )
        } else {
            context.getString(R.string.rova_maps_download_starting)
        }
        val notification: Notification = NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setContentTitle(context.getString(R.string.rova_maps_download_title, name))
            .setContentText(text)
            .setOnlyAlertOnce(true)
            .setOngoing(true)
            .setSilent(true)
            .setCategory(NotificationCompat.CATEGORY_PROGRESS)
            .setProgress(PROGRESS_MAX, progressValue(downloaded, total), total <= 0)
            .build()
        val id = notificationId(regionKey)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(id, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            ForegroundInfo(id, notification)
        }
    }

    private fun ensureChannel() {
        val channel = NotificationChannelCompat.Builder(CHANNEL_ID, NotificationManagerCompat.IMPORTANCE_LOW)
            .setName(context.getString(R.string.rova_maps_download_channel))
            .setDescription(context.getString(R.string.rova_maps_download_channel_description))
            .setShowBadge(false)
            .build()
        NotificationManagerCompat.from(context).createNotificationChannel(channel)
    }

    companion object {
        const val CHANNEL_ID = "rova_offline_maps"
        private const val PROGRESS_MAX = 1000

        fun progressValue(downloaded: Long, total: Long): Int =
            if (total <= 0) 0 else ((downloaded.coerceIn(0, total) * PROGRESS_MAX) / total).toInt()

        fun notificationId(key: String): Int = 0x52000000 or (key.hashCode() and 0x00FFFFFF)
    }
}
