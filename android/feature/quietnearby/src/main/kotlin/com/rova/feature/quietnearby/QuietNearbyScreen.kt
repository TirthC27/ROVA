package com.rova.feature.quietnearby

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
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
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowForward
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.Eco
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.Layers
import androidx.compose.material.icons.outlined.NearMe
import androidx.compose.material.icons.outlined.NorthEast
import androidx.compose.material.icons.outlined.Route
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledIconButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButtonDefaults
import androidx.compose.material3.OutlinedIconButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.toggleableState
import androidx.compose.ui.state.ToggleableState
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaChip
import com.rova.core.designsystem.component.RovaCompactDialog
import com.rova.core.designsystem.component.RovaDotMatrix
import com.rova.core.designsystem.component.RovaOrganicImageCard
import com.rova.core.designsystem.component.RovaPillTag
import com.rova.core.designsystem.component.RovaSectionHeader
import com.rova.core.designsystem.component.RovaSkeletonCard
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaStatusBanner
import com.rova.core.designsystem.component.RovaTagStyle
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.DestinationSummary
import com.rova.core.model.Photo
import com.rova.core.ui.MainTabHeader
import com.rova.core.ui.UiStateContent
import java.util.Locale

data class QuietNearbyActions(
    val onNotifications: () -> Unit,
    val onProfile: () -> Unit,
    val onDestination: (id: String) -> Unit,
    val onCrowdInsights: (id: String) -> Unit,
    val onCrowdMap: (focusDestinationId: String?) -> Unit,
    val onViewOnMap: () -> Unit,
    val onChooseArea: () -> Unit,
    val onSignIn: () -> Unit,
)

@Composable
fun QuietNearbyRouteScreen(actions: QuietNearbyActions, viewModel: QuietNearbyViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    QuietNearbyScreen(
        state = state,
        actions = actions,
        onRetry = viewModel::retry,
        onRefresh = viewModel::refresh,
        onToggleSaved = viewModel::toggleWishlist,
        onToggleAlert = viewModel::toggleQuietAlert,
        onNavigate = { hero ->
            val uri = geoUri(hero) ?: return@QuietNearbyScreen
            try {
                context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(uri)))
            } catch (_: ActivityNotFoundException) {
                viewModel.onNoNavigationApp()
            }
        },
        onMessageShown = viewModel::messageShown,
    )
    if (state.signInPrompt) {
        RovaCompactDialog(
            title = stringResource(R.string.qn_sign_in_title),
            onDismiss = viewModel::dismissSignInPrompt,
            confirmLabel = stringResource(R.string.qn_sign_in),
            onConfirm = {
                viewModel.dismissSignInPrompt()
                actions.onSignIn()
            },
            dismissLabel = stringResource(R.string.qn_not_now),
        ) {
            Text(stringResource(R.string.qn_sign_in_body), style = RovaTheme.typography.bodySmall)
        }
    }
}

/** Hands the place to an installed navigation app. ROVA claims no in-app routing. */
private fun geoUri(place: DestinationSummary): String? {
    val c = place.location ?: return null
    val lat = String.format(Locale.ROOT, "%.6f", c.latitude)
    val lon = String.format(Locale.ROOT, "%.6f", c.longitude)
    return "geo:$lat,$lon?q=$lat,$lon(${Uri.encode(place.name)})"
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun QuietNearbyScreen(
    state: QuietNearbyUiState,
    actions: QuietNearbyActions,
    onRetry: () -> Unit,
    onRefresh: () -> Unit,
    onToggleSaved: (String) -> Unit,
    onToggleAlert: (String) -> Unit,
    onNavigate: (DestinationSummary) -> Unit,
    onMessageShown: () -> Unit,
) {
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            MainTabHeader(onNotifications = actions.onNotifications, onProfile = actions.onProfile)
            state.message?.let { message ->
                RovaStatusBanner(text = messageText(message), kind = StateViewKind.ERROR)
                LaunchedEffect(message) {
                    kotlinx.coroutines.delay(5_000)
                    onMessageShown()
                }
            }
            PullToRefreshBox(isRefreshing = state.isRefreshing, onRefresh = onRefresh, modifier = Modifier.fillMaxSize()) {
                when {
                    state.areaRequired -> NoAreaState(actions.onChooseArea)
                    state.content is UiState.Loading -> LoadingState()
                    else -> UiStateContent(
                        state = state.content,
                        onRetry = onRetry,
                        onSignIn = actions.onSignIn,
                        emptyTitle = stringResource(R.string.qn_empty_title),
                        emptyMessage = stringResource(R.string.qn_empty_message),
                        modifier = Modifier.fillMaxSize(),
                    ) { content ->
                        QuietNearbyContentList(content, state, actions, onToggleSaved, onToggleAlert, onNavigate)
                    }
                }
            }
        }
    }
}

