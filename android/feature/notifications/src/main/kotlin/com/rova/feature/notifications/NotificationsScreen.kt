package com.rova.feature.notifications

import com.rova.core.designsystem.component.CoastalHeader
import com.rova.core.designsystem.displayCopy
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.HelpOutline
import androidx.compose.material.icons.outlined.Eco
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.NotificationsOff
import androidx.compose.material.icons.outlined.Star
import androidx.compose.material.icons.outlined.Tune
import androidx.compose.material.icons.outlined.WorkspacePremium
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.AppNotification
import com.rova.core.model.NotificationType
import com.rova.core.navigation.NotificationPreferencesRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import com.rova.core.ui.UiStateContent
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/** INV-PRF-05 (settings board panel 1). */
@Composable
fun NotificationsScreen(navigator: RovaNavigator, viewModel: NotificationsViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val permission = rememberNotificationPermissionStatus()
    LaunchedEffect(state.destination) {
        val target = state.destination ?: return@LaunchedEffect
        viewModel.onNavigated()
        navigator.navigate(target)
    }
    NotificationsContent(
        state = state,
        permission = permission,
        onBack = navigator::back,
        onPreferences = { navigator.navigate(NotificationPreferencesRoute) },
        onOpenSystemSettings = { openNotificationSettings(context) },
        onOpen = viewModel::open,
        onMarkAllRead = viewModel::markAllRead,
        onLoadMore = viewModel::loadMore,
        onRetry = viewModel::refresh,
        onSignIn = { navigator.replaceAll(SignInRoute) },
        onMessageShown = viewModel::onMessageShown,
    )
}

@Composable
internal fun NotificationsContent(
    state: NotificationsUiState,
    permission: NotificationPermissionStatus,
    onBack: () -> Unit,
    onPreferences: () -> Unit,
    onOpenSystemSettings: () -> Unit,
    onOpen: (AppNotification) -> Unit,
    onMarkAllRead: () -> Unit,
    onLoadMore: () -> Unit,
    onRetry: () -> Unit,
    onSignIn: () -> Unit,
    onMessageShown: () -> Unit,
) {
    val snackbar = remember { SnackbarHostState() }
    val messageText = state.message?.let {
        stringResource(
            when (it) {
                InboxMessage.LINK_UNAVAILABLE -> R.string.notifications_link_unavailable
                InboxMessage.MARK_ALL_FAILED -> R.string.notifications_mark_all_failed
                InboxMessage.LOAD_MORE_FAILED -> R.string.notifications_load_more_failed
                InboxMessage.OFFLINE -> R.string.notifications_offline_action
            },
        )
    }
    LaunchedEffect(state.message) {
        if (messageText == null) return@LaunchedEffect
        onMessageShown()
        snackbar.showSnackbar(messageText)
    }
    RovaBackground {
        Box(Modifier.fillMaxSize()) {
            Column(Modifier.fillMaxSize()) {
                CoastalHeader(coast = R.drawable.inbox_palm, title = stringResource(R.string.notifications_title).uppercase(), onBack = onBack) {
                    IconButton(onClick = onPreferences) {
                        Icon(Icons.Outlined.Tune, contentDescription = stringResource(R.string.notifications_preferences))
                    }
                }
                if (permission != NotificationPermissionStatus.GRANTED) {
                    PermissionBanner(permission, onOpenSystemSettings)
                }
                UiStateContent(
                    state = state.inbox,
                    modifier = Modifier.fillMaxSize(),
                    onRetry = onRetry,
                    onSignIn = onSignIn,
                    emptyTitle = stringResource(R.string.notifications_empty_title),
                    emptyMessage = stringResource(R.string.notifications_empty_message),
                ) { items ->
                    Inbox(items, state, onOpen, onMarkAllRead, onLoadMore)
                }
            }
            SnackbarHost(snackbar, Modifier.align(Alignment.BottomCenter))
        }
    }
}

@Composable
private fun PermissionBanner(permission: NotificationPermissionStatus, onOpenSystemSettings: () -> Unit) {
    Column(
        Modifier.fillMaxWidth()
            .padding(horizontal = RovaTheme.spacing.md, vertical = RovaTheme.spacing.xs)
            .background(RovaTheme.colors.surfaceSecondary, RoundedCornerShape(12.dp))
            .padding(RovaTheme.spacing.sm),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Outlined.NotificationsOff, contentDescription = null, tint = RovaTheme.colors.textPrimary)
            Spacer(Modifier.width(RovaTheme.spacing.xs))
            Text(
                stringResource(
                    if (permission == NotificationPermissionStatus.DENIED) R.string.notifications_permission_denied
                    else R.string.notifications_permission_disabled,
                ),
                style = RovaTheme.typography.bodySmall,
                color = RovaTheme.colors.textPrimary,
            )
        }
        TextButton(onClick = onOpenSystemSettings, modifier = Modifier.heightIn(min = RovaTheme.spacing.minTouchTarget)) {
            Text(stringResource(R.string.notifications_open_settings))
        }
    }
}

