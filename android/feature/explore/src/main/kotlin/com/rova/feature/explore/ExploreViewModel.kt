package com.rova.feature.explore

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.cache.Sourced
import com.rova.core.data.repository.ExploreRepository
import com.rova.core.data.repository.HiddenGemsRepository
import com.rova.core.data.repository.RefreshPolicy
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.model.PlusFeature
import com.rova.core.entitlements.PlusGate
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationProvider
import com.rova.core.model.AreaSelection
import com.rova.core.model.Attribution
import com.rova.core.model.DestinationSummary
import com.rova.core.model.ExploreFeed
import com.rova.core.model.ExploreSection
import com.rova.core.model.Freshness
import com.rova.core.navigation.HiddenGemsRoute
import com.rova.core.navigation.PlusUpgradeRoute
import com.rova.core.navigation.RovaRoute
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
import java.math.BigDecimal
import java.math.RoundingMode
import java.time.Instant
import java.util.Optional
import javax.inject.Inject

/** Explore home content built from `GET /explore`. Only server sections that have items are kept. */
data class ExploreHome(
    val placeId: String?,
    val placeName: String?,
    /** True when the area is the demo build's labelled simulated location fix. */
    val simulatedLocation: Boolean,
    val sections: List<ExploreSection>,
)

/** What the Hidden Gems hero can do for this user (from [PlusGate]). */
enum class HeroAccess { CHECKING, GRANTED, LOCKED, OFFLINE_EXPIRED, UNKNOWN }

data class ExploreUiState(
    val feed: UiState<ExploreHome> = UiState.Loading,
    /** No area chosen and no permitted device location: ask the user, never assume one. */
    val areaRequired: Boolean = false,
    val isRefreshing: Boolean = false,
    /** Fetch time of the content on screen when it is a saved copy or a refresh failed; else null. */
    val savedAt: Instant? = null,
    val heroAccess: HeroAccess = HeroAccess.CHECKING,
    /** First Hidden Gem for entitled users only. Free users never get a name or photo (CC-14). */
    val featured: DestinationSummary? = null,
    /** Data sources of [featured] (the Hidden Gems page `attributions`, contract 0.6.0); empty uses the static credit. */
    val featuredAttributions: List<Attribution> = emptyList(),
)

