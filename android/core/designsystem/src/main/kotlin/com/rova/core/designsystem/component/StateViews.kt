package com.rova.core.designsystem.component

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CloudOff
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material.icons.filled.Inbox
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.LocationOff
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Schedule
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme

/** The shared non-content states every journey must handle. */
enum class StateViewKind { LOADING, EMPTY, OFFLINE, STALE, PERMISSION_DENIED, SESSION_EXPIRED, NOT_CONFIGURED, ERROR }

/**
 * Full-area state view. Copy is passed in by the feature (feature-specific wording); the
 * defaults are generic and honest. [action] is optional; never show an inert button.
 */
@Composable
fun RovaStateView(
    kind: StateViewKind,
    modifier: Modifier = Modifier,
    title: String? = null,
    message: String? = null,
    actionLabel: String? = null,
    onAction: (() -> Unit)? = null,
) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .padding(horizontal = RovaTheme.spacing.screenHorizontal, vertical = RovaTheme.spacing.xl)
            .semantics { liveRegion = LiveRegionMode.Polite },
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        if (kind == StateViewKind.LOADING && !RovaTheme.motion.reducedMotion) {
            CircularProgressIndicator(color = RovaTheme.colors.primary)
        } else if (!RovaTheme.colors.isDark && (kind == StateViewKind.PERMISSION_DENIED || kind == StateViewKind.ERROR)) {
            RovaArtwork(
                if (kind == StateViewKind.ERROR) R.drawable.error_route else R.drawable.area_route,
                Modifier.fillMaxWidth(.78f).height(162.dp), fit = true,
            )
        } else {
            // Reduced motion: a static icon replaces the spinning indicator; the title still says "Loading".
            Icon(
                imageVector = kind.icon(),
                contentDescription = null,
                tint = RovaTheme.colors.textSecondary,
                modifier = Modifier.size(40.dp),
            )
        }
        Spacer(Modifier.height(RovaTheme.spacing.md))
        Text(
            text = title ?: stringResource(kind.defaultTitle()),
            style = RovaTheme.typography.title,
            color = RovaTheme.colors.textPrimary,
            textAlign = TextAlign.Center,
        )
        val body = message ?: kind.defaultMessage()?.let { stringResource(it) }
        if (body != null) {
            Spacer(Modifier.height(RovaTheme.spacing.xs))
            Text(
                text = body,
                style = RovaTheme.typography.bodySmall,
                color = RovaTheme.colors.textSecondary,
                textAlign = TextAlign.Center,
            )
        }
        if (actionLabel != null && onAction != null) {
            Spacer(Modifier.height(RovaTheme.spacing.lg))
            RovaPrimaryButton(text = actionLabel, onClick = onAction)
        }
    }
}

/** Thin banner shown while offline or when content is stale (with the server as-of time). */
@Composable
fun RovaStatusBanner(
    text: String,
    modifier: Modifier = Modifier,
    kind: StateViewKind = StateViewKind.OFFLINE,
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .background(RovaTheme.colors.surfaceSecondary)
            .padding(horizontal = RovaTheme.spacing.screenHorizontal, vertical = RovaTheme.spacing.xs)
            .semantics { liveRegion = LiveRegionMode.Polite },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(RovaTheme.spacing.xs),
    ) {
        Icon(kind.icon(), contentDescription = null, tint = RovaTheme.colors.textSecondary, modifier = Modifier.size(16.dp))
        Text(text = text, style = RovaTheme.typography.technical, color = RovaTheme.colors.textPrimary)
    }
}

private fun StateViewKind.icon(): ImageVector = when (this) {
    StateViewKind.LOADING, StateViewKind.STALE -> Icons.Filled.Schedule
    StateViewKind.EMPTY -> Icons.Filled.Inbox
    StateViewKind.OFFLINE -> Icons.Filled.CloudOff
    StateViewKind.PERMISSION_DENIED -> Icons.Filled.LocationOff
    StateViewKind.SESSION_EXPIRED -> Icons.Filled.Lock
    StateViewKind.NOT_CONFIGURED -> Icons.Filled.Settings
    StateViewKind.ERROR -> Icons.Filled.ErrorOutline
}

private fun StateViewKind.defaultTitle(): Int = when (this) {
    StateViewKind.LOADING -> R.string.rova_ds_state_loading
    StateViewKind.EMPTY -> R.string.rova_ds_state_empty
    StateViewKind.OFFLINE -> R.string.rova_ds_state_offline
    StateViewKind.STALE -> R.string.rova_ds_state_stale
    StateViewKind.PERMISSION_DENIED -> R.string.rova_ds_state_permission
    StateViewKind.SESSION_EXPIRED -> R.string.rova_ds_state_session
    StateViewKind.NOT_CONFIGURED -> R.string.rova_ds_state_not_configured
    StateViewKind.ERROR -> R.string.rova_ds_state_error
}

private fun StateViewKind.defaultMessage(): Int? = when (this) {
    StateViewKind.OFFLINE -> R.string.rova_ds_state_offline_message
    StateViewKind.SESSION_EXPIRED -> R.string.rova_ds_state_session_message
    StateViewKind.NOT_CONFIGURED -> R.string.rova_ds_state_not_configured_message
    StateViewKind.ERROR -> R.string.rova_ds_state_error_message
    else -> null
}
