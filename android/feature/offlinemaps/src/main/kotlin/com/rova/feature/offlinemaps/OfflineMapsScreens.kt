package com.rova.feature.offlinemaps

import android.text.format.Formatter
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaCompactDialog
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaStatusBanner
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.maps.DownloadProgress
import com.rova.core.maps.MapCamera
import com.rova.core.maps.MapSource
import com.rova.core.maps.RovaMapContent
import com.rova.core.maps.ui.RovaMap
import com.rova.core.model.GeoBounds
import com.rova.core.model.MapRegion
import com.rova.core.model.OfflinePackage
import com.rova.core.model.OfflinePackageState
import com.rova.core.ui.MainTabHeader
import com.rova.core.ui.UiStateContent

@Composable
private fun bytes(value: Long): String = Formatter.formatShortFileSize(LocalContext.current, value)

@Composable
private fun noticeText(notice: OfflineNotice): String = stringResource(
    when (notice) {
        OfflineNotice.ENQUEUED -> R.string.offline_notice_enqueued
        OfflineNotice.ALREADY_PRESENT -> R.string.offline_notice_already_present
        OfflineNotice.LOW_STORAGE -> R.string.offline_notice_low_storage
        OfflineNotice.MANIFEST_FAILED -> R.string.offline_notice_manifest_failed
        OfflineNotice.SIGN_IN_REQUIRED -> R.string.offline_notice_sign_in
        OfflineNotice.DOWNLOAD_FAILED -> R.string.offline_notice_download_failed
    },
)

@Composable
private fun stateText(pkg: OfflinePackage): String = when (pkg.state) {
    OfflinePackageState.QUEUED -> stringResource(R.string.offline_state_queued)
    OfflinePackageState.DOWNLOADING -> stringResource(R.string.offline_state_downloading)
    OfflinePackageState.VERIFYING -> stringResource(R.string.offline_state_verifying)
    OfflinePackageState.PAUSED -> stringResource(R.string.offline_state_paused)
    OfflinePackageState.INSTALLED -> stringResource(R.string.offline_state_installed)
    OfflinePackageState.UPDATE_AVAILABLE -> stringResource(R.string.offline_state_update)
    OfflinePackageState.FAILED -> stringResource(R.string.offline_state_failed, pkg.failureReason ?: "")
}

// ---- Library ----------------------------------------------------------------------------------

@Composable
internal fun OfflineLibraryRouteScreen(
    onNotifications: () -> Unit,
    onProfile: () -> Unit,
    onDownloadMap: () -> Unit,
    onOpen: (String) -> Unit,
    onStorage: () -> Unit,
    viewModel: OfflineLibraryViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            MainTabHeader(onNotifications = onNotifications, onProfile = onProfile)
            Text(
                stringResource(R.string.offline_title),
                style = MaterialTheme.typography.headlineMedium,
                modifier = Modifier.padding(horizontal = 18.dp, vertical = 8.dp),
            )
            RovaPrimaryButton(
                text = stringResource(R.string.offline_download_a_map),
                onClick = onDownloadMap,
                leadingIcon = Icons.Filled.Search,
                modifier = Modifier.padding(horizontal = 18.dp).fillMaxWidth(),
            )
            state.notice?.let { RovaStatusBanner(text = noticeText(it), kind = StateViewKind.ERROR) }
            PackageList(state, viewModel, onOpen, Modifier.weight(1f), emptyTitle = stringResource(R.string.offline_empty_title))
            if (state.packages is UiState.Content) {
                RovaSecondaryButton(
                    text = stringResource(R.string.offline_storage_used, bytes(state.usedBytes)),
                    onClick = onStorage,
                    modifier = Modifier.padding(18.dp),
                )
            }
        }
    }
    DeleteDialog(state, viewModel)
}

@Composable
internal fun OfflineStorageRouteScreen(onBack: () -> Unit, onOpen: (String) -> Unit, viewModel: OfflineLibraryViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(title = stringResource(R.string.offline_storage_title), onBack = onBack)
            Text(stringResource(R.string.offline_storage_used, bytes(state.usedBytes)), modifier = Modifier.padding(horizontal = 18.dp))
            state.availableBytes?.let {
                Text(stringResource(R.string.offline_storage_free, bytes(it)), modifier = Modifier.padding(horizontal = 18.dp))
            }
            PackageList(state, viewModel, onOpen, Modifier.weight(1f), emptyTitle = stringResource(R.string.offline_empty_title))
        }
    }
    DeleteDialog(state, viewModel)
}