@Composable
private fun messageText(message: QuietNearbyMessage): String = stringResource(
    when (message) {
        QuietNearbyMessage.WISHLIST_FAILED -> R.string.qn_wishlist_failed
        QuietNearbyMessage.ALERT_CONSENT_REQUIRED -> R.string.qn_alert_consent_required
        QuietNearbyMessage.ALERT_FAILED -> R.string.qn_alert_failed
        QuietNearbyMessage.NO_NAVIGATION_APP -> R.string.qn_no_navigation_app
    },
)

@Composable
private fun NoAreaState(onChooseArea: () -> Unit) {
    LazyColumn(Modifier.fillMaxSize()) {
        item {
            RovaStateView(
                kind = StateViewKind.PERMISSION_DENIED,
                title = stringResource(R.string.qn_no_area_title),
                message = stringResource(R.string.qn_no_area_message),
                actionLabel = stringResource(R.string.qn_choose_area),
                onAction = onChooseArea,
            )
        }
    }
}

@Composable
private fun LoadingState() {
    LazyColumn(Modifier.fillMaxSize().padding(horizontal = 22.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        items(3) { RovaSkeletonCard(Modifier.fillMaxWidth()) }
    }
}

@Composable
private fun QuietNearbyContentList(
    content: QuietNearbyContent,
    state: QuietNearbyUiState,
    actions: QuietNearbyActions,
    onToggleSaved: (String) -> Unit,
    onToggleAlert: (String) -> Unit,
    onNavigate: (DestinationSummary) -> Unit,
) {
    LazyColumn(modifier = Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { TitleBlock(content, actions.onChooseArea) }
        content.hero?.let { hero ->
            item(key = "hero") {
                HeroSection(
                    hero = hero,
                    content = content,
                    saved = state.isSaved(hero.id),
                    savePending = hero.id in state.wishlistPending,
                    actions = actions,
                    onToggleSaved = { onToggleSaved(hero.id) },
                    onNavigate = { onNavigate(hero) },
                )
            }
            if (state.signedIn) {
                item(key = "alert") { AlertRow(state, hero.id, onToggle = { onToggleAlert(hero.id) }) }
            }
        }
        item(key = "alternatives") { AlternativesSection(content, actions.onDestination) }
        if (content.favourites.isNotEmpty()) {
            item(key = "favourites") { FavouritesSection(content.favourites, actions) }
        }
        item { Spacer(Modifier.height(96.dp)) }
    }
}

@Composable
private fun TitleBlock(content: QuietNearbyContent, onChooseArea: () -> Unit) {
    Column(Modifier.padding(start = 22.dp, end = 22.dp, top = 16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = buildAnnotatedString {
                            append(stringResource(R.string.qn_title_lead))
                            append(" ")
                            withStyle(SpanStyle(color = RovaTheme.colors.primary)) { append(stringResource(R.string.qn_title_accent)) }
                        },
                        style = RovaTheme.typography.headline,
                        color = RovaTheme.colors.textPrimary,
                    )
                    Icon(Icons.Outlined.NorthEast, contentDescription = null, tint = RovaTheme.colors.primary, modifier = Modifier.padding(start = 6.dp).size(18.dp))
                }
                Text(stringResource(R.string.qn_subtitle), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textPrimary)
            }
            RovaDotMatrix(columns = 6, rows = 6)
        }
        Spacer(Modifier.height(8.dp))
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = content.areaName?.let { stringResource(R.string.qn_area_named, it) } ?: stringResource(R.string.qn_area_device),
                style = RovaTheme.typography.label,
                color = RovaTheme.colors.textPrimary,
                modifier = Modifier.weight(1f, fill = false),
            )
            if (content.simulatedLocation) RovaPillTag(stringResource(R.string.qn_simulated_location), style = RovaTagStyle.Muted)
        }
        RovaChip(text = stringResource(R.string.qn_change_area), onClick = onChooseArea)
    }
}

