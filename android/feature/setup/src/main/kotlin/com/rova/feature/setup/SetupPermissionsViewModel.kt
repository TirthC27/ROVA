package com.rova.feature.setup

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.location.LocationPermissionController
import com.rova.core.location.LocationPermissionState
import com.rova.core.location.LocationPermissions
import com.rova.core.model.ConsentPurpose
import com.rova.core.navigation.ExploreRoute
import com.rova.core.navigation.RovaRoute
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import javax.inject.Inject

/**
 * Policy version sent with the crowd-contribution consent. PENDING B-13: Kiro Cloud has not
 * supplied the version of the privacy text yet. Replace with the published version when B-13
 * closes; the interim disclosure copy (A-COPY-04) must change with it.
 */
const val PENDING_POLICY_VERSION: String = "pending-b13"

enum class NotificationPermission { NOT_ASKED, GRANTED, DENIED }

enum class ConsentSaveError { OFFLINE, FAILED }

data class SetupPermissionsUiState(
    val location: LocationPermissionState = LocationPermissionState.NotAsked,
    val notifications: NotificationPermission = NotificationPermission.NOT_ASKED,
    /** Confirmed crowd-contribution consent. Off by default; location permission never turns it on. */
    val crowdContribution: Boolean = false,
    val consentSaving: Boolean = false,
    val consentError: ConsentSaveError? = null,
    val finishing: Boolean = false,
    /** One-shot: the flow ends with replaceAll to this route. */
    val destination: RovaRoute? = null,
)

/**
 * INV-SET-03. OS permissions are optional and a denial never blocks setup. The crowd
 * contribution consent is a separate opt-in sent to `PUT /me/consents/location_contribution`.
 */
@HiltViewModel
class SetupPermissionsViewModel @Inject constructor(
    private val preferences: UserPreferencesRepository,
    private val profiles: ProfileRepository,
    private val locationPermission: LocationPermissionController,
) : ViewModel() {

    private val _state = MutableStateFlow(SetupPermissionsUiState())
    val state: StateFlow<SetupPermissionsUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            locationPermission.state.collect { location -> _state.update { it.copy(location = location) } }
        }
        viewModelScope.launch {
            preferences.preferences.collect { prefs ->
                _state.update { if (it.consentSaving) it else it.copy(crowdContribution = prefs.crowdContributionConsent) }
            }
        }
    }

    /** Call on resume: the user may have changed permissions in system Settings. */
    fun refresh(notificationsGranted: Boolean?) {
        locationPermission.refresh()
        if (notificationsGranted == true) _state.update { it.copy(notifications = NotificationPermission.GRANTED) }
    }

    /** Result of `RequestMultiplePermissions(LocationPermissions.FOREGROUND)`. */
    fun onLocationResult(results: Map<String, Boolean>, shouldShowRationale: Boolean) {
        locationPermission.onPermissionResult(
            granted = LocationPermissions.granted(results),
            precise = LocationPermissions.precise(results),
            shouldShowRationale = shouldShowRationale,
        )
    }

    fun onNotificationResult(granted: Boolean) {
        _state.update { it.copy(notifications = if (granted) NotificationPermission.GRANTED else NotificationPermission.DENIED) }
    }

    fun setCrowdContribution(granted: Boolean) {
        val current = _state.value
        if (current.consentSaving || current.finishing || current.crowdContribution == granted) return
        _state.update { it.copy(consentSaving = true, consentError = null) }
        viewModelScope.launch {
            when (val result = profiles.setConsent(ConsentPurpose.LOCATION_CONTRIBUTION, granted, PENDING_POLICY_VERSION)) {
                is DataResult.Success -> {
                    preferences.setCrowdContributionConsent(granted)
                    _state.update { it.copy(consentSaving = false, crowdContribution = granted) }
                }
                is DataResult.Failure -> _state.update {
                    // Keep the previous, confirmed value: the switch never shows an unsaved consent.
                    it.copy(
                        consentSaving = false,
                        consentError = if (result.error is RovaError.Offline) ConsentSaveError.OFFLINE else ConsentSaveError.FAILED,
                    )
                }
            }
        }
    }

    /** "Start exploring" and "Not now" both end setup; neither requires any grant. */
    fun finish() {
        if (_state.value.finishing) return
        _state.update { it.copy(finishing = true) }
        viewModelScope.launch {
            preferences.markPermissionsExplained()
            // Best effort: the local flags already complete setup for the start gate.
            withTimeoutOrNull(COMPLETE_TIMEOUT_MILLIS) { profiles.completeOnboarding() }
            _state.update { it.copy(finishing = false, destination = ExploreRoute) }
        }
    }

    fun onNavigated() {
        _state.update { it.copy(destination = null) }
    }

    internal companion object {
        const val COMPLETE_TIMEOUT_MILLIS = 5_000L
    }
}
