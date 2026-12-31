package com.rova.feature.footprints

import androidx.compose.foundation.*
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.*
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import com.rova.core.designsystem.component.PostArt
import com.rova.core.designsystem.component.PostArtwork
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.*
import com.rova.core.ui.FootprintSticker
import com.rova.core.ui.FootprintPhotoModel
import com.rova.core.designsystem.component.PostcardPaper
import androidx.compose.runtime.*
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.sp
import com.rova.core.ui.isScenicStamp
import com.rova.core.designsystem.theme.LocalRovaColors
import com.rova.core.designsystem.theme.RovaPalettes
import androidx.compose.runtime.CompositionLocalProvider

@Composable
internal fun Traveller(name: String, caption: String) {
    val colors = RovaTheme.colors
    Row(verticalAlignment=Alignment.CenterVertically, horizontalArrangement=Arrangement.spacedBy(8.dp)) {
        Icon(Icons.Outlined.Person,null,Modifier.background(colors.primary.copy(alpha=.19f),
            RovaTheme.shapes.pill).padding(6.dp),tint=colors.textPrimary)
        Column {
            Text(name,style=RovaTheme.typography.label,color=colors.textPrimary)
            Text(caption,style=RovaTheme.typography.bodySmall,color=colors.textSecondary)
        }
    }
}

@Composable
internal fun PlaceRegion(region: String?) {
    if (region.isNullOrBlank()) return
    Row(verticalAlignment=Alignment.CenterVertically) {
        Icon(Icons.Outlined.LocationOn,null,Modifier.size(17.dp),tint=RovaTheme.colors.textAccent)
        Text(region, maxLines = 1, overflow = TextOverflow.Ellipsis, style=RovaTheme.typography.bodySmall,color=RovaTheme.colors.textPrimary)
    }
}

@Composable
private fun PostcardIdentity(shared: Boolean) {
    val colors = RovaTheme.colors
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(7.dp)) {
        Icon(Icons.Outlined.Person, null, Modifier.size(31.dp).background(
            colors.primary.copy(alpha = .15f), RovaTheme.shapes.pill).padding(5.dp), tint = colors.textPrimary)
        Column {
            Text(if (shared) stringResource(R.string.fp_anonymous) else "You",
                style = RovaTheme.typography.label.copy(fontSize = 13.sp, lineHeight = 16.sp), color = colors.textPrimary)
            Text(if (shared) "Shared anonymously" else "Private footprint",
                style = RovaTheme.typography.bodySmall.copy(fontSize = 12.sp, lineHeight = 16.sp), color = colors.textSecondary)
        }
    }
}

@Composable
private fun DraftDestination(place: DestinationSummary, tags: Set<ExperienceTag>) {
    Text(place.name, style = RovaTheme.typography.titleSmall.copy(fontSize = 18.sp),
        color = RovaTheme.colors.textPrimary, maxLines = 2, overflow = TextOverflow.Ellipsis)
    PlaceRegion(place.regionName)
    if (tags.isNotEmpty()) Text(tags.map { stringResource(it.label()) }.joinToString(" · "),
        maxLines = 1, overflow = TextOverflow.Ellipsis, style = RovaTheme.typography.labelSmall,
        color = RovaTheme.colors.textAccent)
}

