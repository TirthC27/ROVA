package com.rova.feature.footprints

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.data.repository.FootprintRepository
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationProvider
import com.rova.core.model.AreaSelection
import com.rova.core.model.CommunityFootprint
import com.rova.core.model.CommunityFootprintSort
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.DestinationSummary
import com.rova.core.model.EntityId
import com.rova.core.model.ExperienceTag
import com.rova.core.model.Footprint
import com.rova.core.model.FootprintDraft
import com.rova.core.model.FootprintUpdate
import com.rova.core.model.PointsLedgerEntry
import com.rova.core.model.ReactionCounts
import com.rova.core.model.ReactionKind
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.Instant
import java.util.Optional
import java.util.UUID
import javax.inject.Inject

/** One-off snackbar messages; [serverText] is the contract message when one exists. */
enum class FpNoticeKind {
    OFFLINE, REACTION_FAILED, OWN_FOOTPRINT, REMOVED, SAVED_VERIFIED, SAVED_UNVERIFIED, NOT_VERIFIED,
    SAVE_FAILED, DELETED, DELETE_FAILED, UPDATED, CONSENT_FAILED, RATE_LIMITED,
}

data class FpNotice(val kind: FpNoticeKind, val serverText: String? = null)

internal object FpCodes {
    const val LOCATION_REQUIRED = "location_required"
    const val LOCATION_NOT_VERIFIED = "location_not_verified"
    const val CONSENT_REQUIRED = "consent_required"
    const val CANNOT_REACT_OWN = "cannot_react_own"
    const val PENDING_POLICY_VERSION = "pending-b13"
}

internal fun RovaError.code(): String? = when (this) {
    is RovaError.Validation -> code
    is RovaError.Forbidden -> code
    is RovaError.Server -> code
    else -> null
}

internal fun RovaError.serverMessage(): String? = when (this) {
    is RovaError.Validation -> message
    is RovaError.Forbidden -> message
    else -> null
}

internal fun RovaError.toNotice(fallback: FpNoticeKind): FpNotice = when {
    this == RovaError.Offline -> FpNotice(FpNoticeKind.OFFLINE)
    this == RovaError.NotFound -> FpNotice(FpNoticeKind.REMOVED)
    this is RovaError.RateLimited -> FpNotice(FpNoticeKind.RATE_LIMITED)
    code() == FpCodes.CANNOT_REACT_OWN -> FpNotice(FpNoticeKind.OWN_FOOTPRINT)
    code() == FpCodes.LOCATION_NOT_VERIFIED -> FpNotice(FpNoticeKind.NOT_VERIFIED, serverMessage())
    else -> FpNotice(fallback, serverMessage())
}

/** Optimistic counts for toggling [kind]. */
internal fun CommunityFootprint.toggled(kind: ReactionKind): CommunityFootprint {
    val on = kind !in myReactions
    val delta = if (on) 1 else -1
    return copy(
        myReactions = if (on) myReactions + kind else myReactions - kind,
        sameExperienceCount = if (kind == ReactionKind.SAME_EXPERIENCE) (sameExperienceCount + delta).coerceAtLeast(0) else sameExperienceCount,
        helpfulCount = if (kind == ReactionKind.HELPFUL) (helpfulCount + delta).coerceAtLeast(0) else helpfulCount,
    )
}

internal fun CommunityFootprint.with(counts: ReactionCounts) =
    copy(sameExperienceCount = counts.sameExperienceCount, helpfulCount = counts.helpfulCount, myReactions = counts.myReactions)

data class FootprintList<T>(val items: List<T>, val nextCursor: String?, val loadingMore: Boolean = false, val loadMoreFailed: Boolean = false)

