package com.rova.feature.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.presence.VenuePresence
import com.rova.core.data.presence.VenuePresenceSetup
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.DataExport
import com.rova.core.model.UserProfile
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.SignInRoute
import com.rova.core.session.SessionRepository
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

enum class PrivacyMessage { CONSENT_FAILED, EXPORT_FAILED, DELETE_FAILED, OFFLINE, WITHDRAWAL_PENDING }

data class PrivacyUiState(
    val profile: UiState<UserProfile> = UiState.Loading,
    /** Purposes with a consent request in flight (switch disabled). */
    val updating: Set<ConsentPurpose> = emptySet(),
    val exporting: Boolean = false,
    /** Latest export, kept for the summary and the share action. */
    val export: DataExport? = null,
    val confirmingDelete: Boolean = false,
    val deleting: Boolean = false,
    /** Server text after deletion (Google Play subscription still renewing), shown before sign-in. */
    val deletionNotice: String? = null,
    val message: PrivacyMessage? = null,
    val replaceAllWith: RovaRoute? = null,
    /** Null until read, and hidden while the server has no disclosure version to accept. */
    val venueDetection: VenuePresenceSetup? = null,
    val venueDisclosureOpen: Boolean = false,
    /** One-shot: ask for precise, then background location. */
    val requestVenuePermissions: Boolean = false,
    /** Location contribution is off on this device and the server has not confirmed it yet. */
    val withdrawalPending: Boolean = false,
) {
    fun granted(purpose: ConsentPurpose): Boolean =
        !(withdrawalPending && purpose == ConsentPurpose.LOCATION_CONTRIBUTION) &&
        ((profile as? UiState.Content)?.data ?: (profile as? UiState.Offline)?.cached)?.consent(purpose)?.granted == true
}

/**
 * Privacy (`PrivacyRoute`): optional, revocable consents from `GET /me` changed with
 * `PUT /me/consents/{purpose}`, data export (`GET /me/export`) and account deletion
 * (`POST /me/delete`, always confirmed, then [SessionRepository.onAccountDeleted]).
 */
