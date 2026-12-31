package com.rova.feature.offlinemaps

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.MapRegionRepository
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationPermissionController
import com.rova.core.location.LocationPermissionState
import com.rova.core.location.LocationProvider
import com.rova.core.maps.DownloadRequestResult
import com.rova.core.maps.InstalledPackage
import com.rova.core.maps.OfflineRegionManager
import com.rova.core.maps.manifest.OfflineManifestSource
import com.rova.core.model.Coordinates
import com.rova.core.model.EntityId
import com.rova.core.model.MapPackageKind
import com.rova.core.model.MapRegion
import com.rova.core.model.OfflinePackage
import com.rova.core.model.OfflinePackageState
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

/** One-shot outcomes shown as a banner; copy lives in strings.xml (A-COPY-09 interim copy). */
enum class OfflineNotice { ENQUEUED, ALREADY_PRESENT, LOW_STORAGE, MANIFEST_FAILED, SIGN_IN_REQUIRED, DOWNLOAD_FAILED }

// ---- Library (INV-OFF-01 / INV-OFF-06) and storage view -------------------------------------

data class LibraryState(
    val packages: UiState<List<OfflinePackage>> = UiState.Loading,
    /** Sum of package sizes (real bytes from the manifest, verified on install). */
    val usedBytes: Long = 0,
    val availableBytes: Long? = null,
    val pendingDelete: OfflinePackage? = null,
    val notice: OfflineNotice? = null,
)

@HiltViewModel
internal class OfflineLibraryViewModel @Inject constructor(
    private val manager: OfflineRegionManager,
    private val manifests: OfflineManifestSource,
) : ViewModel() {
    private val _state = MutableStateFlow(LibraryState())
    val state: StateFlow<LibraryState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            manager.observePackages().collect { list ->
                _state.update {
                    it.copy(
                        packages = if (list.isEmpty()) UiState.Empty else UiState.Content(list),
                        usedBytes = list.filter { p -> p.state.isInstalled() }.sumOf { p -> p.totalBytes },
                    )
                }
            }
        }
        viewModelScope.launch { _state.update { it.copy(availableBytes = manager.availableStorageBytes()) } }
    }

    suspend fun previewBounds(id: String) = manager.installedPackage(id)?.bounds

    fun requestDelete(pkg: OfflinePackage) = _state.update { it.copy(pendingDelete = pkg) }
    fun dismissDelete() = _state.update { it.copy(pendingDelete = null) }

    fun confirmDelete() {
        val pkg = _state.value.pendingDelete ?: return
        _state.update { it.copy(pendingDelete = null) }
        viewModelScope.launch {
            manager.delete(pkg.regionId)
            _state.update { it.copy(availableBytes = manager.availableStorageBytes()) }
        }
    }

    /** Fetches a fresh manifest (signed URLs) and downloads the newer version; the old one keeps rendering. */
    fun update(pkg: OfflinePackage) {
        viewModelScope.launch { _state.update { it.copy(notice = startDownload(manager, manifests, pkg.regionId)) } }
    }

    fun pause(pkg: OfflinePackage) {
        viewModelScope.launch { manager.pause(pkg.regionId) }
    }
    fun resume(pkg: OfflinePackage) {
        viewModelScope.launch { manager.resume(pkg.regionId) }
    }
    fun cancel(pkg: OfflinePackage) {
        viewModelScope.launch { manager.cancel(pkg.regionId) }
    }
    fun retry(pkg: OfflinePackage) {
        viewModelScope.launch { manager.retry(pkg.regionId) }
    }
    fun clearNotice() = _state.update { it.copy(notice = null) }
}

internal fun OfflinePackageState.isInstalled() =
    this == OfflinePackageState.INSTALLED || this == OfflinePackageState.UPDATE_AVAILABLE

internal fun OfflinePackageState.isActive() =
    this == OfflinePackageState.QUEUED || this == OfflinePackageState.DOWNLOADING || this == OfflinePackageState.VERIFYING