@HiltViewModel
class ExploreViewModel @Inject constructor(
    private val explore: ExploreRepository,
    private val hiddenGems: HiddenGemsRepository,
    private val preferences: UserPreferencesRepository,
    private val location: LocationProvider,
    private val plusGate: PlusGate,
    private val demoControls: Optional<DemoControls>,
) : ViewModel() {

    private val _state = MutableStateFlow(ExploreUiState())
    val state: StateFlow<ExploreUiState> = _state.asStateFlow()

    private var resolvedArea: AreaSelection? = null
    private var loadJob: Job? = null
    private var loadToken = 0L
    private var featuredJob: Job? = null
    /** Area and load of the latest Hidden Gems request, so one load asks for it once. */
    private var featuredFor: Pair<AreaSelection, Long>? = null

    /** Area and fetch time of the content on screen. */
    private var shownArea: AreaSelection? = null
    private var shownFetchedAt: Instant? = null
    private var shownFromNetwork = false

    private var revalidateAt: Instant? = null
    private var autoRevalidate = true

    /** From `Retry-After`: blocks automatic loads only, never a user action. */
    private var retryNotBefore: Instant? = null

    internal var now: () -> Instant = Instant::now

    /** Why a load runs; fixes its cache policy, indicator and failure handling. */
    private enum class LoadTrigger(val policy: RefreshPolicy, val indicator: Boolean, val backgroundSafe: Boolean) {
        Selection(RefreshPolicy.IfStale, indicator = false, backgroundSafe = false),
        Retry(RefreshPolicy.Always, indicator = false, backgroundSafe = false),
        Pull(RefreshPolicy.Always, indicator = true, backgroundSafe = true),
        Reconnect(RefreshPolicy.Always, indicator = true, backgroundSafe = true),
        Start(RefreshPolicy.IfStale, indicator = false, backgroundSafe = true),
    }

    init {
        viewModelScope.launch {
            plusGate.access(PlusFeature.HIDDEN_GEMS).distinctUntilChanged().collect { access ->
                _state.update { it.copy(heroAccess = access.toHeroAccess()) }
                loadFeatured()
            }
        }
        viewModelScope.launch {
            preferences.areaSelection.distinctUntilChanged().collect { selection ->
                load(LoadTrigger.Selection, selection)
            }
        }
    }

    fun retry() = load(LoadTrigger.Retry)

    /** Pull to refresh. A second pull joins the refresh in flight. */
    fun onPull() {
        if (_state.value.isRefreshing) return
        load(LoadTrigger.Pull)
    }

    fun onReconnect() {
        if (_state.value.isRefreshing || loadJob?.isActive == true || isBackingOff()) return
        load(LoadTrigger.Reconnect)
    }

    /** The screen became visible: revalidate once if the content's server-given validity passed. No timer. */
    fun onStart() {
        if (loadJob?.isActive == true || isBackingOff()) return
        if (_state.value.feed !is UiState.Content || !autoRevalidate) return
        val due = revalidateAt ?: return
        if (now().isBefore(due)) return
        load(LoadTrigger.Start)
    }
    /** Hidden Gems hero tap: Plus users open the stack, everyone else gets the compact Plus popup. */
    fun heroTarget(): RovaRoute? = heroTarget(_state.value.heroAccess)

    private fun load(trigger: LoadTrigger, chosen: AreaSelection? = null) {
        val token = ++loadToken
        loadJob?.cancel()
        if (trigger != LoadTrigger.Start) autoRevalidate = true
        _state.update {
            val started = it.copy(isRefreshing = trigger.indicator)
            when (trigger) {
                // A new area: the saved time of the old content does not belong to it.
                LoadTrigger.Selection -> started.copy(feed = it.feed.loadingUnlessContent(), areaRequired = false, savedAt = null)
                LoadTrigger.Retry -> {
                    val feed = it.feed.loadingUnlessContent()
                    started.copy(feed = feed, areaRequired = false, savedAt = it.savedAt.takeIf { _ -> feed is UiState.Content })
                }
                else -> started
            }
        }
        loadJob = viewModelScope.launch {
            try {
                runLoad(trigger, chosen ?: preferences.areaSelection.first())
            } finally {
                // The only place the indicator stops; a superseded load leaves the newer one alone.
                if (token == loadToken) _state.update { it.copy(isRefreshing = false) }
            }
        }
    }

    private suspend fun runLoad(trigger: LoadTrigger, selection: AreaSelection) {
        // Background-safe: content of this selection that is on screen survives a failed refresh.
        val keepsContent = trigger.backgroundSafe && _state.value.feed.shownData() != null &&
            when (val shown = shownArea) {
                is AreaSelection.DeviceLocation -> selection == AreaSelection.None
                else -> shown == selection
            }
        val area = when (selection) {
            AreaSelection.None -> deviceArea()
            else -> selection
        }
        if (area == null) {
            if (keepsContent) {
                autoRevalidate = false
                _state.update { it.copy(savedAt = shownFetchedAt) }
            } else {
                resolvedArea = null
                _state.update {
                    it.copy(areaRequired = true, feed = UiState.Loading, featured = null, featuredAttributions = emptyList(), savedAt = null)
                }
            }
            return
        }
        resolvedArea = area
        val simulated = area is AreaSelection.DeviceLocation &&
            demoControls.map { it.simulatedLocationEnabled.value }.orElse(false)
        val token = loadToken
        var last: Sourced<ExploreFeed>? = null
        explore.observeExplore(area, trigger.policy).collect { sourced ->
            last = sourced
            when (val result = sourced.result) {
                is DataResult.Success -> show(area, result.data.toHome(simulated), result.freshness, sourced)
                is DataResult.Failure -> showFailure(result.error, keepsContent)
            }
        }
        val outcome = last ?: return
        val error = (outcome.result as? DataResult.Failure)?.error ?: outcome.refreshError
        if (error != null) {
            autoRevalidate = false
            val retryAfter = (error as? RovaError.RateLimited)?.retryAfterSeconds
            if (retryAfter != null) retryNotBefore = now().plusSeconds(retryAfter)
        } else if (!outcome.fromCache) {
            retryNotBefore = null
            // Loop guard: a response that is already due must not trigger another automatic request.
            if (revalidateAt?.isAfter(now()) != true) autoRevalidate = false
        }
        // A failed background refresh leaves the Hidden Gems hero as it is.
        if (error != null && keepsContent && !error.removesContent()) return
        // Access can be granted while this load runs; that already asked for this area.
        if (featuredFor != area to token) loadFeatured()
    }

    private fun show(area: AreaSelection, home: ExploreHome, freshness: Freshness, sourced: Sourced<ExploreFeed>) {
        revalidateAt = sourced.revalidateAt
        val onScreen = _state.value.feed.shownData()
        if (sourced.fromCache && onScreen != null && shownArea.isSameAreaAs(area)) {
            if (home == onScreen) return
            // A copy older than the network content on screen (its write failed) is not applied.
            val asOf = freshness.asOf
            val fetched = shownFetchedAt
            if (shownFromNetwork && asOf != null && fetched != null && asOf.isBefore(fetched)) return
        }
        val saved = sourced.fromCache || sourced.refreshError != null
        shownArea = area
        shownFromNetwork = !saved
        shownFetchedAt = if (saved) freshness.asOf else now()
        _state.update {
            it.copy(
                feed = UiState.Content(home, freshness),
                areaRequired = false,
                savedAt = if (saved) freshness.asOf else null,
            )
        }
    }

    private fun showFailure(error: RovaError, keepsContent: Boolean) {
        _state.update { current ->
            if (keepsContent && !error.removesContent() && error != RovaError.Offline) {
                current.copy(savedAt = shownFetchedAt)
            } else if (error is RovaError.Validation && error.code == LOCATION_REQUIRED) {
                current.copy(areaRequired = true, savedAt = null)
            } else {
                val feed = failureState(current.feed, error)
                current.copy(feed = feed, savedAt = current.savedAt.takeIf { feed.shownData() != null })
            }
        }
    }

    private fun isBackingOff(): Boolean = retryNotBefore?.let { now().isBefore(it) } == true
    private suspend fun deviceArea(): AreaSelection? =
        when (val fix = location.currentLocation()) {
            is LocationFix.Available -> AreaSelection.DeviceLocation(fix.coordinates, fix.accuracyMeters)
            else -> null
        }

    private fun loadFeatured() {
        featuredJob?.cancel()
        val area = resolvedArea
        if (_state.value.heroAccess != HeroAccess.GRANTED || area == null) {
            featuredFor = null
            _state.update { it.copy(featured = null, featuredAttributions = emptyList()) }
            return
        }
        val key = area to loadToken
        featuredFor = key
        featuredJob = viewModelScope.launch {
            val result = hiddenGems.hiddenGems(area)
            // A failed request does not count: the running load may try again when it ends.
            if (result !is DataResult.Success && featuredFor == key) featuredFor = null
            val page = (result as? DataResult.Success)?.data
            val first = page?.items?.firstOrNull()?.destination
            _state.update { it.copy(featured = first, featuredAttributions = if (first != null) page?.attributions.orEmpty() else emptyList()) }
        }
    }

    companion object {
        const val LOCATION_REQUIRED = "location_required"

        fun heroTarget(access: HeroAccess): RovaRoute? = when (access) {
            HeroAccess.GRANTED -> HiddenGemsRoute
            HeroAccess.LOCKED -> PlusUpgradeRoute(PlusFeature.HIDDEN_GEMS.name)
            // Checking: wait. Offline-expired / unknown: ask to go online, never a paywall.
            HeroAccess.CHECKING, HeroAccess.OFFLINE_EXPIRED, HeroAccess.UNKNOWN -> null
        }
    }
}

