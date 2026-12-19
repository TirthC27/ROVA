package com.rova.app.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.config.AppConfig
import com.rova.core.common.network.ConnectivityMonitor
import com.rova.core.common.result.getOrNull
import com.rova.core.data.repository.EnvironmentRepository
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.model.Appearance
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.UserProfile
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.DeepLinks
import com.rova.core.navigation.ExploreRoute
import com.rova.core.navigation.IntroRoute
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.SetupNameRoute
import com.rova.core.navigation.SignInRoute
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import javax.inject.Inject

/** Persisted look of the app, applied live to RovaTheme. */
data class ShellAppearance(
    val visualTheme: VisualTheme = VisualTheme.BEACH,
    val appearance: Appearance = Appearance.SYSTEM,
)

/**
 * App-shell state (Task 12): start-gate decision, theme, DEMO ribbon visibility, connectivity,
 * session expiry and pending deep links.
 */
@HiltViewModel
class AppShellViewModel @Inject constructor(
    private val session: SessionRepository,
    private val preferences: UserPreferencesRepository,
    private val profiles: ProfileRepository,
    private val environment: EnvironmentRepository,
    connectivity: ConnectivityMonitor,
    appConfig: AppConfig,
) : ViewModel() {

    private val _startRoute = MutableStateFlow<RovaRoute?>(null)

    /** Null until the start gate has decided; the system splash stays up until then. */
    val startRoute: StateFlow<RovaRoute?> = _startRoute.asStateFlow()

    val appearance: StateFlow<ShellAppearance> = preferences.preferences
        .map { ShellAppearance(it.visualTheme, it.appearance) }
        .stateIn(viewModelScope, SharingStarted.Eagerly, ShellAppearance())

    val showDemoRibbon: StateFlow<Boolean> = environment.environment
        .map { appConfig.isDemo || it?.simulatedData == true }
        .stateIn(viewModelScope, SharingStarted.Eagerly, appConfig.isDemo)

    val isOnline: StateFlow<Boolean> = connectivity.isOnline
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), true)

    private val _pendingDeepLink = MutableStateFlow<RovaRoute?>(null)
    val pendingDeepLink: StateFlow<RovaRoute?> = _pendingDeepLink.asStateFlow()

    private val _sessionExpired = MutableStateFlow(false)

    /** True after a signed-in session expired; the shell shows a message and returns to sign-in. */
    val sessionExpired: StateFlow<Boolean> = _sessionExpired.asStateFlow()

    init {
        viewModelScope.launch { environment.refresh() }
        viewModelScope.launch {
            _startRoute.value = decideStart()
            watchSessionExpiry()
        }
    }

    private suspend fun decideStart(): RovaRoute {
        session.restore()
        val onboarding = preferences.onboarding.first()
        val sessionState = session.state.first { it !is SessionState.Restoring }
        val profile = if (sessionState is SessionState.SignedIn) cachedOrFreshProfile() else null
        return StartGate.decide(onboarding, sessionState, profile)
    }

    private suspend fun cachedOrFreshProfile(): UserProfile? =
        withTimeoutOrNull(PROFILE_TIMEOUT_MILLIS) { profiles.observeProfile().first() }
            ?: withTimeoutOrNull(PROFILE_TIMEOUT_MILLIS) { profiles.refreshProfile().getOrNull() }

    private suspend fun watchSessionExpiry() {
        var wasSignedIn = session.state.value is SessionState.SignedIn
        session.state.collect { state ->
            if (state is SessionState.Expired && wasSignedIn) _sessionExpired.value = true
            wasSignedIn = state is SessionState.SignedIn
        }
    }

    fun onSessionExpiredHandled() {
        _sessionExpired.value = false
    }

    /** Accepts only allow-listed `rova://` links ([DeepLinks.parse]); anything else is ignored. */
    fun onDeepLink(link: String?) {
        DeepLinks.parse(link)?.let { route -> _pendingDeepLink.update { route } }
    }

    fun onDeepLinkConsumed() {
        _pendingDeepLink.value = null
    }

    private companion object {
        const val PROFILE_TIMEOUT_MILLIS = 2_000L
    }
}

/** Pure start-gate rule (Task 12), shared by the shell and its tests. */
object StartGate {
    fun decide(onboarding: OnboardingProgress, session: SessionState, profile: UserProfile?): RovaRoute = when {
        session !is SessionState.SignedIn -> SignInRoute
        !onboarding.introCompleted -> IntroRoute
        !isSetupComplete(onboarding, profile) -> SetupNameRoute
        else -> ExploreRoute
    }

    /**
     * Setup is complete when the server no longer requires a name and either the local setup
     * steps are done or the server recorded onboarding completion.
     */
    fun isSetupComplete(onboarding: OnboardingProgress, profile: UserProfile?): Boolean {
        if (profile?.setupRequired == true) return false
        return onboarding.setupCompleted || profile?.onboardingCompletedAt != null
    }
}