@Composable
private fun DeleteDialog(state: LibraryState, viewModel: OfflineLibraryViewModel) {
    val pkg = state.pendingDelete ?: return
    RovaCompactDialog(
        title = stringResource(R.string.offline_delete_title, pkg.regionName),
        onDismiss = viewModel::dismissDelete,
        confirmLabel = stringResource(R.string.offline_delete_confirm),
        onConfirm = viewModel::confirmDelete,
        dismissLabel = stringResource(R.string.offline_cancel),
    ) { Text(stringResource(R.string.offline_delete_body, bytes(pkg.totalBytes))) }
}

@Composable
private fun PackageList(
    state: LibraryState,
    viewModel: OfflineLibraryViewModel,
    onOpen: (String) -> Unit,
    modifier: Modifier,
    emptyTitle: String,
) {
    UiStateContent(
        state = state.packages,
        modifier = modifier,
        emptyTitle = emptyTitle,
        emptyMessage = stringResource(R.string.offline_empty_body),
    ) { packages ->
        LazyColumn(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            items(packages, key = { it.regionId }) { pkg -> PackageCard(pkg, viewModel, onOpen) }
        }
    }
}

@Composable
private fun PackageCard(pkg: OfflinePackage, viewModel: OfflineLibraryViewModel, onOpen: (String) -> Unit) {
    RovaCard(
        modifier = Modifier.padding(horizontal = 18.dp).fillMaxWidth(),
        onClick = if (pkg.state.isInstalled()) ({ onOpen(pkg.regionId) }) else null,
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(pkg.regionName, style = MaterialTheme.typography.titleMedium)
            Text(stringResource(R.string.offline_package_meta, bytes(pkg.totalBytes), pkg.version))
            Text(stateText(pkg), style = MaterialTheme.typography.bodySmall)
            if (pkg.state.isActive() || pkg.state == OfflinePackageState.PAUSED) {
                ProgressBlock(DownloadProgress(pkg.regionId, pkg.bytesDownloaded, pkg.totalBytes))
            }
            if (pkg.attribution.isNotBlank()) Text(pkg.attribution, style = MaterialTheme.typography.labelSmall)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                when {
                    pkg.state.isInstalled() -> {
                        RovaPrimaryButton(stringResource(R.string.offline_open_map), onClick = { onOpen(pkg.regionId) })
                        if (pkg.state == OfflinePackageState.UPDATE_AVAILABLE) {
                            RovaSecondaryButton(stringResource(R.string.offline_update), onClick = { viewModel.update(pkg) })
                        }
                        RovaSecondaryButton(stringResource(R.string.offline_delete), onClick = { viewModel.requestDelete(pkg) })
                    }
                    pkg.state == OfflinePackageState.PAUSED -> {
                        RovaPrimaryButton(stringResource(R.string.offline_resume), onClick = { viewModel.resume(pkg) })
                        RovaSecondaryButton(stringResource(R.string.offline_cancel), onClick = { viewModel.cancel(pkg) })
                    }
                    pkg.state == OfflinePackageState.FAILED -> {
                        RovaPrimaryButton(stringResource(R.string.offline_retry), onClick = { viewModel.retry(pkg) })
                        RovaSecondaryButton(stringResource(R.string.offline_cancel), onClick = { viewModel.cancel(pkg) })
                    }
                    else -> {
                        RovaPrimaryButton(stringResource(R.string.offline_pause), onClick = { viewModel.pause(pkg) })
                        RovaSecondaryButton(stringResource(R.string.offline_cancel), onClick = { viewModel.cancel(pkg) })
                    }
                }
            }
        }
    }
}

@Composable
private fun ProgressBlock(progress: DownloadProgress) {
    val percent = (progress.fraction * 100).toInt()
    Text(stringResource(R.string.offline_progress, percent, bytes(progress.bytesDownloaded), bytes(progress.totalBytes)))
    LinearProgressIndicator(progress = { progress.fraction }, modifier = Modifier.fillMaxWidth())
}

