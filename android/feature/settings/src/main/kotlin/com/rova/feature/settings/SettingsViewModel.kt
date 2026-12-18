package com.rova.feature.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.config.AppConfig
import com.rova.core.common.demo.DemoControls
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.entitlements.PlusGate
import com.rova.core.model.Appearance
import com.rova.core.model.SubscriptionTier
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.IntroRoute
import com.rova.core.navigation.PlusPlansRoute
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.SignInRoute
import com.rova.core.navigation.SubscriptionRoute
import com.rova.core.session.SessionRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import java.util.Optional
import javax.inject.Inject

/** Shown only when [DemoControls] is bound (demo flavour). */
data class DemoSection(
    val datasetLabel: String,
    val simulatedLocation: Boolean,
    val resetting: Boolean = false,
)

data class SettingsUiState(
    /** Null until DataStore has loaded. */
    val theme: VisualTheme? = null,
    val appearance: Appearance? = null,
    val versionName: String = "",
    val isPlus: Boolean = false,
    val demo: DemoSection? = null,
    val signingOut: Boolean = false,
    /** One-shot push navigation. */
    val navigateTo: RovaRoute? = null,
    /** One-shot back-stack reset (sign out, demo reset). */
    val replaceAllWith: RovaRoute? = null,
)

/**
 * INV-PRF-06 Settings and Privacy. Theme and appearance apply at once (DataStore re-tints the
 * shell without resetting navigation) and sync to `PATCH /me/preferences` best effort.
 */
@HiltViewModel
class SettingsViewModel @Inject constructor(
    private val preferences: UserPreferencesRepository,
    private val profiles: ProfileRepository,
    private val session: SessionRepository,
    private val plusGate: PlusGate,
    private val demoControls: Optional<DemoControls>,
    appConfig: AppConfig,
) : ViewModel() {
    private val demo: DemoControls? = demoControls.orElse(null)
    private val _state = MutableStateFlow(
        SettingsUiState(
            versionName = appConfig.versionName,
            demo = demo?.let { DemoSection(it.datasetLabel, it.simulatedLocationEnabled.value) },
        ),
    )
    val state: StateFlow<SettingsUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            preferences.preferences.collect { prefs ->
                _state.update { it.copy(theme = prefs.visualTheme, appearance = prefs.appearance) }
            }
        }
        viewModelScope.launch {
            plusGate.entitlements.collect { ent -> _state.update { it.copy(isPlus = ent?.tier == SubscriptionTier.PLUS) } }
        }
        demo?.let { controls ->
            viewModelScope.launch {
                controls.simulatedLocationEnabled.collect { on ->
                    _state.update { s -> s.copy(demo = s.demo?.copy(simulatedLocation = on)) }
                }
            }
        }
    }

    fun setTheme(theme: VisualTheme) {
        _state.update { it.copy(theme = theme) }
        viewModelScope.launch {
            preferences.setVisualTheme(theme)
            syncBestEffort()
        }
    }

    fun setAppearance(appearance: Appearance) {
        _state.update { it.copy(appearance = appearance) }
        viewModelScope.launch {
            preferences.setAppearance(appearance)
            syncBestEffort()
        }
    }

    /** Offline or a failed sync keeps the local choice; the next change or sign-in syncs again. */
    private suspend fun syncBestEffort() {
        val current = preferences.preferences.first()
        withTimeoutOrNull(SYNC_TIMEOUT_MILLIS) { profiles.syncPreferences(current) }
    }

    fun replayIntro() {
        viewModelScope.launch {
            preferences.resetIntro()
            _state.update { it.copy(navigateTo = IntroRoute) }
        }
    }

    /** Plus users manage the subscription; free users see the plans. */
    fun manageSubscription() {
        _state.update { it.copy(navigateTo = if (it.isPlus) SubscriptionRoute else PlusPlansRoute) }
    }

    fun setSimulatedLocation(enabled: Boolean) {
        val controls = demo ?: return
        viewModelScope.launch { controls.setSimulatedLocationEnabled(enabled) }
    }

    /** Demo only. The reset restores the seed and revokes every session, so sign-in follows. */
    fun resetDemoData() {
        val controls = demo ?: return
        if (_state.value.demo?.resetting == true) return
        _state.update { it.copy(demo = it.demo?.copy(resetting = true)) }
        viewModelScope.launch {
            controls.resetDemoData()
            _state.update { it.copy(demo = it.demo?.copy(resetting = false), replaceAllWith = SignInRoute) }
        }
    }

    fun signOut() {
        if (_state.value.signingOut) return
        _state.update { it.copy(signingOut = true) }
        viewModelScope.launch {
            session.logout()
            _state.update { it.copy(signingOut = false, replaceAllWith = SignInRoute) }
        }
    }

    fun onNavigated() {
        _state.update { it.copy(navigateTo = null, replaceAllWith = null) }
    }

    internal companion object {
        const val SYNC_TIMEOUT_MILLIS = 5_000L
    }
}