@Composable
internal fun DraftStamp(place: DestinationSummary, state: LeaveFootprintUiState, photo: String?) {
    val duration = RovaTheme.motion.durationMillis(240)
    // The physical postcard is light paper in either appearance. Match its landscape ink.
    val paper = if (RovaTheme.visualTheme == VisualTheme.MOUNTAIN) RovaPalettes.MountainLight else RovaPalettes.BeachLight
    CompositionLocalProvider(LocalRovaColors provides paper) {
        BoxWithConstraints(Modifier.fillMaxWidth()) {
            val width = maxWidth
            val height = (width * .505f).coerceIn(164.dp, 210.dp)
            PostcardPaper(Modifier.matchParentSize())
            androidx.compose.animation.Crossfade(photo to state.stickerId,
                animationSpec = androidx.compose.animation.core.tween(duration), label = "Postcard media") { (url, sticker) ->
                Box(Modifier.fillMaxWidth().heightIn(min = height), contentAlignment = Alignment.Center) {
                    val safe = Modifier.fillMaxWidth().padding(horizontal = width * .068f, vertical = 23.dp)
                    if (url != null) {
                        Row(safe, horizontalArrangement = Arrangement.spacedBy(14.dp), verticalAlignment = Alignment.CenterVertically) {
                            var ratio by remember(url) { mutableFloatStateOf(4f / 3f) }
                            val frame = RoundedCornerShape(9.dp)
                            AsyncImage(FootprintPhotoModel(url), place.name,
                                Modifier.width(minOf(width * .431f, (height - 42.dp) * ratio)).aspectRatio(ratio)
                                    .shadow(2.dp, frame).background(Color.White).padding(3.dp).clip(RoundedCornerShape(6.dp)),
                                onSuccess = { result ->
                                    val image = result.result.image
                                    if (image.width > 0 && image.height > 0) ratio = image.width.toFloat() / image.height
                                }, contentScale = ContentScale.Fit)
                            Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
                                Column { DraftDestination(place, state.tags) }
                                PostcardIdentity(state.share)
                            }
                        }
                    } else {
                        PostArtwork(PostArt.POSTCARD_LANDSCAPE_CORNER, Modifier.align(Alignment.BottomEnd)
                            .padding(end = 11.dp, bottom = 10.dp).width(width * .385f))
                        Column(safe, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                val slot = if (sticker == null) .285f else .315f
                                FootprintSticker(sticker, Modifier.size(width * slot, height * .41f))
                                Box(Modifier.width(1.dp).height(height * .36f).background(RovaTheme.colors.textAccent.copy(alpha = .34f)))
                                Column(Modifier.padding(end = 33.dp)) { DraftDestination(place, state.tags) }
                            }
                            Box(Modifier.fillMaxWidth(.69f)) { PostcardIdentity(state.share) }
                        }
                    }
                    PostArtwork(PostArt.POSTMARK_CANCELLATION_LINES,
                        Modifier.align(Alignment.TopEnd).width(width * if (url == null) .19f else .12f))
                }
            }
        }
    }
}

@Composable
internal fun FootprintStamp(item: CommunityFootprint) {
    val photo = item.photoUrl?.takeIf { it.isNotBlank() }
    if (photo != null) {
        var ratio by remember(photo) { mutableFloatStateOf(4f / 3f) }
        val shape = RoundedCornerShape(19.dp)
        Box(Modifier.fillMaxWidth().padding(vertical = 2.dp)) {
            AsyncImage(FootprintPhotoModel(photo), item.destination.name,
                Modifier.fillMaxWidth().padding(bottom = 7.dp).aspectRatio(ratio)
                    .clip(shape).background(RovaTheme.colors.surfaceCard)
                    .border(1.dp, RovaTheme.colors.outline, shape).padding(3.dp).clip(RoundedCornerShape(16.dp)),
                onSuccess = { state ->
                    val image = state.result.image
                    if (image.width > 0 && image.height > 0) ratio = (image.width.toFloat() / image.height).coerceIn(.65f, 2f)
                }, contentScale = ContentScale.Fit)
            PostArtwork(PostArt.FOOTPRINT_FOOTER_LANDSCAPE, Modifier.align(Alignment.BottomEnd).width(51.dp))
        }
    } else if (item.stickerId != null) {
        Box(Modifier.fillMaxWidth().padding(vertical = 8.dp)) {
            Box(Modifier.align(Alignment.Center).fillMaxWidth(.825f).rotate(-3f), contentAlignment = Alignment.Center) {
                if (isScenicStamp(item.stickerId)) {
                    FootprintSticker(item.stickerId, Modifier.fillMaxWidth())
                } else {
                    PostArtwork(PostArt.POSTCARD_BASE, Modifier.fillMaxWidth())
                    FootprintSticker(item.stickerId, Modifier.matchParentSize().padding(22.dp))
                }
            }
            PostArtwork(PostArt.POSTMARK_CANCELLATION_LINES, Modifier.align(Alignment.TopEnd).padding(top = 14.dp).fillMaxWidth(.22f))
        }
    }
}
