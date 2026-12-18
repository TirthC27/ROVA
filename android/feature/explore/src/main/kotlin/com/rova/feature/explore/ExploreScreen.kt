package com.rova.feature.explore

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Place
import androidx.compose.material.icons.outlined.CardGiftcard
import androidx.compose.material.icons.outlined.Eco
import androidx.compose.material.icons.outlined.PinDrop
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.component.CrowdBadge
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaDotMatrix
import com.rova.core.designsystem.component.RovaPillTag
import com.rova.core.designsystem.component.RovaPointsBadge
import com.rova.core.designsystem.component.RovaSectionHeader
import com.rova.core.designsystem.component.RovaSkeletonCard
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaTagStyle
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.CrowdBasis
import com.rova.core.model.DestinationSummary
import com.rova.core.model.ExploreSection
import com.rova.core.ui.MainTabHeader
import com.rova.core.ui.UiStateContent

data class ExploreActions(
    val onNotifications: () -> Unit,
    val onProfile: () -> Unit,
    val onHero: () -> Unit,
    val onLocalAwareness: (placeId: String?) -> Unit,
    val onCommunityFootprints: () -> Unit,
    val onReferral: () -> Unit,
    val onDestination: (id: String) -> Unit,
    val onChooseArea: () -> Unit,
    val onSearch: () -> Unit,
)

@Composable
fun ExploreRouteScreen(actions: ExploreActions, viewModel: ExploreViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    ExploreScreen(state = state, actions = actions, onRetry = viewModel::retry, onRefresh = viewModel::refresh)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ExploreScreen(
    state: ExploreUiState,
    actions: ExploreActions,
    onRetry: () -> Unit,
    onRefresh: () -> Unit,
) {
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            MainTabHeader(onNotifications = actions.onNotifications, onProfile = actions.onProfile)
            PullToRefreshBox(
                isRefreshing = state.isRefreshing,
                onRefresh = onRefresh,
                modifier = Modifier.fillMaxSize(),
            ) {
                when {
                    state.areaRequired -> NoAreaState(actions)
                    state.feed is UiState.Loading -> ExploreSkeleton()
                    else -> UiStateContent(state = state.feed, onRetry = onRetry, modifier = Modifier.fillMaxSize()) { home ->
                        ExploreContent(home = home, state = state, actions = actions)
                    }
                }
            }
        }
    }
}

@Composable
private fun NoAreaState(actions: ExploreActions) {
    LazyColumn(Modifier.fillMaxSize()) {
        item {
            RovaStateView(
                kind = StateViewKind.PERMISSION_DENIED,
                title = stringResource(R.string.explore_no_area_title),
                message = stringResource(R.string.explore_no_area_message),
                actionLabel = stringResource(R.string.explore_choose_area),
                onAction = actions.onChooseArea,
            )
        }
    }
}

@Composable
private fun ExploreSkeleton() {
    LazyColumn(Modifier.fillMaxSize().padding(horizontal = 22.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        items(3) { RovaSkeletonCard(Modifier.fillMaxWidth()) }
    }
}

@Composable
private fun ExploreContent(home: ExploreHome, state: ExploreUiState, actions: ExploreActions) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        item { TitleBlock(home, actions) }
        item { HeroCard(state, onClick = actions.onHero) }
        item { CardGrid(home, actions) }
        home.sections.forEach { section ->
            item(key = "section-${section.key}-${section.title}") { SectionRow(section, actions.onDestination) }
        }
        item { Spacer(Modifier.height(96.dp)) }
    }
}

@Composable
private fun TitleBlock(home: ExploreHome, actions: ExploreActions) {
    Column(Modifier.padding(horizontal = 22.dp, vertical = 16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(
                    text = buildAnnotatedString {
                        append(stringResource(R.string.explore_title_lead))
                        append(" ")
                        withStyle(SpanStyle(color = RovaTheme.colors.primary)) { append(stringResource(R.string.explore_title_brand)) }
                    },
                    style = RovaTheme.typography.headline,
                    color = RovaTheme.colors.textPrimary,
                )
                Text(
                    text = stringResource(R.string.explore_subtitle),
                    style = RovaTheme.typography.bodySmall,
                    color = RovaTheme.colors.textSecondary,
                )
            }
            RovaDotMatrix(columns = 5, rows = 4)
        }
        Spacer(Modifier.height(8.dp))
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            val place = home.placeName
            Text(
                text = when {
                    place != null -> stringResource(R.string.explore_area_named, place)
                    else -> stringResource(R.string.explore_area_device)
                },
                style = RovaTheme.typography.label,
                color = RovaTheme.colors.textPrimary,
                modifier = Modifier.weight(1f, fill = false),
            )
            if (home.simulatedLocation) {
                RovaPillTag(text = stringResource(R.string.explore_simulated_location), style = RovaTagStyle.Muted)
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            com.rova.core.designsystem.component.RovaChip(
                text = stringResource(R.string.explore_change_area),
                onClick = actions.onChooseArea,
            )
            com.rova.core.designsystem.component.RovaChip(
                text = stringResource(R.string.explore_search),
                onClick = actions.onSearch,
                leadingIcon = Icons.Outlined.Search,
            )
        }
    }
}

