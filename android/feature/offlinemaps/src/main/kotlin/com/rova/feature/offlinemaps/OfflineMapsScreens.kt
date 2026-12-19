package com.rova.feature.offlinemaps

import com.rova.core.designsystem.component.RovaArtwork
import androidx.compose.runtime.produceState
import androidx.compose.material.icons.outlined.Place
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.ui.graphics.Color
import android.text.format.Formatter
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.outlined.Map
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Storage
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import com.rova.core.designsystem.theme.RovaTheme
import androidx.compose.material3.IconButton
import androidx.compose.material3.CircularProgressIndicator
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
    RovaBackground(illustrated = true) {
        Column(Modifier.fillMaxSize()) {
            MainTabHeader(onProfile = onProfile)
            LibraryTitle()
            SearchPill(text = stringResource(R.string.offline_search_hint), onClick = onDownloadMap)
            state.notice?.takeUnless { it == OfflineNotice.ENQUEUED }?.let { RovaStatusBanner(text = noticeText(it), kind = StateViewKind.ERROR) }
            if (state.packages is UiState.Empty) {
                EmptyLibrary(onDownloadMap)
            } else {
                PackageList(
                    state,
                    viewModel,
                    onOpen,
                    Modifier.weight(1f),
                    emptyTitle = stringResource(R.string.offline_empty_title),
                    footer = { StorageChip(bytes(state.usedBytes), onStorage) },
                )
            }
        }
    }
    DeleteDialog(state, viewModel)
}

/** Reference: bold "Offline Maps" with a short hand-drawn underline in the accent colour. */
@Composable
private fun LibraryTitle() {
    val accent = RovaTheme.colors.primary
    Column(Modifier.padding(start = 22.dp, end = 22.dp, top = 12.dp, bottom = 16.dp)) {
        Text(
            stringResource(R.string.offline_title),
            style = RovaTheme.typography.display,
            color = RovaTheme.colors.textPrimary,
            modifier = Modifier.semantics { heading() },
        )
        Canvas(Modifier.padding(top = 6.dp).size(width = 44.dp, height = 8.dp)) {
            val path = Path().apply {
                moveTo(0f, size.height * 0.4f)
                cubicTo(size.width * 0.3f, size.height, size.width * 0.6f, size.height, size.width, size.height * 0.3f)
            }
            drawPath(path, accent, style = Stroke(width = 2.dp.toPx(), cap = StrokeCap.Round))
        }
    }
}

