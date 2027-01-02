package com.rova.feature.destination

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.outlined.BarChart
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Map
import androidx.compose.material.icons.outlined.NearMe
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.LifecycleStartEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.brand.RovaWordmark
import com.rova.core.common.attribution.OpenDataAttribution
import com.rova.core.designsystem.R as DsR
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaCompactDialog
import com.rova.core.designsystem.component.crowdStateLabel
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.maps.MapCamera
import com.rova.core.maps.MapPin
import com.rova.core.maps.MapSource
import com.rova.core.maps.RovaMapContent
import com.rova.core.maps.ui.RovaMap
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdDisplayState
import com.rova.core.model.CrowdLevel
import com.rova.core.model.Destination
import com.rova.core.model.DestinationSummary
import com.rova.core.model.Photo
import com.rova.core.model.creditsBestTime
import com.rova.core.model.displayState
import com.rova.core.ui.OpenDataNotice
import com.rova.core.ui.SourceAttributionCredit
import com.rova.core.ui.UiStateContent
import java.time.Instant
import com.rova.core.ui.hasOpenDataNotice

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
    // Re-evaluates crowd expiry after the screen was stopped (device sleep); sends no request.
    LifecycleStartEffect(Unit) {
        viewModel.onStart()
        onStopOrDispose { }
    }
    val context = LocalContext.current
    val wishlistFailed = stringResource(R.string.destination_wishlist_failed)
    val noNavApp = stringResource(R.string.destination_no_navigation_app)
    RovaBackground(illustrated = true) {
        Column(Modifier.fillMaxSize()) {
            Row(Modifier.fillMaxWidth().height(48.dp), verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = actions.onBack) {
                    Icon(Icons.AutoMirrored.Outlined.ArrowBack, stringResource(R.string.go_back))
                }
                Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                    RovaWordmark(height = 14.dp, clearSpace = 0.dp)
                    Text(stringResource(R.string.destination_title), style = RovaTheme.typography.labelSmall)
                }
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
                val preview by androidx.compose.runtime.produceState<String?>(null, destination.location) {
                    value = destination.location?.let { viewModel.previewPackage(it) }
                }
                DestinationContent(
                    preview = preview,
                    destination = destination,
                    crowdNow = state.crowdNow,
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

internal const val PROVENANCE_CREDIT_TAG = "destination-provenance-credit"
internal const val ATTRIBUTION_CREDIT_TAG = "destination-attribution-credit"
internal const val OPEN_DATA_NOTICE_TAG = "destination-open-data-notice"

@Composable
internal fun DestinationContent(
    preview: String?,
    destination: Destination,
    crowdNow: Instant = Instant.now(),
    actions: DestinationActions,
    onNavigate: (String) -> Unit,
) {
    val c = RovaTheme.colors
    val t = RovaTheme.typography
    val point = destination.location
    val geo = safeGeoUri(destination.navigation?.geoUri)
    var information by remember(destination.id) { mutableStateOf(false) }
    val description = destination.description?.takeIf { it.isNotBlank() }
    val hours = destination.openingHours
    // Data credits shown on the page: provenance first, then the other server sources (contract
    // 0.6.0 `attributions`), OpenStreetMap once.
    val credits = OpenDataAttribution.distinctCredits(listOfNotNull(destination.provenance) + destination.attributions)
    val extraCredits = if (destination.provenance != null) credits.drop(1) else credits
    val licenceSources = listOfNotNull(destination.provenance) + destination.attributions
    // Provenance alone no longer needs the dialog: it is shown on the page below. The ODbL notice
    // and ROVA open-data link (when the server sends them) are only in the dialog.
    val hasInfo = destination.descriptionAttribution != null ||
        (hours.verified && hours.weekly.isNotEmpty()) || description != null || hasOpenDataNotice(licenceSources)
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val compact = maxHeight < 700.dp
        val gap = if (compact) 3.dp else 9.dp
        val inner = Modifier.fillMaxWidth().padding(horizontal = 14.dp)
        val cardWidth = (maxWidth - 38.dp) / 2
        val heroHeight = minOf(maxWidth * .54f, maxHeight * (if (compact) .235f else .27f)).coerceAtLeast(128.dp)
        val button = (heroHeight * .42f).coerceIn(60.dp, 84.dp)
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(gap)) {
            Box(Modifier.fillMaxWidth().height(heroHeight)) {
                val shape = androidx.compose.foundation.shape.GenericShape { size, _ ->
                    val w = size.width
                    val h = size.height
                    val r = h * .23f
                    moveTo(0f, 0f)
                    lineTo(w,0f)
                    lineTo(w,h - r * 1.22f)
                    cubicTo(w - r * .26f,h - r * 1.12f,w - r * .42f,h - r * 1.86f,w - r * 1.35f,h - r * 1.86f)
                    cubicTo(w - r * 2.48f,h - r * 1.86f,w - r * 2.16f,h,w - r * 4.45f,h)
                    lineTo(0f,h)
                    close()
                }
                Box(Modifier.fillMaxSize().padding(horizontal = 2.dp)
                    .clip(RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp)).then(if (geo != null) Modifier.clip(shape) else Modifier)) {
                    Photos(destination)
                }
                if (geo != null) {
                    Column(Modifier.align(Alignment.BottomEnd).padding(end = 13.dp).offset(y = 8.dp)
                        .size(button).clip(CircleShape).background(c.primaryStrong)
                        .border(2.dp,c.surfaceCard,CircleShape).clickable { onNavigate(geo) },
                        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                        Icon(Icons.Outlined.NearMe, null, tint = c.onPrimary, modifier = Modifier.size(23.dp))
                        Text(stringResource(R.string.destination_navigate), color = c.onPrimary, style = t.labelSmall)
                    }
                }
            }
            Row(inner, verticalAlignment = Alignment.Bottom) {
                Column(Modifier.weight(1f)) {
                    Text(destination.name, style = t.headline, fontSize = if (compact) 23.sp else 26.sp,
                        lineHeight = if (compact) 26.sp else 31.sp, color = c.textPrimary)
                    (destination.regionName ?: destination.place?.name)?.let {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Outlined.LocationOn, null, Modifier.size(15.dp), tint = c.primaryStrong)
                            Text(it, style = t.labelSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                    }
                }
                if (point != null) {
                    Row(Modifier.height(48.dp).clickable { actions.onViewOnMap(destination.id) },
                        verticalAlignment = Alignment.CenterVertically) {
                        Row(Modifier.background(c.primary.copy(alpha = .13f), RoundedCornerShape(12.dp)).padding(9.dp),
                            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            Icon(Icons.Outlined.Map,null,Modifier.size(17.dp))
                            Text(stringResource(R.string.destination_view_on_map), style = t.labelSmall)
                        }
                    }
                }
            }
            Row(inner.height(if (compact) 126.dp else 148.dp), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                Column(Modifier.weight(1.25f).fillMaxHeight()) {
                    Column(Modifier.fillMaxWidth().weight(1f).background(c.surfaceCard, RoundedCornerShape(14.dp))
                        .padding(horizontal = 12.dp), verticalArrangement = Arrangement.SpaceEvenly) {
                        Text(stringResource(R.string.destination_crowd_now), style = t.label)
                        val level = crowdDisplay(destination.crowd, crowdNow).level
                        Meter(level, Modifier.fillMaxWidth().height(if (compact) 15.dp else 20.dp))
                        Text(if (level == null) crowdStateLabel(destination.crowd.displayState()) else stringResource(R.string.crowd_category, LevelLabel(level)),
                            style = t.titleSmall, color = if (level == CrowdLevel.HIGH) RovaTheme.semantic.error else c.textPrimary)
                        CrowdStatus(destination.crowd, crowdNow)
                    }
                    Row(Modifier.fillMaxWidth().height(48.dp).clickable { actions.onCrowdInsights(destination.id) },
                        verticalAlignment = Alignment.CenterVertically) {
                        Row(Modifier.fillMaxWidth().background(c.surfaceSecondary, RoundedCornerShape(12.dp)).padding(8.dp),
                            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                            Icon(Icons.Outlined.BarChart, null, Modifier.size(17.dp))
                            Text(stringResource(R.string.destination_crowd_insights), style = t.labelSmall, maxLines = 1)
                            Icon(Icons.AutoMirrored.Outlined.KeyboardArrowRight, null, Modifier.size(17.dp))
                        }
                    }
                }
                if (point != null) {
                    Box(Modifier.weight(1f).fillMaxHeight().clip(RoundedCornerShape(16.dp))) {
                        val source = preview?.let { MapSource.OfflinePackageSource(it) } ?: MapSource.ConfiguredOnline
                        DestinationMap(RovaMapContent(source = source, pins = listOf(MapPin(destination.id, point, destination.name,
                            crowdDisplay(destination.crowd, crowdNow).level, true))), MapCamera.Center(point, 12.0), preview,
                            onRetry = { actions.onViewOnMap(destination.id) },
                            previewTap = { actions.onViewOnMap(destination.id) })
                    }
                }
            }
            Box(inner.height(if (compact) 49.dp else 56.dp).clip(RoundedCornerShape(15.dp)).background(c.primary.copy(alpha = .14f))
                .clickable { actions.onLeaveFootprint(destination.id) }) {
                Landscape(Modifier.align(Alignment.BottomEnd).fillMaxWidth(.62f).fillMaxHeight())
                Row(Modifier.fillMaxSize().padding(horizontal = 14.dp), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Footsteps()
                    Column(Modifier.weight(1f)) {
                        Text(stringResource(R.string.destination_leave_footprint), style = t.titleSmall)
                        Text(stringResource(R.string.visit,destination.name), style = t.labelSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    Icon(Icons.AutoMirrored.Outlined.KeyboardArrowRight, null)
                }
            }
            if (hasInfo) {
                Column(inner.clickable { information = true }) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(stringResource(if (description == null) R.string.place_information else R.string.destination_about), style = t.titleSmall)
                        Icon(Icons.Outlined.Info, stringResource(R.string.place_information),Modifier.padding(start = 6.dp).size(14.dp))
                    }
                    description?.let {
                        Text(it, style = t.bodySmall, fontSize = 13.sp, lineHeight = 16.sp,
                            maxLines = if (compact) 2 else 3, overflow = TextOverflow.Ellipsis)
                    }
                }
            }
            // Venue provenance stays visible on the page (ODbL / OSMF attribution, B-31), outside
            // the information dialog; it opens the source's copyright page.
            destination.provenance?.let { SourceAttributionCredit(it, inner.testTag(PROVENANCE_CREDIT_TAG)) }
            extraCredits.forEach { SourceAttributionCredit(it, inner.testTag(ATTRIBUTION_CREDIT_TAG)) }
            if (destination.related.isNotEmpty()) {
                Text(stringResource(R.string.destination_related), inner, style = t.titleSmall)
                LazyRow(modifier = inner, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    items(destination.related, key = { it.id }) { RelatedDestinationCard(it, cardWidth, compact, crowdNow) { actions.onRelated(it.id) } }
                }
            }
        }
    }
    if (information) {
        androidx.compose.material3.AlertDialog(onDismissRequest = { information = false },
            title = { Text(destination.name) },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    description?.let { Text(it) }
                    destination.descriptionAttribution?.let { SourceAttributionCredit(it) }
                    credits.forEach { SourceAttributionCredit(it) }
                    OpenDataNotice(licenceSources, Modifier.testTag(OPEN_DATA_NOTICE_TAG))
                    if (hours.verified && hours.weekly.isNotEmpty()) HoursCard(destination)
                }
            }, confirmButton = {
                androidx.compose.material3.TextButton(onClick = { information = false }) { Text(stringResource(android.R.string.ok)) }
            })
    }
}

