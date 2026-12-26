package com.rova.feature.quietnearby

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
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
import androidx.compose.material.icons.outlined.Place
import androidx.compose.material.icons.outlined.Route
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Outline
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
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
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.R as DsR
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaArtwork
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
    RovaBackground(illustrated = true) {
        if (!RovaTheme.colors.isDark && RovaTheme.visualTheme == com.rova.core.model.VisualTheme.BEACH) {
            Box(Modifier.fillMaxSize().background(Brush.verticalGradient(
                0f to Color.Transparent, .35f to Color(0x66F6DAD9),
                .86f to Color(0x77F5D6D4), 1f to Color.Transparent)))
        }
        RidgeArtwork()
        Column(Modifier.fillMaxSize()) {
            MainTabHeader(onProfile = actions.onProfile)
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
    val hero = pages.getOrNull(pager.currentPage)
    val page = if (hero?.id == content.hero?.id) content else hero?.let { content.pages[it.id] }
    val scope = rememberCoroutineScope()
    val alerts = remember(hero?.id) { mutableStateOf(false) }
    if (alerts.value && hero != null && state.signedIn) {
        Dialog(onDismissRequest = { alerts.value = false }) {
            AlertRow(state, hero.id, onToggle = { onToggleAlert(hero.id) })
        }
    }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        // Units are pixels inside the 626 x 1365 approved phone. Extra height never stretches the image.
        val u = maxWidth / 626f
        // The venue-data credit line (B-31) is reserved below the approved layout.
        val credit = 28.dp
        val v = minOf(u, (maxHeight - credit) / 1050f)
        val compact = maxHeight < 535.dp
        val colors = RovaTheme.colors
        val favouriteList = page?.favourites ?: (listOfNotNull(content.hero) + content.favourites).filter { it.id != hero?.id }
        val inset = u * 21
        Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally) {
            Row(Modifier.fillMaxWidth().height(v * 70).padding(horizontal = u * 39), verticalAlignment = Alignment.CenterVertically) {
                Text(buildAnnotatedString {
                    append(stringResource(R.string.qn_title_lead))
                    append(" ")
                    withStyle(SpanStyle(color = colors.primary)) { append(stringResource(R.string.qn_title_accent)) }
                }, style = RovaTheme.typography.headline, color = colors.textPrimary,
                    fontSize = if (compact) 24.sp else 33.sp, fontWeight = FontWeight.Bold, maxLines = 1)
                Icon(Icons.Outlined.NorthEast, null, tint = colors.primary, modifier = Modifier.size(23.dp))
            }
            Row(Modifier.fillMaxWidth().padding(horizontal = inset).height(v * 61)
                .clip(CircleShape).background(colors.surfaceCard.copy(alpha = .83f))
                .clickable(onClickLabel = stringResource(R.string.qn_change_area), onClick = actions.onChooseArea)
                .padding(horizontal = 15.dp), verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                Icon(Icons.Outlined.Search, null, tint = colors.primary, modifier = Modifier.size(19.dp))
                Text(stringResource(R.string.qn_search_area), style = RovaTheme.typography.bodySmall, color = colors.textSecondary)
            }
            Spacer(Modifier.height(v * 5))
            if (hero != null) {
                HorizontalPager(state = pager, key = { pages[it].id },
                    modifier = Modifier.fillMaxWidth().padding(horizontal = inset).height(v * 320)) { index ->
                    val place = pages[index]
                    val condition = if (index == 0) content.heroCrowd else content.pages[place.id]?.heroCrowd ?: place.crowd
                    DestinationFrame(place, condition, state, actions, index, pages.size, compact,
                        onSave = { onToggleSaved(place.id) },
                        onAlert = { if (state.signedIn) alerts.value = true else actions.onCrowdInsights(place.id) },
                        onDot = { scope.launch { pager.animateScrollToPage(it) } })
                }
                Row(Modifier.fillMaxWidth().height(v * 88).padding(horizontal = u * 42),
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
                    Row(Modifier.clip(CircleShape).clickable { actions.onCrowdInsights(hero.id) }.padding(7.dp),
                        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                        Icon(Icons.Outlined.Groups, null, tint = colors.primary, modifier = Modifier.size(19.dp))
                        Text(stringResource(R.string.qn_crowd_insights), fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = colors.textPrimary)
                    }
                    if (hero.location != null) {
                        Box(Modifier.size(v * 76).clip(CircleShape).background(colors.primaryStrong)
                            .clickable { onNavigate(hero) }, contentAlignment = Alignment.Center) {
                            Icon(Icons.Outlined.NearMe, stringResource(R.string.qn_navigate, hero.name), tint = colors.onPrimary)
                        }
                    }
                }
            }
            Box(Modifier.fillMaxWidth().height(v * 150).padding(horizontal = u * 32), contentAlignment = Alignment.Center) {
                val alternatives = page?.alternatives.orEmpty().map { it.at(Instant.now()) }.let { all ->
                    all.filter { it.photo != null || it.label != AlternativeLabel.UNVERIFIED }.ifEmpty { all }
                }
                if (alternatives.isNotEmpty()) {
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        items(alternatives, key = { it.id }) { item ->
                            Box(Modifier.fillParentMaxWidth()) {
                                AlternativeCard(item, compact, hero?.name) { actions.onDestination(item.id) }
                            }
                        }
                    }
                } else if (page != null) {
                    Note(stringResource(if (page.alternativesStatus == AlternativesStatus.UNAVAILABLE)
                        R.string.qn_alternatives_unavailable else R.string.qn_alternatives_none))
                } else RovaSkeletonCard()
            }
            if (favouriteList.isNotEmpty()) {
                val map = { actions.onCrowdMap(hero?.id) }
                Box(Modifier.fillMaxWidth().height(v * 101).padding(horizontal = inset), contentAlignment = Alignment.Center) {
                    Canvas(Modifier.fillMaxSize()) {
                        val w = size.width
                        val h = size.height
                        repeat(8) { i ->
                            val offset = h * (.095f * i + .05f)
                            drawPath(Path().apply {
                                moveTo(0f, offset + .22f * h)
                                cubicTo(w*.27f,offset+h*.66f,w*.08f,offset-h*.46f,w*.43f,offset)
                                cubicTo(w*.56f,offset+h*.2f,w*.72f,offset-h*.21f,w*.84f,offset-h*.22f)
                            }, colors.primary.copy(alpha = .1f), style = Stroke(.55.dp.toPx()))
                        }
                    }
                    Canvas(Modifier.fillMaxWidth(.41f).height(v * 46)) {
                        val w = size.width
                        val h = size.height
                        val path = Path().apply {
                            moveTo(w*.06f,h*.62f)
                            cubicTo(w*.5f,-h*.35f,w*.16f,h*.76f,w*.51f,h*.66f)
                            cubicTo(w*.73f,h*1.1f,w*.72f,h*.22f,w*.94f,h*.3f)
                        }
                        drawPath(path, colors.primary, style = Stroke(2.dp.toPx()))
                        listOf(Offset(w*.06f,h*.62f),Offset(w*.94f,h*.3f)).forEach {
                            drawCircle(colors.primary.copy(alpha = .12f), h*.52f, it)
                            drawCircle(Color.White, h*.24f, it)
                            drawCircle(colors.primary, h*.17f, it)
                        }
                    }
                    Box(Modifier.align(Alignment.CenterEnd).size(v * 59).clip(RoundedCornerShape(12.dp))
                        .background(colors.surfaceCard.copy(alpha = .66f)).clickable(onClick = map), contentAlignment = Alignment.Center) {
                        Icon(Icons.Outlined.Layers, stringResource(R.string.qn_crowd_map), tint = colors.primary, modifier = Modifier.size(17.dp))
                    }
                }
                Row(Modifier.fillMaxWidth().height(v * 75).padding(start = u * 38, end = inset),
                    verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Outlined.AutoAwesome, null, tint = colors.primary, modifier = Modifier.size(16.dp))
                    Text(stringResource(R.string.qn_favourites_title), modifier = Modifier.weight(1f).padding(start = 6.dp),
                        fontWeight = FontWeight.Bold, fontSize = 16.sp, color = colors.textPrimary, maxLines = 1)
                    Row(Modifier.clip(CircleShape).background(colors.surfaceCard.copy(alpha = .7f))
                        .clickable(onClick = map).padding(horizontal = 11.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text(stringResource(R.string.qn_view_on_map), fontSize = 12.sp, color = colors.primary)
                        Icon(Icons.AutoMirrored.Outlined.ArrowForward, null, tint = colors.primary, modifier = Modifier.size(16.dp))
                    }
                }
                LazyRow(Modifier.fillMaxWidth().padding(horizontal = inset).height(v * 187),
                    horizontalArrangement = Arrangement.spacedBy(u * 10)) {
                    items(favouriteList, key = { it.id }) { place ->
                        FavouriteCard(place, u * 187.95f, v * 187) { actions.onDestination(place.id) }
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
    place: DestinationSummary, crowd: com.rova.core.model.CrowdCondition?, state: QuietNearbyUiState,
    actions: QuietNearbyActions, index: Int, count: Int, compact: Boolean,
    onSave: () -> Unit, onAlert: () -> Unit, onDot: (Int) -> Unit,
) {
    BoxWithConstraints(Modifier.fillMaxSize().clip(DestinationShape).border(2.dp, Color.White.copy(alpha = .82f), DestinationShape)
        .clickable(onClickLabel = stringResource(R.string.qn_open_place, place.name)) { actions.onDestination(place.id) }) {
        val u = maxWidth / 584f
        val v = maxHeight / 318f
        PhotoOrPlaceholder(place.coverPhoto?.takeIf { it.hasCredit() }, place.name)
        Box(Modifier.matchParentSize().background(Brush.verticalGradient(
            0f to Color.Black.copy(alpha = .66f), .37f to Color.Black.copy(alpha = .29f), .73f to Color.Transparent,
            1f to Color.Black.copy(alpha = .24f))))
        Row(Modifier.padding(start = u * 34, top = v * 49).fillMaxWidth(.67f), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Icon(Icons.Outlined.Place, null, tint = Color.White, modifier = Modifier.size(19.dp))
            Column {
                Text(place.name, color = Color.White, fontSize = if (compact) 15.sp else 17.sp,
                    fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                place.regionName?.let { Text(it, color = Color.White, fontSize = 11.sp, maxLines = 1) }
            }
        }
        val saved = state.isSaved(place.id)
        Box(Modifier.align(Alignment.TopEnd).padding(top = v * 28, end = u * 22).size(u * 61)
            .clip(RoundedCornerShape(12.dp)).background(Color.Black.copy(alpha = .43f))
            .border(1.dp, Color.White.copy(alpha = .68f), RoundedCornerShape(12.dp))
            .clickable(enabled = place.id !in state.wishlistPending, onClick = onSave), contentAlignment = Alignment.Center) {
            Icon(if (saved) Icons.Filled.Bookmark else Icons.Outlined.BookmarkBorder,
                stringResource(if (saved) R.string.qn_unsave else R.string.qn_save), tint = Color.White, modifier = Modifier.size(19.dp))
        }
        Box(Modifier.align(Alignment.BottomEnd).padding(end = u * 18, bottom = v * 60).clickable(onClick = onAlert)) {
            HeroCrowdBadge(crowd, compact)
        }
        if (count > 1) Row(Modifier.align(Alignment.BottomStart).padding(start = u * 31, bottom = v * 10)) {
            repeat(count) { dot ->
                Box(Modifier.size(u * 32, v * 44).clickable(onClickLabel = stringResource(R.string.qn_show_page, dot + 1)) { onDot(dot) },
                    contentAlignment = Alignment.Center) {
                    Box(Modifier.size(u * 13).background(Color.White.copy(alpha = if (index == dot) 1f else .55f), CircleShape))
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
private fun AlternativeCard(item: AlternativeItem, compact: Boolean, referenceName: String?, onClick: () -> Unit) {
    Box(Modifier.fillMaxSize().clip(RoundedCornerShape(22.dp)).background(RovaTheme.colors.surfaceCard.copy(alpha = .54f)).border(1.dp, Color.White.copy(alpha = .7f), RoundedCornerShape(22.dp)).clickable(onClick = onClick), contentAlignment = Alignment.Center) {
        Row(Modifier.fillMaxSize().padding(horizontal = 9.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            if (item.photo != null) Box(Modifier.size(width = if (compact) 65.dp else 86.dp, height = if (compact) 57.dp else 75.dp).clip(RoundedCornerShape(14.dp)).background(RovaTheme.colors.surfaceSecondary)) {
                PhotoOrPlaceholder(item.photo, item.name)
            }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                AlternativeLabelRow(item.label, item.crowd)
                Text(item.name, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary, maxLines = 1, overflow = TextOverflow.Ellipsis)
                val distance = item.distanceMeters?.let { stringResource(R.string.qn_distance_km, formatKm(it)) }
                    ?: item.distanceFromReferenceMeters?.takeIf { referenceName != null }
                        ?.let { stringResource(R.string.qn_distance_from, formatKm(it), referenceName!!) }
                val temporary = if ((item.crowd.displayState() as? CrowdDisplayState.Typical)?.liveTemporarilyUnavailable == true) {
                    stringResource(DsR.string.rova_ds_crowd_temporarily_unavailable)
                } else null
                val credit = if (item.crowd.creditsBestTime()) stringResource(DsR.string.rova_ds_crowd_besttime_credit) else null
                val details = listOfNotNull(distance, temporary, credit)
                if (details.isNotEmpty()) Text(details.joinToString(" · "), style = RovaTheme.typography.labelSmall,
                    color = RovaTheme.colors.textSecondary, maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
            Icon(Icons.AutoMirrored.Outlined.ArrowForward, null, tint = RovaTheme.semantic.success, modifier = Modifier.size(32.dp).background(RovaTheme.semantic.success.copy(alpha = .17f), CircleShape).padding(6.dp))
        }
    }
}

@Composable
private fun AlternativeLabelRow(label: AlternativeLabel, crowd: com.rova.core.model.CrowdCondition?) {
    val state = crowd.displayState()
    val text = when (label) {
        AlternativeLabel.QUIETER -> stringResource(R.string.qn_label_quieter)
        AlternativeLabel.LOW_NOW -> stringResource(R.string.qn_label_low_now)
        AlternativeLabel.UNVERIFIED -> when (state) {
            is CrowdDisplayState.Typical, CrowdDisplayState.TypicallyClosed,
            CrowdDisplayState.TemporarilyUnavailable -> crowdStateLabel(state)
            else -> stringResource(R.string.qn_label_unverified)
        }
    }
    val color = if (label == AlternativeLabel.UNVERIFIED) RovaTheme.colors.textSecondary else RovaTheme.semantic.success
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        if (label != AlternativeLabel.UNVERIFIED) Icon(Icons.Outlined.Eco, contentDescription = null, tint = color, modifier = Modifier.size(16.dp))
        Text(text, style = RovaTheme.typography.labelSmall, color = color, maxLines = 2, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
private fun FavouriteCard(place: DestinationSummary, width: Dp, height: Dp, onClick: () -> Unit) {
    val colors = RovaTheme.colors
    val shape = RoundedCornerShape(16.dp)
    Column(Modifier.size(width, height).clip(shape).background(colors.surfaceCard.copy(alpha = .5f))
        .border(1.dp, Color.White.copy(alpha = .76f), shape).clickable(onClick = onClick).padding(5.dp),
        verticalArrangement = Arrangement.SpaceBetween) {
        Box(Modifier.fillMaxWidth().height(height * .43f).clip(RoundedCornerShape(12.dp))) {
            PhotoOrPlaceholder(place.coverPhoto?.takeIf { it.hasCredit() }, place.name)
        }
        Text(place.name, color = colors.textPrimary, fontSize = 12.sp, lineHeight = 14.sp, fontWeight = FontWeight.Bold,
            maxLines = 1, overflow = TextOverflow.Ellipsis)
        CompactCrowd(place.crowd)
        place.distanceMeters?.let {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                Icon(Icons.Outlined.Route, null, modifier = Modifier.size(12.dp), tint = colors.textSecondary)
                Text(stringResource(R.string.qn_distance_km, formatKm(it)), fontSize = 11.sp, lineHeight = 12.sp, color = colors.textPrimary)
            }
        }
    }
}

@Composable
private fun PhotoOrPlaceholder(photo: Photo?, name: String) {
    if (photo != null) {
        // Only the private variant packages credited Commons files. Match the source file, never a place name.
        val assets = LocalContext.current.assets
        val model = remember(assets, photo) {
            val uri = Uri.parse(photo.url)
            val file = uri.lastPathSegment
            if (uri.host == "upload.wikimedia.org" && file != null && assets.list("nearby")?.contains(file) == true) {
                "file:///android_asset/nearby/$file"
            } else photo.thumbnailUrl ?: photo.url
        }
        AsyncImage(model, name, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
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
