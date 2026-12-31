package com.rova.core.datastore

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.core.handlers.ReplaceFileCorruptionHandler
import androidx.datastore.preferences.core.MutablePreferences
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.doublePreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.core.stringSetPreferencesKey
import androidx.datastore.preferences.preferencesDataStoreFile
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.Coordinates
import com.rova.core.model.GeoBounds
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.VisualTheme
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import java.io.File
import java.io.IOException

/**
 * Local, non-secret user preferences (Preferences DataStore file `rova_preferences`).
 *
 * Writes apply immediately and work offline. They throw [IOException] only when the file cannot
 * be written (for example, storage full). Reads never fail: an unreadable file yields defaults.
 */
class RovaPreferencesDataSource(private val dataStore: DataStore<Preferences>) {

    val data: Flow<LocalPreferences> = dataStore.data
        .catch { error -> if (error is IOException) emit(emptyPreferences()) else throw error }
        .map { it.toLocalPreferences() }
        .distinctUntilChanged()

    suspend fun setVisualTheme(theme: VisualTheme) = edit { it[Keys.VisualTheme] = theme.name }

    suspend fun setAppearance(appearance: Appearance) = edit { it[Keys.Appearance] = appearance.name }

    suspend fun setCrowdContributionConsent(granted: Boolean) = edit { it[Keys.CrowdContributionConsent] = granted }

    suspend fun setContributionRevoked(revoked: Boolean) = edit { it[Keys.ContributionRevoked] = revoked }

    /**
     * Location withdrawals the server has not confirmed, one opaque entry per account. Not part of
     * [LocalPreferences]: it belongs to the accounts, not to the device user.
     */
    val pendingWithdrawals: Flow<Set<String>> = dataStore.data
        .catch { error -> if (error is IOException) emit(emptyPreferences()) else throw error }
        .map { it[Keys.PendingWithdrawals].orEmpty() }
        .distinctUntilChanged()

    /** One atomic change of [pendingWithdrawals]. */
    suspend fun updatePendingWithdrawals(change: (Set<String>) -> Set<String>) =
        edit { it[Keys.PendingWithdrawals] = change(it[Keys.PendingWithdrawals].orEmpty()) }

    suspend fun setIntroCompleted(completed: Boolean) = edit { it[Keys.IntroCompleted] = completed }

    suspend fun setNameConfirmed(confirmed: Boolean) = edit { it[Keys.NameConfirmed] = confirmed }

    suspend fun setThemeChosen(chosen: Boolean) = edit { it[Keys.ThemeChosen] = chosen }

    suspend fun setPermissionsExplained(explained: Boolean) = edit { it[Keys.PermissionsExplained] = explained }

    /** Stores the server-provided area, or removes it when [area] is null. */
    suspend fun setLastManualArea(area: Area?) = edit { prefs ->
        Keys.ManualAreaAll.forEach { prefs.remove(it) }
        if (area == null) return@edit
        prefs[Keys.ManualAreaId] = area.id
        prefs[Keys.ManualAreaName] = area.name
        area.parentName?.let { prefs[Keys.ManualAreaParentName] = it }
        area.center?.let {
            prefs[Keys.ManualAreaCenterLatitude] = it.latitude
            prefs[Keys.ManualAreaCenterLongitude] = it.longitude
        }
        area.bounds?.let {
            prefs[Keys.ManualAreaBoundsSouth] = it.south
            prefs[Keys.ManualAreaBoundsWest] = it.west
            prefs[Keys.ManualAreaBoundsNorth] = it.north
            prefs[Keys.ManualAreaBoundsEast] = it.east
        }
    }

    /**
     * Resets every key to its default (account deletion). Pending withdrawals stay: another
     * account's withdrawal must still reach the server.
     */
    suspend fun clear() = edit { prefs ->
        val pending = prefs[Keys.PendingWithdrawals]
        prefs.clear()
        if (pending != null) prefs[Keys.PendingWithdrawals] = pending
    }

    private suspend fun edit(block: (MutablePreferences) -> Unit) {
        dataStore.edit { block(it) }
    }

