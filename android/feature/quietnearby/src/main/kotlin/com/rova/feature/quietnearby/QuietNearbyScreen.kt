package com.rova.feature.quietnearby

import com.rova.core.ui.tabReveal
import com.rova.core.designsystem.component.RovaArtwork
import androidx.compose.ui.graphics.Color
import androidx.compose.material.icons.outlined.Place
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.material.icons.outlined.Search
import androidx.compose.foundation.LocalIndication
import androidx.compose.foundation.clickable
import androidx.compose.foundation.indication
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.requiredHeight
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.runtime.movableContentOf
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.res.painterResource
import androidx.compose.runtime.remember
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.window.Dialog
import androidx.compose.foundation.layout.BoxWithConstraints
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.material.icons.outlined.Info
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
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
import androidx.compose.material3.Icon
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Outline
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.toggleableState
import androidx.compose.ui.state.ToggleableState
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.sp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.R as DsR
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaCompactDialog
import com.rova.core.designsystem.component.RovaSkeletonCard
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaStatusBanner
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.component.crowdStateLabel
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.CrowdDisplayState
import com.rova.core.model.DestinationSummary
import com.rova.core.model.Photo
import com.rova.core.model.creditsBestTime
import com.rova.core.model.displayState
import com.rova.core.ui.MainTabHeader
import com.rova.core.ui.UiStateContent
import com.rova.core.ui.VenueDataCredit
import com.rova.core.ui.destinationImage
import java.time.Instant
import java.util.Locale
import kotlinx.coroutines.launch

data class QuietNearbyActions(
    val onNotifications: () -> Unit,
    val onProfile: () -> Unit,
    val onDestination: (id: String) -> Unit,
    val onCrowdInsights: (id: String) -> Unit,
    val onCrowdMap: (focusDestinationId: String?) -> Unit,
    val onChooseArea: () -> Unit,
    val onSignIn: () -> Unit,
)

@Composable
fun QuietNearbyRouteScreen(actions: QuietNearbyActions, viewModel: QuietNearbyViewModel = hiltViewModel()) {
    com.rova.core.ui.RefreshOnReconnect(viewModel::refresh)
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
                // Only the chosen destination is handed off, never the user's location.
                val destination = hero.location ?: return@QuietNearbyScreen
                val directions = Uri.parse("https://www.google.com/maps/dir/").buildUpon()
                    .appendQueryParameter("api", "1")
                    .appendQueryParameter("destination", "${destination.latitude},${destination.longitude}")
                    .build()
                try {
                    context.startActivity(Intent.createChooser(Intent(Intent.ACTION_VIEW, directions), null))
                } catch (_: ActivityNotFoundException) {
                    viewModel.onNoNavigationApp()
                }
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
    val alpine = RovaTheme.visualTheme == com.rova.core.model.VisualTheme.MOUNTAIN
    RovaBackground(illustrated = !alpine) {
        if (!RovaTheme.colors.isDark && RovaTheme.visualTheme == com.rova.core.model.VisualTheme.BEACH) {
            Box(Modifier.fillMaxSize().background(Brush.verticalGradient(
                0f to Color.Transparent, .35f to Color(0x66F6DAD9),
                .86f to Color(0x77F5D6D4), 1f to Color.Transparent)))
        }
        RidgeArtwork()
        if (alpine) HeaderContours()
        Column(Modifier.fillMaxSize()) {
            MainTabHeader(onProfile = actions.onProfile)
            state.message?.let { message ->
                RovaStatusBanner(text = messageText(message), kind = StateViewKind.ERROR)
                LaunchedEffect(message) {
                    kotlinx.coroutines.delay(5_000)
                    onMessageShown()
                }
            }
            QuietNearbyBody(state, actions, onRetry, onRefresh, onToggleSaved, onToggleAlert, onNavigate)
        }
    }
}

