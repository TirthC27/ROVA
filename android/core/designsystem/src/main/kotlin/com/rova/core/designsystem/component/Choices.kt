package com.rova.core.designsystem.component

import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.outlined.RadioButtonUnchecked
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme

/**
 * Radio-style choice card (setup and Settings: Beach / Mountain). As in the approved theme
 * setup reference, an optional [media] illustration fills the top of the card with the
 * selection indicator over its top-end corner, and the title sits below. Without media the
 * indicator follows the title. Selected cards have a 2 dp accent border and a filled check;
 * unselected cards show an empty circle, so the state is never colour-only. Place cards inside
 * a container with `Modifier.selectableGroup()`. [media] is supplied by the feature (approved
 * illustrations only, never generated photos); [mediaAspectRatio] is width / height.
 */
@Composable
fun RovaChoiceCard(
    title: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    description: String? = null,
    enabled: Boolean = true,
    media: (@Composable BoxScope.() -> Unit)? = null,
    mediaAspectRatio: Float = 2f,
) {
    val colors = RovaTheme.colors
    val shape = RovaTheme.shapes.medium
    val motion = RovaTheme.motion
    val borderColor by animateColorAsState(
        targetValue = if (selected) colors.primaryStrong else colors.outline,
        animationSpec = motion.spec(),
        label = "choiceBorder",
    )
    Column(
        modifier = modifier
            .heightIn(min = RovaTheme.spacing.minTouchTarget)
            .clip(shape)
            .background(colors.surfaceCard)
            .border(if (selected) 2.dp else 1.dp, borderColor, shape)
            .selectable(selected = selected, enabled = enabled, role = Role.RadioButton, onClick = onClick)
            .alpha(if (enabled) 1f else 0.5f),
    ) {
        if (media != null) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .aspectRatio(mediaAspectRatio)
                    .background(colors.surfaceSecondary),
            ) {
                media()
                ChoiceIndicator(
                    selected = selected,
                    backed = true,
                    modifier = Modifier.align(Alignment.TopEnd).padding(8.dp),
                )
            }
        }
        Row(
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(text = title, style = RovaTheme.typography.titleSmall, color = colors.textPrimary)
                if (description != null) {
                    Spacer(Modifier.height(4.dp))
                    Text(text = description, style = RovaTheme.typography.bodySmall, color = colors.textSecondary)
                }
            }
            if (media == null) {
                Spacer(Modifier.size(8.dp))
                ChoiceIndicator(selected = selected, backed = false)
            }
        }
    }
}

/** Filled check (selected) or empty circle; [backed] adds a card-coloured disc for use over artwork. */
@Composable
private fun ChoiceIndicator(selected: Boolean, backed: Boolean, modifier: Modifier = Modifier) {
    val colors = RovaTheme.colors
    Box(
        modifier = modifier
            .size(28.dp)
            .then(if (backed) Modifier.background(colors.surfaceCard, CircleShape) else Modifier),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            imageVector = if (selected) Icons.Filled.CheckCircle else Icons.Outlined.RadioButtonUnchecked,
            contentDescription = null,
            tint = if (selected) colors.primaryStrong else colors.textPrimary,
            modifier = Modifier.size(24.dp),
        )
    }
}

/** One option of a [RovaSegmentedControl]. */
@Immutable
data class RovaSegmentOption<T>(val value: T, val label: String, val icon: ImageVector? = null)

/**
 * Segmented single choice (Settings: Light / Dark / System). The selected segment is filled
 * and its label is heavier; each segment is a radio button for accessibility services.
 * When the labels cannot fit side by side (large font scale or narrow width) the segments
 * stack vertically instead of truncating.
 */
@Composable
fun <T> RovaSegmentedControl(
    options: List<RovaSegmentOption<T>>,
    selected: T,
    onSelect: (T) -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = RovaTheme.colors
    val shape = RovaTheme.shapes.medium
    val fontScale = LocalDensity.current.fontScale
    BoxWithConstraints(modifier = modifier.fillMaxWidth()) {
        val perSegment = if (options.isEmpty()) maxWidth else maxWidth / options.size
        val stacked = perSegment < SegmentMinWidth * fontScale
        val container = Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(colors.surfaceCard)
            .border(1.dp, colors.outline, shape)
            .padding(4.dp)
            .selectableGroup()
        if (stacked) {
            Column(container, verticalArrangement = Arrangement.spacedBy(4.dp)) {
                options.forEach { option ->
                    Segment(option, option.value == selected, { onSelect(option.value) }, Modifier.fillMaxWidth())
                }
            }
        } else {
            Row(container, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                options.forEach { option ->
                    Segment(option, option.value == selected, { onSelect(option.value) }, Modifier.weight(1f))
                }
            }
        }
    }
}

private val SegmentMinWidth = 104.dp

@Composable
private fun <T> Segment(option: RovaSegmentOption<T>, selected: Boolean, onClick: () -> Unit, modifier: Modifier) {
    val colors = RovaTheme.colors
    val container by animateColorAsState(
        targetValue = if (selected) colors.primaryStrong else Color.Transparent,
        animationSpec = RovaTheme.motion.spec(),
        label = "segmentContainer",
    )
    val content = if (selected) colors.onPrimary else colors.textPrimary
    Row(
        modifier = modifier
            .heightIn(min = RovaTheme.spacing.minTouchTarget)
            .clip(RovaTheme.shapes.small)
            .background(container)
            .selectable(selected = selected, role = Role.RadioButton, onClick = onClick)
            .padding(horizontal = 8.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp, Alignment.CenterHorizontally),
    ) {
        if (option.icon != null) Icon(option.icon, contentDescription = null, tint = content, modifier = Modifier.size(20.dp))
        Text(
            text = option.label,
            style = RovaTheme.typography.label.copy(fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal),
            color = content,
            textAlign = TextAlign.Center,
        )
    }
}
