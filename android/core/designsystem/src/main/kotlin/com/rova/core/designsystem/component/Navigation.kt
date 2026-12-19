package com.rova.core.designsystem.component

import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme

/**
 * Bottom bar from the approved main screens (newest Quiet Nearby Beach/Mountain references,
 * INV-NAV-01): a fully rounded floating pill with a 1 dp outline, 8 dp side inset and
 * equal-width items. Applies the navigation-bar inset itself. Use [RovaNavigationItem] for the
 * items: Explore, Quiet Nearby and Offline only (no other tabs are approved).
 */
@Composable
fun RovaNavigationBar(
    modifier: Modifier = Modifier,
    windowInsets: WindowInsets = WindowInsets.navigationBars,
    content: @Composable RowScope.() -> Unit,
) {
    val colors = RovaTheme.colors
    // Fixed radii (not 50%): fully rounded at the default 1.0 font scale, and still a rounded
    // rectangle that never clips a two-line label at 200%.
    val shape = BarShape
    Box(
        modifier = modifier
            .fillMaxWidth()
            .background(colors.background)
            .windowInsetsPadding(windowInsets)
            .padding(horizontal = RovaTheme.spacing.xs, vertical = RovaTheme.spacing.xs),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clip(shape)
                .background(colors.surfaceCard)
                .border(1.dp, colors.outline, shape)
                .padding(6.dp)
                .selectableGroup(),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
            verticalAlignment = Alignment.CenterVertically,
            content = content,
        )
    }
}

/**
 * Navigation item. The selected item is a filled pill containing the icon and label; the
 * label is always shown and set in a heavier weight when selected, so selection is never
 * colour-only. Exposed as a selectable tab.
 */
@Composable
fun RowScope.RovaNavigationItem(
    selected: Boolean,
    onClick: () -> Unit,
    icon: ImageVector,
    label: String,
    modifier: Modifier = Modifier,
    selectedIcon: ImageVector = icon,
) {
    val narrow = androidx.compose.ui.platform.LocalConfiguration.current.screenWidthDp < 340
    val colors = RovaTheme.colors
    val motion = RovaTheme.motion
    val container by animateColorAsState(
        targetValue = if (selected) colors.primaryStrong else Color.Transparent,
        animationSpec = motion.spec(),
        label = "navItemContainer",
    )
    val content = if (selected) colors.onPrimary else colors.textPrimary
    Column(
        modifier = modifier
            .weight(1f)
            .heightIn(min = 56.dp)
            .clip(ItemShape)
            .background(container)
            .selectable(selected = selected, onClick = onClick, role = Role.Tab)
            .padding(horizontal = if (narrow) 1.dp else 8.dp, vertical = 6.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Icon(
            imageVector = if (selected) selectedIcon else icon,
            contentDescription = null,
            tint = content,
            modifier = Modifier.size(24.dp),
        )
        Spacer(Modifier.height(2.dp))
        Text(
            text = label,
            style = (if (narrow) RovaTheme.typography.labelSmall else RovaTheme.typography.label).copy(fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal),
            color = content,
            textAlign = TextAlign.Center,
        )
    }
}

private val BarShape = RoundedCornerShape(36.dp)
private val ItemShape = RoundedCornerShape(28.dp)