@Composable
private fun Footsteps() {
    val ink = RovaTheme.colors.primaryStrong
    Canvas(Modifier.size(28.dp)) {
        val u = size.width / 28
        for (i in 0..1) {
            val x = (3 + i * 12) * u
            val y = (5 + i * 5) * u
            drawOval(ink, Offset(x,y), Size(9*u,12*u))
            drawCircle(ink, 3*u, Offset(x+4*u,y+15*u))
            repeat(4) { toe ->
                drawCircle(ink, (1.7f - .2f * toe)*u, Offset(x + (if (i == 0) 9 - toe*3 else toe*3)*u, y - (2.5f - toe*.55f)*u))
            }
        }
    }
}

/** Provenance under the crowd value: how it was obtained and whom to credit. */
@Composable
internal fun CrowdStatus(crowd: CrowdCondition?, now: Instant = Instant.now()) {
    val state = crowd.displayState(now)
    val status = when {
        state is CrowdDisplayState.Live -> stringResource(DsR.string.rova_ds_crowd_live)
        state is CrowdDisplayState.Typical && state.liveTemporarilyUnavailable ->
            stringResource(DsR.string.rova_ds_crowd_temporarily_unavailable)
        else -> crowdStatusText(crowdDisplay(crowd, now), crowd?.classification)?.let { stringResource(it) }
    }
    val credit = if (crowd.creditsBestTime(now)) stringResource(DsR.string.rova_ds_crowd_besttime_credit) else null
    val parts = listOfNotNull(status, credit)
    if (parts.isEmpty()) return
    Text(parts.joinToString(" · "), style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary)
}

