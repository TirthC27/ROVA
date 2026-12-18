package com.rova.feature.setup

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.location.LocationPermissionAction
import com.rova.core.location.LocationPermissionState
import com.rova.core.location.LocationPermissions
import com.rova.core.navigation.RovaNavigator

/** True when the OS needs a runtime prompt for notifications (Android 13+). */
private val notificationsNeedPrompt: Boolean get() = Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU

private fun notificationsGranted(context: Context): Boolean =
    !notificationsNeedPrompt ||
        ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED

/**
 * INV-SET-03. Permission prompts are requested from this screen with
 * `rememberLauncherForActivityResult`; results are reported to [LocationPermissionController]
 * through the ViewModel. Foreground location only, never background.
 */
@Composable
fun SetupPermissionsScreen(navigator: RovaNavigator, viewModel: SetupPermissionsViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val activity = LocalActivity.current

    LaunchedEffect(state.destination) {
        val target = state.destination ?: return@LaunchedEffect
        viewModel.onNavigated()
        navigator.replaceAll(target)
    }
    LifecycleResumeEffect(Unit) {
        viewModel.refresh(notificationsGranted = notificationsGranted(context))
        onPauseOrDispose { }
    }

    val locationLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { results ->
        val rationale = activity?.let { ActivityCompat.shouldShowRequestPermissionRationale(it, LocationPermissions.FINE) } ?: false
        viewModel.onLocationResult(results, rationale)
    }
    val notificationLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        viewModel.onNotificationResult(granted)
    }
    val openSettings = {
        context.startActivity(
            Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        )
    }

    SetupPermissionsContent(
        state = state,
        notificationsApplicable = notificationsNeedPrompt,
        onRequestLocation = { locationLauncher.launch(LocationPermissions.FOREGROUND) },
        onRequestNotifications = {
            if (notificationsNeedPrompt) notificationLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
        },
        onOpenSettings = openSettings,
        onCrowdContributionChange = viewModel::setCrowdContribution,
        onFinish = viewModel::finish,
        onBack = navigator::back,
    )
}

@Composable
internal fun SetupPermissionsContent(
    state: SetupPermissionsUiState,
    notificationsApplicable: Boolean,
    onRequestLocation: () -> Unit,
    onRequestNotifications: () -> Unit,
    onOpenSettings: () -> Unit,
    onCrowdContributionChange: (Boolean) -> Unit,
    onFinish: () -> Unit,
    onBack: () -> Unit,
) {
    SetupScaffold(
        stepIndex = 2,
        stepLabel = stringResource(R.string.setup_step_permissions),
        onBack = onBack,
        primaryLabel = stringResource(R.string.setup_start_exploring),
        onPrimary = onFinish,
        primaryEnabled = !state.consentSaving,
        busy = state.finishing,
        footer = {
            if (!state.finishing) {
                TextButton(onClick = onFinish, enabled = !state.consentSaving, modifier = Modifier.heightIn(min = 48.dp)) {
                    Text(
                        stringResource(R.string.setup_not_now),
                        style = RovaTheme.typography.label.copy(textDecoration = TextDecoration.Underline),
                        color = RovaTheme.colors.primary,
                    )
                }
            }
        },
    ) {
        SetupIllustrationPlaceholder(Modifier.padding(top = RovaTheme.spacing.md), seed = 4)
        Text(
            stringResource(R.string.setup_permissions_headline),
            style = RovaTheme.typography.headline,
            color = RovaTheme.colors.textPrimary,
            modifier = Modifier.padding(top = RovaTheme.spacing.lg).semantics { heading() },
        )
        Text(
            stringResource(R.string.setup_permissions_subtitle),
            style = RovaTheme.typography.bodySmall,
            color = RovaTheme.colors.textSecondary,
            modifier = Modifier.padding(top = RovaTheme.spacing.xs),
        )
        Column(
            Modifier.fillMaxWidth().padding(top = RovaTheme.spacing.lg),
            verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.sm),
        ) {
            LocationRow(state.location, onRequestLocation, onOpenSettings)
            NotificationsRow(
                status = if (notificationsApplicable) state.notifications else NotificationPermission.GRANTED,
                onRequest = onRequestNotifications,
                onOpenSettings = onOpenSettings,
            )
        }
        Row(
            Modifier.fillMaxWidth().padding(top = RovaTheme.spacing.lg),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Outlined.VerifiedUser, contentDescription = null, tint = RovaTheme.colors.textPrimary)
            Text(
                stringResource(R.string.setup_permissions_consent_note),
                style = RovaTheme.typography.bodySmall,
                color = RovaTheme.colors.textPrimary,
                modifier = Modifier.padding(start = RovaTheme.spacing.sm),
            )
        }
        CrowdContributionCard(
            checked = state.crowdContribution,
            saving = state.consentSaving,
            enabled = !state.finishing,
            error = state.consentError,
            onChange = onCrowdContributionChange,
        )
    }
}