/** Everything below the header: pull to refresh around the state views and the content list. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun QuietNearbyBody(
    state: QuietNearbyUiState,
    actions: QuietNearbyActions,
    onRetry: () -> Unit,
    onRefresh: () -> Unit,
    onToggleSaved: (String) -> Unit,
    onToggleAlert: (String) -> Unit,
    onNavigate: (DestinationSummary) -> Unit,
) {
    // Movable, so a switch between content and offline keeps the pager page and scroll positions.
    val latestActions by rememberUpdatedState(actions)
    val latestToggleSaved by rememberUpdatedState(onToggleSaved)
    val latestToggleAlert by rememberUpdatedState(onToggleAlert)
    val latestNavigate by rememberUpdatedState(onNavigate)
    val contentList = remember {
        movableContentOf<QuietNearbyContent, QuietNearbyUiState> { content, current ->
            QuietNearbyContentList(content, current, latestActions, latestToggleSaved, latestToggleAlert, latestNavigate)
        }
    }
    PullToRefreshBox(isRefreshing = state.isRefreshing, onRefresh = onRefresh, modifier = Modifier.fillMaxSize()) {
        when {
            state.areaRequired -> NoAreaState(actions.onChooseArea)
            state.content is UiState.Loading -> LoadingState()
            state.content is UiState.Content -> contentList(state.content.data, state)
            else -> UiStateContent(
                state = state.content,
                onRetry = onRetry,
                onSignIn = actions.onSignIn,
                emptyTitle = stringResource(R.string.qn_empty_title),
                emptyMessage = stringResource(R.string.qn_empty_message),
                modifier = Modifier.fillMaxSize(),
            ) { content -> contentList(content, state) }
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
        QuietNearbyMessage.REFRESH_FAILED -> R.string.qn_refresh_failed
    },
)

@Composable
private fun NoAreaState(onChooseArea: () -> Unit) {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        RovaStateView(
            kind = StateViewKind.PERMISSION_DENIED,
            title = stringResource(R.string.qn_no_area_title),
            message = stringResource(R.string.qn_no_area_message),
            actionLabel = stringResource(R.string.qn_choose_area),
            onAction = onChooseArea,
        )
    }
}

@Composable
private fun LoadingState() {
    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        repeat(3) { RovaSkeletonCard(Modifier.fillMaxWidth().weight(1f)) }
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
    val pages = remember(content.hero, content.favourites) { content.carousel() }
    val pager = rememberPagerState(pageCount = { pages.size })
    // The settled page, so nothing under the card recomposes or loads images while it is moving.
    val hero = pages.getOrNull(pager.settledPage)
    val page = if (hero?.id == content.hero?.id) content else hero?.let { content.pages[it.id] }
    val scope = rememberCoroutineScope()
    val alerts = remember(hero?.id) { mutableStateOf(false) }
    if (alerts.value && hero != null && state.signedIn) {
        Dialog(onDismissRequest = { alerts.value = false }) {
            AlertRow(state, hero.id, onToggle = { onToggleAlert(hero.id) })
        }
    }
    BoxWithConstraints(Modifier.fillMaxSize().pullCarrier()) {
        val u = maxWidth / 626f
        val compact = maxHeight < 535.dp
        val titleHeight = if (compact) 35.dp else 44.dp
        val searchHeight = (maxWidth * .146f).coerceIn(48.dp, 72.dp)
        // The venue-data credit line (B-31) is reserved below the approved layout.
        val credit = 28.dp
        val available = maxHeight - titleHeight - searchHeight - 8.dp - credit
        val actionHeight = (available * .091f).coerceAtLeast(30.dp)
        val alternativesHeight = (available * .066f).coerceAtLeast(24.dp)
        val favouritesHeight = (available * .081f).coerceAtLeast(27.dp)
        val v = (available - actionHeight - alternativesHeight - favouritesHeight).coerceAtLeast(0.dp) / 706f
        val colors = RovaTheme.colors
        val favouriteList = page?.favourites ?: (listOfNotNull(content.hero) + content.favourites).filter { it.id != hero?.id }
        val inset = u * 21
        val favouriteSlots = if (maxWidth >= 340.dp) 3 else 2
        Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally) {
            Row(Modifier.fillMaxWidth().tabReveal(0).height(titleHeight).padding(horizontal = u * 39), verticalAlignment = Alignment.CenterVertically) {
                Text(buildAnnotatedString {
                    append(stringResource(R.string.qn_title_lead))
                    append(" ")
                    withStyle(SpanStyle(color = if (colors.isDark) colors.textPrimary else colors.primary)) { append(stringResource(R.string.qn_title_accent)) }
                }, style = RovaTheme.typography.headline, color = colors.textPrimary,
                    fontSize = if (compact) 24.sp else 33.sp, fontWeight = FontWeight.Bold, maxLines = 1)
                Icon(Icons.Outlined.NorthEast, null, tint = colors.primary, modifier = Modifier.size(23.dp))
            }
            com.rova.core.ui.RovaSearchPill("Take me to\u2026", actions.onChooseArea)
            Spacer(Modifier.height(5.dp))
            if (hero != null) {
                // Neighbours are composed ahead, so their photos are not decoded mid-swipe.
                HorizontalPager(state = pager, key = { pages[it].id }, beyondViewportPageCount = 1,
                    modifier = Modifier.fillMaxWidth().tabReveal(1).padding(horizontal = inset).height(v * 330)) { index ->
                    val place = pages[index]
                    val condition = if (index == 0) content.heroCrowd else content.pages[place.id]?.heroCrowd ?: place.crowd
                    DestinationFrame(place, condition, state.isSaved(place.id), place.id in state.wishlistPending,
                        index, pages.size, compact,
                        onOpen = { actions.onDestination(place.id) },
                        onSave = { onToggleSaved(place.id) },
                        onAlert = { if (state.signedIn) alerts.value = true else actions.onCrowdInsights(place.id) },
                        onDot = { scope.launch { pager.animateScrollToPage(it) } })
                }
                Row(Modifier.fillMaxWidth().tabReveal(2).height(actionHeight).padding(horizontal = u * 42),
                    verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Icon(Icons.Outlined.Route, null, tint = colors.primary, modifier = Modifier.size(19.dp))
                        Column {
                            hero.distanceMeters?.let {
                                Text(stringResource(R.string.qn_distance_km, formatKm(it)), color = colors.textPrimary,
                                    fontSize = 13.sp, fontWeight = FontWeight.Bold)
                            }
                            hero.travelMinutes?.let { Text(stringResource(R.string.qn_minutes, it), fontSize = 11.sp, color = colors.textSecondary) }
                        }
                    }
                    // 48 dp hit area; the ripple and the drawn row keep their size.
                    val insights = remember { MutableInteractionSource() }
                    Box(Modifier.requiredHeight(48.dp).clickable(insights, indication = null) { actions.onCrowdInsights(hero.id) },
                        contentAlignment = Alignment.Center) {
                        Row(Modifier.clip(CircleShape).indication(insights, LocalIndication.current).padding(horizontal = 5.dp, vertical = 2.dp),
                            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                            Icon(Icons.Outlined.Groups, null, tint = colors.primary, modifier = Modifier.size(19.dp))
                            Text(stringResource(R.string.qn_crowd_insights), fontSize = 13.sp, lineHeight = 16.sp, fontWeight = FontWeight.SemiBold, color = colors.textPrimary)
                        }
                    }
                    if (hero.location != null) {
                        Box(Modifier.size(actionHeight * .88f).clip(CircleShape).background(colors.primaryStrong)
                            .clickable { onNavigate(hero) }, contentAlignment = Alignment.Center) {
                            Icon(Icons.Outlined.NearMe, stringResource(R.string.qn_navigate, hero.name), tint = colors.onPrimary)
                        }
                    }
                }
            }
            val map = { actions.onCrowdMap(hero?.id) }
            val scenery = if (hero != null) {
                val trail = painterResource(R.drawable.alpine_trail)
                // Anchor to the heading and let the transparent upper ridge rise into the action row.
                Modifier.drawBehind {
                    val aspect = trail.intrinsicSize.width / trail.intrinsicSize.height
                    val width = minOf(size.width * .51f, (actionHeight + alternativesHeight).toPx() * .61f * aspect)
                    val height = width / aspect
                    translate(size.width - 25.dp.toPx() - width, size.height * .86f - height) {
                        with(trail) { draw(Size(width, height)) }
                    }
                }
            } else Modifier
            Row(Modifier.fillMaxWidth().tabReveal(3).padding(horizontal = inset).height(alternativesHeight).then(scenery),
                verticalAlignment = Alignment.CenterVertically) {
                Text("Nearby Alternatives", Modifier.weight(1f), fontWeight = FontWeight.Bold,
                    fontSize = 16.sp, color = colors.textPrimary, maxLines = 1)
                val info = remember { mutableStateOf(false) }
                // 48 dp hit area around the 17 dp icon, offset so the icon stays where it was.
                Box(Modifier.offset(x = 10.5.dp).requiredSize(48.dp).clickable { info.value = true },
                    contentAlignment = Alignment.Center) {
                    Icon(Icons.Outlined.Info, "About crowd data", Modifier.size(17.dp), tint = colors.textPrimary)
                }
                if (info.value) androidx.compose.material3.AlertDialog(
                    onDismissRequest = { info.value = false },
                    title = { Text("Nearby Alternatives") },
                    text = { Text("No data means there is no recent, reliable crowd reading. These places are nearby, but may be just as busy.") },
                    confirmButton = { androidx.compose.material3.TextButton(onClick = { info.value = false }) { Text("Got it") } })
            }
            Box(Modifier.fillMaxWidth().height(v * 185).padding(horizontal = inset), contentAlignment = Alignment.Center) {
                AlternativeWindows(page, actions.onDestination)
            }
            if (favouriteList.isNotEmpty()) {
                Row(Modifier.fillMaxWidth().height(favouritesHeight).padding(horizontal = inset),
                    verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Outlined.AutoAwesome, null, tint = colors.primary, modifier = Modifier.size(16.dp))
                    Text(stringResource(R.string.qn_favourites_title), modifier = Modifier.weight(1f).padding(start = 6.dp),
                        fontWeight = FontWeight.Bold, fontSize = 16.sp, color = colors.textPrimary, maxLines = 1)
                    Row(Modifier.clip(CircleShape).background(colors.surfaceCard.copy(alpha = .7f))
                        .clickable(onClick = map).padding(horizontal = 3.dp, vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text(stringResource(R.string.qn_view_on_map), fontSize = 12.sp, lineHeight = 15.sp, color = colors.textAccent)
                        Icon(Icons.AutoMirrored.Outlined.ArrowForward, null, tint = colors.primary, modifier = Modifier.size(16.dp))
                    }
                }
                Box(Modifier.fillMaxWidth().padding(horizontal = inset).height(v * 191)) {
                    PhotoWindows(favouriteList, favouriteSlots,
                        { it.id }, { it.name }, actions.onDestination) { place, fade ->
                        NearbyTile(place.name, place.coverPhoto, place.crowd, place.distanceMeters, place.category, true, fade)
                    }
                }
            }
            // Venues are listed here without a map; the crowd map carries its own credit. The
            // sources of the shown page (explore feed + quiet-nearby, contract 0.7.0); OpenStreetMap
            // once, and the static OSM line when the server sent none.
            VenueDataCredit(
                Modifier.fillMaxWidth().padding(horizontal = inset),
                attributions = (page ?: content).attributions,
            )
        }
    }
}

/** Its own recomposition scope: an unchanged page is skipped when other state is emitted. */
@Composable
private fun AlternativeWindows(page: QuietNearbyContent?, onDestination: (String) -> Unit) {
    // Evidence that expired since the page loaded is shown as unverified.
    val alternatives = page?.alternatives.orEmpty().map { it.at(Instant.now()) }
    if (alternatives.isNotEmpty()) {
        PhotoWindows(alternatives, 2, { it.id }, { it.name }, onDestination) { item, fade ->
            NearbyTile(item.name, item.photo, item.crowd.takeUnless { item.label == AlternativeLabel.UNVERIFIED },
                item.distanceMeters ?: item.distanceFromReferenceMeters, item.category, false, fade)
        }
    } else if (page != null) {
        Note(stringResource(if (page.alternativesStatus == AlternativesStatus.UNAVAILABLE)
            R.string.qn_alternatives_unavailable else R.string.qn_alternatives_none))
    } else RovaSkeletonCard()
}

