package com.rova.feature.hiddengems

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.HiddenGemsRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.entitlements.PlusGate
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationProvider
import com.rova.core.model.AreaSelection
import com.rova.core.model.HiddenGem
import com.rova.core.model.PlusFeature
import com.rova.core.ui.toUiState
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

/** The area to search: the chosen manual area, else the permitted device location; null when neither. */
fun interface GemsAreaSource {
    suspend fun current(): AreaSelection?
}

internal class DefaultGemsAreaSource @Inject constructor(
    private val preferences: UserPreferencesRepository,
    private val location: LocationProvider,
) : GemsAreaSource {
    override suspend fun current(): AreaSelection? = when (val selection = preferences.areaSelection.first()) {
        AreaSelection.None -> (location.currentLocation() as? LocationFix.Available)?.let {
            AreaSelection.DeviceLocation(it.coordinates, it.accuracyMeters)
        }
        else -> selection
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class HiddenGemsModule {
    @Binds
    abstract fun bindAreaSource(impl: DefaultGemsAreaSource): GemsAreaSource
}

data class HiddenGemsUiState(
    val gems: UiState<List<HiddenGem>> = UiState.Loading,
    val nextCursor: String? = null,
    val loadingMore: Boolean = false,
    /** Not entitled (gate Locked, or the server answered `403 plus_required`). Content stays empty. */
    val locked: Boolean = false,
    /** One-shot: open `PlusUpgradeRoute("HIDDEN_GEMS")`. */
    val promptUpgrade: Boolean = false,
    /** No manual area and no permitted location. */
    val areaRequired: Boolean = false,
    /** Name of the manual area for the location row; null means "near your current location". */
    val manualAreaName: String? = null,
)

/**
 * HiddenGemsRoute (INV-HG-01). Content loads only when `PlusGate` grants HIDDEN_GEMS; the server
 * still enforces it (`403 plus_required` re-locks and refreshes entitlements). Cached gems are
 * never shown to a user whose entitlement has ended.
 */
@HiltViewModel
class HiddenGemsViewModel @Inject constructor(
    private val gate: PlusGate,
    private val repository: HiddenGemsRepository,
    private val areaSource: GemsAreaSource,
) : ViewModel() {
    private val _state = MutableStateFlow(HiddenGemsUiState())
    val state: StateFlow<HiddenGemsUiState> = _state.asStateFlow()
    private var area: AreaSelection? = null
    private var loadJob: Job? = null

    init {
        viewModelScope.launch {
            gate.access(PlusFeature.HIDDEN_GEMS).distinctUntilChanged().collect(::onAccess)
        }
    }

    private fun onAccess(access: FeatureAccess) {
        when (access) {
            FeatureAccess.Checking -> _state.update { it.copy(gems = UiState.Loading) }
            FeatureAccess.Granted -> {
                _state.update { it.copy(locked = false) }
                if (_state.value.gems !is UiState.Content) load()
            }
            FeatureAccess.Locked -> lock()
            FeatureAccess.SignInRequired -> _state.update { it.copy(gems = UiState.SessionExpired, nextCursor = null) }
            FeatureAccess.OfflineExpired -> _state.update { it.copy(gems = UiState.Offline(null), nextCursor = null) }
            is FeatureAccess.Unknown -> _state.update { it.copy(gems = UiState.Error(RovaError.Unknown(null)), nextCursor = null) }
        }
    }

    private fun lock() {
        loadJob?.cancel()
        _state.update { it.copy(locked = true, promptUpgrade = !it.locked, gems = UiState.Empty, nextCursor = null) }
    }

    fun onUpgradePromptShown() = _state.update { it.copy(promptUpgrade = false) }

    fun load() {
        if (_state.value.locked) return
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            _state.update { it.copy(gems = UiState.Loading, areaRequired = false) }
            val resolved = areaSource.current()
            area = resolved
            if (resolved == null) {
                _state.update { it.copy(areaRequired = true, gems = UiState.Empty) }
                return@launch
            }
            val manualName = (resolved as? AreaSelection.Manual)?.area?.name
            when (val result = repository.hiddenGems(resolved)) {
                is DataResult.Success -> _state.update {
                    it.copy(
                        gems = if (result.data.items.isEmpty()) UiState.Empty else UiState.Content(result.data.items, result.freshness),
                        nextCursor = result.data.nextCursor,
                        manualAreaName = manualName,
                    )
                }
                is DataResult.Failure -> onFailure(result.error)
            }
        }
    }

    fun loadMore() {
        val current = _state.value
        val cursor = current.nextCursor ?: return
        val loaded = (current.gems as? UiState.Content)?.data ?: return
        val selected = area ?: return
        if (current.loadingMore || current.locked) return
        _state.update { it.copy(loadingMore = true) }
        viewModelScope.launch {
            when (val result = repository.hiddenGems(selected, cursor)) {
                is DataResult.Success -> _state.update {
                    val merged = (loaded + result.data.items).distinctBy { gem -> gem.id }
                    it.copy(gems = UiState.Content(merged, result.freshness), nextCursor = result.data.nextCursor, loadingMore = false)
                }
                is DataResult.Failure -> {
                    _state.update { it.copy(loadingMore = false) }
                    if (result.error.isPlusRequired()) onFailure(result.error)
                }
            }
        }
    }

    private suspend fun onFailure(error: RovaError) {
        if (error.isPlusRequired()) {
            lock()
            // The server says the entitlement ended: re-read it so every Plus screen re-locks.
            gate.refresh()
            return
        }
        _state.update { it.copy(gems = error.toUiState(), nextCursor = null) }
    }
}

internal fun RovaError.isPlusRequired(): Boolean = this is RovaError.Forbidden && (code == null || code == PLUS_REQUIRED)

internal const val PLUS_REQUIRED = "plus_required"