data class CommunityFootprintsUiState(
    val sort: CommunityFootprintSort = CommunityFootprintSort.RECENT,
    val areaName: String? = null,
    val usingDeviceLocation: Boolean = false,
    val simulatedLocation: Boolean = false,
    val areaRequired: Boolean = false,
    val feed: UiState<FootprintList<CommunityFootprint>> = UiState.Loading,
    val signedIn: Boolean = false,
    /** Server `points_balance`; null when signed out or not loaded. Never a client value. */
    val pointsBalance: Int? = null,
    val loadingPoints: Boolean = false,
    val reacting: Set<EntityId> = emptySet(),
    val notice: FpNotice? = null,
    val signInRequested: Boolean = false,
)

/** Shared optimistic reaction toggle used by the feed and the detail screen. */
internal suspend fun FootprintRepository.toggleReaction(item: CommunityFootprint, kind: ReactionKind): DataResult<ReactionCounts> =
    if (kind in item.myReactions) removeReaction(item.id, kind) else react(item.id, kind)

/**
 * INV-FP-01 `GET /footprints/community` (anonymous). Sort tabs map to the contract enum. Area:
 * saved area, else the current fix; without either the screen asks and sends no request.
 */
@HiltViewModel
class CommunityFootprintsViewModel @Inject constructor(
    private val footprints: FootprintRepository,
    private val preferences: UserPreferencesRepository,
    private val location: LocationProvider,
    private val session: SessionRepository,
    private val demoControls: Optional<DemoControls>,
) : ViewModel() {
    private val _state = MutableStateFlow(CommunityFootprintsUiState())
    val state: StateFlow<CommunityFootprintsUiState> = _state.asStateFlow()
    private var area: AreaSelection = AreaSelection.None
    private var loadJob: Job? = null

    init {
        viewModelScope.launch {
            session.state.collect { s ->
                val signedIn = s is SessionState.SignedIn
                _state.update { it.copy(signedIn = signedIn, pointsBalance = if (signedIn) it.pointsBalance else null) }
                if (signedIn) loadBalance()
            }
        }
        viewModelScope.launch { preferences.areaSelection.distinctUntilChanged().collect { applyArea(it) } }
    }

    private suspend fun loadBalance() {
        _state.update { it.copy(loadingPoints = true) }
        val result = footprints.wallet()
        _state.update { state ->
            state.copy(loadingPoints = false, pointsBalance = (result as? DataResult.Success)?.data?.balance?.takeIf { state.signedIn })
        }
    }

    private suspend fun applyArea(selection: AreaSelection) {
        val resolved = if (selection == AreaSelection.None) {
            (location.currentLocation() as? LocationFix.Available)?.let { AreaSelection.DeviceLocation(it.coordinates, it.accuracyMeters) }
        } else {
            selection
        }
        if (resolved == null) {
            area = AreaSelection.None
            _state.update { it.copy(areaRequired = true) }
            return
        }
        area = resolved
        _state.update {
            it.copy(
                areaRequired = false,
                areaName = (resolved as? AreaSelection.Manual)?.area?.name,
                usingDeviceLocation = resolved is AreaSelection.DeviceLocation,
                simulatedLocation = resolved is AreaSelection.DeviceLocation && demoControls.map { c -> c.simulatedLocationEnabled.value }.orElse(false),
            )
        }
        load()
    }

    fun selectSort(sort: CommunityFootprintSort) {
        if (sort == _state.value.sort) return
        _state.update { it.copy(sort = sort) }
        load()
    }

    fun retry() {
        if (area == AreaSelection.None) viewModelScope.launch { applyArea(preferences.areaSelection.first()) } else load()
    }

    private fun load() {
        if (area == AreaSelection.None) return
        loadJob?.cancel()
        val selection = area
        val sort = _state.value.sort
        loadJob = viewModelScope.launch {
            _state.update { it.copy(feed = UiState.Loading) }
            val result = footprints.community(selection, sort = sort)
            _state.update { current ->
                when (result) {
                    is DataResult.Success -> current.copy(
                        feed = if (result.data.items.isEmpty()) UiState.Empty else UiState.Content(FootprintList(result.data.items, result.data.nextCursor), result.freshness),
                    )
                    is DataResult.Failure -> if (result.error.code() == FpCodes.LOCATION_REQUIRED) current.copy(areaRequired = true) else current.copy(feed = result.error.toUiState())
                }
            }
        }
    }

    fun loadMore() {
        val content = _state.value.feed as? UiState.Content ?: return
        val cursor = content.data.nextCursor ?: return
        if (content.data.loadingMore) return
        updateFeed { it.copy(loadingMore = true, loadMoreFailed = false) }
        val selection = area
        val sort = _state.value.sort
        viewModelScope.launch {
            when (val result = footprints.community(selection, cursor = cursor, sort = sort)) {
                is DataResult.Success -> updateFeed { list ->
                    val known = list.items.mapTo(HashSet()) { it.id }
                    list.copy(items = list.items + result.data.items.filterNot { it.id in known }, nextCursor = result.data.nextCursor, loadingMore = false)
                }
                is DataResult.Failure -> updateFeed { it.copy(loadingMore = false, loadMoreFailed = true) }
            }
        }
    }

    fun react(item: CommunityFootprint, kind: ReactionKind) {
        if (!_state.value.signedIn) {
            _state.update { it.copy(signInRequested = true) }
            return
        }
        if (item.id in _state.value.reacting) return
        val current = currentItem(item.id) ?: item
        replace(current.toggled(kind))
        _state.update { it.copy(reacting = it.reacting + item.id) }
        viewModelScope.launch {
            val result = footprints.toggleReaction(current, kind)
            _state.update { it.copy(reacting = it.reacting - item.id) }
            when (result) {
                is DataResult.Success -> currentItem(item.id)?.let { replace(it.with(result.data)) }
                is DataResult.Failure -> {
                    replace(current)
                    if (result.error == RovaError.SessionExpired) {
                        _state.update { it.copy(signInRequested = true) }
                    } else {
                        _state.update { it.copy(notice = result.error.toNotice(FpNoticeKind.REACTION_FAILED)) }
                    }
                }
            }
        }
    }

    /** After the detail screen: re-read reaction counts from the repository's loaded pages. */
    fun syncFromRepository() {
        if (_state.value.signedIn && !_state.value.loadingPoints) viewModelScope.launch { loadBalance() }
        val content = _state.value.feed as? UiState.Content ?: return
        viewModelScope.launch {
            val updated = content.data.items.mapNotNull { item ->
                when (val r = footprints.communityFootprint(item.id)) {
                    is DataResult.Success -> r.data
                    is DataResult.Failure -> if (r.error == RovaError.NotFound) null else item
                }
            }
            updateFeed { it.copy(items = updated) }
        }
    }

    fun onNoticeShown() = _state.update { it.copy(notice = null) }

    fun onSignInHandled() = _state.update { it.copy(signInRequested = false) }

    private fun currentItem(id: EntityId) = (_state.value.feed as? UiState.Content)?.data?.items?.firstOrNull { it.id == id }

    private fun replace(item: CommunityFootprint) = updateFeed { list -> list.copy(items = list.items.map { if (it.id == item.id) item else it }) }

    private fun updateFeed(transform: (FootprintList<CommunityFootprint>) -> FootprintList<CommunityFootprint>) = _state.update { current ->
        val content = current.feed as? UiState.Content ?: return@update current
        current.copy(feed = content.copy(data = transform(content.data)))
    }
}

