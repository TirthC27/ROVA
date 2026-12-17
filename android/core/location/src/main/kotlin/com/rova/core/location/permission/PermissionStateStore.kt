package com.rova.core.location.permission

import android.content.Context
import androidx.core.content.edit
import dagger.hilt.android.qualifiers.ApplicationContext
import javax.inject.Inject

/**
 * What the permission state machine must remember across process restarts. The system only
 * reports "granted" and "should show rationale", which cannot tell "never asked" from
 * "permanently denied" or "revoked in Settings".
 *
 * Holds no location data: four flags about the permission prompt only.
 */
data class PermissionMemory(
    /** A system prompt result has been received at least once. */
    val asked: Boolean = false,
    /** Location was granted the last time the app looked. Used to detect revocation. */
    val lastGranted: Boolean = false,
    /** Consecutive denials since the last grant (Android blocks the prompt after two). */
    val denials: Int = 0,
    /** The last denial was final ("Don't ask again" or the system stopped showing the prompt). */
    val permanentlyDenied: Boolean = false,
    /** Granted before and then revoked outside the app, with no prompt since. */
    val revoked: Boolean = false,
)

interface PermissionStateStore {
    fun read(): PermissionMemory

    fun write(memory: PermissionMemory)
}

/**
 * SharedPreferences file `rova_location_permission` (four keys, no personal data). Kept local to
 * :core:location so the permission state machine has no dependency on the data lanes.
 */
class SharedPreferencesPermissionStateStore @Inject constructor(
    @ApplicationContext context: Context,
) : PermissionStateStore {

    private val prefs = context.getSharedPreferences(FILE, Context.MODE_PRIVATE)

    override fun read(): PermissionMemory = PermissionMemory(
        asked = prefs.getBoolean(KEY_ASKED, false),
        lastGranted = prefs.getBoolean(KEY_LAST_GRANTED, false),
        denials = prefs.getInt(KEY_DENIALS, 0),
        permanentlyDenied = prefs.getBoolean(KEY_PERMANENT, false),
        revoked = prefs.getBoolean(KEY_REVOKED, false),
    )

    override fun write(memory: PermissionMemory) {
        prefs.edit {
            putBoolean(KEY_ASKED, memory.asked)
            putBoolean(KEY_LAST_GRANTED, memory.lastGranted)
            putInt(KEY_DENIALS, memory.denials)
            putBoolean(KEY_PERMANENT, memory.permanentlyDenied)
            putBoolean(KEY_REVOKED, memory.revoked)
        }
    }

    companion object {
        const val FILE = "rova_location_permission"
        private const val KEY_ASKED = "asked"
        private const val KEY_LAST_GRANTED = "last_granted"
        private const val KEY_DENIALS = "denials"
        private const val KEY_PERMANENT = "permanently_denied"
        private const val KEY_REVOKED = "revoked"
    }
}
