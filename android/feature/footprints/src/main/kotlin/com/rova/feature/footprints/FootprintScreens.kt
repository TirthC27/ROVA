package com.rova.feature.footprints

import androidx.compose.foundation.lazy.LazyRow
import com.rova.core.ui.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.layout.offset
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.ui.res.painterResource
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Icon
import com.rova.core.designsystem.displayCopy
import androidx.compose.foundation.layout.height
import androidx.compose.ui.layout.ContentScale
import coil3.compose.AsyncImage
import androidx.compose.ui.graphics.painter.ColorPainter
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.ThumbUp
import androidx.compose.material.icons.outlined.People
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaChip
import com.rova.core.designsystem.component.RovaCompactDialog
import com.rova.core.designsystem.component.RovaFilterChip
import com.rova.core.designsystem.component.RovaPillTag
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaStatusBanner
import com.rova.core.designsystem.component.RovaTagStyle
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.designsystem.component.PostArtwork
import com.rova.core.designsystem.component.IntegratedScene
import com.rova.core.designsystem.component.PostArt
import androidx.compose.foundation.border
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material.icons.filled.Check
import com.rova.core.model.CommunityFootprint
import com.rova.core.model.CommunityFootprintSort
import com.rova.core.model.ExperienceTag
import com.rova.core.model.Footprint
import com.rova.core.model.FootprintVisibility
import com.rova.core.model.PointsReason
import com.rova.core.model.ReactionKind
import com.rova.core.ui.UiStateContent
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

private val dateFormat: DateTimeFormatter = DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM)
private val dateTimeFormat: DateTimeFormatter = DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM, FormatStyle.SHORT).withZone(ZoneId.systemDefault())

internal fun ExperienceTag.label(): Int = when (this) {
    ExperienceTag.PEACEFUL -> R.string.fp_tag_peaceful
    ExperienceTag.HIDDEN_GEM -> R.string.fp_tag_hidden_gem
    ExperienceTag.WORTH_VISITING -> R.string.fp_tag_worth_visiting
    ExperienceTag.OVERCROWDED -> R.string.fp_tag_overcrowded
    ExperienceTag.DIFFICULT_TO_REACH -> R.string.fp_tag_difficult_to_reach
    ExperienceTag.BEAUTIFUL_VIEWS -> R.string.fp_tag_beautiful_views
}

@Composable
internal fun FpNotice.text(): String = serverText?.takeIf { it.isNotBlank() } ?: stringResource(
    when (kind) {
        FpNoticeKind.OFFLINE -> R.string.fp_notice_offline
        FpNoticeKind.REACTION_FAILED -> R.string.fp_notice_reaction_failed
        FpNoticeKind.OWN_FOOTPRINT -> R.string.fp_notice_own
        FpNoticeKind.REMOVED -> R.string.fp_notice_removed
        FpNoticeKind.SAVED_VERIFIED -> R.string.fp_notice_saved_verified
        FpNoticeKind.SAVED_UNVERIFIED -> R.string.fp_notice_saved_unverified
        FpNoticeKind.NOT_VERIFIED -> R.string.fp_notice_not_verified
        FpNoticeKind.SAVE_FAILED -> R.string.fp_notice_save_failed
        FpNoticeKind.DELETED -> R.string.fp_notice_deleted
        FpNoticeKind.DELETE_FAILED -> R.string.fp_notice_delete_failed
        FpNoticeKind.UPDATED -> R.string.fp_notice_updated
        FpNoticeKind.CONSENT_FAILED -> R.string.fp_notice_consent_failed
        FpNoticeKind.RATE_LIMITED -> R.string.fp_notice_rate_limited
    },
)

@Composable
private fun NoticeEffect(notice: FpNotice?, snackbar: SnackbarHostState, onShown: () -> Unit) {
    val text = notice?.text()
    LaunchedEffect(notice) {
        if (text != null) {
            onShown()
            snackbar.showSnackbar(text)
        }
    }
}