@HiltViewModel
class PrivacyViewModel @Inject constructor(
    private val profiles: ProfileRepository,
    private val preferences: UserPreferencesRepository,
    private val session: SessionRepository,
    private val venuePresence: VenuePresence,
) : ViewModel() {
    private val _state = MutableStateFlow(PrivacyUiState())
    val state: StateFlow<PrivacyUiState> = _state.asStateFlow()

    init {
        load()
        viewModelScope.launch {
            venuePresence.withdrawalPending.collect { pending ->
                val confirmed = _state.value.withdrawalPending && !pending
                _state.update { it.copy(withdrawalPending = pending) }
                if (confirmed) load()
            }
        }
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(profile = UiState.Loading) }
            val ui = when (val result = profiles.refreshProfile()) {
                is DataResult.Success -> UiState.Content(result.data)
                is DataResult.Failure -> when (result.error) {
                    RovaError.SessionExpired -> UiState.SessionExpired
                    RovaError.Offline -> UiState.Offline(cachedProfile())
                    else -> result.error.toUiState()
                }
            }
            _state.update { it.copy(profile = ui) }
        }
        refreshVenueDetection()
    }

    private fun refreshVenueDetection() {
        viewModelScope.launch {
            val setup = (venuePresence.setup() as? DataResult.Success)?.data
            _state.update { it.copy(venueDetection = setup) }
        }
    }

    /** Disclosure and 18+ declaration first; the system permission prompts only after them. */
    fun onVenueDetectionClick() {
        val setup = _state.value.venueDetection ?: return
        _state.update { if (setup.authorized) it.copy(requestVenuePermissions = true) else it.copy(venueDisclosureOpen = true) }
    }

    fun cancelVenueDisclosure() {
        _state.update { it.copy(venueDisclosureOpen = false) }
    }

    fun acceptVenueDisclosure() {
        val version = _state.value.venueDetection?.disclosureVersion ?: return
        _state.update { it.copy(venueDisclosureOpen = false) }
        viewModelScope.launch {
            when (val result = venuePresence.authorize(version)) {
                is DataResult.Success -> {
                    _state.update { it.copy(venueDetection = result.data, requestVenuePermissions = result.data.authorized) }
                    // Shows the revoke row for the new grant.
                    load()
                }
                is DataResult.Failure -> _state.update {
                    it.copy(message = if (result.error == RovaError.Offline) PrivacyMessage.OFFLINE else PrivacyMessage.CONSENT_FAILED)
                }
            }
        }
    }

    fun onVenuePermissionsRequested() {
        _state.update { it.copy(requestVenuePermissions = false) }
    }

    fun onVenuePermissionResult() = venuePresence.onPermissionsChanged()

    private suspend fun cachedProfile(): UserProfile? = profiles.observeProfile().first()

    fun setConsent(purpose: ConsentPurpose, granted: Boolean) {
        val profile = (_state.value.profile as? UiState.Content)?.data ?: return
        if (purpose in _state.value.updating) return
        // The version of the text the user was shown. No approved policy text/version exists yet
        // (B-13), so the same interim marker as setup is sent, and revocation reuses the stored one.
        val version = profile.consent(purpose)?.policyVersion?.takeIf { !granted } ?: PENDING_POLICY_VERSION
        _state.update { it.copy(updating = it.updating + purpose) }
        viewModelScope.launch {
            when (val result = profiles.setConsent(purpose, granted, version)) {
                is DataResult.Success -> {
                    if (purpose == ConsentPurpose.LOCATION_CONTRIBUTION) preferences.setCrowdContributionConsent(granted)
                    _state.update { it.copy(profile = UiState.Content(result.data), updating = it.updating - purpose) }
                    if (purpose == ConsentPurpose.LOCATION_CONTRIBUTION) refreshVenueDetection()
                }
                is DataResult.Failure -> {
                    val pending = !granted && purpose == ConsentPurpose.LOCATION_CONTRIBUTION &&
                        venuePresence.withdrawalPending.first()
                    if (pending) preferences.setCrowdContributionConsent(false)
                    _state.update {
                        it.copy(
                            updating = it.updating - purpose,
                            withdrawalPending = it.withdrawalPending || pending,
                            message = when {
                                pending -> PrivacyMessage.WITHDRAWAL_PENDING
                                result.error == RovaError.Offline -> PrivacyMessage.OFFLINE
                                else -> PrivacyMessage.CONSENT_FAILED
                            },
                        )
                    }
                    if (pending) refreshVenueDetection()
                }
            }
        }
    }

    fun exportData() {
        if (_state.value.exporting) return
        _state.update { it.copy(exporting = true) }
        viewModelScope.launch {
            when (val result = profiles.exportData()) {
                is DataResult.Success -> _state.update { it.copy(exporting = false, export = result.data) }
                is DataResult.Failure -> _state.update {
                    it.copy(exporting = false, message = if (result.error == RovaError.Offline) PrivacyMessage.OFFLINE else PrivacyMessage.EXPORT_FAILED)
                }
            }
        }
    }

    fun requestDelete() {
        _state.update { it.copy(confirmingDelete = true) }
    }

    fun cancelDelete() {
        _state.update { it.copy(confirmingDelete = false) }
    }

    /** Only reachable from the confirmation dialog. */
    fun confirmDelete() {
        if (_state.value.deleting) return
        _state.update { it.copy(confirmingDelete = false, deleting = true) }
        viewModelScope.launch {
            when (val result = profiles.deleteAccount()) {
                is DataResult.Success -> {
                    session.onAccountDeleted()
                    val notice = result.data.subscriptionNotice
                    _state.update {
                        if (notice.isNullOrBlank()) it.copy(deleting = false, replaceAllWith = SignInRoute)
                        else it.copy(deleting = false, deletionNotice = notice)
                    }
                }
                is DataResult.Failure -> _state.update {
                    it.copy(deleting = false, message = if (result.error == RovaError.Offline) PrivacyMessage.OFFLINE else PrivacyMessage.DELETE_FAILED)
                }
            }
        }
    }

    fun onDeletionNoticeAcknowledged() {
        _state.update { it.copy(deletionNotice = null, replaceAllWith = SignInRoute) }
    }

    fun onMessageShown() {
        _state.update { it.copy(message = null) }
    }

    fun onNavigated() {
        _state.update { it.copy(replaceAllWith = null) }
    }

    internal companion object {
        /** Same interim marker as feature/setup until the owner publishes the policy version (B-13). */
        const val PENDING_POLICY_VERSION: String = "pending-b13"
    }
}