private object DestinationShape : Shape {
    override fun createOutline(size: Size, layoutDirection: LayoutDirection, density: Density): Outline {
        val x = size.width / 584
        val y = size.height / 318
        return Outline.Generic(Path().apply {
            moveTo(2*x,68*y)
            cubicTo(2*x,40*y,18*x,23*y,46*x,23*y)
            lineTo(227*x,23*y)
            cubicTo(294*x,23*y,258*x,73*y,350*x,60*y)
            cubicTo(435*x,51*y,404*x,2*y,480*x,2*y)
            lineTo(540*x,2*y)
            cubicTo(565*x,2*y,582*x,18*y,582*x,44*y)
            lineTo(582*x,249*y)
            cubicTo(582*x,274*y,565*x,289*y,544*x,289*y)
            lineTo(499*x,289*y)
            cubicTo(462*x,289*y,464*x,316*y,421*x,316*y)
            lineTo(46*x,316*y)
            cubicTo(18*x,316*y,2*x,298*y,2*x,273*y)
            close()
        })
    }
}

@Composable
private fun DestinationFrame(
    place: DestinationSummary, crowd: com.rova.core.model.CrowdCondition?, saved: Boolean, savePending: Boolean,
    index: Int, count: Int, compact: Boolean,
    onOpen: () -> Unit, onSave: () -> Unit, onAlert: () -> Unit, onDot: (Int) -> Unit,
) {
    BoxWithConstraints(Modifier.fillMaxSize().clip(DestinationShape).border(2.dp, Color.White.copy(alpha = .82f), DestinationShape)
        .clickable(onClickLabel = stringResource(R.string.qn_open_place, place.name), onClick = onOpen)) {
        val u = maxWidth / 584f
        val v = maxHeight / 318f
        PhotoOrPlaceholder(place.coverPhoto?.takeIf { it.hasCredit() }, place.name)
        Box(Modifier.matchParentSize().background(Brush.verticalGradient(
            0f to Color.Black.copy(alpha = .66f), .37f to Color.Black.copy(alpha = .29f), .73f to Color.Transparent,
            1f to Color.Black.copy(alpha = .24f))))
        Row(Modifier.padding(start = u * 34, top = v * 49).fillMaxWidth(.67f), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Icon(Icons.Outlined.Place, null, tint = RovaTheme.colors.primary, modifier = Modifier.size(19.dp))
            Column {
                Text(place.name, color = Color.White, fontSize = if (compact) 15.sp else 17.sp,
                    fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                place.regionName?.let { Text(it, color = Color.White, fontSize = 11.sp, maxLines = 1) }
            }
        }
        // The hit area reaches 48 dp; the button is drawn at its own size in the same place.
        val saveSize = u * 61
        val saveExtra = (48.dp - saveSize).coerceAtLeast(0.dp) / 2
        val save = remember { MutableInteractionSource() }
        Box(Modifier.align(Alignment.TopEnd)
            .padding(top = (v * 28 - saveExtra).coerceAtLeast(0.dp), end = (u * 22 - saveExtra).coerceAtLeast(0.dp))
            .size(saveSize + saveExtra * 2)
            .clickable(save, indication = null, enabled = !savePending, onClick = onSave), contentAlignment = Alignment.Center) {
            Box(Modifier.size(saveSize)
                .clip(RoundedCornerShape(12.dp)).background(Color.Black.copy(alpha = .43f))
                .border(1.dp, Color.White.copy(alpha = .68f), RoundedCornerShape(12.dp))
                .indication(save, LocalIndication.current), contentAlignment = Alignment.Center) {
                Icon(if (saved) Icons.Filled.Bookmark else Icons.Outlined.BookmarkBorder,
                    stringResource(if (saved) R.string.qn_unsave else R.string.qn_save), tint = Color.White, modifier = Modifier.size(19.dp))
            }
        }
        Box(Modifier.align(Alignment.BottomEnd).padding(end = u * 18, bottom = v * 49).clickable(onClick = onAlert)) {
            HeroCrowdBadge(crowd, compact)
        }
        // 48 dp tall hit areas; the width stays the dot pitch so the dots do not move apart.
        if (count > 1) Row(Modifier.align(Alignment.BottomStart).padding(start = u * 31)) {
            repeat(count) { dot ->
                Box(Modifier.size(u * 32, 48.dp).clickable(onClickLabel = stringResource(R.string.qn_show_page, dot + 1)) { onDot(dot) },
                    contentAlignment = Alignment.BottomCenter) {
                    Box(Modifier.padding(bottom = (v * 32 - u * 13 / 2).coerceAtLeast(0.dp)).size(u * 13)
                        .background(if (index == dot) RovaTheme.colors.primary else Color.White.copy(alpha = .6f), CircleShape))
                }
            }
        }
    }
}

@Composable
private fun AlertRow(state: QuietNearbyUiState, destinationId: String, onToggle: () -> Unit) {
    val subscribed = state.quietAlertFor(destinationId) != null
    val enabled = state.alertsStatus == AlertsStatus.READY && !state.alertPending
    RovaCard(Modifier.padding(horizontal = 16.dp).fillMaxWidth()) {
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
private fun NearbyTile(name: String, photo: Photo?, crowd: com.rova.core.model.CrowdCondition?,
    distance: Double?, category: String?, favourite: Boolean, fade: () -> Float) {
    val colors = RovaTheme.colors
    val reading = reading(crowd)
    Column(Modifier.fillMaxSize()) {
        Box(Modifier.fillMaxWidth().weight(1f)) {
            PhotoOrPlaceholder(photo?.takeIf { it.hasCredit() }, name, category)
        }
        Column(Modifier.graphicsLayer { alpha = fade() }.padding(horizontal = 6.dp, vertical = 3.dp)) {
            Text(name, color = colors.textPrimary, fontSize = if (favourite) 12.sp else 13.sp,
                lineHeight = 15.sp, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                if (favourite && reading.count > 0) Box(Modifier.size(7.dp).background(reading.color, CircleShape))
                val km = distance?.let { stringResource(R.string.qn_distance_km, formatKm(it).removeSuffix(".0")) }
                Text(listOfNotNull(reading.label, km).joinToString(" \u00b7 "), fontSize = if (favourite) 10.sp else 11.sp,
                    lineHeight = 13.sp, maxLines = 1, color = colors.textSecondary, overflow = TextOverflow.Ellipsis)
            }
            reading.credit?.let { Text(it, fontSize = 9.sp, lineHeight = 11.sp, maxLines = 1, color = colors.textSecondary) }
        }
    }
}

@Composable
private fun PhotoOrPlaceholder(photo: Photo?, name: String, category: String? = null) {
    val failed = remember(photo) { mutableStateOf(false) }
    val card = postcardIndex(category, name)
    if (photo != null && !failed.value) {
        val model = destinationImage(photo.url, photo.thumbnailUrl)
        AsyncImage(model, name, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize(),
            onError = { failed.value = true })
    } else if (card != null) {
        Postcard(card)
    } else {
        PhotoUnavailable(Modifier.fillMaxSize())
    }
}

@Composable
private fun Note(text: String) {
    Text(text, style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
}

@Composable
internal fun Credit(text: String, compact: Boolean = false) {
    Text(text, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary, maxLines = if (compact) 1 else 3, overflow = TextOverflow.Ellipsis)
}

@Composable
private fun RidgeArtwork() {
    val colors = RovaTheme.colors
    if (colors.isDark) return
    val mountain = RovaTheme.visualTheme == com.rova.core.model.VisualTheme.MOUNTAIN
    Box(Modifier.fillMaxWidth().height(218.dp)) {
        RovaArtwork(if (mountain) R.drawable.pine_ridge else R.drawable.quiet_ridge, Modifier.matchParentSize())
        Box(Modifier.matchParentSize().background(androidx.compose.ui.graphics.Brush.verticalGradient(
            0f to colors.background, .45f to Color.Transparent, .76f to Color.Transparent, 1f to colors.background,
        )).background(androidx.compose.ui.graphics.Brush.horizontalGradient(
            0f to colors.background, .42f to colors.background.copy(alpha = .68f), 1f to Color.Transparent,
        )))
    }
}