@Composable
private fun Screen(title: String, onBack: () -> Unit, snackbar: SnackbarHostState, branded: Boolean = false, content: @Composable ColumnScope.() -> Unit) {
    RovaBackground(illustrated = !branded) {
        Box(Modifier.fillMaxSize()) {
            Column(Modifier.fillMaxSize()) {
                Row(Modifier.fillMaxWidth().padding(horizontal = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                    androidx.compose.material3.IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack,
                            stringResource(com.rova.core.designsystem.R.string.rova_ds_back), tint = RovaTheme.colors.textPrimary)
                    }
                    val split = title.lastIndexOf(' ')
                    Text(androidx.compose.ui.text.buildAnnotatedString {
                        if (split < 0) append(title) else {
                            append(title.take(split + 1))
                            pushStyle(androidx.compose.ui.text.SpanStyle(color = if (RovaTheme.colors.isDark) RovaTheme.colors.textPrimary else RovaTheme.colors.primaryStrong))
                            append(title.drop(split + 1))
                            pop()
                        }
                    }, style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary,
                        modifier = if (branded) Modifier.weight(1f) else Modifier)
                    if (branded) {
                        com.rova.core.brand.RovaBrandLockup(Modifier.padding(end = 12.dp), height = 18.dp)
                    }
                }
                content()
            }
            SnackbarHost(snackbar, Modifier.align(Alignment.BottomCenter))
        }
    }
}

data class FootprintsActions(
    val onBack: () -> Unit,
    val onOpen: (String) -> Unit,
    val onLeave: () -> Unit,
    val onWallet: () -> Unit,
    val onChooseArea: () -> Unit,
    val onSignIn: () -> Unit,
    val onDestination: (String) -> Unit,
)

/** INV-FP-01. */
@Composable
fun CommunityFootprintsScreen(actions: FootprintsActions, viewModel: CommunityFootprintsViewModel = hiltViewModel()) {
    com.rova.core.ui.RefreshOnReconnect(viewModel::retry)
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }
    NoticeEffect(state.notice, snackbar, viewModel::onNoticeShown)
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
    CommunityContent(state, actions, snackbar, viewModel::selectSort, viewModel::retry, viewModel::react, viewModel::loadMore)
}