data class FootprintDetailUiState(
    val item: UiState<CommunityFootprint> = UiState.Loading,
    val signedIn: Boolean = false,
    val reacting: Boolean = false,
    val notice: FpNotice? = null,
    val signInRequested: Boolean = false,
)

/** INV-FP-03. From loaded community pages only (CC-22); a cold deep link shows not found. */
@HiltViewModel
class CommunityFootprintDetailViewModel @Inject constructor(
    private val footprints: FootprintRepository,
    private val session: SessionRepository,
    savedStateHandle: SavedStateHandle,
) : ViewModel() {
    private val footprintId: String = savedStateHandle.get<String>("footprintId").orEmpty()
    private val _state = MutableStateFlow(FootprintDetailUiState())
    val state: StateFlow<FootprintDetailUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch { session.state.collect { s -> _state.update { it.copy(signedIn = s is SessionState.SignedIn) } } }
        load()
    }

    fun load() {
        viewModelScope.launch {
            val result = footprints.communityFootprint(footprintId)
            _state.update {
                it.copy(item = if (result is DataResult.Success) UiState.Content(result.data) else (result as DataResult.Failure).error.toUiState())
            }
        }
    }

    fun react(kind: ReactionKind) {
        val current = (_state.value.item as? UiState.Content)?.data ?: return
        if (!_state.value.signedIn) {
            _state.update { it.copy(signInRequested = true) }
            return
        }
        if (_state.value.reacting) return
        _state.update { it.copy(item = UiState.Content(current.toggled(kind)), reacting = true) }
        viewModelScope.launch {
            val result = footprints.toggleReaction(current, kind)
            _state.update { s ->
                when (result) {
                    is DataResult.Success -> s.copy(item = UiState.Content(current.with(result.data)), reacting = false)
                    is DataResult.Failure -> s.copy(
                        item = UiState.Content(current),
                        reacting = false,
                        signInRequested = result.error == RovaError.SessionExpired,
                        notice = if (result.error == RovaError.SessionExpired) null else result.error.toNotice(FpNoticeKind.REACTION_FAILED),
                    )
                }
            }
        }
    }

    fun onNoticeShown() = _state.update { it.copy(notice = null) }

    fun onSignInHandled() = _state.update { it.copy(signInRequested = false) }
}

