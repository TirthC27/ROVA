package com.rova.core.designsystem.component

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.minimumInteractiveComponentSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme

/**
 * Square header action (approved main headers: the bell next to the avatar). 48 dp touch
 * target. When [showBadge] is true a dot is drawn and [badgeDescription] (default
 * "Unread notifications") is exposed as the state description, so the unread state is
 * announced and never shown by colour alone.
 */
@Composable
fun RovaHeaderIconButton(
    icon: ImageVector,
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    showBadge: Boolean = false,
    badgeDescription: String? = null,
) {
    val colors = RovaTheme.colors
    val shape = RovaTheme.shapes.small
    val stateText = if (showBadge) badgeDescription ?: stringResource(R.string.rova_ds_unread_notifications) else null
    Box(
        modifier = modifier
            .size(RovaTheme.spacing.minTouchTarget)
            .clip(shape)
            .background(colors.surfaceSecondary)
            .clickable(role = Role.Button, onClick = onClick)
            .semantics {
                this.contentDescription = contentDescription
                if (stateText != null) stateDescription = stateText
            },
        contentAlignment = Alignment.Center,
    ) {
        Icon(icon, contentDescription = null, tint = colors.textPrimary, modifier = Modifier.size(24.dp))
        if (showBadge) {
            Box(
                Modifier
                    .align(Alignment.TopEnd)
                    .padding(top = 10.dp, end = 10.dp)
                    .size(9.dp)
                    .border(1.5.dp, colors.surfaceSecondary, CircleShape)
                    .background(colors.primary, CircleShape),
            )
        }
    }
}

/** Notifications bell with an unread indicator. Label: "Notifications"; state: "Unread notifications". */
@Composable
fun RovaNotificationButton(
    hasUnread: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    RovaHeaderIconButton(
        icon = Icons.Outlined.Notifications,
        contentDescription = stringResource(R.string.rova_ds_notifications),
        onClick = onClick,
        modifier = modifier,
        showBadge = hasUnread,
    )
}

/**
 * Circular avatar. Shows [image] only when the caller has the user's own photo (load it in
 * the feature, for example with Coil); otherwise the initials of [displayName], otherwise a
 * neutral person icon. Never a stock or generated face.
 *
 * Accessibility: decorative unless [contentDescription] is given; a clickable avatar always
 * has a label (default "Profile") and a 48 dp touch target. Initials are drawn at a fixed
 * size relative to the avatar (they are part of a graphic; the label carries the meaning).
 */
@Composable
fun RovaAvatar(
    displayName: String?,
    modifier: Modifier = Modifier,
    size: Dp = 48.dp,
    contentDescription: String? = null,
    onClick: (() -> Unit)? = null,
    image: (@Composable BoxScope.() -> Unit)? = null,
) {
    val colors = RovaTheme.colors
    val label = contentDescription ?: if (onClick != null) stringResource(R.string.rova_ds_profile) else null
    val semanticsModifier = if (label != null) {
        Modifier.clearAndSetSemantics {
            this.contentDescription = label
            if (onClick != null) role = Role.Button
        }
    } else {
        Modifier.clearAndSetSemantics { }
    }
    val clickModifier = if (onClick != null) {
        Modifier.minimumInteractiveComponentSize().clip(CircleShape).clickable(role = Role.Button, onClick = onClick)
    } else {
        Modifier
    }
    Box(
        modifier = modifier
            .then(clickModifier)
            .then(semanticsModifier)
            .size(size)
            .clip(CircleShape)
            .background(colors.surfaceSecondary),
        contentAlignment = Alignment.Center,
    ) {
        val initials = avatarInitials(displayName)
        when {
            image != null -> image()
            initials.isNotEmpty() -> {
                val fontSize = with(LocalDensity.current) { (size * 0.38f).toSp() }
                Text(
                    text = initials,
                    style = RovaTheme.typography.titleSmall.copy(fontSize = fontSize, lineHeight = fontSize),
                    color = colors.textPrimary,
                    textAlign = TextAlign.Center,
                    maxLines = 1,
                )
            }
            else -> Icon(Icons.Outlined.Person, contentDescription = null, tint = colors.textSecondary, modifier = Modifier.size(size * 0.55f))
        }
    }
}

/**
 * Up to two initials from a display name: the first letter or digit of the first and last
 * words, upper-cased. Returns an empty string when the name has no letters or digits.
 */
fun avatarInitials(displayName: String?): String {
    if (displayName.isNullOrBlank()) return ""
    val firsts = displayName.trim().split(Regex("\\s+")).mapNotNull { word ->
        var index = 0
        var found: String? = null
        while (index < word.length) {
            val codePoint = word.codePointAt(index)
            if (Character.isLetterOrDigit(codePoint)) {
                found = String(Character.toChars(codePoint))
                break
            }
            index += Character.charCount(codePoint)
        }
        found
    }
    val picked = when {
        firsts.isEmpty() -> emptyList()
        firsts.size == 1 -> firsts
        else -> listOf(firsts.first(), firsts.last())
    }
    return picked.joinToString(separator = "").uppercase()
}