/** Manifest (signed-in user) then the WorkManager download. Never simulated. */
internal suspend fun startDownload(manager: OfflineRegionManager, manifests: OfflineManifestSource, regionId: EntityId): OfflineNotice =
    when (val manifest = manifests.fetchManifest(regionId)) {
        is DataResult.Failure -> OfflineNotice.MANIFEST_FAILED
        is DataResult.Success -> when (val result = manager.download(manifest.data)) {
            is DataResult.Failure -> OfflineNotice.DOWNLOAD_FAILED
            is DataResult.Success -> when (result.data) {
                DownloadRequestResult.Enqueued -> OfflineNotice.ENQUEUED
                DownloadRequestResult.AlreadyPresent -> OfflineNotice.ALREADY_PRESENT
                is DownloadRequestResult.InsufficientStorage -> OfflineNotice.LOW_STORAGE
            }
        }
    }

// ---- Region search (INV-OFF-02) --------------------------------------------------------------

data class SearchState(
    val query: String = "",
    /** Null while idle (no query). */
    val results: UiState<List<MapRegion>>? = null,
)

@OptIn(FlowPreview::class)
@HiltViewModel
internal class OfflineSearchViewModel @Inject constructor(
    private val regions: MapRegionRepository,
) : ViewModel() {
    private val query = MutableStateFlow("")
    private val _state = MutableStateFlow(SearchState())
    val state: StateFlow<SearchState> = _state.asStateFlow()

    init {
        // Name search only: this screen never asks for or reads the device location.
        viewModelScope.launch {
            query.debounce(DEBOUNCE_MILLIS).distinctUntilChanged().collect { q -> search(q) }
        }
    }

    fun onQueryChange(value: String) {
        _state.update { it.copy(query = value, results = if (value.isBlank()) null else UiState.Loading) }
        query.value = value.trim()
    }

    fun retry() {
        viewModelScope.launch { search(query.value) }
    }

    private suspend fun search(q: String) {
        if (q.isBlank()) {
            _state.update { it.copy(results = null) }
            return
        }
        val results = when (val page = regions.regions(q)) {
            is DataResult.Success -> if (page.data.items.isEmpty()) UiState.Empty else UiState.Content(page.data.items)
            is DataResult.Failure -> page.error.toUiState()
        }
        if (query.value == q) _state.update { it.copy(results = results) }
    }

    companion object {
        const val DEBOUNCE_MILLIS = 300L
    }
}

// ---- Region selection, download and progress (INV-OFF-03 / INV-OFF-04) -------------------------

data class RegionState(
    val coveringPackageId: String? = null,
    val region: UiState<MapRegion> = UiState.Loading,
    /** Running, paused, failed or installed package for this region (real bytes). */
    val pkg: OfflinePackage? = null,
    val signedIn: Boolean = false,
    val starting: Boolean = false,
    val notice: OfflineNotice? = null,
) {
    /** `PackageSummary.size_bytes` of the 2D package; null when the region has none (not downloadable). */
    val estimatedBytes: Long?
        get() = (region as? UiState.Content)?.data?.let { r ->
            r.packages.firstOrNull { it.kind == MapPackageKind.BASEMAP_2D }?.sizeBytes
        }
    val canDownload: Boolean
        get() = estimatedBytes != null && !starting && (pkg == null || pkg.state == OfflinePackageState.FAILED)
}

