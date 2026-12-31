package com.rova.core.ui

import androidx.compose.animation.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.*
import androidx.compose.ui.graphics.painter.ColorPainter
import coil3.compose.AsyncImage
import com.rova.core.brand.RovaBrandLockup
import com.rova.core.designsystem.component.RovaSkeletonCard
import com.rova.core.model.*
import java.time.format.DateTimeFormatter

object ContributionSizes {
    const val ratio = 1.62f
    val inset = 10.dp
    val gap = 12.dp
    val stickerHeight = 108.dp
    val authorHeight = 52.dp
    val reactionHeight = 44.dp
    val shape = RoundedCornerShape(16.dp)
}

@Composable
fun FeedHeader(title: String, back: () -> Unit, add: (() -> Unit)? = null, location: @Composable () -> Unit) {
    val c = RovaTheme.colors
    Box(Modifier.fillMaxWidth()) {
        com.rova.core.designsystem.component.TravelLandscape(Modifier.matchParentSize())
        Column {
            Box(Modifier.fillMaxWidth().height(44.dp), contentAlignment = Alignment.Center) {
                IconButton(back, Modifier.align(Alignment.CenterStart)) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back", tint = c.textPrimary)
                }
                if (add == null) RovaBrandLockup(height = 21.dp)
                else {
                    Text(title, Modifier.fillMaxWidth().padding(horizontal = 50.dp), style = RovaTheme.typography.title,
                        color = c.textPrimary, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    IconButton(add, Modifier.align(Alignment.CenterEnd).padding(end = 6.dp)) {
                        Icon(Icons.Filled.Add, "Add contribution", Modifier.size(32.dp)
                            .background(c.primary, RoundedCornerShape(9.dp)).padding(4.dp), tint = c.onPrimary)
                    }
                }
            }
            if (add == null) Text(title, Modifier.padding(horizontal = 16.dp), style = RovaTheme.typography.headline,
                fontSize = 23.sp, fontWeight = FontWeight.Bold, color = c.textPrimary)
            location()
        }
    }
}

