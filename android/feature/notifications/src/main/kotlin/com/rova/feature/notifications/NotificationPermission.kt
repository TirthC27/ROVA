package com.rova.feature.notifications

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.provider.Settings
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect

/** System state of ROVA notifications. The inbox works in every state. */
enum class NotificationPermissionStatus {
    GRANTED,

    /** Android 13+: POST_NOTIFICATIONS was not granted (denied or never asked). */
    DENIED,

    /** Notifications are turned off for ROVA in system settings. */
    DISABLED,
}

internal fun notificationPermissionStatus(context: Context): NotificationPermissionStatus {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
        ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
    ) {
        return NotificationPermissionStatus.DENIED
    }
    return if (NotificationManagerCompat.from(context).areNotificationsEnabled()) {
        NotificationPermissionStatus.GRANTED
    } else {
        NotificationPermissionStatus.DISABLED
    }
}

/** Re-reads the status every time the screen resumes (for example, back from system settings). */
@Composable
internal fun rememberNotificationPermissionStatus(): NotificationPermissionStatus {
    val context = LocalContext.current
    var status by remember { mutableStateOf(notificationPermissionStatus(context)) }
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { status = notificationPermissionStatus(context) }
    return status
}

/** Opens ROVA's notification settings page in system settings. */
internal fun openNotificationSettings(context: Context) {
    val intent = Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
        .putExtra(Settings.EXTRA_APP_PACKAGE, context.packageName)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    runCatching { context.startActivity(intent) }.onFailure {
        val fallback = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, android.net.Uri.fromParts("package", context.packageName, null))
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        runCatching { context.startActivity(fallback) }
    }
}