// ---- Search -----------------------------------------------------------------------------------

@Composable
internal fun OfflineSearchRouteScreen(onBack: () -> Unit, onRegion: (String) -> Unit, viewModel: OfflineSearchViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(title = stringResource(R.string.offline_search_title), onBack = onBack)
            OutlinedTextField(
                value = state.query,
                onValueChange = viewModel::onQueryChange,
                singleLine = true,
                leadingIcon = { Icon(Icons.Filled.Search, contentDescription = null) },
                trailingIcon = {
                    if (state.query.isNotEmpty()) {
                        IconButton(onClick = { viewModel.onQueryChange("") }) {
                            Icon(Icons.Filled.Close, contentDescription = stringResource(R.string.offline_search_clear))
                        }
                    }
                },
                placeholder = { Text(stringResource(R.string.offline_search_hint)) },
                modifier = Modifier.padding(horizontal = 18.dp).fillMaxWidth(),
            )
            val results = state.results
            if (results == null) {
                Text(stringResource(R.string.offline_search_idle), modifier = Modifier.padding(18.dp))
            } else {
                UiStateContent(
                    state = results,
                    modifier = Modifier.weight(1f),
                    onRetry = { viewModel.retry() },
                    emptyTitle = stringResource(R.string.offline_search_none),
                ) { regions ->
                    LazyColumn(Modifier.fillMaxSize()) {
                        item {
                            Text(stringResource(R.string.offline_search_results, regions.size), modifier = Modifier.padding(horizontal = 22.dp, vertical = 8.dp))
                        }
                        items(regions, key = { it.id }) { region -> RegionRow(region) { onRegion(region.id) } }
                    }
                }
            }
        }
    }
}

@Composable
private fun RegionRow(region: MapRegion, onClick: () -> Unit) {
    Column(
        Modifier.fillMaxWidth().heightIn(min = 52.dp).clickable(onClick = onClick).padding(horizontal = 22.dp, vertical = 8.dp),
    ) {
        Text(region.name, style = MaterialTheme.typography.titleSmall)
        val size = region.packages.firstOrNull { it.kind == com.rova.core.model.MapPackageKind.BASEMAP_2D }?.sizeBytes
        Text(
            if (size != null) stringResource(R.string.offline_region_size_line, bytes(size)) else stringResource(R.string.offline_region_no_package),
            style = MaterialTheme.typography.bodySmall,
        )
    }
}

// ---- Region selection + download progress -----------------------------------------------------

/** Rectangle from `bounds`, used only when the region has no boundary geometry (contract: show a rectangle). */
internal fun boundsPolygon(b: GeoBounds): String =
    """{"type":"Polygon","coordinates":[[[${b.west},${b.south}],[${b.east},${b.south}],[${b.east},${b.north}],[${b.west},${b.north}],[${b.west},${b.south}]]]}"""

@Composable
internal fun OfflineRegionRouteScreen(
    onBack: () -> Unit,
    onSignIn: () -> Unit,
    onSearch: () -> Unit,
    onOpen: (String) -> Unit,
    viewModel: OfflineRegionViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(title = stringResource(R.string.offline_select_area), onBack = onBack)
            UiStateContent(
                state = state.region,
                modifier = Modifier.weight(1f),
                onRetry = viewModel::load,
                emptyTitle = stringResource(R.string.offline_select_area),
                emptyMessage = stringResource(R.string.offline_select_area_body),
            ) { region ->
                Column(Modifier.fillMaxSize()) {
                    RovaMap(
                        content = RovaMapContent(
                            source = MapSource.ConfiguredOnline,
                            regionOutlineGeoJson = region.boundaryGeoJson ?: boundsPolygon(region.bounds),
                        ),
                        camera = MapCamera.Fit(region.bounds),
                        modifier = Modifier.fillMaxWidth().weight(1f),
                        contentDescription = stringResource(R.string.offline_region_map_cd, region.name),
                    )
                    region.boundaryAttribution?.let { Text(it, style = MaterialTheme.typography.labelSmall, modifier = Modifier.padding(horizontal = 18.dp)) }
                    RegionPanel(region, state, viewModel, onSignIn, onOpen)
                }
            }
            if (state.region is UiState.Empty) {
                RovaPrimaryButton(stringResource(R.string.offline_download_a_map), onClick = onSearch, modifier = Modifier.padding(18.dp))
            }
        }
    }
}

