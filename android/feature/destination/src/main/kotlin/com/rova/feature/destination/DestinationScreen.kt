package com.rova.feature.destination

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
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
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import com.rova.core.designsystem.component.CrowdBadge
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaCompactDialog
import com.rova.core.designsystem.component.RovaPillTag
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaSectionHeader
import com.rova.core.designsystem.component.RovaTagStyle
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.CrowdLevel
import com.rova.core.model.Destination
import com.rova.core.model.DestinationSummary
import com.rova.core.model.Photo
import com.rova.core.ui.UiStateContent
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

data class DestinationActions(
    val onBack: () -> Unit,
    val onViewOnMap: (String) -> Unit,
    val onLeaveFootprint: (String) -> Unit,
    val onCrowdInsights: (String) -> Unit,
    val onRelated: (String) -> Unit,
    val onSignIn: () -> Unit,
)

@Composable
fun DestinationRouteScreen(actions: DestinationActions, viewModel: DestinationViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val wishlistFailed = stringResource(R.string.destination_wishlist_failed)
    val noNavApp = stringResource(R.string.destination_no_navigation_app)
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(title = stringResource(R.string.destination_title), onBack = actions.onBack) {
                IconButton(onClick = viewModel::toggleWishlist, enabled = !state.wishlistPending) {
                    Icon(
                        if (state.wishlisted) Icons.Filled.Bookmark else Icons.Outlined.BookmarkBorder,
                        contentDescription = stringResource(if (state.wishlisted) R.string.destination_wishlist_remove else R.string.destination_wishlist_add),
                    )
                }
            }
            state.message?.let { message ->
                Text(
                    text = if (message == DestinationMessage.WISHLIST_FAILED) wishlistFailed else noNavApp,
                    style = RovaTheme.typography.bodySmall,
                    color = RovaTheme.semantic.error,
                    modifier = Modifier.padding(horizontal = 16.dp),
                )
                LaunchedEffect(message) {
                    kotlinx.coroutines.delay(4_000)
                    viewModel.messageShown()
                }
            }
            UiStateContent(state = state.detail, onRetry = viewModel::retry, modifier = Modifier.fillMaxSize()) { destination ->
                DestinationContent(
                    destination = destination,
                    actions = actions,
                    onNavigate = { uri ->
                        try {
                            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(uri)))
                        } catch (_: ActivityNotFoundException) {
                            viewModel.onNoNavigationApp()
                        }
                    },
                )
            }
        }
    }
    if (state.signInPrompt) {
        RovaCompactDialog(
            title = stringResource(R.string.destination_sign_in_title),
            onDismiss = viewModel::dismissSignInPrompt,
            confirmLabel = stringResource(R.string.destination_sign_in),
            onConfirm = {
                viewModel.dismissSignInPrompt()
                actions.onSignIn()
            },
            dismissLabel = stringResource(R.string.destination_not_now),
        ) {
            Text(stringResource(R.string.destination_sign_in_body), style = RovaTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun DestinationContent(destination: Destination, actions: DestinationActions, onNavigate: (String) -> Unit) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item { Photos(destination) }
        item {
            Column {
                Text(destination.name, style = RovaTheme.typography.headline, color = RovaTheme.colors.textPrimary)
                (destination.place?.name ?: destination.regionName)?.let {
                    Text(it, style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
                }
            }
        }
        item { CrowdCard(destination, onInsights = { actions.onCrowdInsights(destination.id) }) }
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                val geo = safeGeoUri(destination.navigation?.geoUri)
                if (geo != null) {
                    RovaPrimaryButton(text = stringResource(R.string.destination_navigate), onClick = { onNavigate(geo) }, modifier = Modifier.weight(1f))
                }
                RovaSecondaryButton(
                    text = stringResource(R.string.destination_view_on_map),
                    onClick = { actions.onViewOnMap(destination.id) },
                    modifier = Modifier.weight(1f),
                )
            }
        }
        destination.description?.let { description ->
            item {
                InfoCard(title = stringResource(R.string.destination_about)) {
                    Text(description, style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textPrimary)
                    destination.descriptionAttribution?.let { Credit(it.text) }
                }
            }
        }
        item { HoursCard(destination) }
        destination.provenance?.let { provenance ->
            item { Credit(stringResource(R.string.destination_source, provenance.text.ifBlank { provenance.sourceName })) }
        }
        item {
            RovaSecondaryButton(
                text = stringResource(R.string.destination_leave_footprint),
                onClick = { actions.onLeaveFootprint(destination.id) },
                modifier = Modifier.fillMaxWidth(),
            )
        }
        if (destination.related.isNotEmpty()) {
            item {
                Column {
                    RovaSectionHeader(stringResource(R.string.destination_related))
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        items(destination.related, key = { it.id }) { RelatedCard(it, onClick = { actions.onRelated(it.id) }) }
                    }
                }
            }
        }
    }
}

