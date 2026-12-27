package com.rova.feature.quietnearby

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.CrowdRepository
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.entitlements.PlusGate
import com.rova.core.model.CommunityBand
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdForecast
import com.rova.core.model.EntityId
import com.rova.core.model.PlusFeature
import com.rova.core.model.PredictionDay
import com.rova.core.navigation.PlusUpgradeRoute
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

/** Free, current-condition part of the sheet (the place row). */
data class InsightsPlace(
    val name: String,
    val crowd: CrowdCondition?,
    /** `opening_hours.timezone` when known; prediction windows are formatted in it (CC-11). */
    val timezone: String?,
    /** Participating ROVA users; null renders nothing. */
    val community: CommunityBand? = null,
)

/** The Plus-only forecast slot. Locked users see a compact prompt, never a full-screen paywall. */
sealed interface ForecastState {
    data object Checking : ForecastState
    /** Not entitled (gate says so, or the server answered `403 plus_required`). */
    data object Locked : ForecastState
    /** Plus could not be confirmed offline: ask to go online, no paywall. */
    data object OfflineExpired : ForecastState
    data object AccessUnknown : ForecastState
    data object Loading : ForecastState
    data class Available(val forecast: CrowdForecast) : ForecastState
    /** `status = unavailable`, with the server reason (for example `insufficient_history`). */
    data class Unavailable(val reason: String?) : ForecastState
    data object Offline : ForecastState
    data object SessionExpired : ForecastState
    data class Failed(val error: RovaError) : ForecastState
}

data class CrowdInsightsUiState(
    val place: UiState<InsightsPlace> = UiState.Loading,
    val day: PredictionDay = PredictionDay.TODAY,
    val forecast: ForecastState = ForecastState.Checking,
)

@HiltViewModel
class CrowdInsightsViewModel @Inject constructor(
    private val savedStateHandle: SavedStateHandle,
    private val destinations: DestinationRepository,
    private val crowd: CrowdRepository,
    private val plusGate: PlusGate,
) : ViewModel() {

    val destinationId: EntityId = checkNotNull(savedStateHandle.get<String>("destinationId")) { "destinationId missing" }

    private val _state = MutableStateFlow(
        CrowdInsightsUiState(day = savedStateHandle.get<String>(KEY_DAY)?.let { name -> PredictionDay.entries.firstOrNull { it.name == name } } ?: PredictionDay.TODAY),
    )
    val state: StateFlow<CrowdInsightsUiState> = _state.asStateFlow()

    private var access: FeatureAccess = FeatureAccess.Checking

    /** Set after a server `403 plus_required`: the server outranks a stale client-side Granted. */
    private var serverDenied = false
    private var forecastJob: Job? = null
    private var placeJob: Job? = null

    /** Newest `/crowds/conditions` value and community band; kept until the place row exists. */
    private var latestCrowd: CrowdCondition? = null
    private var community: CommunityBand? = null

    init {
        loadPlace()
        loadCrowd()
        viewModelScope.launch {
            plusGate.access(PlusFeature.CROWD_PREDICTIONS).distinctUntilChanged().collect { next ->
                access = next
                applyAccess()
            }
        }
    }

    fun selectDay(day: PredictionDay) {
        if (day == _state.value.day) return
        savedStateHandle[KEY_DAY] = day.name
        _state.update { it.copy(day = day) }
        applyAccess()
    }

    fun retry() {
        serverDenied = false
        if (_state.value.place !is UiState.Content) loadPlace()
        applyAccess()
    }

    /** Where the locked prompt leads. */
    fun upgradeRoute(): PlusUpgradeRoute = PlusUpgradeRoute(PlusFeature.CROWD_PREDICTIONS.name)

    private fun loadPlace() {
        placeJob?.cancel()
        placeJob = viewModelScope.launch {
            destinations.observeDestination(destinationId).collect { result ->
                when (result) {
                    is DataResult.Success -> {
                        val d = result.data
                        _state.update { current ->
                            current.copy(
                                place = UiState.Content(
                                    InsightsPlace(d.name, latestCrowd ?: d.crowd, d.openingHours.timezone, community),
                                    result.freshness,
                                ),
                            )
                        }
                    }
                    is DataResult.Failure -> _state.update { current ->
                        if (current.place is UiState.Content) current else current.copy(place = result.error.toUiState())
                    }
                }
            }
        }
    }

    /**
     * Shows the cached value at once, then asks once for this destination (`fetch=demand`). This runs
     * once per sheet instance; a failed request keeps what is on screen.
     */
    private fun loadCrowd() {
        viewModelScope.launch {
            (crowd.conditions(listOf(destinationId)) as? DataResult.Success)?.data?.get(destinationId)?.let(::showCrowd)
            (crowd.requestCondition(destinationId) as? DataResult.Success)?.data?.let(::showCrowd)
        }
        viewModelScope.launch {
            community = (crowd.communityPresence(destinationId) as? DataResult.Success)?.data ?: return@launch
            updatePlace { it.copy(community = community) }
        }
    }

    private fun showCrowd(condition: CrowdCondition) {
        latestCrowd = condition
        updatePlace { it.copy(crowd = condition) }
    }

    private fun updatePlace(change: (InsightsPlace) -> InsightsPlace) {
        _state.update { s ->
            val place = (s.place as? UiState.Content) ?: return@update s
            s.copy(place = place.copy(data = change(place.data)))
        }
    }

    private fun applyAccess() {
        forecastJob?.cancel()
        val slot = when (access) {
            FeatureAccess.Checking -> ForecastState.Checking
            // Plus needs an account; the compact Plus popup offers sign-in.
            FeatureAccess.Locked, FeatureAccess.SignInRequired -> ForecastState.Locked
            FeatureAccess.OfflineExpired -> ForecastState.OfflineExpired
            is FeatureAccess.Unknown -> ForecastState.AccessUnknown
            FeatureAccess.Granted -> if (serverDenied) ForecastState.Locked else null
        }
        if (slot != null) {
            _state.update { it.copy(forecast = slot) }
            return
        }
        val day = _state.value.day
        _state.update { it.copy(forecast = ForecastState.Loading) }
        forecastJob = viewModelScope.launch {
            val next = when (val result = crowd.forecast(destinationId, day)) {
                is DataResult.Success -> if (result.data.available) {
                    ForecastState.Available(result.data)
                } else {
                    ForecastState.Unavailable(result.data.unavailableReason)
                }
                is DataResult.Failure -> when (val error = result.error) {
                    is RovaError.Forbidden -> if (error.code == PLUS_REQUIRED) {
                        serverDenied = true
                        // Let the gate catch up with the server; the slot stays locked meanwhile.
                        viewModelScope.launch { plusGate.refresh() }
                        ForecastState.Locked
                    } else {
                        ForecastState.Failed(error)
                    }
                    RovaError.Offline -> ForecastState.Offline
                    RovaError.SessionExpired -> ForecastState.SessionExpired
                    else -> ForecastState.Failed(error)
                }
            }
            _state.update { if (it.day == day) it.copy(forecast = next) else it }
        }
    }

    companion object {
        const val PLUS_REQUIRED = "plus_required"
        private const val KEY_DAY = "crowd_insights_day"
    }
}
