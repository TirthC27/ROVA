package com.rova.feature.localawareness

import com.rova.core.designsystem.displayCopy
import com.rova.core.ui.*
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.background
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
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaAvatar
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaPillTag
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaSkeletonCard
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.component.RovaTagStyle
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.LocalAwarenessCategoryCode
import com.rova.core.model.LocalAwarenessTip
import com.rova.core.model.VoteValue
import com.rova.core.ui.UiStateContent

data class LocalAwarenessActions(
    val onBack: () -> Unit,
    val onOpenTip: (String) -> Unit,
    val onChooseArea: () -> Unit,
    val onSignIn: () -> Unit,
)

/** INV-LA-01 feed with the INV-LA-02 filter menu and the post-a-tip sheet. */
@Composable
fun LocalAwarenessRouteScreen(
    actions: LocalAwarenessActions,
    viewModel: LocalAwarenessViewModel = hiltViewModel(),
    postViewModel: PostTipViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val postState by postViewModel.state.collectAsStateWithLifecycle()
    var posting by rememberSaveable { mutableStateOf(false) }
    // The detail dialog may have changed votes or deleted a tip.
    LifecycleResumeEffect(Unit) {
        viewModel.syncFromRepository()
        onPauseOrDispose { }
    }
    LaunchedEffect(state.signInRequested) {
        if (state.signInRequested) {
            viewModel.onSignInHandled()
            actions.onSignIn()
        }
    }
    LaunchedEffect(postState.posted) {
        val tip = postState.posted ?: return@LaunchedEffect
        postViewModel.onPostedHandled()
        posting = false
        viewModel.onTipPosted(tip)
    }
    LocalAwarenessContent(
        state = state,
        actions = actions,
        onSelectCategory = viewModel::selectCategory,
        onVote = viewModel::vote,
        onLoadMore = viewModel::loadMore,
        onRetry = viewModel::retry,
        onNoticeShown = viewModel::onNoticeShown,
        onPost = { posting = true },
    )
    if (posting) {
        PostTipSheet(
            state = postState,
            categories = state.categories.ifEmpty { null },
            onDismiss = { posting = false },
            onCategory = postViewModel::onCategory,
            onTitle = postViewModel::onTitle,
            onBody = postViewModel::onBody,
            onMedia = postViewModel::onMedia,
            onLocationLabel = postViewModel::onLocationLabel,
            onGrantConsent = postViewModel::grantConsent,
            onSignIn = {
                posting = false
                actions.onSignIn()
            },
            onSubmit = { postViewModel.submit(state.placeId) },
        )
    }
}

@Composable
internal fun LocalAwarenessContent(
    state: LocalAwarenessUiState,
    actions: LocalAwarenessActions,
    onSelectCategory: (LocalAwarenessCategoryCode?) -> Unit,
    onVote: (LocalAwarenessTip, VoteValue) -> Unit,
    onLoadMore: () -> Unit,
    onRetry: () -> Unit,
    onNoticeShown: () -> Unit,
    onPost: () -> Unit,
) {
    val snackbar = remember { SnackbarHostState() }
    val noticeText = state.notice?.text()
    LaunchedEffect(state.notice) {
        if (noticeText != null) {
            onNoticeShown()
            snackbar.showSnackbar(noticeText)
        }
    }
    RovaBackground(illustrated = true) {
        Box(Modifier.fillMaxSize()) {
            Column(Modifier.fillMaxSize()) {
                val area = state.areaName ?: stringResource(
                    if (state.usingDeviceLocation) R.string.la_area_near_you else R.string.la_area_unknown)
                FeedHeader(stringResource(R.string.la_title), actions.onBack, onPost) {
                    Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp),
                        horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        FeedLocation(area, actions.onChooseArea)
                        FilterButton(state, onSelectCategory)
                    }
                }
                Text(if (state.areaName == null) "Local advice" else "Local advice for $area",
                    Modifier.padding(horizontal = 16.dp, vertical = 8.dp), style = RovaTheme.typography.title,
                    color = RovaTheme.colors.textPrimary, maxLines = 1, overflow = TextOverflow.Ellipsis)
                when {
                    state.areaRequired -> RovaStateView(
                        StateViewKind.PERMISSION_DENIED,
                        message = stringResource(R.string.la_no_area_message),
                        actionLabel = stringResource(R.string.la_choose_area),
                        onAction = actions.onChooseArea,
                    )
                    state.feed is UiState.Empty && state.selectedCategory != null -> RovaStateView(
                        StateViewKind.EMPTY,
                        title = stringResource(R.string.la_empty_title),
                        message = stringResource(R.string.la_empty_filtered_message),
                        actionLabel = stringResource(R.string.la_clear_filter),
                        onAction = { onSelectCategory(null) },
                    )
                    state.feed is UiState.Loading -> ContributionLoading(false)
                    else -> UiStateContent(
                        state = state.feed,
                        onRetry = onRetry,
                        onSignIn = actions.onSignIn,
                        emptyTitle = stringResource(R.string.la_empty_title),
                        emptyMessage = stringResource(R.string.la_empty_message),
                    ) { feed ->
                        TipList(feed, state.voting, actions.onOpenTip, onVote, onLoadMore)
                    }
                }
            }
            SnackbarHost(snackbar, Modifier.align(Alignment.BottomCenter))
        }
    }
}

