package com.rova.core.designsystem.component

import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.compositeOver
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.HideImage
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme

/** Test tag of the progress dot at [index] (unmerged semantics tree). */
fun progressDotTestTag(index: Int): String = "rova_progress_dot_$index"

@Composable
fun RovaCard(
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val colors = CardDefaults.cardColors(containerColor = RovaTheme.colors.surfaceCard)
    if (onClick != null) {
        Card(onClick = onClick, modifier = modifier, shape = RovaTheme.shapes.medium, colors = colors, content = content)
    } else {
        Card(modifier = modifier, shape = RovaTheme.shapes.medium, colors = colors, content = content)
    }
}

/** Honest placeholder when no authorized photo exists. Never substitute a generated image. */
@Composable
fun PhotoUnavailable(modifier: Modifier = Modifier) {
    val description = stringResource(R.string.rova_ds_photo_unavailable)
    BoxWithConstraints(
        modifier = modifier
            .background(RovaTheme.colors.surfaceSecondary)
            .semantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) {
        // Thumbnails are too narrow for the label (it broke mid-word); they show the icon only and
        // keep the label as the content description.
        val showLabel = maxWidth >= 140.dp
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Icon(Icons.Filled.HideImage, contentDescription = null, tint = RovaTheme.colors.textSecondary)
            if (showLabel) {
                Text(
                    description,
                    style = RovaTheme.typography.technical,
                    color = RovaTheme.colors.textSecondary,
                    textAlign = TextAlign.Center,
                )
            }
        }
    }
}

/** End-state width of a reached (done or active) progress node. */
internal val ProgressDotReachedWidth = 12.dp

/** End-state width of an upcoming progress node. */
internal val ProgressDotUpcomingWidth = 10.dp

/**
 * Setup stepper nodes joined by 1 dp lines (`screen-specs/auth-setup.md`, "Setup screens:
 * shared chrome"). Done and active nodes are filled and wider than upcoming ones, so state is
 * not colour-only. Width and colour changes use [RovaTheme.motion] (ADR-A106).
 */
@Composable
fun RovaProgressDots(
    count: Int,
    activeIndex: Int,
    modifier: Modifier = Modifier,
) {
    val description = stringResource(R.string.rova_ds_progress, activeIndex + 1, count)
    Row(
        modifier = modifier.semantics(mergeDescendants = true) { contentDescription = description },
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        repeat(count) { index ->
            if (index > 0) Box(Modifier.width(34.dp).height(1.dp).background(RovaTheme.colors.accentMuted))
            val active = index <= activeIndex
            val motion = RovaTheme.motion
            val width by animateDpAsState(if (active) ProgressDotReachedWidth else ProgressDotUpcomingWidth, animationSpec = motion.spec(), label = "dotWidth")
            val color by animateColorAsState(
                if (active) RovaTheme.colors.primary else RovaTheme.colors.accentMuted,
                animationSpec = motion.spec(),
                label = "dotColor",
            )
            Box(
                Modifier
                    .testTag(progressDotTestTag(index))
                    .height(8.dp)
                    .width(width)
                    .background(color, RovaTheme.shapes.pill),
            )
        }
    }
}

/**
 * Compact dialog used for ROVA Plus upgrade, plan and Trip Pass popups (approved compact
 * popups, never a full-screen paywall).
 */
@Composable
fun RovaCompactDialog(
    title: String,
    onDismiss: () -> Unit,
    confirmLabel: String?,
    onConfirm: (() -> Unit)?,
    dismissLabel: String,
    modifier: Modifier = Modifier,
    body: @Composable ColumnScope.() -> Unit,
) {
    AlertDialog(
        modifier = modifier,
        onDismissRequest = onDismiss,
        containerColor = RovaTheme.colors.surfaceCard,
        shape = RovaTheme.shapes.large,
        title = { Text(title, style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary) },
        text = { Column(verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.sm), content = body) },
        confirmButton = {
            if (confirmLabel != null && onConfirm != null) {
                RovaPrimaryButton(text = confirmLabel, onClick = onConfirm)
            }
        },
        dismissButton = { RovaSecondaryButton(text = dismissLabel, onClick = onDismiss) },
    )
}

/** Fills the screen with the theme background; use as the root of every screen. */
@Composable
fun RovaBackground(modifier: Modifier = Modifier, illustrated: Boolean = false, content: @Composable () -> Unit) {
    val colors = RovaTheme.colors
    // One opaque fill: the gradient stops are composited over the background up front, so an
    // illustrated screen does not paint every pixel twice.
    val fill = if (illustrated) Modifier.background(Brush.verticalGradient(listOf(
        colors.background, colors.surface.copy(alpha = .95f).compositeOver(colors.background), colors.background,
        colors.surface.copy(alpha = .75f).compositeOver(colors.background), colors.background,
    ))) else Modifier.background(colors.background)
    Box(modifier.fillMaxSize().then(fill)) {
        if (illustrated) CornerContours()
        content()
    }
}

/**
 * Section title (for example "Nearby Favourites") with an optional trailing action such as
 * "View on Map". When both do not fit on one line (large font scale, narrow screens) the
 * action moves below the title instead of squeezing it into broken words.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun RovaSectionHeader(text: String, modifier: Modifier = Modifier, trailing: @Composable () -> Unit = {}) {
    // No horizontal padding of its own: every caller already sits inside screen padding, and
    // adding it here doubled the inset ("Alternatives nearby" was indented 44 dp).
    FlowRow(
        modifier = modifier
            .fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.xxs),
        itemVerticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text,
            style = RovaTheme.typography.title,
            color = RovaTheme.colors.textPrimary,
            modifier = Modifier.semantics { heading() },
        )
        trailing()
    }
}
