package com.rova.feature.explore

import com.rova.core.designsystem.component.RovaArtwork
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.material3.IconButton
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.compositeOver
import androidx.compose.ui.graphics.vector.ImageVector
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
import androidx.compose.ui.unit.sp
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
import com.rova.core.designsystem.component.RovaSkeleton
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
import com.rova.core.ui.VenueDataCredit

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
    RovaBackground(illustrated = true) {
        Column(Modifier.fillMaxSize()) {
            MainTabHeader(onProfile = actions.onProfile)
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
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        RovaStateView(
            kind = StateViewKind.PERMISSION_DENIED,
            title = stringResource(R.string.explore_no_area_title),
            message = stringResource(R.string.explore_no_area_message),
            actionLabel = stringResource(R.string.explore_choose_area),
            onAction = actions.onChooseArea,
        )
    }
}

@Composable
private fun ExploreSkeleton() {
    Column(Modifier.fillMaxSize().padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        RovaSkeletonCard(Modifier.fillMaxWidth().weight(1.4f))
        RovaSkeleton(Modifier.fillMaxWidth().weight(0.48f), shape = RovaTheme.shapes.medium)
        Row(Modifier.weight(0.65f), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            repeat(3) { RovaSkeleton(Modifier.fillMaxHeight().weight(1f), shape = RovaTheme.shapes.medium) }
        }
        RovaSkeleton(Modifier.fillMaxWidth(0.65f).height(16.dp))
        RovaSkeleton(Modifier.fillMaxWidth(0.4f).height(12.dp))
    }
}

@Composable
private fun ExploreContent(home: ExploreHome, state: ExploreUiState, actions: ExploreActions) {
    Column(Modifier.fillMaxSize()) {
        TitleBlock(actions)
        BoxWithConstraints(Modifier.weight(1f).padding(bottom = 6.dp)) {
            val heroHeight = minOf((maxWidth - 24.dp) * .67f, (maxHeight - 10.dp) * .48f)
            val gridHeight = minOf((maxWidth - 24.dp) * .73f, (maxHeight - 10.dp) * .52f)
            val compact = maxHeight < 550.dp || maxWidth < 352.dp || LocalDensity.current.fontScale > 1.1f
            val lead = (maxHeight - heroHeight - gridHeight - 10.dp).coerceAtLeast(0.dp) * .65f
            Column(Modifier.fillMaxSize().padding(top = lead), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Box(Modifier.height(heroHeight)) {
                    HeroCard(state, Modifier.fillMaxSize(), onClick = actions.onHero)
                }
                Box(Modifier.height(gridHeight)) { CardGrid(home, actions, compact) }
            }
        }
    }
}

@Composable
private fun TitleBlock(actions: ExploreActions) {
    Column(Modifier.padding(horizontal = 20.dp, vertical = 12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(
                    text = buildAnnotatedString {
                        append(stringResource(R.string.explore_title_lead))
                        append(" ")
                        withStyle(SpanStyle(color = RovaTheme.colors.primary)) { append(stringResource(R.string.explore_title_brand)) }
                    },
                    style = if (androidx.compose.ui.platform.LocalConfiguration.current.screenWidthDp < 340) RovaTheme.typography.titleSmall else RovaTheme.typography.headline,
                    color = RovaTheme.colors.textPrimary,
                    fontSize = 30.sp,
                )
            }
            IconButton(onClick = actions.onChooseArea) {
                Icon(Icons.Filled.Place, stringResource(R.string.explore_change_area), tint = RovaTheme.colors.primary)
            }
            IconButton(onClick = actions.onSearch) {
                Icon(Icons.Outlined.Search, stringResource(R.string.explore_search), tint = RovaTheme.colors.primary)
            }
        }
    }
}

@Composable
private fun HeroCard(state: ExploreUiState, modifier: Modifier, onClick: () -> Unit) {
    val featured = state.featured?.takeIf { state.heroAccess == HeroAccess.GRANTED }
    val label = stringResource(R.string.explore_hidden_gems)
    RovaCard(
        modifier = Modifier.padding(horizontal = 12.dp).fillMaxWidth(),
        onClick = onClick.takeIf { ExploreViewModel.heroTarget(state.heroAccess) != null },
    ) {
        Box(modifier.fillMaxWidth().background(RovaTheme.colors.surfaceSecondary)) {
            val photo = featured?.coverPhoto
            if (photo != null) {
                AsyncImage(
                    model = photo.thumbnailUrl ?: photo.url,
                    contentDescription = featured.name,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxSize(),
                )
            } else if (featured != null) {
                PhotoUnavailable(Modifier.fillMaxSize())
            } else {
                RovaArtwork(R.drawable.gems_valley, Modifier.fillMaxSize())
            }
            RovaPillTag(
                text = label,
                leadingIcon = Icons.Filled.Place,
                modifier = Modifier.align(Alignment.TopStart).padding(16.dp),
            )
            // Reference: white title on a dark fade over the photo. Without a photo the flat
            // surface keeps the dark text colours.
            val onPhoto = photo != null || featured == null
            val primaryText = if (onPhoto) RovaTheme.colors.onScrim else RovaTheme.colors.textPrimary
            val secondaryText = if (onPhoto) RovaTheme.colors.onScrim.copy(alpha = 0.85f) else RovaTheme.colors.textSecondary
            Column(
                Modifier
                    .align(Alignment.BottomStart)
                    .fillMaxWidth()
                    .then(
                        if (onPhoto) {
                            Modifier.background(Brush.verticalGradient(listOf(Color.Transparent, RovaTheme.colors.scrim)))
                        } else {
                            Modifier
                        },
                    )
                    .padding(start = 16.dp, end = 16.dp, bottom = 16.dp, top = 40.dp),
            ) {
                if (featured != null) {
                    Text(featured.name, style = RovaTheme.typography.headline, color = primaryText)
                    featured.place?.name?.let { Text(it, style = RovaTheme.typography.bodySmall, color = primaryText) }
                    // The featured venue is shown without a map (B-31): server sources, else the static OSM line.
                    VenueDataCredit(attributions = state.featuredAttributions, color = secondaryText)
                }
                when (state.heroAccess) {
                    HeroAccess.OFFLINE_EXPIRED, HeroAccess.UNKNOWN -> Text(
                        stringResource(R.string.explore_plus_check_online),
                        style = RovaTheme.typography.labelSmall,
                        color = secondaryText,
                    )
                    else -> Unit
                }
            }
        }
    }
}