enum class FixProblem { PERMISSION, SERVICES_OFF, UNAVAILABLE, LOW_ACCURACY }

data class LeaveFootprintUiState(
    val destination: UiState<DestinationSummary> = UiState.Loading,
    /** Nearest places when the route had no destination (first is preselected). */
    val choices: List<DestinationSummary> = emptyList(),
    val tags: Set<ExperienceTag> = emptySet(),
    val review: String = "",
    val stickerId: String? = null,
    val photoUploadId: String? = null,
    val share: Boolean = false,
    val signedIn: Boolean = false,
    val consentGranted: Boolean = false,
    val consentPrompt: Boolean = false,
    val consentSaving: Boolean = false,
    val submitting: Boolean = false,
    val fixProblem: FixProblem? = null,
    val error: FpNotice? = null,
    val simulatedLocation: Boolean = false,
    /** Event: the server saved the footprint. */
    val saved: Footprint? = null,
)

/**
 * INV-FP-02 `POST /footprints`. Verification is server-side: the current fix (≤ 200 m accuracy)
 * is sent with `observed_at`; an unverified footprint is saved private with no points, and sharing
 * an unverified one returns `422 location_not_verified`, shown as sent. Sharing needs the
 * `community_sharing` consent, asked when the toggle is switched on.
 */