@Composable
private fun RegionPanel(region: MapRegion, state: RegionState, viewModel: OfflineRegionViewModel, onSignIn: () -> Unit, onOpen: (String) -> Unit) {
    Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(region.name, style = MaterialTheme.typography.titleLarge)
        if (region.boundaryGeoJson == null) Text(stringResource(R.string.offline_bounds_only), style = MaterialTheme.typography.bodySmall)
        state.notice?.let { notice ->
            RovaStatusBanner(text = noticeText(notice), kind = StateViewKind.ERROR)
            if (notice == OfflineNotice.SIGN_IN_REQUIRED) RovaPrimaryButton(stringResource(R.string.offline_sign_in), onClick = onSignIn)
        }
        val pkg = state.pkg
        when {
            pkg != null && pkg.state.isInstalled() -> {
                Text(stateText(pkg))
                RovaPrimaryButton(stringResource(R.string.offline_open_map), onClick = { onOpen(pkg.regionId) })
            }
            pkg != null && pkg.state != OfflinePackageState.FAILED -> {
                Text(stateText(pkg))
                ProgressBlock(DownloadProgress(pkg.regionId, pkg.bytesDownloaded, pkg.totalBytes))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (pkg.state == OfflinePackageState.PAUSED) {
                        RovaPrimaryButton(stringResource(R.string.offline_resume), onClick = { viewModel.resume() })
                    } else {
                        RovaPrimaryButton(stringResource(R.string.offline_pause), onClick = { viewModel.pause() })
                    }
                    RovaSecondaryButton(stringResource(R.string.offline_cancel), onClick = { viewModel.cancel() })
                }
            }
            else -> {
                if (pkg?.state == OfflinePackageState.FAILED) Text(stateText(pkg))
                val size = state.estimatedBytes
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    Box(Modifier.weight(1f)) {
                        Column {
                            Text(stringResource(R.string.offline_estimated_size), style = MaterialTheme.typography.bodySmall)
                            Text(
                                if (size != null) bytes(size) else stringResource(R.string.offline_region_no_package),
                                style = MaterialTheme.typography.titleLarge,
                            )
                        }
                    }
                    RovaPrimaryButton(
                        text = stringResource(if (pkg?.state == OfflinePackageState.FAILED) R.string.offline_retry else R.string.offline_download),
                        onClick = if (pkg?.state == OfflinePackageState.FAILED) ({ viewModel.retry() }) else viewModel::download,
                        enabled = state.canDownload,
                    )
                }
            }
        }
    }
}

// ---- Viewer -----------------------------------------------------------------------------------

@Composable
internal fun OfflineViewerRouteScreen(onBack: () -> Unit, onDownload: (String) -> Unit, viewModel: OfflineViewerViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(title = stringResource(R.string.offline_viewer_title), onBack = onBack)
            when (val content = state.content) {
                ViewerContent.Loading -> RovaStateView(StateViewKind.LOADING)
                ViewerContent.Missing -> RovaStateView(
                    kind = StateViewKind.ERROR,
                    title = stringResource(R.string.offline_viewer_missing_title),
                    message = stringResource(R.string.offline_viewer_missing_body),
                    actionLabel = stringResource(R.string.offline_download),
                    onAction = { onDownload(state.regionId) },
                )
                is ViewerContent.Ready -> {
                    RovaMap(
                        content = RovaMapContent(
                            source = MapSource.OfflinePackageSource(content.pkg.regionId),
                            showUserLocation = state.locationPermitted,
                            userLocation = state.userLocation,
                            userLocationAccuracyMeters = state.accuracyMeters,
                        ),
                        camera = content.pkg.bounds?.let { MapCamera.Fit(it) },
                        modifier = Modifier.fillMaxWidth().weight(1f),
                        contentDescription = stringResource(R.string.offline_viewer_title),
                    )
                    Text(
                        stringResource(R.string.offline_viewer_no_routing),
                        style = MaterialTheme.typography.labelSmall,
                        modifier = Modifier.padding(horizontal = 18.dp, vertical = 6.dp),
                    )
                }
            }
        }
    }
}
