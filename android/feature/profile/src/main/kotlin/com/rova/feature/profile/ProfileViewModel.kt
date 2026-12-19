package com.rova.feature.profile

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.FootprintRepository
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.entitlements.PlusGate
import com.rova.core.model.SubscriptionTier
import com.rova.core.model.UserProfile
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.SignInRoute
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ProfileUiState(
    val profile: UiState<UserProfile> = UiState.Loading,
    /** Saved entries in the locally synced wishlist (Room), so it works offline. */
    val savedCount: Int? = null,
    /**
     * Number of my footprints, only when the first page is the whole list (`next_cursor` null).
     * `FootprintPage` has no total (CC-17), so a partial count is never shown.
     */
    val footprintCount: Int? = null,
    val isPlus: Boolean = false,
    val signingOut: Boolean = false,
    /** One-shot: clear the back stack and open this route (sign out, expired session). */
    val replaceAllWith: RovaRoute? = null,
)

/** INV-PRF-01 Profile. */
@HiltViewModel
class ProfileViewModel @Inject constructor(
    private val profiles: ProfileRepository,
    private val wishlist: WishlistRepository,
    private val footprints: FootprintRepository,
    private val plusGate: PlusGate,
    private val session: SessionRepository,
) : ViewModel() {
    private val _state = MutableStateFlow(ProfileUiState())
    val state: StateFlow<ProfileUiState> = _state.asStateFlow()
    private var cached: UserProfile? = null

    init {
        viewModelScope.launch {
            profiles.observeProfile().collect { profile ->
                cached = profile
                if (profile != null) {
                    _state.update { current ->
                        val keepOffline = current.profile is UiState.Offline
                        current.copy(profile = if (keepOffline) UiState.Offline(profile) else UiState.Content(profile))
                    }
                }
            }
        }
        viewModelScope.launch {
            wishlist.observeWishlist().collect { items -> _state.update { it.copy(savedCount = items.size) } }
        }
        viewModelScope.launch {
            plusGate.entitlements.collect { ent -> _state.update { it.copy(isPlus = ent?.tier == SubscriptionTier.PLUS) } }
        }
        viewModelScope.launch {
            session.state.collect { state ->
                if (state is SessionState.Expired) _state.update { it.copy(profile = UiState.SessionExpired) }
            }
        }
        refresh()
    }

    fun refresh() {
        // A new session starts with an empty local wishlist. Refresh even if its screen was never opened.
        viewModelScope.launch { wishlist.sync() }
        viewModelScope.launch {
            if (cached == null) _state.update { it.copy(profile = UiState.Loading) }
            when (val result = profiles.refreshProfile()) {
                is DataResult.Success -> _state.update { it.copy(profile = UiState.Content(result.data)) }
                is DataResult.Failure -> _state.update { it.copy(profile = failureState(result.error, cached)) }
            }
            val page = footprints.mine()
            if (page is DataResult.Success && page.data.nextCursor == null) {
                _state.update { it.copy(footprintCount = page.data.items.size) }
            }
        }
    }

    /** `POST /auth/logout` when reachable; local credentials are always cleared by the repository. */
    fun signOut() {
        if (_state.value.signingOut) return
        _state.update { it.copy(signingOut = true) }
        viewModelScope.launch {
            session.logout()
            _state.update { it.copy(signingOut = false, replaceAllWith = SignInRoute) }
        }
    }

    fun onSignInRequested() {
        _state.update { it.copy(replaceAllWith = SignInRoute) }
    }

    fun onNavigated() {
        _state.update { it.copy(replaceAllWith = null) }
    }

    private fun failureState(error: RovaError, cached: UserProfile?): UiState<UserProfile> = when {
        error == RovaError.SessionExpired -> UiState.SessionExpired
        error == RovaError.Offline -> UiState.Offline(cached)
        cached != null -> UiState.Content(cached)
        else -> error.toUiState()
    }
}