@HiltViewModel
class LeaveFootprintViewModel @Inject constructor(
    private val footprints: FootprintRepository,
    private val destinations: DestinationRepository,
    private val profiles: ProfileRepository,
    private val location: LocationProvider,
    private val session: SessionRepository,
    private val demoControls: Optional<DemoControls>,
    savedStateHandle: SavedStateHandle,
) : ViewModel() {
    private val destinationId: String? = savedStateHandle.get<String>("destinationId")?.takeIf { it.isNotBlank() }
    private val _state = MutableStateFlow(LeaveFootprintUiState())
    val state: StateFlow<LeaveFootprintUiState> = _state.asStateFlow()
    private var idempotencyKey: String? = null

    init {
        viewModelScope.launch { session.state.collect { s -> _state.update { it.copy(signedIn = s is SessionState.SignedIn) } } }
        viewModelScope.launch {
            profiles.observeProfile().collect { p ->
                _state.update { it.copy(consentGranted = p?.consent(ConsentPurpose.COMMUNITY_SHARING)?.granted == true) }
            }
        }
        loadDestination()
    }

    fun loadDestination() {
        viewModelScope.launch {
            _state.update { it.copy(destination = UiState.Loading) }
            if (destinationId != null) {
                val result = destinations.refresh(destinationId)
                _state.update {
                    it.copy(
                        destination = when (result) {
                            is DataResult.Success -> UiState.Content(result.data.let { d -> DestinationSummary(d.id, d.name, d.regionName, d.location, d.photos.firstOrNull(), d.crowd, null, null) })
                            is DataResult.Failure -> result.error.toUiState()
                        },
                    )
                }
                return@launch
            }
            val fix = location.currentLocation()
            if (fix !is LocationFix.Available) {
                _state.update { it.copy(destination = UiState.PermissionDenied(permanently = false), fixProblem = fix.problem()) }
                return@launch
            }
            when (val result = destinations.nearby(fix.coordinates, radiusMeters = NEARBY_RADIUS_M)) {
                is DataResult.Success -> _state.update {
                    val items = result.data.items.take(MAX_CHOICES)
                    it.copy(choices = items, destination = items.firstOrNull()?.let { d -> UiState.Content(d) } ?: UiState.Empty)
                }
                is DataResult.Failure -> _state.update { it.copy(destination = result.error.toUiState()) }
            }
        }
    }

    fun choose(destination: DestinationSummary) = edit { it.copy(destination = UiState.Content(destination)) }

    /** Multi-select; the contract has six tags, all of which may be chosen. */
    fun toggleTag(tag: ExperienceTag) = edit {
        val next = if (tag in it.tags) it.tags - tag else if (it.tags.size < MAX_TAGS) it.tags + tag else it.tags
        it.copy(tags = next)
    }

    fun onMedia(sticker: String?, photo: String?) = edit {
        it.copy(stickerId = sticker, photoUploadId = photo)
    }

    fun onReview(value: String) = edit { it.copy(review = value.take(REVIEW_MAX)) }

    fun setShare(share: Boolean) {
        if (share && !_state.value.consentGranted) {
            _state.update { it.copy(consentPrompt = true) }
            return
        }
        edit { it.copy(share = share) }
    }

    fun dismissConsent() = _state.update { it.copy(consentPrompt = false) }

    fun grantConsent() {
        if (_state.value.consentSaving) return
        _state.update { it.copy(consentSaving = true) }
        viewModelScope.launch {
            val result = profiles.setConsent(ConsentPurpose.COMMUNITY_SHARING, true, FpCodes.PENDING_POLICY_VERSION)
            _state.update {
                when (result) {
                    is DataResult.Success -> it.copy(consentSaving = false, consentPrompt = false, consentGranted = true, share = true)
                    is DataResult.Failure -> it.copy(consentSaving = false, consentPrompt = false, error = result.error.toNotice(FpNoticeKind.CONSENT_FAILED))
                }
            }
        }
    }

    private fun edit(transform: (LeaveFootprintUiState) -> LeaveFootprintUiState) {
        idempotencyKey = null
        _state.update { transform(it).copy(error = null, fixProblem = null) }
    }

    fun submit() {
        val s = _state.value
        val destination = (s.destination as? UiState.Content)?.data ?: return
        if (s.submitting || !s.signedIn) return
        _state.update { it.copy(submitting = true, error = null, fixProblem = null) }
        viewModelScope.launch {
            val fix = location.currentLocation()
            val accuracy = (fix as? LocationFix.Available)?.accuracyMeters
            if (fix !is LocationFix.Available || accuracy == null || accuracy <= 0f || accuracy > MAX_ACCURACY_M) {
                _state.update { it.copy(submitting = false, fixProblem = if (fix is LocationFix.Available) FixProblem.LOW_ACCURACY else fix.problem()) }
                return@launch
            }
            val draft = FootprintDraft(
                destinationId = destination.id,
                currentLocation = fix.coordinates,
                accuracyMeters = accuracy.toDouble(),
                observedAt = Instant.ofEpochMilli(fix.timeMillis).takeIf { fix.timeMillis > 0 } ?: Instant.now(),
                experienceTags = s.tags,
                stickerId = s.stickerId,
                photoUploadId = s.photoUploadId,
                review = s.review.trim().ifEmpty { null },
                shareWithCommunity = s.share,
            )
            val key = idempotencyKey ?: UUID.randomUUID().toString().also { idempotencyKey = it }
            val simulated = demoControls.map { it.simulatedLocationEnabled.value }.orElse(false)
            when (val result = footprints.create(draft, key)) {
                is DataResult.Success -> {
                    idempotencyKey = null
                    _state.update { it.copy(submitting = false, saved = result.data, simulatedLocation = simulated) }
                }
                is DataResult.Failure -> _state.update {
                    when {
                        result.error == RovaError.SessionExpired -> it.copy(submitting = false, signedIn = false)
                        result.error.code() == FpCodes.CONSENT_REQUIRED -> it.copy(submitting = false, consentGranted = false, share = false, consentPrompt = true)
                        else -> it.copy(submitting = false, simulatedLocation = simulated, error = result.error.toNotice(FpNoticeKind.SAVE_FAILED))
                    }
                }
            }
        }
    }

    fun onSavedHandled() = _state.update { it.copy(saved = null) }

    internal companion object {
        const val MAX_TAGS = 6
        const val REVIEW_MAX = 100
        const val MAX_ACCURACY_M = 200f
        const val NEARBY_RADIUS_M = 2_000
        const val MAX_CHOICES = 5
    }
}