@Composable
private fun Inbox(
    items: List<AppNotification>,
    state: NotificationsUiState,
    onOpen: (AppNotification) -> Unit,
    onMarkAllRead: () -> Unit,
    onLoadMore: () -> Unit,
) {
    val zone = remember { ZoneId.systemDefault() }
    val today = remember { LocalDate.now(zone) }
    val sections = remember(items) { sectionsOf(items, today, zone) }
    LazyColumn(Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.sm)) {
        item {
            Row(Modifier.fillMaxWidth().padding(horizontal = RovaTheme.spacing.md), horizontalArrangement = Arrangement.End) {
                TextButton(onClick = onMarkAllRead, enabled = state.hasUnread && !state.markingAll) {
                    Text(stringResource(R.string.notifications_mark_all_read), color = RovaTheme.colors.textAccent)
                }
            }
            HorizontalDivider(Modifier.padding(horizontal = RovaTheme.spacing.md), color = RovaTheme.colors.outline)
        }
        sections.forEach { (section, list) ->
            item(key = section.name) {
                Text(
                    stringResource(if (section == InboxSection.TODAY) R.string.notifications_today else R.string.notifications_earlier).uppercase(),
                    style = RovaTheme.typography.label,
                    color = RovaTheme.colors.textPrimary,
                    modifier = Modifier.padding(horizontal = 20.dp, vertical = RovaTheme.spacing.xs).semantics { heading() },
                )
            }
            items(list, key = { it.id }) { notification ->
                NotificationCard(notification, section, zone, today, onClick = { onOpen(notification) })
            }
        }
        if (state.nextCursor != null) {
            item {
                Box(Modifier.fillMaxWidth().padding(RovaTheme.spacing.md), contentAlignment = Alignment.Center) {
                    if (state.loadingMore) {
                        CircularProgressIndicator(Modifier.size(24.dp))
                    } else {
                        RovaSecondaryButton(text = stringResource(R.string.notifications_load_more), onClick = onLoadMore)
                    }
                }
            }
        }
    }
}

@Composable
private fun NotificationCard(
    notification: AppNotification,
    section: InboxSection,
    zone: ZoneId,
    today: LocalDate,
    onClick: () -> Unit,
) {
    val (icon, tile) = iconFor(notification.type)
    val created = notification.createdAt.atZone(zone)
    val time = when {
        section == InboxSection.TODAY -> created.format(DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT))
        created.toLocalDate() == today.minusDays(1) -> stringResource(R.string.notifications_yesterday)
        else -> created.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM))
    }
    val unreadLabel = stringResource(R.string.notifications_unread)
    Row(
        Modifier.fillMaxWidth()
            .padding(horizontal = RovaTheme.spacing.md)
            .background(if (notification.isRead) RovaTheme.colors.surfaceCard else RovaTheme.colors.surfaceSecondary, RoundedCornerShape(16.dp))
            .clickable(role = Role.Button, onClick = onClick)
            .heightIn(min = 68.dp)
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.size(44.dp).background(tile, RoundedCornerShape(12.dp)), contentAlignment = Alignment.Center) {
            Icon(icon, contentDescription = null, tint = RovaTheme.colors.primary, modifier = Modifier.size(24.dp))
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(notification.title, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
            notification.body?.let { Text(it.displayCopy(), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textPrimary) }
            if (!notification.isRead) {
                // Text for screen readers and a dot: colour is never the only signal.
                Text(unreadLabel, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textAccent)
            }
        }
        Spacer(Modifier.width(RovaTheme.spacing.xs))
        Column(horizontalAlignment = Alignment.End) {
            Text(time, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary)
            if (!notification.isRead) {
                Spacer(Modifier.size(6.dp))
                Box(Modifier.size(10.dp).background(RovaTheme.colors.primary, CircleShape))
            }
        }
    }
}

@Composable
private fun iconFor(type: NotificationType): Pair<ImageVector, androidx.compose.ui.graphics.Color> = when (type) {
    NotificationType.CROWD_ALERT -> Icons.Outlined.Groups to RovaTheme.colors.surfaceSecondary
    NotificationType.COMMUNITY -> Icons.Outlined.Eco to RovaTheme.colors.surface
    NotificationType.CREATOR_APPLICATION, NotificationType.CREATOR_REWARD -> Icons.Outlined.Star to RovaTheme.colors.surfaceSecondary
    NotificationType.SUBSCRIPTION -> Icons.Outlined.WorkspacePremium to RovaTheme.colors.surfaceSecondary
    NotificationType.SUPPORT -> Icons.AutoMirrored.Outlined.HelpOutline to RovaTheme.colors.surface
    NotificationType.UNKNOWN -> Icons.Outlined.Notifications to RovaTheme.colors.surface
}