@Composable
internal fun CommunityContent(
    state: CommunityFootprintsUiState, actions: FootprintsActions, snackbar: SnackbarHostState,
    select: (CommunityFootprintSort) -> Unit, retry: () -> Unit,
    react: (CommunityFootprint, ReactionKind) -> Unit, loadMore: () -> Unit,
) {
    val c = RovaTheme.colors
    val compact = RovaTheme.windowSize.height <= 680.dp
    RovaBackground(illustrated = true) {
        Box(Modifier.fillMaxSize()) {
            Column(Modifier.fillMaxSize()) {
                FeedHeader(stringResource(R.string.fp_community_title), actions.onBack) {
                    Box(Modifier.padding(start = 16.dp)) {
                        FeedLocation(state.areaName ?: stringResource(if (state.usingDeviceLocation)
                            R.string.fp_area_near_you else R.string.fp_area_choose), actions.onChooseArea, compact = true)
                    }
                }
                Row(Modifier.fillMaxWidth().padding(horizontal = ContributionSizes.inset, vertical = if (compact) 1.dp else 5.dp)
                    .height(36.dp).background(c.surfaceSecondary, RovaTheme.shapes.pill)) {
                    CommunityFootprintSort.entries.forEach { sort ->
                        val selected = state.sort == sort
                        val color by androidx.compose.animation.animateColorAsState(if (selected) c.primary else c.surfaceSecondary)
                        Box(Modifier.weight(1f).fillMaxHeight().clip(RovaTheme.shapes.pill)
                            .background(color).clickable { select(sort) }, contentAlignment = Alignment.Center) {
                            Text(stringResource(when (sort) {
                                CommunityFootprintSort.NEARBY -> R.string.fp_sort_nearby
                                CommunityFootprintSort.RECENT -> R.string.fp_sort_recent
                                CommunityFootprintSort.DISCOVERIES -> R.string.fp_sort_discoveries
                            }), style = RovaTheme.typography.label, color = if (selected) c.onPrimary else c.textPrimary)
                        }
                    }
                }
                FootprintRewardsCard(state, compact, if (state.signedIn) actions.onWallet else actions.onSignIn)
                Box(Modifier.weight(1f)) {
                    if (state.areaRequired) {
                        RovaStateView(StateViewKind.PERMISSION_DENIED, message = stringResource(R.string.fp_no_area), actionLabel = stringResource(R.string.fp_area_choose), onAction = actions.onChooseArea)
                    } else if (state.feed is UiState.Loading) {
                        ContributionLoading(true)
                    } else {
                        UiStateContent(
                            state = state.feed,
                            onRetry = retry,
                            onSignIn = actions.onSignIn,
                            emptyTitle = stringResource(R.string.fp_empty_title),
                            emptyMessage = stringResource(R.string.fp_empty_message),
                        ) { list ->
                            LazyColumn(contentPadding = PaddingValues(horizontal = ContributionSizes.inset, vertical = if (compact) 4.dp else 10.dp), verticalArrangement = Arrangement.spacedBy(ContributionSizes.gap)) {
                                items(list.items, key = { it.id }) { item ->
                                    Box(Modifier.animateItem()) {
                                        val enabled = item.id !in state.reacting
                                        if (item.photoUrl.isNullOrBlank()) {
                                            CommunityFootprintStickerCard(item, enabled, { actions.onOpen(item.id) }) { react(item, it) }
                                        } else {
                                            CommunityFootprintPhotoCard(item, enabled, { actions.onOpen(item.id) }) { react(item, it) }
                                        }
                                    }
                                }
                                if (list.nextCursor != null) {
                                    item {
                                        LaunchedEffect(list.items.size) { if (!list.loadMoreFailed) loadMore() }
                                        if (list.loadMoreFailed) RovaSecondaryButton(stringResource(R.string.fp_retry), onClick = loadMore)
                                    }
                                }
                            }
                        }
                    }
                }
                Row(Modifier.fillMaxWidth().padding(horizontal = ContributionSizes.inset, vertical = if (compact) 3.dp else 6.dp)
                    .height(48.dp).clip(RovaTheme.shapes.small).background(c.primary)
                    .clickable { if (state.signedIn) actions.onLeave() else actions.onSignIn() },
                    horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                    Icon(painterResource(com.rova.core.designsystem.R.drawable.rova_sole_mark), null, Modifier.size(27.dp), tint = c.onPrimary)
                    Text(stringResource(R.string.fp_leave), Modifier.padding(start = 6.dp),
                        color = c.onPrimary, style = RovaTheme.typography.titleSmall)
                }
            }
            androidx.compose.material3.SnackbarHost(snackbar, Modifier.align(Alignment.BottomCenter))
        }
    }
}

@Composable
private fun FootprintRewardsCard(state: CommunityFootprintsUiState, compact: Boolean, onOpen: () -> Unit) {
    val c = RovaTheme.colors
    Row(Modifier.fillMaxWidth().padding(horizontal = ContributionSizes.inset, vertical = if (compact) 3.dp else 6.dp)
        .height(if (compact) 54.dp else 60.dp).clip(RovaTheme.shapes.small).background(c.accentMuted).clickable(onClick = onOpen),
        verticalAlignment = Alignment.CenterVertically) {
        Row(Modifier.weight(1.1f).fillMaxHeight().background(c.primary), verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.Center) {
            Icon(painterResource(com.rova.core.designsystem.R.drawable.rova_sole_mark), null, Modifier.size(34.dp), tint = c.onPrimary)
            Column(Modifier.padding(start = 6.dp)) {
                val value = when {
                    !state.signedIn -> "Sign in"
                    state.pointsBalance != null -> "${state.pointsBalance} FP"
                    state.loadingPoints -> "Loading…"
                    else -> "Unavailable"
                }
                Text(value, style = RovaTheme.typography.title, fontSize = if (state.pointsBalance == null) 14.sp else 20.sp,
                    fontWeight = FontWeight.Bold, color = c.onPrimary)
                Text("1 FP per footprint", style = RovaTheme.typography.labelSmall, color = c.onPrimary)
            }
        }
        Row(Modifier.weight(1f), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
            Text("Your rewards", style = RovaTheme.typography.label, fontWeight = FontWeight.Bold, color = c.textPrimary)
            Icon(Icons.AutoMirrored.Filled.ArrowForward, null, Modifier.padding(start = 6.dp).size(18.dp), tint = c.textPrimary)
        }
    }
}

internal fun com.rova.core.model.Photo.footprintCredit(): String? =
    (credit?.text?.takeIf { it.isNotBlank() } ?: attribution)?.takeIf { it.isNotBlank() }

