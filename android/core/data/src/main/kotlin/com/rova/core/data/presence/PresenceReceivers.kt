package com.rova.core.data.presence

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.google.android.gms.location.Geofence
import com.google.android.gms.location.GeofenceStatusCodes
import com.google.android.gms.location.GeofencingEvent
import com.rova.core.location.device.toRawFix
import dagger.hilt.android.EntryPointAccessors
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull

/** Runs [block] against the controller while the broadcast is kept alive, within the system's limit. */
private fun BroadcastReceiver.withController(context: Context, block: suspend (VenuePresenceController) -> Unit) {
    val controller = EntryPointAccessors
        .fromApplication(context.applicationContext, PresenceWorker.PresenceEntryPoint::class.java)
        .venuePresence()
    val pending = goAsync()
    CoroutineScope(SupervisorJob() + Dispatchers.Default).launch {
        try {
            withTimeoutOrNull(RECEIVER_TIMEOUT_MILLIS) { block(controller) }
        } finally {
            pending.finish()
        }
    }
}

private const val RECEIVER_TIMEOUT_MILLIS = 9_000L

/** Geofence transitions. They only wake the device; nothing here counts a visit. */
class PresenceGeofenceReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val event = GeofencingEvent.fromIntent(intent) ?: return
        if (event.hasError()) {
            if (event.errorCode == GeofenceStatusCodes.GEOFENCE_NOT_AVAILABLE) {
                withController(context) { it.onGeofencesLost() }
            }
            return
        }
        val ids = event.triggeringGeofences.orEmpty().map { it.requestId }
        val triggering = event.triggeringLocation?.toRawFix()
        when (event.geofenceTransition) {
            Geofence.GEOFENCE_TRANSITION_ENTER -> withController(context) { it.onEnter(ids, triggering) }
            Geofence.GEOFENCE_TRANSITION_EXIT -> withController(context) { it.onExit(ids, triggering) }
        }
    }
}

/** Geofences do not survive a reboot or a reinstall. */
class PresenceBootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED || intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) {
            withController(context) { it.onGeofencesLost() }
        }
    }
}
