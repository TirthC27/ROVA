package com.rova.core.designsystem.component

import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.minimumInteractiveComponentSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme

private val ChipMinHeight = 40.dp
private val ChipIconSize = 18.dp
private const val DisabledAlpha = 0.5f

/**
 * Outlined action chip, for example "View on Map". Visual height 40 dp, touch target 48 dp.
 * Text uses `textAccent`, which meets 4.5:1 in every palette.
 */
@Composable
fun RovaChip(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    leadingIcon: ImageVector? = null,
    trailingIcon: ImageVector? = null,
) {
    val colors = RovaTheme.colors
    val shape = RovaTheme.shapes.pill
    Row(
        modifier = modifier
            .minimumInteractiveComponentSize()
            .heightIn(min = ChipMinHeight)
            .clip(shape)
            .background(colors.surfaceCard)
            .border(1.dp, colors.outline, shape)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .alpha(if (enabled) 1f else DisabledAlpha)
            .padding(horizontal = 16.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        if (leadingIcon != null) Icon(leadingIcon, contentDescription = null, tint = colors.textAccent, modifier = Modifier.size(ChipIconSize))
        Text(text = text, style = RovaTheme.typography.label, color = colors.textAccent)
        if (trailingIcon != null) Icon(trailingIcon, contentDescription = null, tint = colors.textAccent, modifier = Modifier.size(ChipIconSize))
    }
}

/**
 * Filter chip (for example Nearby / Recent / Discoveries). Selected chips are filled and show
 * a check mark, so selection is never colour-only; the selected state is exposed to
 * accessibility services. For single-choice rows, wrap the chips in `Modifier.selectableGroup()`.
 */
@Composable
fun RovaFilterChip(
    text: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    leadingIcon: ImageVector? = null,
) {
    val colors = RovaTheme.colors
    val shape = RovaTheme.shapes.pill
    val motion = RovaTheme.motion
    val container by animateColorAsState(
        targetValue = if (selected) colors.primaryStrong else colors.surfaceCard,
        animationSpec = motion.spec(),
        label = "chipContainer",
    )
    val border by animateColorAsState(
        targetValue = if (selected) colors.primaryStrong else colors.outline,
        animationSpec = motion.spec(),
        label = "chipBorder",
    )
    val content = if (selected) colors.onPrimary else colors.textPrimary
    Row(
        modifier = modifier
            .minimumInteractiveComponentSize()
            .heightIn(min = ChipMinHeight)
            .clip(shape)
            .background(container)
            .border(1.dp, border, shape)
            .selectable(selected = selected, enabled = enabled, role = Role.Checkbox, onClick = onClick)
            .alpha(if (enabled) 1f else DisabledAlpha)
            .padding(horizontal = 16.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        val icon = if (selected) Icons.Filled.Check else leadingIcon
        if (icon != null) Icon(icon, contentDescription = null, tint = content, modifier = Modifier.size(ChipIconSize))
        Text(text = text, style = RovaTheme.typography.label, color = content)
    }
}