@Composable
private fun FilterButton(state: LocalAwarenessUiState, onSelectCategory: (LocalAwarenessCategoryCode?) -> Unit) {
    var open by remember { mutableStateOf(false) }
    val active = state.selectedCategory != null
    val colors = RovaTheme.colors
    val description = state.selectedCategoryLabel?.let { stringResource(R.string.la_filter_selected, it) }
        ?: stringResource(R.string.la_filter)
    Box {
        IconButton(
            onClick = { open = true },
            enabled = state.categories.isNotEmpty() && !state.areaRequired,
            modifier = Modifier.semantics { contentDescription = description },
        ) {
            Box(
                Modifier
                    .size(36.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(if (active || open) colors.primary else colors.surfaceSecondary),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    Icons.Outlined.Tune,
                    contentDescription = null,
                    tint = if (active || open) colors.onPrimary else colors.textPrimary,
                )
            }
        }
        DropdownMenu(
            expanded = open,
            onDismissRequest = { open = false },
            shape = RoundedCornerShape(20.dp),
            containerColor = RovaTheme.colors.surfaceCard,
        ) {
            state.categories.forEach { category ->
                val selected = category.code == state.selectedCategory
                DropdownMenuItem(
                    text = { Text(category.label) },
                    leadingIcon = { Icon(category.code.icon(), contentDescription = null) },
                    trailingIcon = if (selected) {
                        { Icon(Icons.Filled.Check, contentDescription = null, tint = colors.primary) }
                    } else {
                        null
                    },
                    onClick = {
                        open = false
                        onSelectCategory(category.code)
                    },
                )
            }
        }
    }
}

@Composable
private fun TipList(
    feed: TipFeed,
    voting: Set<String>,
    onOpen: (String) -> Unit,
    onVote: (LocalAwarenessTip, VoteValue) -> Unit,
    onLoadMore: () -> Unit,
) {
    val listState = rememberLazyListState()
    val nearEnd by remember {
        derivedStateOf {
            val last = listState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0
            last >= listState.layoutInfo.totalItemsCount - 2
        }
    }
    LaunchedEffect(nearEnd, feed.nextCursor) {
        if (nearEnd && feed.nextCursor != null && !feed.loadMoreFailed) onLoadMore()
    }
    LazyColumn(
        state = listState,
        contentPadding = PaddingValues(start = ContributionSizes.inset, end = ContributionSizes.inset, top = 4.dp, bottom = 24.dp),
        verticalArrangement = Arrangement.spacedBy(ContributionSizes.gap),
        modifier = Modifier.fillMaxSize(),
    ) {
        items(feed.tips, key = { it.id }) { tip ->
            Box(Modifier.animateItem()) {
                val enabled = tip.id !in voting && !tip.isMine
                if (tip.photoUrl.isNullOrBlank()) {
                    LocalAwarenessStickerCard(tip, enabled, { onOpen(tip.id) }) { onVote(tip, it) }
                } else {
                    LocalAwarenessPhotoCard(tip, enabled, { onOpen(tip.id) }) { onVote(tip, it) }
                }
            }
        }
        if (feed.loadingMore) {
            item { RovaSkeletonCard(Modifier.fillMaxWidth().height(120.dp)) }
        }
        if (feed.loadMoreFailed) {
            item {
                Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(stringResource(R.string.la_load_more_failed), style = RovaTheme.typography.bodySmall)
                    RovaSecondaryButton(stringResource(R.string.la_retry), onClick = onLoadMore)
                }
            }
        }
    }
}
