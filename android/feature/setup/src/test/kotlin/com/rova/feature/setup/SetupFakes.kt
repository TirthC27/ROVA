package com.rova.feature.setup

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.location.LocationPermissionController
import com.rova.core.location.LocationPermissionState
import com.rova.core.model.AccountDeletion
import com.rova.core.model.AccountPreferences
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.DataExport
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.UserPreferences
import com.rova.core.model.UserProfile
import com.rova.core.model.VisualTheme
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.update

/** Shared call log so tests can assert the order of repository calls across fakes. */
internal class CallLog {
    val calls = mutableListOf<String>()
    fun add(call: String) {
        calls += call
    }
}

internal fun profile(name: String? = "Asha", setupRequired: Boolean = false) =
    UserProfile("u1", name, null, null, null, setupRequired = setupRequired)

internal class FakeProfiles(
    private val log: CallLog = CallLog(),
    var cached: UserProfile? = profile(),
    var refreshed: DataResult<UserProfile> = DataResult.Failure(RovaError.Offline),
    var updateResult: (String) -> DataResult<UserProfile> = { DataResult.Success(profile(it)) },
    var syncResult: DataResult<UserPreferences>? = null,
    var consentResult: DataResult<UserProfile> = DataResult.Success(profile()),
    var completeResult: DataResult<UserProfile> = DataResult.Success(profile()),
) : ProfileRepository {
    val savedNames = mutableListOf<String>()
    /** When set, updateDisplayName and completeOnboarding suspend until it completes. */
    var gate: CompletableDeferred<Unit>? = null
    val synced = mutableListOf<UserPreferences>()
    val consents = mutableListOf<Triple<ConsentPurpose, Boolean, String>>()

    override fun observeProfile(): Flow<UserProfile?> = MutableStateFlow(cached)
    override suspend fun refreshProfile(): DataResult<UserProfile> = refreshed.also { log.add("refreshProfile") }
    override suspend fun updateDisplayName(name: String): DataResult<UserProfile> {
        log.add("updateDisplayName")
        savedNames += name
        gate?.await()
        return updateResult(name)
    }
    override suspend fun completeOnboarding(): DataResult<UserProfile> = completeResult.also { log.add("completeOnboarding") }
    override suspend fun updatePhoto(localUri: String?): DataResult<UserProfile> = DataResult.Failure(RovaError.NotConfigured("photo"))
    override suspend fun accountPreferences(): DataResult<AccountPreferences> = DataResult.Failure(RovaError.Offline)
    override suspend fun syncPreferences(preferences: UserPreferences): DataResult<UserPreferences> {
        log.add("syncPreferences")
        synced += preferences
        return syncResult ?: DataResult.Success(preferences)
    }
    override suspend fun setConsent(purpose: ConsentPurpose, granted: Boolean, policyVersion: String): DataResult<UserProfile> {
        log.add("setConsent")
        consents += Triple(purpose, granted, policyVersion)
        return consentResult
    }
    override suspend fun exportData(): DataResult<DataExport> = DataResult.Failure(RovaError.Offline)
    override suspend fun deleteAccount(): DataResult<AccountDeletion> = DataResult.Failure(RovaError.Offline)
}

internal class FakePreferences(
    private val log: CallLog = CallLog(),
    initial: UserPreferences = UserPreferences(VisualTheme.BEACH, Appearance.SYSTEM, crowdContributionConsent = false),
) : UserPreferencesRepository {
    val prefs = MutableStateFlow(initial)
    val progress = MutableStateFlow(OnboardingProgress.Initial.copy(introCompleted = true))

    override val preferences: Flow<UserPreferences> = prefs
    override val onboarding: Flow<OnboardingProgress> = progress
    override val areaSelection: Flow<AreaSelection> = emptyFlow()
    override suspend fun setVisualTheme(theme: VisualTheme) {
        log.add("setVisualTheme:$theme")
        prefs.update { it.copy(visualTheme = theme) }
    }
    override suspend fun setAppearance(appearance: Appearance) {
        prefs.update { it.copy(appearance = appearance) }
    }
    override suspend fun setCrowdContributionConsent(granted: Boolean) {
        log.add("setCrowdContributionConsent:$granted")
        prefs.update { it.copy(crowdContributionConsent = granted) }
    }
    override suspend fun setManualArea(area: Area?) = Unit
    override suspend fun markIntroCompleted() {
        progress.update { it.copy(introCompleted = true) }
    }
    override suspend fun markNameConfirmed() {
        log.add("markNameConfirmed")
        progress.update { it.copy(nameConfirmed = true) }
    }
    override suspend fun markThemeChosen() {
        log.add("markThemeChosen")
        progress.update { it.copy(themeChosen = true) }
    }
    override suspend fun markPermissionsExplained() {
        log.add("markPermissionsExplained")
        progress.update { it.copy(permissionsExplained = true) }
    }
    override suspend fun resetIntro() = Unit
    override suspend fun clearAll() = Unit
}

internal class FakeLocationController(initial: LocationPermissionState = LocationPermissionState.NotAsked) : LocationPermissionController {
    private val mutable = MutableStateFlow(initial)
    override val state: StateFlow<LocationPermissionState> = mutable
    var refreshes = 0
    var lastResult: Triple<Boolean, Boolean, Boolean>? = null

    override fun refresh() {
        refreshes++
    }

    override fun onPermissionResult(granted: Boolean, precise: Boolean, shouldShowRationale: Boolean) {
        lastResult = Triple(granted, precise, shouldShowRationale)
        mutable.value = when {
            granted -> LocationPermissionState.Granted(precise)
            shouldShowRationale -> LocationPermissionState.Denied
            else -> LocationPermissionState.PermanentlyDenied
        }
    }
}