@Composable
internal fun RelatedDestinationCard(
    item: DestinationSummary,
    width: androidx.compose.ui.unit.Dp,
    compact: Boolean,
    now: Instant,
    onClick: () -> Unit,
) {
    val level = crowdDisplay(item.crowd, now).level
    Column(Modifier.width(width).clip(RoundedCornerShape(14.dp)).background(RovaTheme.colors.surfaceCard).clickable(onClick = onClick)) {
        PlacePhoto(item.coverPhoto, item.name, Modifier.fillMaxWidth().aspectRatio(if (compact) 2.03f else 1.76f).clip(RoundedCornerShape(14.dp)))
        Column(Modifier.fillMaxWidth().height(53.dp).padding(horizontal = 9.dp), verticalArrangement = Arrangement.SpaceEvenly) {
            Text(item.name, style = RovaTheme.typography.label, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                val state = item.crowd.displayState()
                val credit = if (item.crowd.creditsBestTime()) stringResource(DsR.string.rova_ds_crowd_besttime_credit) else null
                if (level == null && state != CrowdDisplayState.Unavailable) {
                    Text(listOfNotNull(crowdStateLabel(state), credit).joinToString(" · "),
                        style = RovaTheme.typography.labelSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                } else {
                    if (credit == null) Meter(level, Modifier.weight(1f).height(12.dp), 6)
                    LevelPill(level)
                    credit?.let { Text(it, style = RovaTheme.typography.labelSmall, maxLines = 1) }
                }
            }
        }
    }
}

@Composable
private fun Photos(destination: Destination) {
    val photos = destination.photos.ifEmpty { listOfNotNull(destination.primaryPhoto) }
    if (photos.isEmpty()) {
        PlacePhoto(null, destination.name, Modifier.fillMaxSize())
        return
    }
    val pager = rememberPagerState { photos.size }
    HorizontalPager(state = pager, modifier = Modifier.fillMaxSize()) { page -> PhotoWithCredit(photos[page], destination.name) }
}

@Composable
private fun PhotoWithCredit(photo: Photo, name: String) {
    Box {
        PlacePhoto(photo, name, Modifier.fillMaxSize(), highQuality = true)
        val attribution = photo.credit?.text ?: photo.attribution
        val license = photo.credit?.licenseName ?: photo.license
        val credit = listOfNotNull(attribution, license?.takeUnless { attribution?.contains(it) == true })
        if (credit.isNotEmpty()) {
            var open by remember(photo) { mutableStateOf(false) }
            val label = stringResource(R.string.destination_photo_credit)
            IconButton(onClick = { open = true }, modifier = Modifier.align(Alignment.BottomStart)) {
                Icon(Icons.Outlined.Info, label, tint = Color.White,
                    modifier = Modifier.background(Color(0x99000000), CircleShape).padding(5.dp))
            }
            if (open) {
                androidx.compose.material3.AlertDialog(
                    onDismissRequest = { open = false },
                    title = { Text(label) },
                    text = { Text(credit.joinToString("\n"), Modifier.verticalScroll(rememberScrollState())) },
                    confirmButton = {
                        androidx.compose.material3.TextButton(onClick = { open = false }) {
                            Text(stringResource(android.R.string.ok))
                        }
                    },
                )
            }
        }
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
private fun stringArrayDays(): List<String> {
    // Read the locale from the configuration, not Locale.getDefault(), so that lint (NonObservableLocale) passes
    // and the labels follow a locale change (Sprint 4.5 DEF-15).
    val locale = LocalConfiguration.current.locales[0]
    return java.time.DayOfWeek.entries.map { it.getDisplayName(java.time.format.TextStyle.SHORT, locale) }
}

@Composable
private fun InfoCard(title: String, content: @Composable () -> Unit) {
    RovaCard(modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(title, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
            content()
        }
    }
}

@Composable
private fun Credit(text: String) {
    Text(text, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary)
}