@Composable
private fun HeroSection(
    hero: DestinationSummary,
    content: QuietNearbyContent,
    saved: Boolean,
    savePending: Boolean,
    actions: QuietNearbyActions,
    onToggleSaved: () -> Unit,
    onNavigate: () -> Unit,
) {
    val photo = hero.coverPhoto?.takeIf { it.hasCredit() }
    Column(Modifier.padding(horizontal = 22.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        RovaOrganicImageCard(
            title = hero.name,
            subtitle = hero.place?.adminName ?: hero.place?.name ?: hero.regionName,
            onClick = { actions.onDestination(hero.id) },
            onClickLabel = stringResource(R.string.qn_open_place, hero.name),
            minHeight = 200.dp,
            topEnd = {
                FilledIconButton(
                    onClick = onToggleSaved,
                    enabled = !savePending,
                    colors = IconButtonDefaults.filledIconButtonColors(containerColor = RovaTheme.colors.scrim, contentColor = RovaTheme.colors.onScrim),
                ) {
                    Icon(
                        if (saved) Icons.Filled.Bookmark else Icons.Outlined.BookmarkBorder,
                        contentDescription = stringResource(if (saved) R.string.qn_unsave else R.string.qn_save),
                    )
                }
            },
        ) {
            if (photo != null) {
                AsyncImage(photo.thumbnailUrl ?: photo.url, photo.altText ?: hero.name, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
            } else {
                PhotoUnavailable(Modifier.fillMaxSize())
            }
        }
        photo?.creditText()?.let { Credit(stringResource(R.string.qn_photo_credit, it)) }
        CrowdSummary(content.heroCrowd)
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            hero.distanceMeters?.let { meters ->
                Icon(Icons.Outlined.Route, contentDescription = null, tint = RovaTheme.colors.primary)
                Text(stringResource(R.string.qn_distance_km, formatKm(meters)), style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
            }
            Spacer(Modifier.weight(1f))
            RovaChip(text = stringResource(R.string.qn_crowd_insights), onClick = { actions.onCrowdInsights(hero.id) })
            OutlinedIconButton(onClick = { actions.onCrowdMap(hero.id) }) {
                Icon(Icons.Outlined.Layers, contentDescription = stringResource(R.string.qn_crowd_map), tint = RovaTheme.colors.primary)
            }
            if (hero.location != null) {
                FilledIconButton(
                    onClick = onNavigate,
                    modifier = Modifier.size(52.dp),
                    colors = IconButtonDefaults.filledIconButtonColors(containerColor = RovaTheme.colors.primaryStrong, contentColor = RovaTheme.colors.onPrimary),
                ) {
                    Icon(Icons.Outlined.NearMe, contentDescription = stringResource(R.string.qn_navigate, hero.name))
                }
            }
        }
    }
}

@Composable
private fun AlertRow(state: QuietNearbyUiState, destinationId: String, onToggle: () -> Unit) {
    val subscribed = state.quietAlertFor(destinationId) != null
    val enabled = state.alertsStatus == AlertsStatus.READY && !state.alertPending
    RovaCard(Modifier.padding(horizontal = 22.dp).fillMaxWidth()) {
        Row(
            Modifier
                .padding(16.dp)
                .semantics(mergeDescendants = true) { toggleableState = ToggleableState(subscribed) },
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(Modifier.weight(1f)) {
                Text(stringResource(R.string.qn_alert_title), style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
                Text(
                    stringResource(if (state.alertsStatus == AlertsStatus.UNAVAILABLE) R.string.qn_alert_unavailable else R.string.qn_alert_body),
                    style = RovaTheme.typography.labelSmall,
                    color = RovaTheme.colors.textSecondary,
                )
            }
            Switch(checked = subscribed, onCheckedChange = { onToggle() }, enabled = enabled)
        }
    }
}

@Composable
private fun AlternativesSection(content: QuietNearbyContent, onDestination: (String) -> Unit) {
    Column(Modifier.padding(horizontal = 22.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        RovaSectionHeader(stringResource(R.string.qn_alternatives_title))
        when (content.alternativesStatus) {
            AlternativesStatus.UNVERIFIED_ONLY -> Note(stringResource(R.string.qn_alternatives_unverified_only))
            AlternativesStatus.NONE -> Note(stringResource(R.string.qn_alternatives_none))
            AlternativesStatus.UNAVAILABLE -> Note(stringResource(R.string.qn_alternatives_unavailable))
            AlternativesStatus.AVAILABLE -> Unit
        }
        content.alternatives.forEach { item ->
            AlternativeCard(item, referenceName = content.hero?.name, onClick = { onDestination(item.id) })
        }
    }
}

@Composable
private fun AlternativeCard(item: AlternativeItem, referenceName: String?, onClick: () -> Unit) {
    RovaCard(Modifier.fillMaxWidth(), onClick = onClick) {
        Row(Modifier.padding(8.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Box(Modifier.size(width = 82.dp, height = 70.dp).background(RovaTheme.colors.surfaceSecondary, RoundedCornerShape(14.dp))) {
                PhotoOrPlaceholder(item.photo, item.name)
            }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                AlternativeLabelRow(item.label)
                Text(item.name, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
                if (item.reasons.isNotEmpty()) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        Icon(Icons.Outlined.Groups, contentDescription = null, modifier = Modifier.size(14.dp), tint = RovaTheme.colors.textSecondary)
                        Text(item.reasons.joinToString(" • "), style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textPrimary)
                    }
                }
                val distance = item.distanceMeters?.let { stringResource(R.string.qn_distance_km, formatKm(it)) }
                    ?: item.distanceFromReferenceMeters?.takeIf { referenceName != null }
                        ?.let { stringResource(R.string.qn_distance_from, formatKm(it), referenceName!!) }
                distance?.let { Text(it, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary) }
                CrowdSummary(item.crowd)
                item.photo?.creditText()?.let { Credit(stringResource(R.string.qn_photo_credit, it)) }
            }
            Icon(Icons.AutoMirrored.Outlined.ArrowForward, contentDescription = null, tint = RovaTheme.semantic.success)
        }
    }
}

@Composable
private fun AlternativeLabelRow(label: AlternativeLabel) {
    val text = stringResource(
        when (label) {
            AlternativeLabel.QUIETER -> R.string.qn_label_quieter
            AlternativeLabel.LOW_NOW -> R.string.qn_label_low_now
            AlternativeLabel.UNVERIFIED -> R.string.qn_label_unverified
        },
    )
    val color = if (label == AlternativeLabel.UNVERIFIED) RovaTheme.colors.textSecondary else RovaTheme.semantic.success
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        if (label != AlternativeLabel.UNVERIFIED) Icon(Icons.Outlined.Eco, contentDescription = null, tint = color, modifier = Modifier.size(16.dp))
        Text(text, style = RovaTheme.typography.labelSmall, color = color)
    }
}

@Composable
private fun FavouritesSection(favourites: List<DestinationSummary>, actions: QuietNearbyActions) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        RovaSectionHeader(
            text = stringResource(R.string.qn_favourites_title),
            modifier = Modifier.padding(horizontal = 22.dp),
        ) {
            RovaChip(
                text = stringResource(R.string.qn_view_on_map),
                onClick = actions.onViewOnMap,
                trailingIcon = Icons.AutoMirrored.Outlined.ArrowForward,
            )
        }
        LazyRow(contentPadding = PaddingValues(horizontal = 22.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            items(favourites, key = { it.id }) { place -> FavouriteCard(place, onClick = { actions.onDestination(place.id) }) }
        }
    }
}

@Composable
private fun FavouriteCard(place: DestinationSummary, onClick: () -> Unit) {
    val photo = place.coverPhoto?.takeIf { it.hasCredit() }
    RovaCard(Modifier.width(160.dp), onClick = onClick) {
        Box(Modifier.fillMaxWidth().height(72.dp)) { PhotoOrPlaceholder(photo, place.name) }
        Column(Modifier.padding(8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(place.name, style = RovaTheme.typography.label, color = RovaTheme.colors.textPrimary, maxLines = 2, overflow = TextOverflow.Ellipsis)
            photo?.creditText()?.let { Credit(it) }
            CrowdSummary(place.crowd)
            place.distanceMeters?.let {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    Icon(Icons.Outlined.Route, contentDescription = null, modifier = Modifier.size(14.dp), tint = RovaTheme.colors.textSecondary)
                    Text(stringResource(R.string.qn_distance_km, formatKm(it)), style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textPrimary)
                }
            }
        }
    }
}

@Composable
private fun PhotoOrPlaceholder(photo: Photo?, name: String) {
    if (photo != null) {
        AsyncImage(photo.thumbnailUrl ?: photo.url, photo.altText ?: name, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
    } else {
        PhotoUnavailable(Modifier.fillMaxSize())
    }
}

@Composable
private fun Note(text: String) {
    Text(text, style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
}

@Composable
internal fun Credit(text: String) {
    Text(text, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary, maxLines = 3, overflow = TextOverflow.Ellipsis)
}

