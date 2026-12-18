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
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bookmark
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
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaSkeletonCard
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaStatusBanner
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.WishlistItem
import com.rova.core.navigation.DestinationRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute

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
    RovaBackground {
        Box(Modifier.fillMaxSize()) {
            Column(Modifier.fillMaxSize()) {
                RovaToolbar(title = stringResource(R.string.wishlist_title).uppercase(), onBack = onBack)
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
                    items.isEmpty() -> RovaStateView(
                        StateViewKind.EMPTY,
                        title = stringResource(R.string.wishlist_empty_title),
                        message = stringResource(R.string.wishlist_empty_message),
                        actionLabel = if (state.sync == WishlistSyncStatus.OFFLINE || state.sync == WishlistSyncStatus.FAILED) {
                            stringResource(R.string.wishlist_retry)
                        } else {
                            null
                        },
                        onAction = onRetry,
                    )
                    else -> {
                        SearchField(state.query, onQueryChange)
                        val visible = state.visible
                        if (visible.isEmpty()) {
                            Text(
                                stringResource(R.string.wishlist_no_matches, state.query.trim()),
                                style = RovaTheme.typography.body,
                                color = RovaTheme.colors.textSecondary,
                                modifier = Modifier.padding(RovaTheme.spacing.md),
                            )
                        } else {
                            LazyVerticalGrid(
                                columns = GridCells.Adaptive(minSize = 150.dp),
                                contentPadding = PaddingValues(12.dp),
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                                verticalArrangement = Arrangement.spacedBy(12.dp),
                                modifier = Modifier.fillMaxSize(),
                            ) {
                                items(visible, key = { it.destination.id }) { item ->
                                    WishlistCard(item, onOpen = { onOpen(item) }, onRemove = { onRemove(item) })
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
        shape = RoundedCornerShape(12.dp),
        modifier = Modifier.fillMaxWidth().padding(horizontal = RovaTheme.spacing.md, vertical = RovaTheme.spacing.sm),
    )
}

@Composable
private fun WishlistCard(item: WishlistItem, onOpen: () -> Unit, onRemove: () -> Unit) {
    val destination = item.destination
    val shape = RoundedCornerShape(14.dp)
    val name = destination.name.ifBlank { stringResource(R.string.wishlist_name_pending) }
    Column(
        Modifier
            .clip(shape)
            .border(BorderStroke(1.dp, RovaTheme.colors.outline), shape)
            .background(RovaTheme.colors.surfaceCard)
            .clickable(role = Role.Button, onClickLabel = stringResource(R.string.wishlist_open, name), onClick = onOpen)
            .alpha(if (item.pendingSync) 0.75f else 1f),
    ) {
        Box(Modifier.fillMaxWidth().height(164.dp)) {
            val photo = destination.coverPhoto
            if (photo != null) {
                AsyncImage(
                    model = photo.thumbnailUrl ?: photo.url,
                    contentDescription = photo.altText,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxSize(),
                )
            } else {
                PhotoUnavailable(Modifier.fillMaxSize())
            }
            IconButton(onClick = onRemove, modifier = Modifier.align(Alignment.TopEnd).padding(4.dp)) {
                Box(
                    Modifier.size(34.dp).background(Color.White, RoundedCornerShape(8.dp)),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(
                        Icons.Filled.Bookmark,
                        contentDescription = stringResource(R.string.wishlist_remove, name),
                        tint = RovaTheme.colors.primary,
                        modifier = Modifier.size(20.dp),
                    )
                }
            }
        }
        Column(Modifier.padding(horizontal = 12.dp, vertical = 10.dp)) {
            Text(name, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary, maxLines = 2, overflow = TextOverflow.Ellipsis)
            destination.regionName?.let { region ->
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Outlined.LocationOn, contentDescription = null, tint = RovaTheme.colors.primary, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(4.dp))
                    Text(region, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary)
                }
            }
            destination.coverPhoto?.attribution?.let {
                Text(it, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            if (item.pendingSync) {
                // Text plus icon: the dimmed card is never the only signal.
                Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(top = 4.dp)) {
                    Icon(Icons.Outlined.CloudUpload, contentDescription = null, tint = RovaTheme.colors.textSecondary, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(4.dp))
                    Text(stringResource(R.string.wishlist_pending_sync), style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary)
                }
            }
        }
    }
}
