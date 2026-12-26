package com.rova.feature.wishlist

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.CloudUpload
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import com.rova.core.designsystem.R as DsR
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaArtwork
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaCrowdMeter
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaSkeletonCard
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaStatusBanner
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.component.crowdColor
import com.rova.core.designsystem.component.crowdStateLabel
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.CrowdDisplayState
import com.rova.core.model.WishlistItem
import com.rova.core.model.creditsBestTime
import com.rova.core.model.displayState
import com.rova.core.navigation.DestinationRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import com.rova.core.navigation.TopLevelDestination

/** INV-PRF-04 (profile board panel 4). Empty state: INV-SYS-03. */
@Composable
fun WishlistScreen(navigator: RovaNavigator, viewModel: WishlistViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    WishlistContent(
        state = state,
        onBack = navigator::back,
        onQueryChange = viewModel::onQueryChange,
        onOpen = { navigator.navigate(DestinationRoute(it.destination.id)) },
        onRemove = viewModel::remove,
        onUndo = viewModel::undoRemove,
        onUndoDismissed = viewModel::onUndoDismissed,
        onActionFailureShown = viewModel::onActionFailureShown,
        onRetry = viewModel::sync,
        onExplore = { navigator.navigateToTopLevel(TopLevelDestination.EXPLORE) },
        onSignIn = { navigator.replaceAll(SignInRoute) },
    )
}

@Composable
internal fun WishlistContent(
    state: WishlistUiState,
    onBack: () -> Unit,
    onQueryChange: (String) -> Unit,
    onOpen: (WishlistItem) -> Unit,
    onRemove: (WishlistItem) -> Unit,
    onUndo: () -> Unit,
    onUndoDismissed: () -> Unit,
    onActionFailureShown: () -> Unit,
    onRetry: () -> Unit,
    onSignIn: () -> Unit,
    onExplore: () -> Unit,
) {
    val snackbar = remember { SnackbarHostState() }
    val removedMessage = stringResource(R.string.wishlist_removed)
    val undoLabel = stringResource(R.string.wishlist_undo)
    val failedMessage = stringResource(R.string.wishlist_action_failed)
    LaunchedEffect(state.lastRemoved) {
        if (state.lastRemoved == null) return@LaunchedEffect
        val result = snackbar.showSnackbar(removedMessage, actionLabel = undoLabel, duration = SnackbarDuration.Long)
        if (result == SnackbarResult.ActionPerformed) onUndo() else onUndoDismissed()
    }
    LaunchedEffect(state.actionFailed) {
        if (!state.actionFailed) return@LaunchedEffect
        onActionFailureShown()
        snackbar.showSnackbar(failedMessage)
    }
    RovaBackground(illustrated = true) {
        Box(Modifier.fillMaxSize()) {
            Column(Modifier.fillMaxSize()) {
                var searching by rememberSaveable { mutableStateOf(false) }
                val populated = !state.items.isNullOrEmpty()
                RovaToolbar(
                    title = if (populated) stringResource(R.string.saved_places) else stringResource(R.string.wishlist_title).uppercase(),
                    onBack = onBack,
                ) {
                    if (populated) IconButton(onClick = {
                        searching = !searching
                        if (!searching) onQueryChange("")
                    }) { Icon(Icons.Outlined.Search, stringResource(R.string.wishlist_search_hint)) }
                }
                when (state.sync) {
                    WishlistSyncStatus.OFFLINE -> RovaStatusBanner(stringResource(R.string.wishlist_offline))
                    WishlistSyncStatus.FAILED -> RovaStatusBanner(stringResource(R.string.wishlist_sync_failed), kind = StateViewKind.ERROR)
                    else -> Unit
                }
                val items = state.items
                when {
                    state.sync == WishlistSyncStatus.SESSION_EXPIRED && items.isNullOrEmpty() ->
                        RovaStateView(StateViewKind.SESSION_EXPIRED, actionLabel = stringResource(R.string.wishlist_sign_in), onAction = onSignIn)
                    items == null -> LoadingGrid()
                    items.isEmpty() && state.sync == WishlistSyncStatus.SYNCING -> LoadingGrid()
                    items.isEmpty() && state.sync != WishlistSyncStatus.OFFLINE && state.sync != WishlistSyncStatus.FAILED -> {
                        Column(
                            Modifier.fillMaxSize().padding(horizontal = 24.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
                        ) {
                    RovaArtwork(R.drawable.empty_bookmark, Modifier.fillMaxWidth(.74f).height(180.dp), fit = true)
                            Text(stringResource(R.string.wishlist_empty_title), textAlign = TextAlign.Center,
                                style = RovaTheme.typography.title.copy(fontFamily = RovaTheme.typography.technical.fontFamily))
                            Text(stringResource(R.string.wishlist_empty_message), textAlign = TextAlign.Center,
                                style = RovaTheme.typography.technical, color = RovaTheme.colors.textSecondary)
                            RovaPrimaryButton(stringResource(R.string.wishlist_explore), onClick = onExplore, modifier = Modifier.fillMaxWidth())
                        }
                    }
                    items.isEmpty() -> RovaStateView(
                        StateViewKind.EMPTY,
                        title = stringResource(R.string.wishlist_empty_title),
                        message = stringResource(R.string.wishlist_empty_message),
                        actionLabel = stringResource(R.string.wishlist_retry),
                        onAction = onRetry,
                    )
                    else -> {
                        if (searching || state.query.isNotEmpty()) SearchField(state.query, onQueryChange)
                        val visible = state.visible
                        if (visible.isEmpty()) {
                            Text(
                                stringResource(R.string.wishlist_no_matches, state.query.trim()),
                                style = RovaTheme.typography.body,
                                color = RovaTheme.colors.textSecondary,
                                modifier = Modifier.padding(RovaTheme.spacing.md),
                            )
                        } else {
                            LazyColumn(
                                contentPadding = PaddingValues(12.dp),
                                verticalArrangement = Arrangement.spacedBy(12.dp),
                                modifier = Modifier.fillMaxSize(),
                            ) {
                                itemsIndexed(visible, key = { _, item -> item.destination.id }) { index, item ->
                                    WishlistCard(item, featured = index == 0, onOpen = { onOpen(item) }, onRemove = { onRemove(item) })
                                }
                            }
                        }
                    }
                }
            }
            SnackbarHost(snackbar, Modifier.align(Alignment.BottomCenter))
        }
    }
}

@Composable
private fun LoadingGrid() {
    Row(Modifier.fillMaxWidth().padding(12.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        RovaSkeletonCard(Modifier.weight(1f))
        RovaSkeletonCard(Modifier.weight(1f))
    }
}

@Composable
private fun SearchField(query: String, onQueryChange: (String) -> Unit) {
    OutlinedTextField(
        value = query,
        onValueChange = onQueryChange,
        singleLine = true,
        leadingIcon = { Icon(Icons.Outlined.Search, contentDescription = null) },
        placeholder = { Text(stringResource(R.string.wishlist_search_hint)) },
        shape = RovaTheme.shapes.pill,
        modifier = Modifier.fillMaxWidth().padding(horizontal = RovaTheme.spacing.md, vertical = RovaTheme.spacing.sm),
    )
}

@Composable
private fun WishlistCard(item: WishlistItem, featured: Boolean, onOpen: () -> Unit, onRemove: () -> Unit) {
    val destination = item.destination
    val shape = RoundedCornerShape(if (featured) 32.dp else 24.dp)
    val name = destination.name.ifBlank { stringResource(R.string.wishlist_name_pending) }
    @Composable fun cover(modifier: Modifier) {
        Box(modifier.clip(shape)) {
            val photo = destination.coverPhoto
            if (photo != null) {
                AsyncImage(com.rova.core.ui.destinationImage(photo.url, photo.thumbnailUrl), photo.altText,
                    contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
            } else PhotoUnavailable(Modifier.fillMaxSize())
        }
    }
    Column(
        Modifier.fillMaxWidth().clip(shape)
            .border(BorderStroke(1.dp, RovaTheme.colors.outline), shape)
            .background(RovaTheme.colors.surfaceCard.copy(alpha = .68f))
            .clickable(role = Role.Button, onClickLabel = stringResource(R.string.wishlist_open, name), onClick = onOpen)
            .alpha(if (item.pendingSync) .75f else 1f),
    ) {
        if (featured) cover(Modifier.fillMaxWidth().height(160.dp))
        Row(Modifier.fillMaxWidth().padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
            if (!featured) cover(Modifier.size(width = 114.dp, height = 98.dp))
            Column(Modifier.weight(1f).padding(start = 10.dp, top = 6.dp, bottom = 6.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(name, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary,
                    maxLines = 2, overflow = TextOverflow.Ellipsis)
                destination.regionName?.let {
                    Text(it, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary)
                }
                destination.distanceMeters?.let {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Outlined.LocationOn, null, tint = RovaTheme.colors.primary, modifier = Modifier.size(16.dp))
                        Text(stringResource(R.string.saved_distance, it / 1000),
                            style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textPrimary)
                    }
                }
                SavedCrowdChip(destination.crowd)
                if (item.pendingSync) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Outlined.CloudUpload, null, modifier = Modifier.size(16.dp))
                        Text(stringResource(R.string.wishlist_pending_sync), style = RovaTheme.typography.labelSmall)
                    }
                }
            }
            IconButton(onClick = onRemove, modifier = Modifier.align(Alignment.Top)) {
                Icon(Icons.Filled.Bookmark, stringResource(R.string.wishlist_remove, name), tint = RovaTheme.colors.primary)
            }
        }
    }
}

