package com.rova.feature.localawareness

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.LocalAwarenessRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationProvider
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.EntityId
import com.rova.core.model.LocalAwarenessCategory
import com.rova.core.model.LocalAwarenessCategoryCode
import com.rova.core.model.LocalAwarenessTip
import com.rova.core.model.VoteValue
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.Instant
import java.util.Optional
import javax.inject.Inject

data class TipFeed(
    val tips: List<LocalAwarenessTip>,
    val nextCursor: String?,
    val loadingMore: Boolean = false,
    val loadMoreFailed: Boolean = false,
)

data class LocalAwarenessUiState(
    /** Manual area name; null for the device location (or a route place whose name is not known yet). */
    val areaName: String? = null,
    val usingDeviceLocation: Boolean = false,
    /** Demo only: the device location is the labelled simulated Goa fix. */
    val simulatedLocation: Boolean = false,
    /** Place id sent with new tips (manual area or route argument). */
    val placeId: EntityId? = null,
    val areaRequired: Boolean = false,
    /** Server categories from the latest feed response (unknown codes are not offered as filters). */
    val categories: List<LocalAwarenessCategory> = emptyList(),
    val selectedCategory: LocalAwarenessCategoryCode? = null,
    val feed: UiState<TipFeed> = UiState.Loading,
    val signedIn: Boolean = false,
    /** Tips with a vote request in flight. */
    val voting: Set<EntityId> = emptySet(),
    val notice: TipNotice? = null,
    /** Event: the user tried an account action while signed out or expired. */
    val signInRequested: Boolean = false,
) {
    val selectedCategoryLabel: String?
        get() = categories.firstOrNull { it.code == selectedCategory }?.label
}

/**
 * INV-LA-01/02. Area-scoped community tips (`GET /local-awareness`): the route `placeId` wins,
 * otherwise the saved area, otherwise the current device fix; with none of them the screen asks
 * for an area and sends no request. The server applies the free regional limit before filtering and pagination.
 */