@Composable
private fun CardGrid(home: ExploreHome, actions: ExploreActions, compact: Boolean) {
    // Reference grid: a tall tinted card on the left, two shorter tinted cards stacked on the
    // right, all ending on the same baseline.
    val colors = RovaTheme.colors
    val blush = colors.primary.copy(alpha = .10f).compositeOver(colors.background)
    val sage = colors.illustrationFoliage.copy(alpha = 0.2f).compositeOver(colors.background)
    Row(
        modifier = Modifier.padding(horizontal = 12.dp).fillMaxSize(),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        TintedCard(
            container = colors.primary.copy(alpha = 0.12f).compositeOver(colors.background),
            modifier = Modifier.weight(1f).fillMaxHeight(),
            artwork = R.drawable.awareness_hills,
            onClick = { actions.onLocalAwareness(home.placeId) },
        ) {
            IconTile(Icons.Outlined.Eco, tile = colors.primary.copy(alpha = 0.18f), tint = colors.textAccent)
            Spacer(Modifier.height(7.dp))
            Text(stringResource(R.string.explore_local_awareness).replaceFirst(" ", "\n"), style = if (compact) RovaTheme.typography.titleSmall else RovaTheme.typography.title, color = colors.textAccent)
        }
        Column(Modifier.weight(1f).fillMaxHeight(), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            PointsCard(
                title = stringResource(R.string.explore_footprints_title),
                body = stringResource(R.string.explore_footprints_body),
                compact = compact,
                points = 1,
                container = blush,
                icon = { IconTile(Icons.Outlined.PinDrop, tile = colors.primary.copy(alpha = 0.18f), tint = colors.textAccent) },
                onClick = actions.onCommunityFootprints,
            )
            PointsCard(
                title = stringResource(R.string.explore_referral_title),
                body = stringResource(R.string.explore_referral_body),
                compact = compact,
                points = 10,
                container = sage,
                icon = { IconTile(Icons.Outlined.CardGiftcard, tile = colors.illustrationFoliage.copy(alpha = 0.3f), tint = RovaTheme.semantic.success) },
                onClick = actions.onReferral,
            )
        }
    }
}

@Composable
private fun TintedCard(container: Color, artwork: Int? = null, modifier: Modifier, onClick: () -> Unit, content: @Composable ColumnScope.() -> Unit) {
    Card(
        onClick = onClick,
        modifier = modifier,
        shape = RovaTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = container),
    ) {
        Box(Modifier.fillMaxSize()) {
            if (artwork != null) {
                RovaArtwork(artwork, Modifier.matchParentSize())
                Box(Modifier.matchParentSize().background(Brush.verticalGradient(
                    0f to container, .42f to container.copy(alpha = .68f), .72f to Color.Transparent,
                )))
            }
            Column(Modifier.fillMaxSize().padding(10.dp), content = content)
        }
    }
}

@Composable
private fun IconTile(icon: ImageVector, tile: Color, tint: Color) {
    Box(Modifier.size(30.dp).background(tile, RoundedCornerShape(12.dp)), contentAlignment = Alignment.Center) {
        Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(18.dp))
    }
}

@Composable
private fun ColumnScope.PointsCard(compact: Boolean, title: String, body: String, points: Int, container: Color, icon: @Composable () -> Unit, onClick: () -> Unit) {
    val label = if (compact) Modifier.semantics { contentDescription = "$title. $body" } else Modifier
    TintedCard(container = container, modifier = Modifier.fillMaxWidth().weight(1f).then(label), onClick = onClick) {
        if (compact) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                icon()
                RovaPointsBadge(points = points)
            }
        } else icon()
        Spacer(Modifier.height(3.dp))
        Text(title, style = if (compact) RovaTheme.typography.label else RovaTheme.typography.titleSmall, color = RovaTheme.colors.textAccent)
        if (!compact) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom) {
                Text(body, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textPrimary, modifier = Modifier.weight(1f), lineHeight = 12.sp)
                RovaPointsBadge(points = points)
            }
        }
    }
}