/** Only a current value is coloured; typical, closed and temporary states are neutral text. */
@Composable
private fun SavedCrowdChip(crowd: com.rova.core.model.CrowdCondition?) {
    val state = crowd.displayState()
    if (state == CrowdDisplayState.Unavailable) return
    val level = state.currentLevel
    val label = when (level) {
        null -> crowdStateLabel(state)
        else -> stringResource(when (level) {
            com.rova.core.model.CrowdLevel.LOW -> R.string.saved_low
            com.rova.core.model.CrowdLevel.MODERATE -> R.string.saved_moderate
            else -> R.string.saved_high
        })
    }
    val named = if (state is CrowdDisplayState.Live) stringResource(DsR.string.rova_ds_crowd_live_level, label) else label
    val credit = if (crowd.creditsBestTime()) stringResource(DsR.string.rova_ds_crowd_besttime_credit) else null
    Row(Modifier.background(crowdColor(level ?: com.rova.core.model.CrowdLevel.UNKNOWN).copy(alpha = .13f), RovaTheme.shapes.pill)
        .padding(horizontal = 8.dp, vertical = 3.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        level?.let { RovaCrowdMeter(it, barWidth = 2.dp, maxHeight = 10.dp) }
        Text(listOfNotNull(named, credit).joinToString(" · "), style = RovaTheme.typography.labelSmall,
            color = RovaTheme.colors.textPrimary)
    }
}