@Composable
private fun Photos(destination: Destination) {
    val photos = destination.photos.ifEmpty { listOfNotNull(destination.primaryPhoto) }
    if (photos.isEmpty()) {
        // 178 OSM places have no photo: say so honestly.
        PhotoUnavailable(Modifier.fillMaxWidth().height(220.dp))
        return
    }
    val pager = rememberPagerState { photos.size }
    HorizontalPager(state = pager) { page -> PhotoWithCredit(photos[page], destination.name) }
}

@Composable
private fun PhotoWithCredit(photo: Photo, name: String) {
    Column {
        AsyncImage(
            model = photo.thumbnailUrl ?: photo.url,
            contentDescription = photo.altText ?: name,
            contentScale = ContentScale.Crop,
            modifier = Modifier.fillMaxWidth().height(220.dp),
        )
        val credit = listOfNotNull(photo.credit?.text ?: photo.attribution, photo.credit?.licenseName ?: photo.license).distinct()
        if (credit.isNotEmpty()) Credit(credit.joinToString(" · "))
    }
}

@Composable
private fun CrowdCard(destination: Destination, onInsights: () -> Unit) {
    val display = crowdDisplay(destination.crowd)
    InfoCard(title = stringResource(R.string.destination_crowd_now)) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            if (display.level != null) {
                CrowdBadge(destination.crowd)
            } else {
                Text(stringResource(R.string.destination_crowd_unavailable), style = RovaTheme.typography.label, color = RovaTheme.colors.textPrimary)
            }
            if (display.simulated) RovaPillTag(stringResource(R.string.destination_crowd_simulated), style = RovaTagStyle.Muted)
        }
        display.asOf?.let { asOf ->
            Text(
                stringResource(if (display.stale) R.string.destination_crowd_stale_as_of else R.string.destination_crowd_as_of, timeFormatter.format(asOf)),
                style = RovaTheme.typography.labelSmall,
                color = RovaTheme.colors.textSecondary,
            )
        }
        RovaSecondaryButton(text = stringResource(R.string.destination_crowd_insights), onClick = onInsights, modifier = Modifier.fillMaxWidth())
    }
}

@Composable
private fun HoursCard(destination: Destination) {
    val hours = destination.openingHours
    InfoCard(title = stringResource(R.string.destination_hours)) {
        if (!hours.verified || hours.weekly.isEmpty()) {
            Text(stringResource(R.string.destination_hours_unknown), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textPrimary)
        } else {
            hours.openNow?.let {
                Text(stringResource(if (it) R.string.destination_open_now else R.string.destination_closed_now), style = RovaTheme.typography.label)
            }
            val days = stringArrayDays()
            hours.weekly.forEach { w ->
                Text("${days.getOrElse(w.dayOfWeek) { "?" }} ${w.open}–${w.close}", style = RovaTheme.typography.bodySmall)
            }
            hours.sourceName?.let { Credit(stringResource(R.string.destination_source, it)) }
        }
    }
}

@Composable
private fun stringArrayDays(): List<String> =
    java.time.DayOfWeek.entries.map { it.getDisplayName(java.time.format.TextStyle.SHORT, java.util.Locale.getDefault()) }

@Composable
private fun RelatedCard(item: DestinationSummary, onClick: () -> Unit) {
    RovaCard(modifier = Modifier.width(180.dp), onClick = onClick) {
        Box(Modifier.fillMaxWidth().height(100.dp)) {
            val photo = item.coverPhoto
            if (photo != null) {
                AsyncImage(photo.thumbnailUrl ?: photo.url, photo.altText ?: item.name, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
            } else {
                PhotoUnavailable(Modifier.fillMaxSize())
            }
        }
        Column(Modifier.padding(10.dp)) {
            Text(item.name, style = RovaTheme.typography.label, color = RovaTheme.colors.textPrimary)
            item.coverPhoto?.let { p -> (p.credit?.text ?: p.attribution)?.let { Credit(it) } }
            Spacer(Modifier.height(4.dp))
            if (crowdDisplay(item.crowd).level != null) CrowdBadge(item.crowd)
            else Text(stringResource(R.string.destination_crowd_unavailable), style = RovaTheme.typography.labelSmall)
        }
    }
}

@Composable
private fun InfoCard(title: String, content: @Composable () -> Unit) {
    RovaCard(modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(title, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
            content()
        }
    }
}

@Composable
private fun Credit(text: String) {
    Text(text, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary)
}

private val timeFormatter: DateTimeFormatter =
    DateTimeFormatter.ofLocalizedDateTime(FormatStyle.SHORT).withZone(ZoneId.systemDefault())

@Suppress("unused")
private val levels = CrowdLevel.entries