private fun LocationFix.problem(): FixProblem = when (this) {
    LocationFix.PermissionMissing -> FixProblem.PERMISSION
    LocationFix.ServicesDisabled -> FixProblem.SERVICES_OFF
    LocationFix.Unavailable -> FixProblem.UNAVAILABLE
    is LocationFix.Available -> FixProblem.LOW_ACCURACY
}

data class MyFootprintsUiState(
    val list: UiState<FootprintList<Footprint>> = UiState.Loading,
    val editing: Footprint? = null,
    val busy: Boolean = false,
    val notice: FpNotice? = null,
)

/** INV-PRF-03 My Footprints: `GET /footprints`, `PATCH` (tags, review, sharing) and `DELETE`. */
@HiltViewModel
class MyFootprintsViewModel @Inject constructor(
    private val footprints: FootprintRepository,
) : ViewModel() {
    private val _state = MutableStateFlow(MyFootprintsUiState())
    val state: StateFlow<MyFootprintsUiState> = _state.asStateFlow()

    init { load() }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(list = UiState.Loading) }
            val result = footprints.mine()
            _state.update {
                it.copy(
                    list = when (result) {
                        is DataResult.Success -> if (result.data.items.isEmpty()) UiState.Empty else UiState.Content(FootprintList(result.data.items, result.data.nextCursor), result.freshness)
                        is DataResult.Failure -> result.error.toUiState()
                    },
                )
            }
        }
    }

    fun loadMore() {
        val content = _state.value.list as? UiState.Content ?: return
        val cursor = content.data.nextCursor ?: return
        if (content.data.loadingMore) return
        update { it.copy(loadingMore = true, loadMoreFailed = false) }
        viewModelScope.launch {
            when (val result = footprints.mine(cursor)) {
                is DataResult.Success -> update { l ->
                    val known = l.items.mapTo(HashSet()) { it.id }
                    l.copy(items = l.items + result.data.items.filterNot { it.id in known }, nextCursor = result.data.nextCursor, loadingMore = false)
                }
                is DataResult.Failure -> update { it.copy(loadingMore = false, loadMoreFailed = true) }
            }
        }
    }

    fun startEdit(item: Footprint) = _state.update { it.copy(editing = item) }

    fun cancelEdit() = _state.update { it.copy(editing = null) }

    fun saveEdit(item: Footprint, tags: Set<ExperienceTag>, review: String, share: Boolean) {
        if (_state.value.busy) return
        val trimmed = review.trim()
        val change = FootprintUpdate(
            experienceTags = tags.takeIf { it != item.experienceTags },
            review = trimmed.takeIf { it.isNotEmpty() && it != item.review },
            clearReview = trimmed.isEmpty() && item.review != null,
            shareWithCommunity = share.takeIf { it != (item.visibility == com.rova.core.model.FootprintVisibility.COMMUNITY) },
        )
        _state.update { it.copy(busy = true) }
        viewModelScope.launch {
            val result = footprints.update(item.id, change)
            when (result) {
                is DataResult.Success -> {
                    update { l -> l.copy(items = l.items.map { if (it.id == item.id) result.data else it }) }
                    _state.update { it.copy(busy = false, editing = null, notice = FpNotice(FpNoticeKind.UPDATED)) }
                }
                is DataResult.Failure -> _state.update { it.copy(busy = false, notice = result.error.toNotice(FpNoticeKind.SAVE_FAILED)) }
            }
        }
    }

    fun delete(item: Footprint) {
        if (_state.value.busy) return
        _state.update { it.copy(busy = true) }
        viewModelScope.launch {
            when (val result = footprints.delete(item.id)) {
                is DataResult.Success -> {
                    update { l -> l.copy(items = l.items.filterNot { it.id == item.id }) }
                    _state.update { s ->
                        val empty = (s.list as? UiState.Content)?.data?.let { it.items.isEmpty() && it.nextCursor == null } == true
                        s.copy(busy = false, editing = null, list = if (empty) UiState.Empty else s.list, notice = FpNotice(FpNoticeKind.DELETED))
                    }
                }
                is DataResult.Failure -> _state.update { it.copy(busy = false, notice = result.error.toNotice(FpNoticeKind.DELETE_FAILED)) }
            }
        }
    }

    fun onNoticeShown() = _state.update { it.copy(notice = null) }

    private fun update(transform: (FootprintList<Footprint>) -> FootprintList<Footprint>) = _state.update { s ->
        val content = s.list as? UiState.Content ?: return@update s
        s.copy(list = content.copy(data = transform(content.data)))
    }
}