@Composable
private fun VerifiedLine(verified: Boolean) {
    RovaPillTag(
        stringResource(if (verified) R.string.fp_verified else R.string.fp_unverified),
        leadingIcon = if (verified) Icons.Filled.CheckCircle else null,
        style = if (verified) RovaTagStyle.Surface else RovaTagStyle.Muted,
    )
}

@Composable
private fun Reactions(item: CommunityFootprint, enabled: Boolean, onReact: (ReactionKind) -> Unit) {
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        RovaFilterChip(
            text = stringResource(R.string.fp_reaction_count, stringResource(R.string.fp_same_experience), item.sameExperienceCount),
            selected = ReactionKind.SAME_EXPERIENCE in item.myReactions,
            enabled = enabled,
            onClick = { onReact(ReactionKind.SAME_EXPERIENCE) },
            leadingIcon = Icons.Outlined.People,
        )
        RovaFilterChip(
            text = stringResource(R.string.fp_reaction_count, stringResource(R.string.fp_helpful), item.helpfulCount),
            selected = ReactionKind.HELPFUL in item.myReactions,
            enabled = enabled,
            onClick = { onReact(ReactionKind.HELPFUL) },
            leadingIcon = Icons.Outlined.ThumbUp,
        )
    }
}

/** INV-FP-03. */
@Composable
fun CommunityFootprintDetailScreen(
    onBack: () -> Unit,
    onSignIn: () -> Unit,
    onDestination: (String) -> Unit,
    viewModel: CommunityFootprintDetailViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }
    NoticeEffect(state.notice, snackbar, viewModel::onNoticeShown)
    LaunchedEffect(state.signInRequested) {
        if (state.signInRequested) {
            viewModel.onSignInHandled()
            onSignIn()
        }
    }
    DetailPage(onBack, snackbar) {
        UiStateContent(state = state.item, onRetry = viewModel::load, onSignIn = onSignIn) { item ->
            DetailContent(item, !state.reacting, viewModel::react, onDestination)
        }
    }
}

@Composable
internal fun DetailPage(back: () -> Unit, snackbar: SnackbarHostState, content: @Composable ColumnScope.() -> Unit) =
    Screen(stringResource(R.string.fp_detail_title), back, snackbar, branded = true, content = content)

@Composable
internal fun DetailContent(item: CommunityFootprint, enabled: Boolean, react: (ReactionKind) -> Unit,
                           onDestination: (String) -> Unit) {
    val colors = RovaTheme.colors
    val photo = !item.photoUrl.isNullOrBlank()
    val mediaFree = !photo && item.stickerId == null
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val footerHeight = if (mediaFree) (maxWidth * .45f).coerceAtMost(204.dp) else (maxWidth * .255f).coerceAtMost(122.dp)
        val rhythm = when {
            mediaFree -> (maxHeight * .026f).coerceIn(12.dp, 22.dp)
            photo -> 6.dp
            else -> 15.dp
        }
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).heightIn(min = maxHeight),
            verticalArrangement = Arrangement.SpaceBetween) {
            Column(Modifier.padding(horizontal = 18.dp), verticalArrangement = Arrangement.spacedBy(rhythm)) {
                if (mediaFree) {
                    androidx.compose.foundation.layout.Spacer(Modifier.height(2.dp))
                } else {
                    FootprintStamp(item)
                }
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(item.destination.name, style = RovaTheme.typography.headline.copy(fontSize = 28.sp, lineHeight = 33.sp),
                            color = colors.textPrimary)
                        PlaceRegion(item.destination.regionName)
                    }
                    PostArtwork(PostArt.DESTINATION_SIDE_ART, Modifier.fillMaxWidth(if (mediaFree) .37f else .29f))
                }
                if (item.verified) VerifiedLine(true)
                Traveller(stringResource(R.string.fp_anonymous), stringResource(R.string.fp_visited_on, dateFormat.format(item.visitedOn)))
                if (item.experienceTags.isNotEmpty()) TagChips(item.experienceTags)
                item.review?.takeIf { it.isNotBlank() }?.let {
                    Row(Modifier.fillMaxWidth().background(colors.primaryStrong.copy(alpha = .085f), RoundedCornerShape(18.dp))
                        .padding(12.dp, 10.dp), horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                        Text("“", style = RovaTheme.typography.headline, color = colors.textAccent)
                        Text(it.displayCopy(), Modifier.weight(1f), style = RovaTheme.typography.body, color = colors.textPrimary,
                            fontStyle = androidx.compose.ui.text.font.FontStyle.Italic)
                        PostArtwork(PostArt.REVIEW_FIELD_CORNER, Modifier.align(Alignment.Bottom).width(43.dp))
                    }
                }
                if (!mediaFree) DetailActions(item, enabled, react, onDestination, rhythm)
            }
            if (mediaFree) {
                Column(Modifier.padding(horizontal = 18.dp, vertical = rhythm)) {
                    DetailActions(item, enabled, react, onDestination, rhythm)
                }
            }
            Column(Modifier.fillMaxWidth().padding(top = 14.dp)) {
                Row(Modifier.padding(horizontal = 21.dp), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Icon(Icons.Outlined.Info, null, tint = colors.textSecondary)
                    Text(stringResource(R.string.fp_verified_only), style = RovaTheme.typography.bodySmall, color = colors.textSecondary)
                }
                DetailScenery(footerHeight, mediaFree)
            }
        }
    }
}

