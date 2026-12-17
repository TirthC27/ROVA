package com.rova.core.designsystem.component

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme
import java.text.NumberFormat
import kotlin.math.abs

/** Visual weight of a [RovaPillTag]. */
enum class RovaTagStyle {
    /** Light pill, readable over photographs (for example "Hidden Gems" on a hero image). */
    Surface,

    /** Filled accent pill. */
    Accent,

    /** Soft secondary-surface pill. */
    Muted,
}

/**
 * Non-interactive pill label (for example the "Hidden Gems" tag). Read once as a single
 * element by accessibility services; the icon is decorative.
 */
@Composable
fun RovaPillTag(
    text: String,
    modifier: Modifier = Modifier,
    leadingIcon: ImageVector? = null,
    style: RovaTagStyle = RovaTagStyle.Surface,
) {
    val colors = RovaTheme.colors
    val (container, content) = when (style) {
        RovaTagStyle.Surface -> colors.surfaceCard.copy(alpha = 0.94f) to colors.textPrimary
        RovaTagStyle.Accent -> colors.primaryStrong to colors.onPrimary
        RovaTagStyle.Muted -> colors.surfaceSecondary to colors.textPrimary
    }
    Row(
        modifier = modifier
            .heightIn(min = 32.dp)
            .background(container, RovaTheme.shapes.pill)
            .padding(horizontal = 12.dp, vertical = 6.dp)
            .semantics(mergeDescendants = true) { },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        if (leadingIcon != null) Icon(leadingIcon, contentDescription = null, tint = content, modifier = Modifier.size(16.dp))
        Text(text = text, style = RovaTheme.typography.label, color = content)
    }
}

/**
 * Points badge ("+1" per approved footprint, "+10" per verified referral). Shows only the
 * value it is given (server-reported); it never computes points. Uses the theme-independent
 * success colour with its paired text colour (ADR-A105); the sign and number are always
 * shown as text, so meaning never depends on colour.
 */
@Composable
fun RovaPointsBadge(
    points: Int,
    modifier: Modifier = Modifier,
) {
    val semantic = RovaTheme.semantic
    val locale = LocalConfiguration.current.locales[0]
    val number = NumberFormat.getIntegerInstance(locale).format(abs(points.toLong()))
    val text = if (points >= 0) {
        stringResource(R.string.rova_ds_points_positive, number)
    } else {
        stringResource(R.string.rova_ds_points_negative, number)
    }
    val description = pluralStringResource(R.plurals.rova_ds_points_description, abs(points), text)
    PointsBadgeContent(
        text = text,
        description = description,
        showPlusIcon = points >= 0,
        container = semantic.success,
        content = semantic.onSuccess,
        modifier = modifier,
    )
}

@Composable
private fun PointsBadgeContent(
    text: String,
    description: String,
    showPlusIcon: Boolean,
    container: Color,
    content: Color,
    modifier: Modifier,
) {
    Row(
        modifier = modifier
            .heightIn(min = 28.dp)
            .background(container, RovaTheme.shapes.pill)
            .padding(horizontal = 10.dp, vertical = 4.dp)
            .clearAndSetSemantics { contentDescription = description },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        if (showPlusIcon) Icon(Icons.Filled.Add, contentDescription = null, tint = content, modifier = Modifier.size(14.dp))
        Text(text = text, style = RovaTheme.typography.label, color = content)
    }
}