@HiltViewModel
class LocalAwarenessViewModel @Inject constructor(
    private val repository: LocalAwarenessRepository,
    private val preferences: UserPreferencesRepository,
    private val location: LocationProvider,
    private val session: SessionRepository,
    private val demoControls: Optional<DemoControls>,
    savedStateHandle: SavedStateHandle,
) : ViewModel() {
    private val routePlaceId: String? = savedStateHandle.get<String>("placeId")?.takeIf { it.isNotBlank() }
    private val _state = MutableStateFlow(LocalAwarenessUiState())
    val state: StateFlow<LocalAwarenessUiState> = _state.asStateFlow()

    private var area: AreaSelection = AreaSelection.None
    private var loadJob: Job? = null

    init {
        viewModelScope.launch {
            session.state.collect { s -> _state.update { it.copy(signedIn = s is SessionState.SignedIn) } }
        }
        viewModelScope.launch {
            if (routePlaceId != null) {
                applyArea(AreaSelection.Manual(Area(routePlaceId, name = "", parentName = null, center = null, bounds = null)))
            } else {
                preferences.areaSelection.distinctUntilChanged().collect { applyArea(it) }
            }
        }
    }

    private suspend fun applyArea(selection: AreaSelection) {
        val resolved = if (selection == AreaSelection.None) deviceArea() else selection
        if (resolved == null) {
            loadJob?.cancel()
            area = AreaSelection.None
            _state.update { it.copy(areaRequired = true, feed = UiState.Loading, areaName = null, placeId = null) }
            return
        }
        area = resolved
        val manual = resolved as? AreaSelection.Manual
        _state.update {
            it.copy(
                areaRequired = false,
                areaName = manual?.area?.name?.takeIf { name -> name.isNotBlank() },
                usingDeviceLocation = resolved is AreaSelection.DeviceLocation,
                simulatedLocation = resolved is AreaSelection.DeviceLocation &&
                    demoControls.map { c -> c.simulatedLocationEnabled.value }.orElse(false),
                placeId = manual?.area?.id,
            )
        }
        load()
    }

    private suspend fun deviceArea(): AreaSelection? = when (val fix = location.currentLocation()) {
        is LocationFix.Available -> AreaSelection.DeviceLocation(fix.coordinates, fix.accuracyMeters)
        else -> null
    }

    fun retry() {
        if (area == AreaSelection.None) {
            viewModelScope.launch { applyArea(AreaSelection.None) }
        } else {
            load()
        }
    }

    /** Single-select filter; selecting the active category again clears it (interim, A-INV-18). */
    fun selectCategory(code: LocalAwarenessCategoryCode?) {
        val next = if (code == _state.value.selectedCategory) null else code
        _state.update { it.copy(selectedCategory = next) }
        load()
    }

    private fun load() {
        if (area == AreaSelection.None) return
        loadJob?.cancel()
        val selection = area
        val category = _state.value.selectedCategory
        loadJob = viewModelScope.launch {
            _state.update { it.copy(feed = UiState.Loading) }
            when (val result = repository.feed(selection, setOfNotNull(category))) {
                is DataResult.Success -> {
                    val tips = result.data.items.live()
                    _state.update { current ->
                        current.copy(
                            categories = result.data.categories.filter { it.code != LocalAwarenessCategoryCode.UNKNOWN },
                            areaName = current.areaName ?: tips.firstNotNullOfOrNull { it.place?.name }
                                .takeIf { selection is AreaSelection.Manual },
                            feed = if (tips.isEmpty() && result.data.nextCursor == null) {
                                UiState.Empty
                            } else {
                                UiState.Content(TipFeed(tips, result.data.nextCursor), result.freshness)
                            },
                        )
                    }
                }
                is DataResult.Failure -> _state.update { current ->
                    if (result.error.code() == ErrorCodes.LOCATION_REQUIRED) {
                        current.copy(areaRequired = true)
                    } else {
                        current.copy(feed = result.error.toUiState())
                    }
                }
            }
        }
    }

    fun loadMore() {
        val content = _state.value.feed as? UiState.Content ?: return
        val cursor = content.data.nextCursor ?: return
        if (content.data.loadingMore) return
        val selection = area
        val category = _state.value.selectedCategory
        updateFeed { it.copy(loadingMore = true, loadMoreFailed = false) }
        viewModelScope.launch {
            when (val result = repository.feed(selection, setOfNotNull(category), cursor)) {
                is DataResult.Success -> updateFeed { feed ->
                    val known = feed.tips.mapTo(HashSet()) { it.id }
                    feed.copy(
                        tips = feed.tips + result.data.items.live().filterNot { it.id in known },
                        nextCursor = result.data.nextCursor,
                        loadingMore = false,
                    )
                }
                is DataResult.Failure -> updateFeed { it.copy(loadingMore = false, loadMoreFailed = true) }
            }
        }
    }

    /** Up/down vote: the active value again removes the vote. Optimistic, reverted on failure. */
    fun vote(tip: LocalAwarenessTip, value: VoteValue) {
        if (!_state.value.signedIn) {
            _state.update { it.copy(signInRequested = true) }
            return
        }
        if (tip.isMine) {
            _state.update { it.copy(notice = TipNotice(TipNoticeKind.OWN_TIP)) }
            return
        }
        if (tip.id in _state.value.voting) return
        val current = currentTip(tip.id) ?: tip
        val previous = current.votes
        replaceTip(current.copy(votes = previous.toggled(value)))
        _state.update { it.copy(voting = it.voting + tip.id) }
        viewModelScope.launch {
            val result = if (previous.myVote == value) repository.removeVote(tip.id) else repository.vote(tip.id, value)
            _state.update { it.copy(voting = it.voting - tip.id) }
            when (result) {
                is DataResult.Success -> currentTip(tip.id)?.let { replaceTip(it.copy(votes = result.data)) }
                is DataResult.Failure -> when (result.error) {
                    RovaError.SessionExpired -> {
                        currentTip(tip.id)?.let { replaceTip(it.copy(votes = previous)) }
                        _state.update { it.copy(signInRequested = true) }
                    }
                    RovaError.NotFound -> {
                        removeTip(tip.id)
                        _state.update { it.copy(notice = TipNotice(TipNoticeKind.REMOVED)) }
                    }
                    else -> {
                        currentTip(tip.id)?.let { replaceTip(it.copy(votes = previous)) }
                        _state.update { it.copy(notice = result.error.toActionNotice(TipNoticeKind.VOTE_FAILED)) }
                    }
                }
            }
        }
    }

    /** Re-reads loaded tips after the detail dialog closes: votes changed there, deleted tips leave. */
    fun syncFromRepository() {
        val content = _state.value.feed as? UiState.Content ?: return
        viewModelScope.launch {
            val updated = content.data.tips.mapNotNull { tip ->
                when (val result = repository.tip(tip.id)) {
                    is DataResult.Success -> result.data
                    is DataResult.Failure -> if (result.error == RovaError.NotFound) null else tip
                }
            }
            updateFeed { it.copy(tips = updated) }
            if (updated.isEmpty() && content.data.nextCursor == null) _state.update { it.copy(feed = UiState.Empty) }
        }
    }

    /** A tip was posted from this screen: show it first without another request. */
    fun onTipPosted(tip: LocalAwarenessTip) {
        val state = _state.value
        if (state.selectedCategory != null || ((state.feed as? UiState.Content)?.data?.tips?.size ?: 0) >= 5) {
            _state.update { it.copy(notice = TipNotice(TipNoticeKind.POSTED)) }
            load()
            return
        }
        _state.update { current ->
            val feed = (current.feed as? UiState.Content)?.data
            val tips = listOf(tip) + feed?.tips.orEmpty().filterNot { it.id == tip.id }
            current.copy(
                feed = UiState.Content(TipFeed(tips, feed?.nextCursor)),
                notice = TipNotice(TipNoticeKind.POSTED),
            )
        }
    }

    fun onNoticeShown() = _state.update { it.copy(notice = null) }

    fun onSignInHandled() = _state.update { it.copy(signInRequested = false) }

    private fun currentTip(id: EntityId): LocalAwarenessTip? =
        (_state.value.feed as? UiState.Content)?.data?.tips?.firstOrNull { it.id == id }

    private fun replaceTip(tip: LocalAwarenessTip) = updateFeed { feed ->
        feed.copy(tips = feed.tips.map { if (it.id == tip.id) tip else it })
    }

    private fun removeTip(id: EntityId) = updateFeed { feed -> feed.copy(tips = feed.tips.filterNot { it.id == id }) }

    private fun updateFeed(transform: (TipFeed) -> TipFeed) = _state.update { current ->
        val content = current.feed as? UiState.Content ?: return@update current
        current.copy(feed = content.copy(data = transform(content.data)))
    }

    /** Cached pages may hold tips past `valid_until`; those are dropped, never shown. */
    private fun List<LocalAwarenessTip>.live(now: Instant = Instant.now()): List<LocalAwarenessTip> =
        filter { it.validUntil.isAfter(now) }
}
