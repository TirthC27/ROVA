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
import com.rova.core.model.CrowdClassification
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
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.Duration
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

/**
 * The crowd chip at [now]. A level is shown only while it is current ([CrowdCondition.currentLevelAt]):
 * an expired usable level gives `level = null, stale = true` ("Out of date"), a usable level with no
 * `valid_until` gives `level = null, stale = false` (unavailable). An `unavailable` marker is never stale.
 */
fun crowdDisplay(condition: CrowdCondition?, now: Instant = Instant.now()): CrowdDisplay {
    val usable = condition?.isUsable == true
    return CrowdDisplay(
        level = condition.displayState(now).currentLevel?.takeIf { condition?.currentLevelAt(now) != null },
        simulated = condition?.basis == CrowdBasis.SIMULATED,
        stale = usable && condition!!.isStaleAt(now),
        asOf = condition?.asOf,
        unavailableReason = if (usable) null else condition?.unavailableReason,
    )
}

/**
 * The status line under a crowd level: "Out of date" for an expired level; otherwise, only while a
 * level is shown, the estimate or prediction label; null when nothing is drawn.
 */
internal fun crowdStatusText(display: CrowdDisplay, classification: CrowdClassification?): Int? = when {
    display.stale -> R.string.crowd_stale
    display.level == null -> null
    classification == CrowdClassification.ESTIMATED -> R.string.crowd_estimate
    classification == CrowdClassification.PREDICTED -> R.string.crowd_prediction
    else -> null
}

/** The earliest `valid_until` after [now] among the usable [conditions], or null (nothing to expire). */
internal fun nextCrowdExpiry(conditions: List<CrowdCondition?>, now: Instant): Instant? =
    conditions.mapNotNull { condition -> condition?.takeIf { it.isUsable }?.validUntil?.takeIf { it.isAfter(now) } }.minOrNull()

/** Delay until 1 ms after [expiry], so the evaluation at the end of it sees the level as expired. */
internal fun crowdExpiryDelayMillis(now: Instant, expiry: Instant): Long =
    Duration.between(now, expiry).toMillis().coerceAtLeast(0) + 1

/** Only server-built `geo:` URIs are handed to external apps. */
fun safeGeoUri(uri: String?): String? = uri?.trim()?.takeIf { it.startsWith("geo:") && it.length <= 512 }

enum class DestinationMessage { WISHLIST_FAILED, NO_NAVIGATION_APP }

data class DestinationUiState(
    val detail: UiState<Destination> = UiState.Loading,
    val wishlisted: Boolean = false,
    val wishlistPending: Boolean = false,
    val signInPrompt: Boolean = false,
    val message: DestinationMessage? = null,
    /** The time crowd levels are evaluated at; set whenever [detail] holds a destination. */
    val crowdNow: Instant = Instant.EPOCH,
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

    /** Device time for crowd expiry; replaced by tests. */
    internal var now: () -> Instant = Instant::now

    private val _state = MutableStateFlow(DestinationUiState(crowdNow = now()))
    val state: StateFlow<DestinationUiState> = _state.asStateFlow()

    private var observeJob: Job? = null
    private var crowdJob: Job? = null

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
                evaluateCrowd()
            }
        }
    }

    /**
     * Screen start: re-evaluates crowd expiry at once, because `delay` does not advance while the
     * device sleeps. Sends no request.
     */
    fun onStart() = evaluateCrowd()

    /**
     * Sets [DestinationUiState.crowdNow] and schedules the next evaluation at 1 ms after the earliest
     * usable `valid_until` of the shown destination and its related places. Only the crowd evaluation
     * changes: no request is sent and [DestinationUiState.detail] is untouched.
     */
    private fun evaluateCrowd() {
        crowdJob?.cancel()
        crowdJob = null
        val destination = shownDestination(_state.value.detail) ?: return
        val at = now()
        _state.update { it.copy(crowdNow = at) }
        val next = nextCrowdExpiry(listOf(destination.crowd) + destination.related.map { it.crowd }, at) ?: return
        crowdJob = viewModelScope.launch {
            delay(crowdExpiryDelayMillis(at, next))
            crowdJob = null
            evaluateCrowd()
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

private fun shownDestination(detail: UiState<Destination>): Destination? =
    (detail as? UiState.Content)?.data ?: (detail as? UiState.Offline)?.cached

private fun failure(previous: UiState<Destination>, error: RovaError): UiState<Destination> {
    val cached = (previous as? UiState.Content)?.data ?: (previous as? UiState.Offline)?.cached
    return if (error == RovaError.Offline) {
        UiState.Offline(cached, (previous as? UiState.Content)?.freshness ?: Freshness.Unknown)
    } else {
        error.toUiState()
    }
}
