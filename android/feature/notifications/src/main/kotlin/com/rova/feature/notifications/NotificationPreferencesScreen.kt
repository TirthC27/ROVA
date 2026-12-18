package com.rova.feature.notifications

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.CrowdLevel
import com.rova.core.model.NotificationPreferences
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import com.rova.core.ui.UiStateContent

/** Notification preferences (no reference; contract `NotificationPrefs`, A-INV-21). */
@Composable
fun NotificationPreferencesScreen(navigator: RovaNavigator, viewModel: NotificationPreferencesViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val permission = rememberNotificationPermissionStatus()
    val snackbar = remember { SnackbarHostState() }
    val message = state.message?.let {
        stringResource(
            when (it) {
                PreferencesMessage.SAVE_FAILED -> R.string.notification_prefs_save_failed
                PreferencesMessage.OFFLINE -> R.string.notifications_offline_action
                PreferencesMessage.ALERT_REMOVE_FAILED -> R.string.notification_prefs_alert_remove_failed
            },
        )
    }
    LaunchedEffect(state.message) {
        if (message == null) return@LaunchedEffect
        viewModel.onMessageShown()
        snackbar.showSnackbar(message)
    }
    RovaBackground {
        Box(Modifier.fillMaxSize()) {
            Column(Modifier.fillMaxSize()) {
                RovaToolbar(title = stringResource(R.string.notification_prefs_title).uppercase(), onBack = navigator::back)
                if (permission != NotificationPermissionStatus.GRANTED) {
                    Column(Modifier.padding(horizontal = RovaTheme.spacing.md)) {
                        Text(
                            stringResource(
                                if (permission == NotificationPermissionStatus.DENIED) R.string.notifications_permission_denied
                                else R.string.notifications_permission_disabled,
                            ),
                            style = RovaTheme.typography.bodySmall,
                            color = RovaTheme.colors.textPrimary,
                        )
                        TextButton(onClick = { openNotificationSettings(context) }) {
                            Text(stringResource(R.string.notifications_open_settings))
                        }
                    }
                }
                UiStateContent(
                    state = state.preferences,
                    modifier = Modifier.fillMaxSize(),
                    onRetry = viewModel::load,
                    onSignIn = { navigator.replaceAll(SignInRoute) },
                ) { prefs ->
                    PreferencesBody(prefs, state, viewModel::setToggle, viewModel::removeAlert)
                }
            }
            SnackbarHost(snackbar, Modifier.align(Alignment.BottomCenter))
        }
    }
}

@Composable
private fun PreferencesBody(
    prefs: NotificationPreferences,
    state: NotificationPreferencesUiState,
    onToggle: (NotificationToggle, Boolean) -> Unit,
    onRemoveAlert: (CrowdAlertSubscription) -> Unit,
) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(RovaTheme.spacing.md)) {
        NotificationToggle.entries.forEach { toggle ->
            val (title, subtitle) = when (toggle) {
                NotificationToggle.PUSH -> R.string.notification_prefs_push to R.string.notification_prefs_push_hint
                NotificationToggle.CROWD_ALERTS -> R.string.notification_prefs_crowd to R.string.notification_prefs_crowd_hint
                NotificationToggle.COMMUNITY -> R.string.notification_prefs_community to R.string.notification_prefs_community_hint
                NotificationToggle.CREATOR -> R.string.notification_prefs_creator to R.string.notification_prefs_creator_hint
                NotificationToggle.SUBSCRIPTION -> R.string.notification_prefs_subscription to R.string.notification_prefs_subscription_hint
            }
            SwitchRow(
                title = stringResource(title),
                subtitle = stringResource(subtitle),
                checked = prefs.value(toggle),
                enabled = !state.saving,
                onChange = { onToggle(toggle, it) },
            )
            Spacer(Modifier.size(RovaTheme.spacing.xs))
        }
        if (prefs.quietHoursStart != null && prefs.quietHoursEnd != null) {
            Text(
                stringResource(R.string.notification_prefs_quiet_hours, prefs.quietHoursStart!!, prefs.quietHoursEnd!!),
                style = RovaTheme.typography.bodySmall,
                color = RovaTheme.colors.textSecondary,
                modifier = Modifier.padding(vertical = RovaTheme.spacing.xs),
            )
        }
        Spacer(Modifier.size(RovaTheme.spacing.md))
        Text(
            stringResource(R.string.notification_prefs_alerts_title).uppercase(),
            style = RovaTheme.typography.label,
            color = RovaTheme.colors.textPrimary,
            modifier = Modifier.semantics { heading() },
        )
        Spacer(Modifier.size(RovaTheme.spacing.xs))
        if (state.alerts.isEmpty()) {
            Text(stringResource(R.string.notification_prefs_alerts_empty), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
        }
        state.alerts.forEach { alert ->
            Row(
                Modifier.fillMaxWidth()
                    .heightIn(min = RovaTheme.spacing.minTouchTarget)
                    .border(BorderStroke(1.dp, RovaTheme.colors.outline), RoundedCornerShape(12.dp))
                    .padding(horizontal = RovaTheme.spacing.sm),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(Modifier.weight(1f)) {
                    Text(alert.destinationName, style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary)
                    Text(
                        stringResource(if (alert.threshold == CrowdLevel.HIGH) R.string.notification_prefs_alert_high else R.string.notification_prefs_alert_low),
                        style = RovaTheme.typography.labelSmall,
                        color = RovaTheme.colors.textSecondary,
                    )
                }
                TextButton(onClick = { onRemoveAlert(alert) }) {
                    Text(stringResource(R.string.notification_prefs_alert_remove))
                }
            }
            Spacer(Modifier.size(RovaTheme.spacing.xs))
        }
    }
}

@Composable
private fun SwitchRow(title: String, subtitle: String, checked: Boolean, enabled: Boolean, onChange: (Boolean) -> Unit) {
    Row(
        Modifier.fillMaxWidth()
            .heightIn(min = RovaTheme.spacing.minTouchTarget)
            .border(BorderStroke(1.dp, RovaTheme.colors.outline), RoundedCornerShape(12.dp))
            .toggleable(value = checked, enabled = enabled, role = Role.Switch, onValueChange = onChange)
            .padding(horizontal = RovaTheme.spacing.sm, vertical = RovaTheme.spacing.xs),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(title, style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary)
            Text(subtitle, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary)
        }
        Switch(checked = checked, onCheckedChange = null, enabled = enabled)
    }
}