data class WalletContent(
    val balance: Int,
    val entries: List<PointsLedgerEntry>,
    val nextCursor: String?,
    val note: String?,
    val loadingMore: Boolean = false,
    val loadMoreFailed: Boolean = false,
)

/** INV-FP-04 `GET /creators/rewards`: balance and ledger exactly as the server reports them. */
@HiltViewModel
class PointsWalletViewModel @Inject constructor(
    private val footprints: FootprintRepository,
) : ViewModel() {
    private val _state = MutableStateFlow<UiState<WalletContent>>(UiState.Loading)
    val state: StateFlow<UiState<WalletContent>> = _state.asStateFlow()

    init { load() }

    fun load() {
        viewModelScope.launch {
            _state.value = UiState.Loading
            _state.value = when (val result = footprints.wallet()) {
                is DataResult.Success -> UiState.Content(
                    WalletContent(result.data.balance, result.data.history, result.data.nextCursor, result.data.note),
                    result.freshness,
                )
                is DataResult.Failure -> result.error.toUiState()
            }
        }
    }

    fun loadMore() {
        val content = _state.value as? UiState.Content ?: return
        val cursor = content.data.nextCursor ?: return
        if (content.data.loadingMore) return
        _state.value = content.copy(data = content.data.copy(loadingMore = true, loadMoreFailed = false))
        viewModelScope.launch {
            val result = footprints.wallet(cursor)
            val latest = _state.value as? UiState.Content ?: return@launch
            _state.value = when (result) {
                is DataResult.Success -> {
                    val known = latest.data.entries.mapTo(HashSet()) { it.id }
                    latest.copy(
                        data = latest.data.copy(
                            entries = latest.data.entries + result.data.history.filterNot { it.id in known },
                            nextCursor = result.data.nextCursor,
                            loadingMore = false,
                        ),
                    )
                }
                is DataResult.Failure -> latest.copy(data = latest.data.copy(loadingMore = false, loadMoreFailed = true))
            }
        }
    }
}
