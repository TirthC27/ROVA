package com.rova.feature.destination

import kotlinx.coroutines.flow.first
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.model.CrowdBasis
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdLevel
import com.rova.core.model.displayState
import com.rova.core.model.Destination
import com.rova.core.model.Freshness
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.Instant
import javax.inject.Inject

/** How the crowd chip must be rendered. Unavailable is never shown as quiet or low. */
data class CrowdDisplay(
    /** Null when there is no usable evidence: show "unavailable", never LOW or an empty meter. */
    val level: CrowdLevel?,
    /** `basis = SIMULATED` (demo backend): labelled as simulated, never as measured. */
    val simulated: Boolean,
    val stale: Boolean,
    val asOf: Instant?,
    val unavailableReason: String?,
)

fun crowdDisplay(condition: CrowdCondition?, now: Instant = Instant.now()): CrowdDisplay {
    val level = condition.displayState(now).currentLevel
    val usable = level != null
    return CrowdDisplay(
        level = level,
        simulated = condition?.basis == CrowdBasis.SIMULATED,
        stale = condition?.isStaleAt(now) == true,
        asOf = condition?.asOf,
        unavailableReason = if (usable) null else condition?.unavailableReason,
    )
}

/** Only server-built `geo:` URIs are handed to external apps. */
fun safeGeoUri(uri: String?): String? = uri?.trim()?.takeIf { it.startsWith("geo:") && it.length <= 512 }

enum class DestinationMessage { WISHLIST_FAILED, NO_NAVIGATION_APP }

data class DestinationUiState(
    val detail: UiState<Destination> = UiState.Loading,
    val wishlisted: Boolean = false,
    val wishlistPending: Boolean = false,
    val signInPrompt: Boolean = false,
    val message: DestinationMessage? = null,
)

@HiltViewModel
class DestinationViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val destinations: DestinationRepository,
    private val wishlist: WishlistRepository,
    private val session: SessionRepository,
) : ViewModel() {

    @Inject internal lateinit var offlineRegions: com.rova.core.maps.OfflineRegionManager

    internal suspend fun previewPackage(point: com.rova.core.model.Coordinates): String? =
        offlineRegions.coverage(point)

    val destinationId: String = checkNotNull(savedStateHandle.get<String>("destinationId")) { "destinationId missing" }

    private val _state = MutableStateFlow(DestinationUiState())
    val state: StateFlow<DestinationUiState> = _state.asStateFlow()

    private var observeJob: Job? = null

    init {
        observe()
        viewModelScope.launch {
            wishlist.observeIsWishlisted(destinationId).collect { saved ->
                _state.update { if (it.wishlistPending) it else it.copy(wishlisted = saved) }
            }
        }
    }

    fun retry() {
        _state.update { it.copy(detail = UiState.Loading) }
        observe()
        viewModelScope.launch { destinations.refresh(destinationId) }
    }

    private fun observe() {
        observeJob?.cancel()
        observeJob = viewModelScope.launch {
            destinations.observeDestination(destinationId).collect { result ->
                _state.update { current ->
                    when (result) {
                        is DataResult.Success -> current.copy(detail = UiState.Content(result.data, result.freshness))
                        is DataResult.Failure -> current.copy(detail = failure(current.detail, result.error))
                    }
                }
            }
        }
    }

    /** Optimistic toggle with rollback. Signed-out users get a sign-in prompt and nothing is sent. */
    fun toggleWishlist() {
        if (session.state.value !is SessionState.SignedIn) {
            _state.update { it.copy(signInPrompt = true) }
            return
        }
        val current = _state.value
        if (current.wishlistPending) return
        val target = !current.wishlisted
        _state.update { it.copy(wishlisted = target, wishlistPending = true) }
        viewModelScope.launch {
            val result = if (target) wishlist.add(destinationId) else wishlist.remove(destinationId)
            _state.update {
                when (result) {
                    is DataResult.Success -> it.copy(wishlistPending = false)
                    is DataResult.Failure -> it.copy(
                        wishlisted = !target,
                        wishlistPending = false,
                        message = DestinationMessage.WISHLIST_FAILED,
                        signInPrompt = result.error == RovaError.SessionExpired,
                    )
                }
            }
        }
    }

    fun dismissSignInPrompt() = _state.update { it.copy(signInPrompt = false) }

    fun onNoNavigationApp() = _state.update { it.copy(message = DestinationMessage.NO_NAVIGATION_APP) }

    fun messageShown() = _state.update { it.copy(message = null) }
}

private fun failure(previous: UiState<Destination>, error: RovaError): UiState<Destination> {
    val cached = (previous as? UiState.Content)?.data ?: (previous as? UiState.Offline)?.cached
    return if (error == RovaError.Offline) {
        UiState.Offline(cached, (previous as? UiState.Content)?.freshness ?: Freshness.Unknown)
    } else {
        error.toUiState()
    }
}