/** Search-field look (reference) that opens the region search screen. */
@Composable
private fun SearchPill(text: String, onClick: () -> Unit) {
    Row(
        Modifier
            .padding(horizontal = 22.dp)
            .fillMaxWidth()
            .heightIn(min = 48.dp)
            .background(RovaTheme.colors.surfaceCard, RovaTheme.shapes.pill)
            .clickable(role = Role.Button, onClick = onClick)
            .padding(horizontal = 20.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Icon(Icons.Outlined.Search, contentDescription = null, tint = RovaTheme.colors.textPrimary)
        Text(text, style = RovaTheme.typography.body, color = RovaTheme.colors.textSecondary)
    }
}

@Composable
private fun EmptyLibrary(onAddRegion: () -> Unit) {
    Column(Modifier.fillMaxSize().padding(horizontal = 12.dp, vertical = 18.dp)) {
        Column(
            Modifier.fillMaxWidth().aspectRatio(1.46f).clip(RovaTheme.shapes.organic)
                .background(RovaTheme.colors.surfaceCard).padding(vertical = 12.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            Box(Modifier.weight(1f), contentAlignment = Alignment.BottomCenter) {
                RovaArtwork(R.drawable.library_map, Modifier.size(104.dp).clip(RoundedCornerShape(32.dp)), fit = true)
            }
            RovaPrimaryButton(text = stringResource(R.string.offline_select_area), onClick = onAddRegion, modifier = Modifier.padding(bottom = 24.dp, top = 10.dp))
        }
        Column(Modifier.weight(1f).padding(start = 10.dp, top = 22.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(stringResource(R.string.offline_downloaded_heading), style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary)
            Text(stringResource(R.string.offline_empty_title), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
        }
    }
}

@Composable
private fun StorageChip(used: String, onClick: () -> Unit) {
    Row(
        Modifier
            .padding(horizontal = 22.dp)
            .heightIn(min = 48.dp)
            .background(RovaTheme.colors.illustrationFoliage.copy(alpha = 0.2f), RovaTheme.shapes.pill)
            .clickable(role = Role.Button, onClick = onClick)
            .padding(horizontal = 18.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Icon(Icons.Outlined.Storage, contentDescription = null, tint = RovaTheme.semantic.success)
        Text(stringResource(R.string.offline_storage_used, used), style = RovaTheme.typography.label, color = RovaTheme.colors.textPrimary)
    }
}

@Composable
internal fun OfflineStorageRouteScreen(onBack: () -> Unit, onOpen: (String) -> Unit, viewModel: OfflineLibraryViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    RovaBackground(illustrated = true) {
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
    footer: (@Composable () -> Unit)? = null,
) {
    UiStateContent(
        state = state.packages,
        modifier = modifier,
        emptyTitle = emptyTitle,
        emptyMessage = stringResource(R.string.offline_empty_body),
    ) { packages ->
        LazyColumn(
            Modifier.fillMaxSize(),
            contentPadding = PaddingValues(top = 20.dp, bottom = 16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            items(packages, key = { it.regionId }) { pkg -> PackageCard(pkg, viewModel, onOpen, preview = pkg in packages.take(2)) }
            footer?.let { item(key = "footer") { it() } }
        }
    }
}

/** Reference card: organic surface, real offline map thumbnail on the left, name with a check when ready. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun PackageCard(pkg: OfflinePackage, viewModel: OfflineLibraryViewModel, onOpen: (String) -> Unit, preview: Boolean) {
    val installed = pkg.state.isInstalled()
    Row(
        Modifier
            .padding(horizontal = 12.dp)
            .fillMaxWidth()
            .clip(RoundedCornerShape(36.dp))
            .background(RovaTheme.colors.surfaceCard)
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        val thumbShape = RoundedCornerShape(topStart = 40.dp, topEnd = 24.dp, bottomEnd = 40.dp, bottomStart = 24.dp)
        // Bound native previews to the two leading packages on long lists.
        val bounds by produceState<GeoBounds?>(null, pkg.regionId, installed, preview) {
            value = if (installed && preview) viewModel.previewBounds(pkg.regionId) else null
        }
        Box(
            Modifier
                .size(width = 126.dp, height = 134.dp)
                .clip(thumbShape)
                .background(RovaTheme.colors.illustrationWater.copy(alpha = 0.3f)),
            contentAlignment = Alignment.Center,
        ) {
            val area = bounds
            if (area != null) {
                RovaMap(
                    content = RovaMapContent(source = MapSource.OfflinePackageSource(pkg.regionId)),
                    camera = MapCamera.Fit(area, paddingDp = 0),
                    adjacentAttribution = pkg.attribution,
                    modifier = Modifier.fillMaxSize(),
                )
                Box(Modifier.fillMaxSize().clickable { onOpen(pkg.regionId) })
            } else {
                Icon(Icons.Outlined.Map, contentDescription = null, tint = RovaTheme.colors.textPrimary, modifier = Modifier.size(40.dp))
            }
        }
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (installed) {
                    Icon(
                        Icons.Filled.CheckCircle,
                        contentDescription = stringResource(R.string.offline_state_installed),
                        tint = RovaTheme.semantic.success,
                        modifier = Modifier.size(24.dp),
                    )
                }
                Text(pkg.regionName, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary, modifier = Modifier.weight(1f))
                if (installed) PackageMenu(pkg, viewModel)
            }
            Text(bytes(pkg.totalBytes), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
            if (!installed || pkg.state == OfflinePackageState.UPDATE_AVAILABLE) {
                Text(stateText(pkg), style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary)
            }
            if (pkg.state.isActive() || pkg.state == OfflinePackageState.PAUSED) {
                ProgressBlock(DownloadProgress(pkg.regionId, pkg.bytesDownloaded, pkg.totalBytes))
            }
            if (pkg.attribution.isNotBlank()) {
                Text(pkg.attribution, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary)
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                when {
                    installed -> {
                        RovaPrimaryButton(
                            stringResource(R.string.offline_open_map),
                            onClick = { onOpen(pkg.regionId) },
                            trailingIcon = Icons.AutoMirrored.Filled.ArrowForward,
                        )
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

/** Overflow menu of an installed package (reference three-dot button): update when offered, delete. */
@Composable
private fun PackageMenu(pkg: OfflinePackage, viewModel: OfflineLibraryViewModel) {
    var open by remember { mutableStateOf(false) }
    Box {
        IconButton(onClick = { open = true }) {
            Icon(Icons.Filled.MoreVert, contentDescription = stringResource(R.string.offline_more_options, pkg.regionName), tint = RovaTheme.colors.textPrimary)
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            if (pkg.state == OfflinePackageState.UPDATE_AVAILABLE) {
                DropdownMenuItem(text = { Text(stringResource(R.string.offline_update)) }, onClick = { open = false; viewModel.update(pkg) })
            }
            DropdownMenuItem(text = { Text(stringResource(R.string.offline_delete)) }, onClick = { open = false; viewModel.requestDelete(pkg) })
        }
    }
}

@Composable
private fun ProgressBlock(progress: DownloadProgress) {
    val percent = (progress.fraction * 100).toInt()
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(
            stringResource(R.string.offline_progress, percent, bytes(progress.bytesDownloaded), bytes(progress.totalBytes)),
            style = RovaTheme.typography.label,
            color = RovaTheme.colors.textPrimary,
            modifier = Modifier.weight(1f),
        )
        Box(contentAlignment = Alignment.Center) {
            CircularProgressIndicator(
                progress = { progress.fraction },
                modifier = Modifier.size(88.dp),
                color = RovaTheme.colors.primaryStrong,
                trackColor = RovaTheme.colors.outline,
                strokeWidth = 6.dp,
            )
            Text("$percent%", style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
        }
    }
}

// ---- Search -----------------------------------------------------------------------------------

@Composable
internal fun OfflineSearchRouteScreen(onBack: () -> Unit, onRegion: (String) -> Unit, viewModel: OfflineSearchViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    RovaBackground(illustrated = true) {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(title = stringResource(R.string.offline_search_title), onBack = onBack)
            OutlinedTextField(
                shape = RoundedCornerShape(32.dp),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedContainerColor = RovaTheme.colors.surfaceCard,
                    unfocusedContainerColor = RovaTheme.colors.surfaceCard,
                    unfocusedBorderColor = Color.Transparent,
                    focusedBorderColor = RovaTheme.colors.outline,
                ),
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
                    LazyColumn(Modifier.fillMaxWidth().background(RovaTheme.colors.surfaceCard.copy(alpha = .63f), RoundedCornerShape(bottomStart = 38.dp, bottomEnd = 38.dp)), contentPadding = PaddingValues(bottom = 18.dp)) {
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
    Row(
        Modifier.fillMaxWidth().heightIn(min = 64.dp).clickable(onClick = onClick).padding(horizontal = 22.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Icon(
            Icons.Outlined.Place, contentDescription = null, tint = RovaTheme.colors.primary,
            modifier = Modifier.background(RovaTheme.colors.surfaceSecondary, RoundedCornerShape(50)).padding(8.dp),
        )
        Column(Modifier.weight(1f)) {
            Text(region.name, style = RovaTheme.typography.titleSmall)
            val size = region.packages.firstOrNull { it.kind == com.rova.core.model.MapPackageKind.BASEMAP_2D }?.sizeBytes
            Text(
                if (size != null) stringResource(R.string.offline_region_size_line, bytes(size)) else stringResource(R.string.offline_region_no_package),
                style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary,
            )
        }
        Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = null, modifier = Modifier.size(18.dp))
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
    RovaBackground(illustrated = true) {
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
                            source = if (state.pkg?.state?.isInstalled() == true) {
                                MapSource.OfflinePackageSource(region.id)
                            } else state.coveringPackageId?.let { MapSource.OfflinePackageSource(it) }
                                ?: MapSource.ConfiguredOnline,
                            regionOutlineGeoJson = region.boundaryGeoJson ?: boundsPolygon(region.bounds),
                        ),
                        camera = MapCamera.Fit(region.bounds),
                        modifier = Modifier.fillMaxWidth().weight(1f).clip(RoundedCornerShape(bottomStart = 46.dp, bottomEnd = 32.dp)),
                        contentDescription = stringResource(R.string.offline_region_map_cd, region.name),
                    )
                    if (state.coveringPackageId == null && state.pkg?.state?.isInstalled() != true) {
                        region.boundaryAttribution?.let { Text(it, style = MaterialTheme.typography.labelSmall, modifier = Modifier.padding(horizontal = 18.dp)) }
                    }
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
    Column(Modifier.fillMaxWidth().background(RovaTheme.colors.surfaceCard, RoundedCornerShape(topStart = 32.dp, topEnd = 32.dp))
        .padding(horizontal = 22.dp, vertical = 16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Box(Modifier.align(Alignment.CenterHorizontally).size(40.dp, 4.dp).background(RovaTheme.colors.outline, RovaTheme.shapes.pill))
        Text(region.name, style = RovaTheme.typography.title)
        if (region.boundaryGeoJson == null) Text(stringResource(R.string.offline_bounds_only), style = MaterialTheme.typography.bodySmall)
        state.notice?.takeUnless { it == OfflineNotice.ENQUEUED && state.pkg != null }?.let { notice ->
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
                ProgressBlock(DownloadProgress(pkg.regionId, pkg.bytesDownloaded, pkg.totalBytes))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (pkg.state == OfflinePackageState.PAUSED) {
                        RovaPrimaryButton(stringResource(R.string.offline_resume), onClick = { viewModel.resume() }, modifier = Modifier.weight(1f))
                    } else {
                        RovaPrimaryButton(stringResource(R.string.offline_pause), onClick = { viewModel.pause() }, modifier = Modifier.weight(1f))
                    }
                    RovaSecondaryButton(stringResource(R.string.offline_cancel), onClick = { viewModel.cancel() }, modifier = Modifier.weight(1f))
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
    RovaBackground(illustrated = true) {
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