@Composable
private fun LocationRow(location: LocationPermissionState, onRequest: () -> Unit, onOpenSettings: () -> Unit) {
    val status = when (location) {
        is LocationPermissionState.Granted ->
            stringResource(if (location.precise) R.string.setup_permission_granted else R.string.setup_permission_approximate)
        LocationPermissionState.Denied, LocationPermissionState.PermanentlyDenied -> stringResource(R.string.setup_permission_denied)
        LocationPermissionState.NotAsked, LocationPermissionState.Revoked -> null
    }
    val trailing: TrailingAction = when (LocationPermissions.actionFor(location)) {
        LocationPermissionAction.NONE -> TrailingAction.None
        LocationPermissionAction.REQUEST, LocationPermissionAction.SHOW_RATIONALE_THEN_REQUEST -> TrailingAction.Allow(onRequest)
        LocationPermissionAction.OPEN_SETTINGS -> TrailingAction.Settings(onOpenSettings)
    }
    PermissionRow(
        icon = Icons.Outlined.LocationOn,
        title = stringResource(R.string.setup_permission_location),
        body = stringResource(R.string.setup_permission_location_body),
        status = status,
        trailing = trailing,
    )
}

@Composable
private fun NotificationsRow(status: NotificationPermission, onRequest: () -> Unit, onOpenSettings: () -> Unit) {
    PermissionRow(
        icon = Icons.Outlined.Notifications,
        title = stringResource(R.string.setup_permission_notifications),
        body = stringResource(R.string.setup_permission_notifications_body),
        status = when (status) {
            NotificationPermission.GRANTED -> stringResource(R.string.setup_permission_granted)
            NotificationPermission.DENIED -> stringResource(R.string.setup_permission_notifications_denied)
            NotificationPermission.NOT_ASKED -> null
        },
        trailing = when (status) {
            NotificationPermission.NOT_ASKED -> TrailingAction.Allow(onRequest)
            NotificationPermission.DENIED -> TrailingAction.Settings(onOpenSettings)
            NotificationPermission.GRANTED -> TrailingAction.None
        },
    )
}

private sealed interface TrailingAction {
    data object None : TrailingAction
    data class Allow(val onClick: () -> Unit) : TrailingAction
    data class Settings(val onClick: () -> Unit) : TrailingAction
}