@Composable
private fun DetailActions(item: CommunityFootprint, enabled: Boolean, react: (ReactionKind) -> Unit,
                          onDestination: (String) -> Unit, rhythm: androidx.compose.ui.unit.Dp) {
    Column(verticalArrangement = Arrangement.spacedBy(rhythm)) {
        Reactions(item, enabled, react)
        RovaSecondaryButton(stringResource(R.string.fp_open_destination), onClick = { onDestination(item.destination.id) },
                    leadingIcon = Icons.Outlined.LocationOn)
    }
}

@Composable
private fun DetailScenery(height: androidx.compose.ui.unit.Dp, expanded: Boolean) {
    val base = RovaTheme.colors.primaryStrong
    val clear = base.copy(alpha = 0f)
    Box(Modifier.fillMaxWidth().height(height).clip(androidx.compose.ui.graphics.RectangleShape)
        .background(androidx.compose.ui.graphics.Brush.verticalGradient(listOf(clear, base.copy(alpha = .12f))))) {
        if (expanded) {
            PostArtwork(PostArt.POSTCARD_LANDSCAPE_CORNER, Modifier.align(Alignment.TopEnd).fillMaxWidth(.55f))
        }
        IntegratedScene(PostArt.FOOTPRINT_FOOTER_LANDSCAPE,
            Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(if (expanded) height * .67f else height)
                .offset(y = 12.dp),
            topFade = .32f, opacity = .84f, alignment = Alignment.BottomCenter, scale = 1.12f)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TagChips(tags: Set<ExperienceTag>) {
    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        ExperienceTag.entries.filter { it in tags }.forEach { RovaPillTag(stringResource(it.label())) }
    }
}

/** INV-FP-02. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun LeaveFootprintScreen(onBack: () -> Unit, onSignIn: () -> Unit, viewModel: LeaveFootprintViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }
    var savedNotice by remember { mutableStateOf<FpNotice?>(null) }
    LaunchedEffect(state.saved) {
        val saved = state.saved ?: return@LaunchedEffect
        viewModel.onSavedHandled()
        savedNotice = FpNotice(if (saved.locationVerified) FpNoticeKind.SAVED_VERIFIED else FpNoticeKind.SAVED_UNVERIFIED)
    }
    NoticeEffect(savedNotice, snackbar) { savedNotice = null }
    Screen(stringResource(R.string.fp_leave_title), onBack, snackbar, branded = true) {
        if (!state.signedIn) {
            RovaStateView(StateViewKind.SESSION_EXPIRED, message = stringResource(R.string.fp_sign_in_needed), actionLabel = stringResource(R.string.fp_sign_in), onAction = onSignIn)
            return@Screen
        }
        val upload: com.rova.core.ui.ContributionUpload = hiltViewModel()
        var uploading by remember { mutableStateOf(false) }
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 15.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            UiStateContent(
                state = state.destination,
                onRetry = viewModel::loadDestination,
                emptyMessage = stringResource(R.string.fp_no_place_nearby),
            ) { destination ->
                Text("Preview", style = RovaTheme.typography.label)
                DraftStamp(destination, state, upload.previewFor(state.photoUploadId))
            }
            if (state.choices.size > 1) {
                LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    items(state.choices.size) { index ->
                        val choice = state.choices[index]
                        val selected = (state.destination as? UiState.Content)?.data?.id == choice.id
                        val colors = RovaTheme.colors
                        val ink = if (selected) colors.onPrimary else colors.textPrimary
                        Row(Modifier.heightIn(min = 48.dp).clickable { viewModel.choose(choice) }
                            .padding(vertical = 6.dp).background(if (selected) colors.primaryStrong else colors.surfaceCard, RovaTheme.shapes.pill)
                            .border(1.dp, colors.outline, RovaTheme.shapes.pill).padding(horizontal = 12.dp),
                            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                            if (selected) Icon(Icons.Default.Check, null, Modifier.size(15.dp), tint = ink)
                            Text(choice.name, style = RovaTheme.typography.labelSmall, color = ink)
                        }
                    }
                }
            }
            Text(stringResource(R.string.fp_your_experience), style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
            ExperienceTag.entries.chunked(if (androidx.compose.ui.platform.LocalDensity.current.fontScale > 1.2f) 2 else 3).forEach { row ->
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    row.forEach { tag ->
                        val selected = tag in state.tags
                        val colors = RovaTheme.colors
                        val ink = if (selected) colors.onPrimary else colors.textPrimary
                        Row(Modifier.weight(1f).heightIn(min = 48.dp).toggleable(selected) { viewModel.toggleTag(tag) }
                            .padding(vertical = 5.dp).clip(RovaTheme.shapes.pill)
                            .background(if (selected) colors.primaryStrong else colors.surfaceCard)
                            .border(1.dp, colors.outline, RovaTheme.shapes.pill)
                            .padding(4.dp),
                            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.Center) {
                            if (selected) Icon(Icons.Default.Check, null, Modifier.size(16.dp), tint = ink)
                            Text(stringResource(tag.label()), style = RovaTheme.typography.labelSmall, color = ink,
                                textAlign = androidx.compose.ui.text.style.TextAlign.Center)
                        }
                    }
                }
            }
            OutlinedTextField(
                value = state.review,
                onValueChange = viewModel::onReview,
                label = { Text(stringResource(R.string.fp_review_label)) },
                placeholder = { Text(stringResource(R.string.fp_review_hint)) },
                trailingIcon = {
                    Column(Modifier.padding(end = 8.dp), horizontalAlignment = Alignment.End) {
                        PostArtwork(PostArt.REVIEW_FIELD_CORNER, Modifier.width(68.dp))
                        Text("${state.review.length} / ${LeaveFootprintViewModel.REVIEW_MAX}", style = RovaTheme.typography.labelSmall)
                    }
                },
                minLines = 2,
                maxLines = 4,
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth(),
            )
            ContributionMedia("footprint", state.stickerId, state.photoUploadId, !state.submitting, viewModel::onMedia, onBusy = { uploading = it })
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                Text(stringResource(R.string.fp_share_label), style = RovaTheme.typography.label, color = RovaTheme.colors.textPrimary)
                    Text(stringResource(R.string.fp_share_note), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
                }
                Switch(checked = state.share, onCheckedChange = viewModel::setShare)
            }
            Row(Modifier.background(RovaTheme.colors.surfaceCard, RoundedCornerShape(14.dp)).padding(10.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Outlined.LocationOn,null,tint = RovaTheme.colors.textSecondary)
                Text(stringResource(R.string.fp_location_note), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
            }
            state.fixProblem?.let { problem ->
                RovaStatusBanner(
                    stringResource(
                        when (problem) {
                            FixProblem.PERMISSION -> R.string.fp_fix_permission
                            FixProblem.SERVICES_OFF -> R.string.fp_fix_services_off
                            FixProblem.UNAVAILABLE -> R.string.fp_fix_unavailable
                            FixProblem.LOW_ACCURACY -> R.string.fp_fix_low_accuracy
                        },
                    ),
                    kind = StateViewKind.PERMISSION_DENIED,
                )
            }
            state.error?.let { RovaStatusBanner(it.text(), kind = StateViewKind.ERROR) }
        }
        Box(Modifier.fillMaxWidth().navigationBarsPadding().imePadding()) {
            IntegratedScene(PostArt.FOOTPRINT_FOOTER_LANDSCAPE, Modifier.align(Alignment.BottomEnd).fillMaxWidth().height(18.dp),
                topFade = .55f, opacity = .42f, alignment = Alignment.BottomCenter)
            RovaPrimaryButton(
                stringResource(R.string.fp_submit),
                leadingIcon = Icons.AutoMirrored.Outlined.Send,
                onClick = viewModel::submit,
                enabled = !uploading && !state.submitting && state.destination is UiState.Content && (state.photoUploadId != null || state.stickerId != null),
                modifier = Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 18.dp),
            )
        }
    }
    if (state.consentPrompt) {
        RovaCompactDialog(
            title = stringResource(R.string.fp_consent_title),
            onDismiss = viewModel::dismissConsent,
            confirmLabel = stringResource(R.string.fp_consent_agree),
            onConfirm = viewModel::grantConsent.takeIf { !state.consentSaving },
            dismissLabel = stringResource(R.string.fp_cancel),
        ) {
            Text(stringResource(R.string.fp_consent_message), style = RovaTheme.typography.body)
        }
    }
}

/** INV-PRF-03. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun MyFootprintsScreen(onBack: () -> Unit, onSignIn: () -> Unit, viewModel: MyFootprintsViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }
    NoticeEffect(state.notice, snackbar, viewModel::onNoticeShown)
    var deleting by remember { mutableStateOf<Footprint?>(null) }
    Screen(stringResource(R.string.fp_mine_title), onBack, snackbar) {
        UiStateContent(
            state = state.list,
            onRetry = viewModel::load,
            onSignIn = onSignIn,
            emptyTitle = stringResource(R.string.fp_mine_empty_title),
            emptyMessage = stringResource(R.string.fp_mine_empty_message),
        ) { list ->
            LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                items(list.items, key = { it.id }) { item ->
                    RovaCard(Modifier.fillMaxWidth()) {
                        Column(Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                val thumbnail = Modifier.size(84.dp, 76.dp).clip(RoundedCornerShape(14.dp))
                                if (!item.photoUrl.isNullOrBlank()) {
                                    AsyncImage(FootprintPhotoModel(item.photoUrl.orEmpty()), item.destination.name,
                                        thumbnail, placeholder = ColorPainter(RovaTheme.colors.surfaceSecondary),
                                        contentScale = ContentScale.Crop)
                                } else if (item.stickerId != null) FootprintSticker(item.stickerId, thumbnail)
                                Column(Modifier.weight(1f)) {
                                    Text(item.destination.name, style = RovaTheme.typography.titleSmall)
                                    Text(dateTimeFormat.format(item.visitedAt), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
                                }
                            }
                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                VerifiedLine(item.locationVerified)
                                RovaPillTag(stringResource(if (item.visibility == FootprintVisibility.COMMUNITY) R.string.fp_shared else R.string.fp_private))
                                if (item.pointsAwarded > 0) RovaPillTag(stringResource(R.string.fp_points_awarded, item.pointsAwarded))
                            }
                            if (item.experienceTags.isNotEmpty()) TagChips(item.experienceTags)
                            item.review?.let { Text(it.displayCopy(), style = RovaTheme.typography.body) }
                            Row {
                                TextButton(onClick = { viewModel.startEdit(item) }, enabled = !state.busy) { Text(stringResource(R.string.fp_edit)) }
                                TextButton(onClick = { deleting = item }, enabled = !state.busy) { Text(stringResource(R.string.fp_delete)) }
                            }
                        }
                    }
                }
                if (list.nextCursor != null) {
                    item {
                        LaunchedEffect(list.items.size) { if (!list.loadMoreFailed) viewModel.loadMore() }
                        if (list.loadMoreFailed) RovaSecondaryButton(stringResource(R.string.fp_retry), onClick = viewModel::loadMore)
                    }
                }
            }
        }
    }
    state.editing?.let { item ->
        var tags by rememberSaveable(item.id) { mutableStateOf(item.experienceTags.toList()) }
        val initialReview = item.review.orEmpty().displayCopy()
        var review by rememberSaveable(item.id) { mutableStateOf(initialReview) }
        var share by rememberSaveable(item.id) { mutableStateOf(item.visibility == FootprintVisibility.COMMUNITY) }
        RovaCompactDialog(
            title = stringResource(R.string.fp_edit),
            onDismiss = viewModel::cancelEdit,
            confirmLabel = stringResource(R.string.fp_save),
            onConfirm = { viewModel.saveEdit(item, tags.toSet(), if (review == initialReview) item.review.orEmpty() else review, share) },
            dismissLabel = stringResource(R.string.fp_cancel),
        ) {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                ExperienceTag.entries.forEach { tag ->
                    RovaFilterChip(stringResource(tag.label()), selected = tag in tags, onClick = { tags = if (tag in tags) tags - tag else tags + tag })
                }
            }
            OutlinedTextField(
                value = review,
                onValueChange = { if (it.length <= maxOf(review.length, LeaveFootprintViewModel.REVIEW_MAX)) review = it },
                label = { Text(stringResource(R.string.fp_review_label)) },
                modifier = Modifier.fillMaxWidth(),
            )
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(stringResource(R.string.fp_share_label), modifier = Modifier.weight(1f))
                Switch(checked = share, onCheckedChange = { share = it }, enabled = item.locationVerified)
            }
        }
    }
    deleting?.let { item ->
        RovaCompactDialog(
            title = stringResource(R.string.fp_delete_title),
            onDismiss = { deleting = null },
            confirmLabel = stringResource(R.string.fp_delete),
            onConfirm = {
                deleting = null
                viewModel.delete(item)
            },
            dismissLabel = stringResource(R.string.fp_cancel),
        ) {
            Text(stringResource(R.string.fp_delete_message), style = RovaTheme.typography.body)
        }
    }
}

/** INV-FP-04. No redemption (B-20); values only from `GET /creators/rewards`. */
@Composable
fun PointsLedgerScreen(onBack: () -> Unit, onSignIn: () -> Unit, viewModel: PointsWalletViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }
    Screen(stringResource(R.string.fp_wallet_title), onBack, snackbar) {
        UiStateContent(state = state, onRetry = viewModel::load, onSignIn = onSignIn) { wallet ->
            LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                item {
                    Column(
                        Modifier.fillMaxWidth()
                            .background(androidx.compose.ui.graphics.Brush.linearGradient(
                                listOf(RovaTheme.colors.primary, RovaTheme.colors.primaryStrong),
                            ), RoundedCornerShape(24.dp))
                            .padding(24.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        Text(stringResource(R.string.fp_wallet_balance), style = RovaTheme.typography.label, color = RovaTheme.colors.onPrimary)
                        Text(stringResource(R.string.fp_points_chip, wallet.balance), style = RovaTheme.typography.display, color = RovaTheme.colors.onPrimary)
                        wallet.note?.let { Text(it, style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.onPrimary) }
                    }
                }
                item { Text(stringResource(R.string.fp_wallet_history), style = RovaTheme.typography.titleSmall) }
                if (wallet.entries.isEmpty()) {
                    item { Text(stringResource(R.string.fp_wallet_empty), style = RovaTheme.typography.body) }
                }
                items(wallet.entries, key = { it.id }) { entry ->
                    RovaCard {
                        Row(Modifier.fillMaxWidth().padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                // Only the footprint reason has approved copy (A-COPY-12); others show delta and time only.
                                if (entry.reason == PointsReason.QUALIFYING_FOOTPRINT) {
                                    Text(stringResource(R.string.fp_reason_footprint), style = RovaTheme.typography.titleSmall)
                                }
                                Text(dateTimeFormat.format(entry.createdAt), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
                            }
                            Text(
                                if (entry.points >= 0) stringResource(R.string.fp_delta_positive, entry.points) else stringResource(R.string.fp_delta_negative, -entry.points),
                                style = RovaTheme.typography.titleSmall,
                            )
                        }
                    }
                }
                if (wallet.nextCursor != null) {
                    item {
                        LaunchedEffect(wallet.entries.size) { if (!wallet.loadMoreFailed) viewModel.loadMore() }
                        if (wallet.loadMoreFailed) RovaSecondaryButton(stringResource(R.string.fp_retry), onClick = viewModel::loadMore)
                    }
                }
            }
        }
    }
}