internal fun FeatureAccess.toHeroAccess(): HeroAccess = when (this) {
    FeatureAccess.Checking -> HeroAccess.CHECKING
    FeatureAccess.Granted -> HeroAccess.GRANTED
    // Signed-out users see the same compact popup; it offers sign-in (Plus needs an account).
    FeatureAccess.Locked, FeatureAccess.SignInRequired -> HeroAccess.LOCKED
    FeatureAccess.OfflineExpired -> HeroAccess.OFFLINE_EXPIRED
    is FeatureAccess.Unknown -> HeroAccess.UNKNOWN
}

internal fun ExploreFeed.toHome(simulatedLocation: Boolean): ExploreHome = ExploreHome(
    placeId = place?.id,
    placeName = place?.name ?: area?.name,
    simulatedLocation = simulatedLocation,
    sections = sections.filter { it.items.isNotEmpty() },
)

private fun <T> UiState<T>.shownData(): T? = when (this) {
    is UiState.Content -> data
    is UiState.Offline -> cached
    else -> null
}

/** Deleted or no longer authorized data is never kept on screen. */
private fun RovaError.removesContent(): Boolean =
    this == RovaError.NotFound || this is RovaError.Forbidden || this == RovaError.SessionExpired

/** Device areas match at the 3-decimal precision that discovery queries use, so GPS jitter is ignored. */
private fun AreaSelection?.isSameAreaAs(other: AreaSelection): Boolean =
    if (this is AreaSelection.DeviceLocation && other is AreaSelection.DeviceLocation) {
        coordinates.latitude.toQueryPrecision() == other.coordinates.latitude.toQueryPrecision() &&
            coordinates.longitude.toQueryPrecision() == other.coordinates.longitude.toQueryPrecision()
    } else {
        this == other
    }

private fun Double.toQueryPrecision(): BigDecimal = BigDecimal.valueOf(this).setScale(3, RoundingMode.HALF_UP)

private fun <T> UiState<T>.loadingUnlessContent(): UiState<T> = if (this is UiState.Content) this else UiState.Loading

private fun <T> failureState(previous: UiState<T>, error: RovaError): UiState<T> {
    val cached = (previous as? UiState.Content)?.data ?: (previous as? UiState.Offline)?.cached
    return if (error == RovaError.Offline) {
        UiState.Offline(cached, (previous as? UiState.Content)?.freshness ?: com.rova.core.model.Freshness.Unknown)
    } else {
        error.toUiState()
    }
}