/** Permission row (proposed `RovaPermissionRow`, not in the registry yet). Status text is never colour-only. */
@Composable
private fun PermissionRow(icon: ImageVector, title: String, body: String, status: String?, trailing: TrailingAction) {
    Row(
        Modifier
            .fillMaxWidth()
            .background(RovaTheme.colors.surfaceCard, RovaTheme.shapes.medium)
            .padding(horizontal = RovaTheme.spacing.md, vertical = RovaTheme.spacing.sm),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = RovaTheme.colors.textPrimary, modifier = Modifier.size(24.dp))
        Box(
            Modifier
                .padding(horizontal = RovaTheme.spacing.sm)
                .width(1.dp)
                .height(36.dp)
                .background(RovaTheme.colors.illustrationFoliage),
        )
        Column(Modifier.weight(1f).semantics(mergeDescendants = true) { }) {
            Text(title, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
            Text(body, style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
            if (status != null) {
                Text(
                    status,
                    style = RovaTheme.typography.labelSmall,
                    color = RovaTheme.colors.textPrimary,
                    modifier = Modifier.padding(top = 2.dp).semantics { liveRegion = LiveRegionMode.Polite },
                )
            }
        }
        when (trailing) {
            TrailingAction.None -> Unit
            is TrailingAction.Allow -> SmallOutlinedAction(stringResource(R.string.setup_permission_allow), null, trailing.onClick)
            is TrailingAction.Settings -> SmallOutlinedAction(
                stringResource(R.string.setup_permission_open_settings),
                stringResource(R.string.setup_permission_open_settings_a11y),
                trailing.onClick,
            )
        }
    }
}

@Composable
private fun SmallOutlinedAction(label: String, a11yLabel: String?, onClick: () -> Unit) {
    OutlinedButton(
        onClick = onClick,
        shape = RovaTheme.shapes.pill,
        border = androidx.compose.foundation.BorderStroke(1.dp, RovaTheme.colors.primary),
        modifier = Modifier
            .heightIn(min = 48.dp)
            .then(if (a11yLabel != null) Modifier.semantics { contentDescription = a11yLabel } else Modifier),
    ) {
        Text(label, style = RovaTheme.typography.label, color = RovaTheme.colors.primary)
    }
}

/** Separate, optional crowd-contribution consent (onboarding rules §6). Off by default. */
@Composable
private fun CrowdContributionCard(
    checked: Boolean,
    saving: Boolean,
    enabled: Boolean,
    error: ConsentSaveError?,
    onChange: (Boolean) -> Unit,
) {
    Column(
        Modifier
            .fillMaxWidth()
            .padding(top = RovaTheme.spacing.md, bottom = RovaTheme.spacing.md)
            .background(RovaTheme.colors.surfaceCard, RovaTheme.shapes.medium)
            .padding(RovaTheme.spacing.md),
    ) {
        Row(
            Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp)
                .toggleable(value = checked, enabled = enabled && !saving, role = Role.Switch, onValueChange = onChange),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                stringResource(R.string.setup_consent_title),
                style = RovaTheme.typography.titleSmall,
                color = RovaTheme.colors.textPrimary,
                modifier = Modifier.weight(1f),
            )
            Switch(
                checked = checked,
                onCheckedChange = null,
                enabled = enabled && !saving,
                colors = SwitchDefaults.colors(
                    checkedTrackColor = RovaTheme.colors.primaryStrong,
                    checkedThumbColor = RovaTheme.colors.onPrimary,
                ),
            )
        }
        Text(
            stringResource(R.string.setup_consent_body),
            style = RovaTheme.typography.bodySmall,
            color = RovaTheme.colors.textSecondary,
            modifier = Modifier.padding(top = RovaTheme.spacing.xs),
        )
        Text(
            stringResource(R.string.setup_consent_revoke),
            style = RovaTheme.typography.bodySmall,
            color = RovaTheme.colors.textSecondary,
            modifier = Modifier.padding(top = RovaTheme.spacing.xs),
        )
        if (saving) {
            Text(
                stringResource(R.string.setup_saving),
                style = RovaTheme.typography.labelSmall,
                color = RovaTheme.colors.textPrimary,
                modifier = Modifier.padding(top = RovaTheme.spacing.xs).semantics { liveRegion = LiveRegionMode.Polite },
            )
        }
        if (error != null) {
            Text(
                stringResource(if (error == ConsentSaveError.OFFLINE) R.string.setup_consent_offline else R.string.setup_consent_error),
                style = RovaTheme.typography.bodySmall,
                color = RovaTheme.semantic.error,
                modifier = Modifier.padding(top = RovaTheme.spacing.xs).semantics { liveRegion = LiveRegionMode.Polite },
            )
        }
    }
}
