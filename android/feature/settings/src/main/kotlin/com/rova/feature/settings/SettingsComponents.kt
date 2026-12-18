package com.rova.feature.settings

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material3.Icon
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme

@Composable
internal fun SectionLabel(text: String) {
    Text(
        text.uppercase(),
        style = RovaTheme.typography.label,
        color = RovaTheme.colors.textPrimary,
        modifier = Modifier.padding(top = RovaTheme.spacing.md, bottom = RovaTheme.spacing.xs).semantics { heading() },
    )
}

private val RowShape = RoundedCornerShape(12.dp)

/** One bordered settings row (INV-PRF-06). [onClick] null renders an informational row. */
@Composable
internal fun SettingsRow(
    icon: ImageVector,
    title: String,
    subtitle: String? = null,
    enabled: Boolean = true,
    onClick: (() -> Unit)?,
) {
    val clickable = if (onClick != null) Modifier.clickable(enabled = enabled, role = Role.Button, onClick = onClick) else Modifier
    Row(
        Modifier.fillMaxWidth()
            .padding(vertical = 4.dp)
            .heightIn(min = RovaTheme.spacing.minTouchTarget)
            .border(BorderStroke(1.dp, RovaTheme.colors.outline), RowShape)
            .then(clickable)
            .padding(horizontal = RovaTheme.spacing.sm, vertical = RovaTheme.spacing.xs),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = RovaTheme.colors.textPrimary, modifier = Modifier.size(22.dp))
        Spacer(Modifier.width(RovaTheme.spacing.sm))
        Column(Modifier.weight(1f)) {
            Text(title, style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary)
            subtitle?.let { Text(it, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary) }
        }
        if (onClick != null) {
            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = RovaTheme.colors.textSecondary)
        }
    }
}

@Composable
internal fun SettingsSwitchRow(
    icon: ImageVector,
    title: String,
    subtitle: String?,
    checked: Boolean,
    enabled: Boolean,
    onChange: (Boolean) -> Unit,
) {
    Row(
        Modifier.fillMaxWidth()
            .padding(vertical = 4.dp)
            .heightIn(min = RovaTheme.spacing.minTouchTarget)
            .border(BorderStroke(1.dp, RovaTheme.colors.outline), RowShape)
            .toggleable(value = checked, enabled = enabled, role = Role.Switch, onValueChange = onChange)
            .padding(horizontal = RovaTheme.spacing.sm, vertical = RovaTheme.spacing.xs),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = RovaTheme.colors.textPrimary, modifier = Modifier.size(22.dp))
        Spacer(Modifier.width(RovaTheme.spacing.sm))
        Column(Modifier.weight(1f)) {
            Text(title, style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary)
            subtitle?.let { Text(it, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary) }
        }
        Switch(checked = checked, onCheckedChange = null, enabled = enabled)
    }
}
