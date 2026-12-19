package com.rova.core.designsystem.component

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilledIconButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButtonDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme

/**
 * Filled pill button. The container is `primaryStrong` (Beach: deep terracotta #A9433E) so the
 * label meets 4.5:1; Burnt Terracotta #BD623E is not used behind text (ADR-A101).
 */
@Composable
fun RovaPrimaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    leadingIcon: ImageVector? = null,
    trailingIcon: ImageVector? = null,
) {
    Button(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier.defaultMinSize(minHeight = RovaTheme.spacing.minTouchTarget),
        shape = RovaTheme.shapes.pill,
        colors = ButtonDefaults.buttonColors(
            containerColor = RovaTheme.colors.primaryStrong,
            contentColor = RovaTheme.colors.onPrimary,
        ),
        contentPadding = PaddingValues(horizontal = 24.dp, vertical = 12.dp),
    ) {
        ButtonContent(text = text, leadingIcon = leadingIcon)
        if (trailingIcon != null) {
            Spacer(Modifier.width(8.dp))
            Icon(trailingIcon, contentDescription = null, modifier = Modifier.size(20.dp))
        }
    }
}

@Composable
fun RovaSecondaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    leadingIcon: ImageVector? = null,
) {
    OutlinedButton(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier.defaultMinSize(minHeight = RovaTheme.spacing.minTouchTarget),
        shape = RovaTheme.shapes.pill,
        border = BorderStroke(1.dp, RovaTheme.colors.outline),
        colors = ButtonDefaults.outlinedButtonColors(contentColor = RovaTheme.colors.textAccent),
        contentPadding = PaddingValues(horizontal = 24.dp, vertical = 12.dp),
    ) {
        ButtonContent(text = text, leadingIcon = leadingIcon)
    }
}

@Composable
private fun RowScope.ButtonContent(text: String, leadingIcon: ImageVector?) {
    if (leadingIcon != null) {
        Icon(leadingIcon, contentDescription = null, modifier = Modifier.size(20.dp))
        Spacer(Modifier.width(8.dp))
    }
    Text(text = text, style = RovaTheme.typography.label, textAlign = TextAlign.Center)
}

/** Circular next-arrow button used by onboarding (44-56 dp, 48 dp minimum touch target). */
@Composable
fun RovaNextButton(
    onClick: () -> Unit,
    contentDescription: String,
    modifier: Modifier = Modifier,
) {
    FilledIconButton(
        onClick = onClick,
        modifier = modifier.size(56.dp),
        colors = IconButtonDefaults.filledIconButtonColors(
            containerColor = RovaTheme.colors.primary,
            contentColor = RovaTheme.colors.onPrimary,
        ),
    ) {
        Icon(imageVector = Icons.AutoMirrored.Filled.ArrowForward, contentDescription = contentDescription)
    }
}