@Composable
private fun HeroCard(state: ExploreUiState, onClick: () -> Unit) {
    val featured = state.featured?.takeIf { state.heroAccess == HeroAccess.GRANTED }
    val label = stringResource(R.string.explore_hidden_gems)
    RovaCard(
        modifier = Modifier.padding(horizontal = 22.dp).fillMaxWidth(),
        onClick = onClick.takeIf { ExploreViewModel.heroTarget(state.heroAccess) != null },
    ) {
        Box(Modifier.fillMaxWidth().aspectRatio(340f / 229f).background(RovaTheme.colors.surfaceSecondary)) {
            val photo = featured?.coverPhoto
            if (photo != null) {
                AsyncImage(
                    model = photo.thumbnailUrl ?: photo.url,
                    contentDescription = photo.altText ?: featured.name,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxSize(),
                )
            } else if (featured != null) {
                PhotoUnavailable(Modifier.fillMaxSize())
            }
            RovaPillTag(
                text = label,
                leadingIcon = Icons.Filled.Place,
                modifier = Modifier.align(Alignment.TopStart).padding(16.dp),
            )
            Column(Modifier.align(Alignment.BottomStart).padding(16.dp)) {
                if (featured != null) {
                    Text(featured.name, style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary)
                    photo?.let { p ->
                        val credit = p.credit?.text ?: p.attribution
                        if (credit != null) {
                            Text(credit, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary)
                        }
                    }
                }
                when (state.heroAccess) {
                    HeroAccess.OFFLINE_EXPIRED, HeroAccess.UNKNOWN -> Text(
                        stringResource(R.string.explore_plus_check_online),
                        style = RovaTheme.typography.labelSmall,
                        color = RovaTheme.colors.textSecondary,
                    )
                    else -> Unit
                }
            }
        }
    }
}

@Composable
private fun CardGrid(home: ExploreHome, actions: ExploreActions) {
    Row(
        modifier = Modifier.padding(horizontal = 22.dp).fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        RovaCard(
            modifier = Modifier.weight(1f).heightIn(min = 248.dp),
            onClick = { actions.onLocalAwareness(home.placeId) },
        ) {
            Column(Modifier.padding(16.dp)) {
                Icon(Icons.Outlined.Eco, contentDescription = null, tint = RovaTheme.colors.primary)
                Spacer(Modifier.height(12.dp))
                Text(stringResource(R.string.explore_local_awareness), style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.primary)
            }
        }
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            PointsCard(
                title = stringResource(R.string.explore_footprints_title),
                body = stringResource(R.string.explore_footprints_body),
                points = 1,
                icon = { Icon(Icons.Outlined.PinDrop, contentDescription = null, tint = RovaTheme.colors.primary) },
                onClick = actions.onCommunityFootprints,
            )
            PointsCard(
                title = stringResource(R.string.explore_referral_title),
                body = stringResource(R.string.explore_referral_body),
                points = 10,
                icon = { Icon(Icons.Outlined.CardGiftcard, contentDescription = null, tint = RovaTheme.colors.primary) },
                onClick = actions.onReferral,
            )
        }
    }
}

@Composable
private fun PointsCard(title: String, body: String, points: Int, icon: @Composable () -> Unit, onClick: () -> Unit) {
    RovaCard(modifier = Modifier.fillMaxWidth(), onClick = onClick) {
        Column(Modifier.padding(16.dp)) {
            icon()
            Spacer(Modifier.height(8.dp))
            Text(title, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.primary)
            Text(body, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textPrimary)
            Spacer(Modifier.height(8.dp))
            RovaPointsBadge(points = points, modifier = Modifier.align(Alignment.End))
        }
    }
}

@Composable
private fun SectionRow(section: ExploreSection, onDestination: (String) -> Unit) {
    Column(Modifier.padding(top = 16.dp)) {
        // Server-supplied title only (A-INV-08): no invented section copy.
        RovaSectionHeader(text = section.title, modifier = Modifier.padding(horizontal = 22.dp))
        LazyRow(
            contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 22.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            items(section.items, key = { it.id }) { item -> DestinationCard(item, onClick = { onDestination(item.id) }) }
        }
    }
}

@Composable
internal fun DestinationCard(item: DestinationSummary, onClick: () -> Unit) {
    RovaCard(modifier = Modifier.width(220.dp), onClick = onClick) {
        Box(Modifier.fillMaxWidth().height(120.dp)) {
            val photo = item.coverPhoto
            if (photo != null) {
                AsyncImage(
                    model = photo.thumbnailUrl ?: photo.url,
                    contentDescription = photo.altText ?: item.name,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxSize(),
                )
            } else {
                // OSM places have no photo: say so instead of showing a stand-in image.
                PhotoUnavailable(Modifier.fillMaxSize())
            }
        }
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            item.coverPhoto?.let { p ->
                (p.credit?.text ?: p.attribution)?.let {
                    Text(it, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary, maxLines = 2, overflow = TextOverflow.Ellipsis)
                }
            }
            Text(item.name, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
            (item.place?.name ?: item.regionName)?.let {
                Text(it, style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
            }
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                CrowdBadge(item.crowd)
                if (item.crowd?.basis == CrowdBasis.SIMULATED) {
                    RovaPillTag(text = stringResource(R.string.explore_crowd_simulated), style = RovaTagStyle.Muted)
                }
            }
        }
    }
}
