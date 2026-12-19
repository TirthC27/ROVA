package com.rova.core.designsystem.component

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaOrganicShape
import com.rova.core.designsystem.theme.RovaTheme

/**
 * Hero image card with the curved organic clip from the approved references (Quiet Nearby
 * hero, Community Footprints card). The [image] slot is filled by the feature with an
 * authorised photo (for example Coil's `AsyncImage` with `ContentScale.Crop` and real alt text)
 * or with [PhotoUnavailable]; this module never loads images.
 *
 * The title and subtitle sit on a scrim band (not a tint over the whole photo) so they keep
 * 4.5:1 on any photo. The card grows with the text at large font scales; [topStart] /
 * [topEnd] slots (tag, bookmark action) never overlap the text.
 */
@Composable
fun RovaOrganicImageCard(
    title: String,
    modifier: Modifier = Modifier,
    subtitle: String? = null,
    onClick: (() -> Unit)? = null,
    onClickLabel: String? = null,
    shape: RovaOrganicShape = RovaTheme.shapes.organic,
    minHeight: Dp = 220.dp,
    compact: Boolean = false,
    topStart: @Composable () -> Unit = {},
    topEnd: @Composable () -> Unit = {},
    /** Optional trailing element on the scrim band, for example the crowd badge. */
    bottomEnd: (@Composable () -> Unit)? = null,
    titleAtTop: Boolean = false,
    image: @Composable BoxScope.() -> Unit,
) {
    val colors = RovaTheme.colors
    val clickModifier = if (onClick != null) {
        Modifier.clickable(onClickLabel = onClickLabel, role = Role.Button, onClick = onClick)
    } else {
        Modifier
    }
    val fade = if (compact) 10.dp else ScrimFade
    val fadePx = with(LocalDensity.current) { fade.toPx() }
    // A clickable card already merges its text into one focusable node; only a static card
    // needs its own merge boundary (a nested boundary would split the label from the action).
    val textSemantics = if (onClick == null) Modifier.semantics(mergeDescendants = true) { } else Modifier
    Box(
        modifier = modifier
            .clip(shape)
            .background(colors.surfaceSecondary)
            .then(clickModifier),
    ) {
        Box(modifier = Modifier.matchParentSize(), content = image)
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = minHeight),
            verticalArrangement = Arrangement.SpaceBetween,
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = RovaTheme.spacing.md),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top,
            ) {
                Row(Modifier.weight(1f).padding(top = shape.startTopInset + RovaTheme.spacing.sm)) {
                    topStart()
                    if (titleAtTop) {
                        Column(Modifier.weight(1f).then(textSemantics)) {
                            Text(title, style = RovaTheme.typography.titleSmall, color = colors.onScrim,
                                maxLines = 2, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
                                modifier = Modifier.semantics { heading() })
                            if (subtitle != null && !compact) {
                                Text(subtitle, style = RovaTheme.typography.labelSmall, color = colors.onScrim,
                                    maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                            }
                        }
                    }
                }
                Box(Modifier.padding(top = shape.endTopInset + RovaTheme.spacing.sm)) { topEnd() }
            }
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(
                        Brush.verticalGradient(
                            colors = listOf(Color.Transparent, colors.scrim),
                            startY = 0f,
                            endY = fadePx,
                        ),
                    )
                    .padding(start = RovaTheme.spacing.md, end = RovaTheme.spacing.md, top = fade, bottom = if (compact) 8.dp else RovaTheme.spacing.md)
                    .then(textSemantics),
            ) {
                if (titleAtTop) {
                    Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.BottomEnd) { bottomEnd?.invoke() }
                } else Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(RovaTheme.spacing.sm)) {
                    Column(Modifier.weight(1f)) {
                        Text(
                            text = title,
                            style = if (compact) RovaTheme.typography.titleSmall else RovaTheme.typography.headline,
                            color = colors.onScrim,
                            modifier = Modifier.semantics { heading() },
                        )
                        if (subtitle != null) {
                            Text(text = subtitle, style = RovaTheme.typography.body, color = colors.onScrim)
                        }
                    }
                    bottomEnd?.invoke()
                }
            }
        }
    }
}

/** Height of the transparent-to-scrim fade above the text; the text itself sits on full scrim. */
private val ScrimFade = 32.dp
