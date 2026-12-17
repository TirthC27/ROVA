package com.rova.core.data.preferences

import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.datastore.LocalPreferences
import com.rova.core.datastore.RovaPreferencesDataSource
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.UserPreferences
import com.rova.core.model.VisualTheme
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Local-first [UserPreferencesRepository] on the preferences DataStore. Every change applies
 * immediately and offline. Syncing theme, appearance and consent to `/me/preferences` is
 * `ProfileRepository.syncPreferences`, not this class; nothing here calls the network.
 *
 * [areaSelection] only reflects the persisted manual area: it is [AreaSelection.Manual] or
 * [AreaSelection.None]. Device location is never persisted, so combining it with the permitted
 * device location is the caller's job (`:core:location`).
 */
@Singleton
internal class DataStoreUserPreferencesRepository @Inject constructor(
    private val dataSource: RovaPreferencesDataSource,
) : UserPreferencesRepository {

    override val preferences: Flow<UserPreferences> = dataSource.data
        .map { it.toUserPreferences() }
        .distinctUntilChanged()

    override val onboarding: Flow<OnboardingProgress> = dataSource.data
        .map { it.onboarding }
        .distinctUntilChanged()

    override val areaSelection: Flow<AreaSelection> = dataSource.data
        .map { prefs -> prefs.lastManualArea?.let(AreaSelection::Manual) ?: AreaSelection.None }
        .distinctUntilChanged()

    override suspend fun setVisualTheme(theme: VisualTheme) = dataSource.setVisualTheme(theme)

    override suspend fun setAppearance(appearance: Appearance) = dataSource.setAppearance(appearance)

    override suspend fun setCrowdContributionConsent(granted: Boolean) = dataSource.setCrowdContributionConsent(granted)

    override suspend fun setManualArea(area: Area?) = dataSource.setLastManualArea(area)

    override suspend fun markIntroCompleted() = dataSource.setIntroCompleted(true)

    override suspend fun markNameConfirmed() = dataSource.setNameConfirmed(true)

    override suspend fun markThemeChosen() = dataSource.setThemeChosen(true)

    override suspend fun markPermissionsExplained() = dataSource.setPermissionsExplained(true)

    /** Shows the intro pages again. Setup progress (name, theme, permissions) is kept. */
    override suspend fun resetIntro() = dataSource.setIntroCompleted(false)

    /** Resets every preference to its default (account deletion). */
    override suspend fun clearAll() = dataSource.clear()
}

private fun LocalPreferences.toUserPreferences() = UserPreferences(
    visualTheme = visualTheme,
    appearance = appearance,
    crowdContributionConsent = crowdContributionConsent,
)
