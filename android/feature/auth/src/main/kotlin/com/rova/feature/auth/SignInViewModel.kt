package com.rova.feature.auth

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.result.getOrNull
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.model.DemoAccountOption
import com.rova.core.navigation.ExploreRoute
import com.rova.core.navigation.IntroRoute
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.SetupNameRoute
import com.rova.core.session.DemoAccountDirectory
import com.rova.core.session.GoogleIdTokenProvider
import com.rova.core.session.GoogleIdTokenResult
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.Optional
import javax.inject.Inject

/** Honest outcome messages shown under the sign-in button. */
enum class SignInMessage { NOT_CONFIGURED, OFFLINE, SERVER_ERROR, REJECTED, NO_ACCOUNT }

/** DEMO-only account list state. */
sealed interface DemoAccountsState {
    data object Loading : DemoAccountsState
    data class Ready(val accounts: List<DemoAccountOption>) : DemoAccountsState
    data class Unavailable(val offline: Boolean) : DemoAccountsState
}

data class SignInUiState(
    val busy: Boolean = false,
    /** Key of the demo account being signed in, or "google". */
    val busyTarget: String? = null,
    val message: SignInMessage? = null,
    /** Null outside the demo flavour: no demo UI exists in LIVE. */
    val demoAccounts: DemoAccountsState? = null,
    /** One-shot navigation target after a successful sign-in. */
    val destination: RovaRoute? = null,
)

@HiltViewModel
class SignInViewModel @Inject constructor(
    private val session: SessionRepository,
    private val googleIdTokens: GoogleIdTokenProvider,
    private val demoDirectory: Optional<DemoAccountDirectory>,
    private val profiles: ProfileRepository,
    private val preferences: UserPreferencesRepository,
) : ViewModel() {

    private val _state = MutableStateFlow(SignInUiState(demoAccounts = if (demoDirectory.isPresent) DemoAccountsState.Loading else null))
    val state: StateFlow<SignInUiState> = _state.asStateFlow()

    init {
        if (demoDirectory.isPresent) loadDemoAccounts()
    }

    fun loadDemoAccounts() {
        val directory = demoDirectory.orElse(null) ?: return
        _state.update { it.copy(demoAccounts = DemoAccountsState.Loading) }
        viewModelScope.launch {
            val next = when (val result = directory.accounts()) {
                is DataResult.Success -> DemoAccountsState.Ready(result.data)
                is DataResult.Failure -> DemoAccountsState.Unavailable(offline = result.error is RovaError.Offline)
            }
            _state.update { it.copy(demoAccounts = next) }
        }
    }

    fun signInWithGoogle(activityContext: Context) {
        if (_state.value.busy) return
        _state.update { it.copy(busy = true, busyTarget = GOOGLE, message = null) }
        viewModelScope.launch {
            when (val token = googleIdTokens.requestIdToken(activityContext)) {
                is GoogleIdTokenResult.Success -> completeSignIn(session.signInWithGoogle(token.idToken))
                GoogleIdTokenResult.Cancelled -> idle(null)
                GoogleIdTokenResult.NoAccount -> idle(SignInMessage.NO_ACCOUNT)
                GoogleIdTokenResult.NotConfigured -> idle(SignInMessage.NOT_CONFIGURED)
                is GoogleIdTokenResult.Failure -> idle(SignInMessage.SERVER_ERROR)
            }
        }
    }

    fun signInWithDemoAccount(key: String) {
        if (_state.value.busy || !demoDirectory.isPresent) return
        _state.update { it.copy(busy = true, busyTarget = key, message = null) }
        viewModelScope.launch { completeSignIn(session.signInWithDemoAccount(key)) }
    }

    fun onNavigated() {
        _state.update { it.copy(destination = null) }
    }

    private suspend fun completeSignIn(result: DataResult<SessionState.SignedIn>) {
        when (result) {
            is DataResult.Failure -> idle(result.error.toMessage())
            is DataResult.Success -> {
                val profile = profiles.refreshProfile().getOrNull()
                val onboarding = preferences.onboarding.first()
                val setupDone = profile?.setupRequired != true &&
                    (onboarding.setupCompleted || profile?.onboardingCompletedAt != null)
                // Sign-in comes first; the intro pages follow it, then setup.
                val next = when {
                    !onboarding.introCompleted -> IntroRoute
                    setupDone -> ExploreRoute
                    else -> SetupNameRoute
                }
                _state.update { it.copy(busy = false, busyTarget = null, destination = next) }
            }
        }
    }

    private fun idle(message: SignInMessage?) {
        _state.update { it.copy(busy = false, busyTarget = null, message = message) }
    }

    companion object {
        const val GOOGLE = "google"
    }
}

internal fun RovaError.toMessage(): SignInMessage = when (this) {
    RovaError.Offline -> SignInMessage.OFFLINE
    is RovaError.NotConfigured -> SignInMessage.NOT_CONFIGURED
    is RovaError.Server -> if (httpStatus == 503 && code?.endsWith("_not_configured") == true) {
        SignInMessage.NOT_CONFIGURED
    } else {
        SignInMessage.SERVER_ERROR
    }
    // 401 invalid / expired / replayed token, or a revoked session during sign-in.
    RovaError.SessionExpired -> SignInMessage.REJECTED
    is RovaError.Validation -> if (httpStatus == 401) SignInMessage.REJECTED else SignInMessage.SERVER_ERROR
    is RovaError.Forbidden, RovaError.NotFound, is RovaError.RateLimited, is RovaError.Unknown -> SignInMessage.SERVER_ERROR
}
