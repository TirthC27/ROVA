package com.rova.feature.hiddengems

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.MyLocation
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaOrganicImageCard
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.HiddenGem
import com.rova.core.model.PlusFeature
import com.rova.core.navigation.DestinationRoute
import com.rova.core.navigation.PlusUpgradeRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import com.rova.core.ui.UiStateContent
import java.util.Locale

internal fun distanceKm(meters: Double): String = String.format(Locale.getDefault(), "%.1f", meters / 1000.0)

@Composable
fun HiddenGemsScreen(navigator: RovaNavigator, viewModel: HiddenGemsViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val openUpgrade = { navigator.navigate(PlusUpgradeRoute(PlusFeature.HIDDEN_GEMS.name)) }
    LaunchedEffect(state.promptUpgrade) {
        if (state.promptUpgrade) {
            viewModel.onUpgradePromptShown()
            openUpgrade()
        }
    }
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(title = "", onBack = navigator::back)
            Text(
                buildAnnotatedString {
                    append(stringResource(R.string.hidden_gems_title_line1))
                    append("\n")
                    withStyle(SpanStyle(color = RovaTheme.colors.primary)) { append(stringResource(R.string.hidden_gems_title_line2)) }
                },
                style = RovaTheme.typography.display,
                color = RovaTheme.colors.textPrimary,
                modifier = Modifier.padding(horizontal = 30.dp).semantics { heading() },
            )
            when {
                state.locked -> RovaStateView(
                    kind = StateViewKind.EMPTY,
                    title = stringResource(R.string.hidden_gems_locked_title),
                    message = stringResource(R.string.hidden_gems_locked_message),
                    actionLabel = stringResource(R.string.hidden_gems_locked_action),
                    onAction = openUpgrade,
                )
                state.areaRequired -> RovaStateView(
                    kind = StateViewKind.PERMISSION_DENIED,
                    title = stringResource(R.string.hidden_gems_area_required_title),
                    message = stringResource(R.string.hidden_gems_area_required_message),
                    actionLabel = stringResource(R.string.hidden_gems_retry),
                    onAction = viewModel::load,
                )
                else -> UiStateContent(
                    state = state.gems,
                    onRetry = viewModel::load,
                    onSignIn = { navigator.navigate(SignInRoute) },
                    emptyMessage = stringResource(R.string.hidden_gems_empty),
                ) { gems ->
                    GemList(
                        gems = gems,
                        areaName = state.manualAreaName,
                        hasMore = state.nextCursor != null,
                        loadingMore = state.loadingMore,
                        onOpen = { navigator.navigate(DestinationRoute(it.destination.id)) },
                        onLoadMore = viewModel::loadMore,
                    )
                }
            }
        }
    }
}

@Composable
private fun GemList(
    gems: List<HiddenGem>,
    areaName: String?,
    hasMore: Boolean,
    loadingMore: Boolean,
    onOpen: (HiddenGem) -> Unit,
    onLoadMore: () -> Unit,
) {
    LazyColumn(
        contentPadding = PaddingValues(horizontal = 24.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
        modifier = Modifier.fillMaxSize(),
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Outlined.MyLocation, contentDescription = null, tint = RovaTheme.colors.textPrimary, modifier = Modifier.size(22.dp))
                Spacer(Modifier.size(10.dp))
                Text(areaName ?: stringResource(R.string.hidden_gems_near_you), style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary)
            }
        }
        items(gems, key = { it.id }) { gem ->
            val destination = gem.destination
            val photo = destination.coverPhoto
            RovaOrganicImageCard(
                title = destination.name,
                subtitle = destination.distanceMeters?.let { stringResource(R.string.hidden_gems_distance, distanceKm(it)) },
                onClick = { onOpen(gem) },
                onClickLabel = stringResource(R.string.hidden_gems_open, destination.name),
                minHeight = 260.dp,
            ) {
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
            }
            photo?.attribution?.let {
                Text(it, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary, modifier = Modifier.padding(top = 4.dp))
            }
        }
        if (hasMore) {
            item {
                if (loadingMore) {
                    CircularProgressIndicator(Modifier.fillMaxWidth().padding(8.dp).size(24.dp))
                } else {
                    RovaSecondaryButton(stringResource(R.string.hidden_gems_load_more), onClick = onLoadMore, modifier = Modifier.fillMaxWidth())
                }
            }
        }
    }
}
