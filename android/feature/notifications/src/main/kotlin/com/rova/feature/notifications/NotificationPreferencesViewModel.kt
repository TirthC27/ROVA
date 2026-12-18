package com.rova.feature.notifications

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.CrowdRepository
import com.rova.core.data.repository.NotificationRepository
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.NotificationPreferences
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

/** Contract `NotificationPrefs` booleans. */
enum class NotificationToggle { PUSH, CROWD_ALERTS, COMMUNITY, CREATOR, SUBSCRIPTION }

enum class PreferencesMessage { SAVE_FAILED, OFFLINE, ALERT_REMOVE_FAILED }

data class NotificationPreferencesUiState(
    val preferences: UiState<NotificationPreferences> = UiState.Loading,
    val saving: Boolean = false,
    val alerts: List<CrowdAlertSubscription> = emptyList(),
    val message: PreferencesMessage? = null,
)

internal fun NotificationPreferences.value(toggle: NotificationToggle): Boolean = when (toggle) {
    NotificationToggle.PUSH -> pushEnabled
    NotificationToggle.CROWD_ALERTS -> crowdAlerts
    NotificationToggle.COMMUNITY -> communityActivity
    NotificationToggle.CREATOR -> creatorUpdates
    NotificationToggle.SUBSCRIPTION -> subscriptionUpdates
}

internal fun NotificationPreferences.with(toggle: NotificationToggle, on: Boolean): NotificationPreferences = when (toggle) {
    NotificationToggle.PUSH -> copy(pushEnabled = on)
    NotificationToggle.CROWD_ALERTS -> copy(crowdAlerts = on)
    NotificationToggle.COMMUNITY -> copy(communityActivity = on)
    NotificationToggle.CREATOR -> copy(creatorUpdates = on)
    NotificationToggle.SUBSCRIPTION -> copy(subscriptionUpdates = on)
}

/**
 * Notification preferences (`GET/PATCH /notifications/preferences`, full desired state) and the
 * crowd alert subscriptions (`GET /crowd-alerts`, `DELETE /crowd-alerts/{id}`). Quiet hours and
 * time zone are kept unchanged on every PATCH (no editor is drawn).
 */
@HiltViewModel
class NotificationPreferencesViewModel @Inject constructor(
    private val notifications: NotificationRepository,
    private val crowd: CrowdRepository,
) : ViewModel() {
    private val _state = MutableStateFlow(NotificationPreferencesUiState())
    val state: StateFlow<NotificationPreferencesUiState> = _state.asStateFlow()

    init {
        load()
        viewModelScope.launch {
            crowd.observeAlertSubscriptions().collect { result ->
                if (result is DataResult.Success) _state.update { it.copy(alerts = result.data) }
            }
        }
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(preferences = UiState.Loading) }
            val ui = when (val result = notifications.preferences()) {
                is DataResult.Success -> UiState.Content(result.data)
                is DataResult.Failure -> if (result.error == RovaError.SessionExpired) UiState.SessionExpired else result.error.toUiState()
            }
            _state.update { it.copy(preferences = ui) }
        }
    }

    fun setToggle(toggle: NotificationToggle, on: Boolean) {
        val current = (_state.value.preferences as? UiState.Content)?.data ?: return
        if (_state.value.saving) return
        val desired = current.with(toggle, on)
        _state.update { it.copy(preferences = UiState.Content(desired), saving = true) }
        viewModelScope.launch {
            when (val result = notifications.updatePreferences(desired)) {
                is DataResult.Success -> _state.update { it.copy(preferences = UiState.Content(result.data), saving = false) }
                is DataResult.Failure -> _state.update {
                    it.copy(
                        preferences = UiState.Content(current),
                        saving = false,
                        message = if (result.error == RovaError.Offline) PreferencesMessage.OFFLINE else PreferencesMessage.SAVE_FAILED,
                    )
                }
            }
        }
    }

    fun removeAlert(subscription: CrowdAlertSubscription) {
        val before = _state.value.alerts
        _state.update { it.copy(alerts = before.filterNot { a -> a.id == subscription.id }) }
        viewModelScope.launch {
            val result = crowd.unsubscribeAlert(subscription.id)
            if (result is DataResult.Failure) {
                _state.update { it.copy(alerts = before, message = PreferencesMessage.ALERT_REMOVE_FAILED) }
            }
        }
    }

    fun onMessageShown() {
        _state.update { it.copy(message = null) }
    }
}
