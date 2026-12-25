package com.rova.feature.explore

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.ExploreRepository
import com.rova.core.data.repository.HiddenGemsRepository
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
    private var featuredJob: Job? = null

    init {
        viewModelScope.launch {
            plusGate.access(PlusFeature.HIDDEN_GEMS).distinctUntilChanged().collect { access ->
                _state.update { it.copy(heroAccess = access.toHeroAccess()) }
                loadFeatured()
            }
        }
        viewModelScope.launch {
            preferences.areaSelection.distinctUntilChanged().collect { selection ->
                load(selection, refreshing = false)
            }
        }
    }

    fun retry() {
        viewModelScope.launch { load(preferences.areaSelection.first(), refreshing = false) }
    }

    fun refresh() {
        viewModelScope.launch { load(preferences.areaSelection.first(), refreshing = true) }
    }

    /** Hidden Gems hero tap: Plus users open the stack, everyone else gets the compact Plus popup. */
    fun heroTarget(): RovaRoute? = heroTarget(_state.value.heroAccess)

    private fun load(selection: AreaSelection, refreshing: Boolean) {
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            _state.update {
                if (refreshing) it.copy(isRefreshing = true) else it.copy(feed = it.feed.loadingUnlessContent(), areaRequired = false)
            }
            val area = when (selection) {
                AreaSelection.None -> deviceArea()
                else -> selection
            }
            if (area == null) {
                resolvedArea = null
                _state.update { it.copy(areaRequired = true, isRefreshing = false, feed = UiState.Loading, featured = null, featuredAttributions = emptyList()) }
                return@launch
            }
            resolvedArea = area
            val simulated = area is AreaSelection.DeviceLocation &&
                demoControls.map { it.simulatedLocationEnabled.value }.orElse(false)
            when (val result = explore.explore(area)) {
                is DataResult.Success -> _state.update {
                    it.copy(
                        feed = UiState.Content(result.data.toHome(simulated), result.freshness),
                        areaRequired = false,
                        isRefreshing = false,
                    )
                }
                is DataResult.Failure -> _state.update { current ->
                    val error = result.error
                    if (error is RovaError.Validation && error.code == LOCATION_REQUIRED) {
                        current.copy(areaRequired = true, isRefreshing = false)
                    } else {
                        current.copy(feed = failureState(current.feed, error), isRefreshing = false)
                    }
                }
            }
            loadFeatured()
        }
    }

    private suspend fun deviceArea(): AreaSelection? =
        when (val fix = location.currentLocation()) {
            is LocationFix.Available -> AreaSelection.DeviceLocation(fix.coordinates, fix.accuracyMeters)
            else -> null
        }

    private fun loadFeatured() {
        featuredJob?.cancel()
        val area = resolvedArea
        if (_state.value.heroAccess != HeroAccess.GRANTED || area == null) {
            _state.update { it.copy(featured = null, featuredAttributions = emptyList()) }
            return
        }
        featuredJob = viewModelScope.launch {
            val page = (hiddenGems.hiddenGems(area) as? DataResult.Success)?.data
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

private fun <T> UiState<T>.loadingUnlessContent(): UiState<T> = if (this is UiState.Content) this else UiState.Loading

private fun <T> failureState(previous: UiState<T>, error: RovaError): UiState<T> {
    val cached = (previous as? UiState.Content)?.data ?: (previous as? UiState.Offline)?.cached
    return if (error == RovaError.Offline) {
        UiState.Offline(cached, (previous as? UiState.Content)?.freshness ?: com.rova.core.model.Freshness.Unknown)
    } else {
        error.toUiState()
    }
}
