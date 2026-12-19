package com.rova.feature.localawareness

import com.rova.core.designsystem.displayCopy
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
import androidx.compose.material.icons.outlined.FilterAlt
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
                RovaToolbar(title = "", onBack = actions.onBack, actions = {
                    IconButton(onClick = onPost) {
                        Icon(Icons.Filled.Add, contentDescription = stringResource(R.string.la_post))
                    }
                })
                Text(
                    stringResource(R.string.la_title),
                    style = RovaTheme.typography.headline,
                    color = RovaTheme.colors.textPrimary,
                    modifier = Modifier.padding(horizontal = 20.dp),
                )
                AreaRow(state, actions.onChooseArea, onSelectCategory)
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
                    state.feed is UiState.Loading -> LoadingCards()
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
private fun AreaRow(state: LocalAwarenessUiState, onChooseArea: () -> Unit, onSelectCategory: (LocalAwarenessCategoryCode?) -> Unit) {
    val areaName = state.areaName
        ?: if (state.usingDeviceLocation) stringResource(R.string.la_area_near_you) else stringResource(R.string.la_area_unknown)
    val changeDescription = stringResource(R.string.la_area_change, areaName)
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Row(
            Modifier
                .weight(1f)
                .heightIn(min = 48.dp)
                .clip(RoundedCornerShape(12.dp))
                .clickable(role = Role.Button, onClick = onChooseArea)
                .semantics(mergeDescendants = true) { contentDescription = changeDescription }
                .padding(horizontal = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Outlined.LocationOn, contentDescription = null, tint = RovaTheme.colors.textPrimary)
            Spacer(Modifier.width(8.dp))
            Text(
                areaName,
                style = RovaTheme.typography.body,
                color = RovaTheme.colors.textPrimary,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f, fill = false),
            )
            Icon(Icons.Filled.KeyboardArrowDown, contentDescription = null, tint = RovaTheme.colors.textPrimary)
        }
        FilterButton(state, onSelectCategory)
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
                    .size(44.dp)
                    .clip(CircleShape)
                    .background(if (active || open) colors.primary else colors.surfaceSecondary),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    Icons.Outlined.FilterAlt,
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
private fun LoadingCards() {
    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        repeat(3) { RovaSkeletonCard(Modifier.fillMaxWidth().height(268.dp)) }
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
        contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 24.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
        modifier = Modifier.fillMaxSize(),
    ) {
        items(feed.tips, key = { it.id }) { tip ->
            TipCard(tip, votingEnabled = tip.id !in voting && !tip.isMine, onOpen = { onOpen(tip.id) }, onVote = { onVote(tip, it) })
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

@Composable
private fun TipCard(tip: LocalAwarenessTip, votingEnabled: Boolean, onOpen: () -> Unit, onVote: (VoteValue) -> Unit) {
    val colors = RovaTheme.colors
    val description = stringResource(R.string.la_card_description, tip.title, tip.category.label)
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(20.dp))
            .background(colors.surfaceCard),
    ) {
        Box(
            Modifier
                .fillMaxWidth()
                .aspectRatio(if (tip.photoUrl == null) 3.5f else 1.54f)
                .clickable(role = Role.Button, onClick = onOpen)
                .semantics { contentDescription = description },
        ) {
            val photo = tip.photoUrl
            if (photo != null) {
                AsyncImage(model = photo, contentDescription = null, contentScale = androidx.compose.ui.layout.ContentScale.Crop, modifier = Modifier.fillMaxSize())
            } else {
                Row(Modifier.fillMaxSize().padding(start = 70.dp, end = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(tip.body, style = RovaTheme.typography.bodySmall, color = colors.textSecondary,
                        maxLines = 3, overflow = TextOverflow.Ellipsis)
                }
            }
            RovaAvatar(
                displayName = tip.authorDisplayName?.displayCopy(),
                size = 48.dp,
                modifier = Modifier.padding(12.dp),
            )
        }
        Row(
            Modifier
                .fillMaxWidth()
                .heightIn(min = 52.dp)
                .background(colors.surfaceSecondary)
                .padding(start = 16.dp, end = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                tip.title,
                style = RovaTheme.typography.titleSmall,
                color = colors.textPrimary,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f).clickable(onClick = onOpen),
            )
            VotePill(tip.votes, enabled = votingEnabled, onVote = onVote)
        }
    }
}