    internal object Keys {
        val VisualTheme = stringPreferencesKey("visual_theme")
        val Appearance = stringPreferencesKey("appearance")
        val CrowdContributionConsent = booleanPreferencesKey("crowd_contribution_consent")
        val ContributionRevoked = booleanPreferencesKey("contribution_revoked")
        val PendingWithdrawals = stringSetPreferencesKey("pending_withdrawals")
        val IntroCompleted = booleanPreferencesKey("intro_completed")
        val NameConfirmed = booleanPreferencesKey("name_confirmed")
        val ThemeChosen = booleanPreferencesKey("theme_chosen")
        val PermissionsExplained = booleanPreferencesKey("permissions_explained")
        val ManualAreaId = stringPreferencesKey("manual_area_id")
        val ManualAreaName = stringPreferencesKey("manual_area_name")
        val ManualAreaParentName = stringPreferencesKey("manual_area_parent_name")
        val ManualAreaCenterLatitude = doublePreferencesKey("manual_area_center_lat")
        val ManualAreaCenterLongitude = doublePreferencesKey("manual_area_center_lng")
        val ManualAreaBoundsSouth = doublePreferencesKey("manual_area_bounds_south")
        val ManualAreaBoundsWest = doublePreferencesKey("manual_area_bounds_west")
        val ManualAreaBoundsNorth = doublePreferencesKey("manual_area_bounds_north")
        val ManualAreaBoundsEast = doublePreferencesKey("manual_area_bounds_east")

        val ManualAreaAll: List<Preferences.Key<*>> = listOf(
            ManualAreaId, ManualAreaName, ManualAreaParentName,
            ManualAreaCenterLatitude, ManualAreaCenterLongitude,
            ManualAreaBoundsSouth, ManualAreaBoundsWest, ManualAreaBoundsNorth, ManualAreaBoundsEast,
        )
    }

    companion object {
        /** DataStore name; the file is `files/datastore/rova_preferences.preferences_pb`. */
        const val FILE_NAME = "rova_preferences"

        fun preferencesFile(context: Context): File = context.preferencesDataStoreFile(FILE_NAME)

        /** Creates the production DataStore (file storage) with [corruptionHandler]. */
        fun createDataStore(scope: CoroutineScope, produceFile: () -> File): DataStore<Preferences> =
            PreferenceDataStoreFactory.create(
                corruptionHandler = corruptionHandler(),
                scope = scope,
                produceFile = produceFile,
            )

        /** An unreadable file is replaced with empty preferences, so every value falls back to its default. */
        fun corruptionHandler(): ReplaceFileCorruptionHandler<Preferences> =
            ReplaceFileCorruptionHandler { emptyPreferences() }
    }
}

private fun Preferences.toLocalPreferences(): LocalPreferences {
    val keys = RovaPreferencesDataSource.Keys
    return LocalPreferences(
        visualTheme = enumOrDefault(this[keys.VisualTheme], VisualTheme.BEACH),
        appearance = enumOrDefault(this[keys.Appearance], Appearance.SYSTEM),
        crowdContributionConsent = this[keys.CrowdContributionConsent] ?: false,
        onboarding = OnboardingProgress(
            introCompleted = this[keys.IntroCompleted] ?: false,
            nameConfirmed = this[keys.NameConfirmed] ?: false,
            themeChosen = this[keys.ThemeChosen] ?: false,
            permissionsExplained = this[keys.PermissionsExplained] ?: false,
        ),
        lastManualArea = manualArea(),
        contributionRevoked = this[keys.ContributionRevoked] ?: false,
    )
}

private fun Preferences.manualArea(): Area? {
    val keys = RovaPreferencesDataSource.Keys
    val id = this[keys.ManualAreaId]?.takeIf { it.isNotBlank() } ?: return null
    val name = this[keys.ManualAreaName] ?: return null
    val lat = this[keys.ManualAreaCenterLatitude]
    val lng = this[keys.ManualAreaCenterLongitude]
    val center = if (lat != null && lng != null && lat in -90.0..90.0 && lng in -180.0..180.0) {
        Coordinates(lat, lng)
    } else {
        null
    }
    val south = this[keys.ManualAreaBoundsSouth]
    val west = this[keys.ManualAreaBoundsWest]
    val north = this[keys.ManualAreaBoundsNorth]
    val east = this[keys.ManualAreaBoundsEast]
    val bounds = if (south != null && west != null && north != null && east != null) {
        GeoBounds(south = south, west = west, north = north, east = east)
    } else {
        null
    }
    return Area(id = id, name = name, parentName = this[keys.ManualAreaParentName], center = center, bounds = bounds)
}

private inline fun <reified E : Enum<E>> enumOrDefault(value: String?, default: E): E =
    value?.let { stored -> enumValues<E>().firstOrNull { it.name == stored } } ?: default