@HiltViewModel
internal class OfflineRegionViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val regions: MapRegionRepository,
    private val manager: OfflineRegionManager,
    private val manifests: OfflineManifestSource,
    private val session: SessionRepository,
) : ViewModel() {
    private val regionId: String? = savedStateHandle.get<String>("regionId")
    private val _state = MutableStateFlow(RegionState())
    val state: StateFlow<RegionState> = _state.asStateFlow()

    init {
        load()
        viewModelScope.launch {
            session.state.collect { s -> _state.update { it.copy(signedIn = s is SessionState.SignedIn) } }
        }
        regionId?.let { id ->
            viewModelScope.launch { manager.observePackage(id).collect { p -> _state.update { it.copy(pkg = p) } } }
        }
    }

    fun load() {
        val id = regionId
        if (id == null) {
            // Selecting on the map without a region (A-INV-17) is not built: send the user to search.
            _state.update { it.copy(region = UiState.Empty) }
            return
        }
        _state.update { it.copy(region = UiState.Loading) }
        viewModelScope.launch {
            val region = when (val r = regions.region(id)) {
                is DataResult.Success -> UiState.Content(r.data)
                is DataResult.Failure -> r.error.toUiState()
            }
            _state.update { it.copy(region = region) }
            // A wider installed package can supply real tiles before the selected region is downloaded.
            if (region is UiState.Content) {
                val target = region.data.bounds
                val covering = manager.observePackages().first().firstOrNull { candidate ->
                    if (candidate.regionId == id || !candidate.state.isInstalled()) return@firstOrNull false
                    val b = manager.installedPackage(candidate.regionId)?.bounds ?: return@firstOrNull false
                    b.south <= target.south && b.north >= target.north && b.west <= target.west && b.east >= target.east
                }
                _state.update { it.copy(coveringPackageId = covering?.regionId) }
            }
        }
    }

    fun download() {
        val id = regionId ?: return
        if (!_state.value.signedIn) {
            _state.update { it.copy(notice = OfflineNotice.SIGN_IN_REQUIRED) }
            return
        }
        if (!_state.value.canDownload) return // duplicate prevention: one request per region at a time
        _state.update { it.copy(starting = true) }
        viewModelScope.launch {
            // A FAILED row is retried with a fresh manifest (new signed URLs); verified bytes are kept.
            val notice = startDownload(manager, manifests, id)
            _state.update { it.copy(starting = false, notice = notice) }
        }
    }

    fun pause() {
        val id = regionId ?: return
        viewModelScope.launch { manager.pause(id) }
    }
    fun resume() {
        val id = regionId ?: return
        viewModelScope.launch { manager.resume(id) }
    }
    fun cancel() {
        val id = regionId ?: return
        viewModelScope.launch { manager.cancel(id) }
    }
    fun retry() {
        val id = regionId ?: return
        viewModelScope.launch { manager.retry(id) }
    }
    fun clearNotice() = _state.update { it.copy(notice = null) }
}

// ---- Offline viewer ---------------------------------------------------------------------------

sealed interface ViewerContent {
    data object Loading : ViewerContent
    data class Ready(val pkg: InstalledPackage) : ViewerContent

    /** Not installed, or its verified files are gone (honest error, no online fallback). */
    data object Missing : ViewerContent
}

data class ViewerState(
    val regionName: String = "",
    val regionId: String = "",
    val content: ViewerContent = ViewerContent.Loading,
    val locationPermitted: Boolean = false,
    val userLocation: Coordinates? = null,
    val accuracyMeters: Float? = null,
)

@HiltViewModel
internal class OfflineViewerViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val manager: OfflineRegionManager,
    private val permission: LocationPermissionController,
    @com.rova.core.location.DeviceLocation private val location: LocationProvider,
) : ViewModel() {
    private val regionId: String = savedStateHandle.get<String>("regionId").orEmpty()
    private val _state = MutableStateFlow(ViewerState(regionId = regionId))
    val state: StateFlow<ViewerState> = _state.asStateFlow()
    @Inject lateinit var plusGate: com.rova.core.entitlements.PlusGate
    private var updates: Job? = null
    /** GPS runs only while the viewer is resumed and location is granted. */
    private var resumed = false

    init {
        viewModelScope.launch {
            val installed = if (regionId.isEmpty()) null else manager.installedPackage(regionId)
            _state.update { it.copy(content = installed?.let { p -> ViewerContent.Ready(p) } ?: ViewerContent.Missing) }
            if (installed != null) manager.observePackage(regionId).collect { pkg ->
                _state.update { it.copy(regionName = pkg?.regionName.orEmpty()) }
            }
        }
        viewModelScope.launch {
            permission.state.collect { p ->
                val granted = p is LocationPermissionState.Granted
                _state.update { it.copy(locationPermitted = granted, userLocation = if (granted) it.userLocation else null) }
                if (!granted) stopUpdates() else if (resumed) startUpdates()
            }
        }
    }

    fun onResume() {
        resumed = true
        if (_state.value.locationPermitted) startUpdates()
    }

    /** The last known dot stays on screen; a new fix arrives after [onResume]. */
    fun onPause() {
        resumed = false
        stopUpdates()
    }

    /** Device GNSS works without network; the dot is shown only with a granted permission. */
    private fun startUpdates() {
        if (updates?.isActive == true) return
        updates = viewModelScope.launch {
            location.locationUpdates().collect { fix ->
                if (fix is LocationFix.Available) {
                    _state.update { it.copy(userLocation = fix.coordinates, accuracyMeters = fix.accuracyMeters) }
                } else _state.update { it.copy(userLocation = null, accuracyMeters = null) }
            }
        }
    }

    private fun stopUpdates() {
        updates?.cancel()
        updates = null
    }

    fun refreshPermission() = permission.refresh()
}