@Composable
fun FeedLocation(area: String, onChoose: () -> Unit, compact: Boolean = false) {
    val c = RovaTheme.colors
    val shape = RoundedCornerShape(if (compact) 22.dp else 10.dp)
    Row(Modifier.height(48.dp).widthIn(max = 245.dp).clickable(onClick = onChoose).padding(vertical = 6.dp)
        .clip(shape).background(c.surfaceCard.copy(alpha = .82f)).border(1.dp, c.outline.copy(alpha = .45f), shape)
        .padding(horizontal = 10.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(Icons.Filled.LocationOn, null, Modifier.size(18.dp), tint = c.textPrimary)
        Crossfade(area, Modifier.weight(1f, fill = false)) {
            Text(it, Modifier.padding(horizontal = 6.dp), style = RovaTheme.typography.label,
                color = c.textPrimary, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
        Icon(Icons.Filled.KeyboardArrowDown, "Change area", Modifier.size(18.dp), tint = c.textPrimary)
    }
}

@Composable
fun ContributionLoading(community: Boolean) {
    Column(Modifier.padding(ContributionSizes.inset), verticalArrangement = Arrangement.spacedBy(ContributionSizes.gap)) {
        repeat(3) { i ->
            Column(Modifier.clip(ContributionSizes.shape)) {
                RovaSkeletonCard(Modifier.fillMaxWidth().then(if (i == 1) Modifier.height(ContributionSizes.stickerHeight)
                    else Modifier.aspectRatio(ContributionSizes.ratio)))
                RovaSkeletonCard(Modifier.fillMaxWidth().height(ContributionSizes.authorHeight +
                    if (community) ContributionSizes.reactionHeight + 1.dp else 0.dp))
            }
        }
    }
}

@Composable
private fun FeedText(text: String, size: Int, color: Color, lines: Int = 1, bold: Boolean = false, modifier: Modifier = Modifier) {
    Text(text, modifier, style = RovaTheme.typography.body, fontSize = size.sp, lineHeight = (size + 3).sp,
        fontWeight = if (bold) FontWeight.Bold else FontWeight.Normal, color = color,
        maxLines = lines, overflow = TextOverflow.Ellipsis)
}

@Composable
private fun ContributionCard(
    photo: String?, sticker: String?, fallback: String, heading: String, message: String, local: Boolean,
    onOpen: (() -> Unit)?, footer: @Composable ColumnScope.() -> Unit,
) {
    val c = RovaTheme.colors
    val illustrated = photo.isNullOrBlank()
    val ink = if (illustrated) c.textPrimary else c.onScrim
    val copy: @Composable () -> Unit = {
        if (local) {
            FeedText(heading.uppercase(), 10, c.textPrimary, bold = true,
                modifier = Modifier.background(c.accentMuted, RoundedCornerShape(6.dp)).padding(horizontal = 9.dp, vertical = 4.dp))
        } else FeedText(heading, 17, ink, bold = true)
        Spacer(Modifier.height(4.dp))
        FeedText(message, if (!local) 13 else if (illustrated) 17 else 22, ink, if (local) 3 else 2, local)
    }
    Surface(Modifier.fillMaxWidth().then(if (onOpen == null) Modifier else Modifier.clickable(onClick = onOpen)), shape = ContributionSizes.shape,
        color = c.surfaceCard, shadowElevation = 2.dp) {
        Column {
            if (illustrated) {
                Row(Modifier.fillMaxWidth().height(ContributionSizes.stickerHeight).padding(horizontal = 10.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    StickerArt(sticker, Modifier.fillMaxWidth(.33f).fillMaxHeight().padding(4.dp), fallback)
                    if (!local) VerticalDivider(Modifier.height(62.dp), color = c.outline.copy(alpha = .45f))
                    Column(Modifier.padding(horizontal = 10.dp)) { copy() }
                }
            } else {
                Box(Modifier.fillMaxWidth().aspectRatio(ContributionSizes.ratio).clip(RoundedCornerShape(10.dp))
                    .background(c.surfaceSecondary)) {
                    // A static placeholder: no skeleton blink when a cached photo comes back on revisits.
                    var failed by remember(photo) { mutableStateOf(false) }
                    AsyncImage(if (local) photo else FootprintPhotoModel(photo), null, Modifier.fillMaxSize(),
                        placeholder = ColorPainter(c.surfaceSecondary),
                        onSuccess = { failed = false }, onError = { failed = true }, contentScale = ContentScale.Crop)
                    if (failed && local) StickerArt(sticker, Modifier.fillMaxSize().padding(28.dp), fallback)
                    Box(Modifier.matchParentSize().background(Brush.verticalGradient(
                        .15f to Color.Transparent, 1f to Color.Black.copy(alpha = .82f))))
                    Column(Modifier.align(Alignment.BottomStart).padding(14.dp)) { copy() }
                }
            }
            footer()
        }
    }
}

@Composable
private fun RowScope.Attribution(name: String?, location: String) {
    val c = RovaTheme.colors
    val display = name?.replace(Regex("""(?i)\s*\((demo|simulated)\)"""), "")?.takeIf { it.isNotBlank() } ?: "Anonymous"
    Box(Modifier.size(33.dp).background(c.accentMuted, CircleShape), contentAlignment = Alignment.Center) {
        if (name.isNullOrBlank()) Icon(Icons.Outlined.Person, null, Modifier.size(20.dp), tint = c.textPrimary)
        else FeedText(display.trim().split(' ').filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1) }.uppercase(),
            12, c.textPrimary, bold = true)
    }
    Column(Modifier.weight(1f).padding(horizontal = 8.dp)) {
        FeedText(display, 13, c.textPrimary, bold = true)
        FeedText(location, 11, c.textSecondary)
    }
}

@Composable
private fun Action(icon: ImageVector, label: String, count: Int, active: Boolean, enabled: Boolean,
                   modifier: Modifier, showLabel: Boolean = false, click: () -> Unit) {
    val c = RovaTheme.colors
    val background by animateColorAsState(if (active) c.primary else Color.Transparent)
    val text by animateColorAsState(if (active) c.onPrimary else c.textPrimary)
    Row(modifier.fillMaxHeight().clip(RoundedCornerShape(12.dp)).background(background)
        .semantics { selected = active }.clickable(enabled = enabled, role = Role.Button, onClick = click),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.Center) {
        Icon(icon, if (showLabel) null else label, Modifier.size(17.dp), tint = text)
        if (showLabel) FeedText(label, 11, text, bold = true, modifier = Modifier.weight(1f, false).padding(start = 5.dp))
        FeedText(count.toString(), 12, text, modifier = Modifier.padding(start = 4.dp))
    }
}

@Composable
fun LocalAwarenessPhotoCard(tip: LocalAwarenessTip, enabled: Boolean, open: () -> Unit, vote: (VoteValue) -> Unit) =
    AwarenessCard(tip, tip.photoUrl, enabled, open, vote)

@Composable
fun LocalAwarenessStickerCard(tip: LocalAwarenessTip, enabled: Boolean, open: () -> Unit, vote: (VoteValue) -> Unit) =
    AwarenessCard(tip, null, enabled, open, vote)

@Composable
private fun AwarenessCard(tip: LocalAwarenessTip, photo: String?, enabled: Boolean, open: () -> Unit, vote: (VoteValue) -> Unit) {
    val fallback = when (tip.category.code) {
        LocalAwarenessCategoryCode.TRANSPORT -> "bus"
        LocalAwarenessCategoryCode.EXPENSES -> "cash_payment"
        LocalAwarenessCategoryCode.FOOD -> "local_food"
        else -> "trail_sign"
    }
    ContributionCard(photo, tip.stickerId, fallback, tip.category.label, tip.body.ifBlank { tip.title }, true, open) {
        Row(Modifier.height(ContributionSizes.authorHeight).padding(horizontal = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Attribution(tip.authorDisplayName, tip.locationLabel)
            VerticalDivider(Modifier.height(24.dp))
            Action(Icons.Filled.ArrowUpward, "Upvote", tip.votes.up, tip.votes.myVote == VoteValue.UP,
                enabled, Modifier.width(60.dp)) { vote(VoteValue.UP) }
            Action(Icons.Filled.ArrowDownward, "Downvote", tip.votes.down, tip.votes.myVote == VoteValue.DOWN,
                enabled, Modifier.width(58.dp)) { vote(VoteValue.DOWN) }
        }
    }
}

@Composable
fun CommunityFootprintPhotoCard(item: CommunityFootprint, enabled: Boolean, open: () -> Unit, react: (ReactionKind) -> Unit) =
    FootprintCard(item, item.photoUrl, enabled, open, react)

@Composable
fun CommunityFootprintStickerCard(item: CommunityFootprint, enabled: Boolean, open: () -> Unit, react: (ReactionKind) -> Unit) =
    FootprintCard(item, null, enabled, open, react)

@Composable
private fun FootprintCard(item: CommunityFootprint, photo: String?, enabled: Boolean, open: () -> Unit, react: (ReactionKind) -> Unit) {
    val c = RovaTheme.colors
    val fallback = when {
        ExperienceTag.PEACEFUL in item.experienceTags -> "quiet_place"
        ExperienceTag.OVERCROWDED in item.experienceTags -> "crowd"
        else -> "footprints"
    }
    val summary = item.review ?: item.experienceTags.joinToString(" · ") { it.name.lowercase().replace('_', ' ') }
    ContributionCard(photo, item.stickerId, fallback, item.destination.name, summary, false, open) {
        Row(Modifier.height(ContributionSizes.authorHeight).padding(horizontal = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Attribution(null, "Visited " + item.visitedOn.format(DateTimeFormatter.ofPattern("d MMM")))
            if (item.verified) Row(Modifier.background(c.surfaceSecondary, CircleShape).padding(horizontal = 8.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Filled.CheckCircle, null, Modifier.size(14.dp), tint = c.primaryStrong)
                FeedText(" Verified report", 10, c.textPrimary)
            }
        }
        HorizontalDivider(Modifier.padding(horizontal = 14.dp), color = c.outline.copy(alpha = .35f))
        Row(Modifier.height(ContributionSizes.reactionHeight), verticalAlignment = Alignment.CenterVertically) {
            Action(Icons.Outlined.People, "Same experience", item.sameExperienceCount,
                ReactionKind.SAME_EXPERIENCE in item.myReactions, enabled, Modifier.weight(1.15f), true) { react(ReactionKind.SAME_EXPERIENCE) }
            VerticalDivider(Modifier.height(16.dp))
            Action(Icons.Outlined.ThumbUp, "Helpful", item.helpfulCount,
                ReactionKind.HELPFUL in item.myReactions, enabled, Modifier.weight(1f), true) { react(ReactionKind.HELPFUL) }
        }
    }
}


@Composable
fun ContributionPreview(
    heading: String, message: String, sticker: String?, photo: String?,
    fallback: String, location: String, local: Boolean = false,
) {
    FeedText("Preview", 13, RovaTheme.colors.textSecondary, bold = true)
    ContributionCard(photo, sticker, fallback, heading, message, local, null) {
        Row(Modifier.height(ContributionSizes.authorHeight).padding(horizontal = 12.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Attribution(if (local) "You" else null, location)
        }
    }
}
