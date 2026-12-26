package com.rova.feature.settings

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.BarChart
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Download
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.NotificationsActive
import androidx.compose.material.icons.outlined.Place
import androidx.compose.material.icons.outlined.Share
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaCompactDialog
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.location.LocationPermissions
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.DataExport
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import com.rova.core.ui.UiStateContent
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/** Privacy: consents, data export and account deletion (no reference, A-INV-21). */
@Composable
fun PrivacyScreen(navigator: RovaNavigator, viewModel: PrivacyViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val snackbar = remember { SnackbarHostState() }
    LaunchedEffect(state.replaceAllWith) {
        val target = state.replaceAllWith ?: return@LaunchedEffect
        viewModel.onNavigated()
        navigator.replaceAll(target)
    }
    val message = state.message?.let {
        stringResource(
            when (it) {
                PrivacyMessage.CONSENT_FAILED -> R.string.privacy_consent_failed
                PrivacyMessage.EXPORT_FAILED -> R.string.privacy_export_failed
                PrivacyMessage.DELETE_FAILED -> R.string.privacy_delete_failed
                PrivacyMessage.OFFLINE -> R.string.privacy_offline
                PrivacyMessage.WITHDRAWAL_PENDING -> R.string.privacy_withdrawal_pending
            },
        )
    }
    LaunchedEffect(state.message) {
        if (message == null) return@LaunchedEffect
        viewModel.onMessageShown()
        snackbar.showSnackbar(message)
    }
    val shareTitle = stringResource(R.string.privacy_export_share_title)
    RovaBackground {
        Box(Modifier.fillMaxSize()) {
            Column(Modifier.fillMaxSize()) {
                RovaToolbar(title = stringResource(R.string.privacy_title).uppercase(), onBack = navigator::back)
                UiStateContent(
                    state = state.profile,
                    modifier = Modifier.fillMaxSize(),
                    onRetry = viewModel::load,
                    onSignIn = { navigator.replaceAll(SignInRoute) },
                ) { _ ->
                    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = RovaTheme.spacing.md)) {
                        SectionLabel(stringResource(R.string.privacy_consents))
                        Text(stringResource(R.string.privacy_consents_hint), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
                        ConsentPurpose.entries.forEach { purpose ->
                            val (icon, title, hint) = when (purpose) {
                                ConsentPurpose.LOCATION_CONTRIBUTION -> {
                                    // Preserve revocation for accounts with an existing grant.
                                    if (state.granted(purpose)) {
                                        SettingsRow(
                                            Icons.Outlined.BarChart,
                                            stringResource(R.string.privacy_revoke_contribution),
                                            enabled = purpose !in state.updating && state.profile is com.rova.core.common.ui.UiState.Content,
                                        ) { viewModel.setConsent(purpose, false) }
                                    }
                                    return@forEach
                                }
                                ConsentPurpose.COMMUNITY_SHARING -> Triple(Icons.Outlined.Groups, R.string.privacy_consent_community, R.string.privacy_consent_community_hint)
                                ConsentPurpose.CROWD_ALERTS -> Triple(Icons.Outlined.NotificationsActive, R.string.privacy_consent_alerts, R.string.privacy_consent_alerts_hint)
                                ConsentPurpose.PUSH_NOTIFICATIONS -> Triple(Icons.Outlined.Notifications, R.string.privacy_consent_push, R.string.privacy_consent_push_hint)
                            }
                            SettingsSwitchRow(
                                icon = icon,
                                title = stringResource(title),
                                subtitle = stringResource(hint),
                                checked = state.granted(purpose),
                                // Consents change only online (PUT /me/consents/{purpose}).
                                enabled = purpose !in state.updating && state.profile is com.rova.core.common.ui.UiState.Content,
                                onChange = { viewModel.setConsent(purpose, it) },
                            )
                        }

                        if (state.withdrawalPending) {
                            Text(
                                stringResource(R.string.privacy_withdrawal_pending),
                                style = RovaTheme.typography.bodySmall,
                                color = RovaTheme.colors.textPrimary,
                                modifier = Modifier.padding(vertical = RovaTheme.spacing.xs),
                            )
                        }

                        state.venueDetection?.takeIf { it.disclosureVersion != null }?.let { setup ->
                            SettingsRow(
                                Icons.Outlined.Place,
                                stringResource(R.string.privacy_venue_title),
                                stringResource(
                                    when {
                                        !setup.authorized -> R.string.privacy_venue_off
                                        hasVenuePermissions(context) -> R.string.privacy_venue_on
                                        else -> R.string.privacy_venue_needs_permission
                                    },
                                ),
                                onClick = viewModel::onVenueDetectionClick,
                            )
                        }

                        SectionLabel(stringResource(R.string.privacy_your_data))
                        SettingsRow(
                            Icons.Outlined.Download,
                            stringResource(if (state.exporting) R.string.privacy_exporting else R.string.privacy_export),
                            stringResource(R.string.privacy_export_hint),
                            enabled = !state.exporting,
                            onClick = viewModel::exportData,
                        )
                        state.export?.let { export ->
                            Text(
                                exportSummary(export),
                                style = RovaTheme.typography.bodySmall,
                                color = RovaTheme.colors.textPrimary,
                                modifier = Modifier.padding(vertical = RovaTheme.spacing.xs),
                            )
                            SettingsRow(Icons.Outlined.Share, stringResource(R.string.privacy_export_share)) {
                                scope.launch { shareExport(context, export, shareTitle) }
                            }
                        }
                        SettingsRow(
                            Icons.Outlined.Delete,
                            stringResource(if (state.deleting) R.string.privacy_deleting else R.string.privacy_delete),
                            stringResource(R.string.privacy_delete_hint),
                            enabled = !state.deleting,
                            onClick = viewModel::requestDelete,
                        )
                        Spacer(Modifier.size(RovaTheme.spacing.lg))
                    }
                }
            }
            SnackbarHost(snackbar, Modifier.align(Alignment.BottomCenter))
        }
    }
    val backgroundLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        viewModel.onVenuePermissionResult()
    }
    // Android requires background location to be requested on its own, after precise location.
    val requestBackground = {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            backgroundLauncher.launch(Manifest.permission.ACCESS_BACKGROUND_LOCATION)
        } else {
            viewModel.onVenuePermissionResult()
        }
    }
    val foregroundLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { results ->
        if (LocationPermissions.precise(results)) requestBackground()
    }
    LaunchedEffect(state.requestVenuePermissions) {
        if (!state.requestVenuePermissions) return@LaunchedEffect
        viewModel.onVenuePermissionsRequested()
        if (granted(context, LocationPermissions.FINE)) requestBackground() else foregroundLauncher.launch(LocationPermissions.FOREGROUND)
    }
    if (state.venueDisclosureOpen) {
        RovaCompactDialog(
            title = stringResource(R.string.privacy_venue_title),
            onDismiss = viewModel::cancelVenueDisclosure,
            confirmLabel = stringResource(R.string.privacy_venue_agree),
            onConfirm = viewModel::acceptVenueDisclosure,
            dismissLabel = stringResource(R.string.settings_cancel),
        ) {
            Text(
                stringResource(R.string.privacy_venue_disclosure),
                style = RovaTheme.typography.body,
                color = RovaTheme.colors.textPrimary,
                modifier = Modifier.heightIn(max = 320.dp).verticalScroll(rememberScrollState()),
            )
        }
    }
    if (state.confirmingDelete) {
        RovaCompactDialog(
            title = stringResource(R.string.privacy_delete_confirm_title),
            onDismiss = viewModel::cancelDelete,
            confirmLabel = stringResource(R.string.privacy_delete_confirm),
            onConfirm = viewModel::confirmDelete,
            dismissLabel = stringResource(R.string.settings_cancel),
        ) {
            Text(stringResource(R.string.privacy_delete_confirm_body), style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary)
        }
    }
    state.deletionNotice?.let { notice ->
        RovaCompactDialog(
            title = stringResource(R.string.privacy_deleted_title),
            onDismiss = viewModel::onDeletionNoticeAcknowledged,
            confirmLabel = null,
            onConfirm = null,
            dismissLabel = stringResource(R.string.privacy_deleted_ok),
        ) {
            Text(notice, style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary)
        }
    }
}

private fun granted(context: Context, permission: String) =
    ContextCompat.checkSelfPermission(context, permission) == PackageManager.PERMISSION_GRANTED

private fun hasVenuePermissions(context: Context) = granted(context, Manifest.permission.ACCESS_FINE_LOCATION) &&
    (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q || granted(context, Manifest.permission.ACCESS_BACKGROUND_LOCATION))

@Composable
private fun exportSummary(export: DataExport): String {
    val date = export.generatedAt.atZone(ZoneId.systemDefault()).format(DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM, FormatStyle.SHORT))
    val kb = (export.json.toByteArray(Charsets.UTF_8).size + 1023) / 1024
    return stringResource(R.string.privacy_export_summary, date, kb)
}

/** Writes the JSON to the app cache and offers it through the FileProvider (no storage permission). */
private suspend fun shareExport(context: Context, export: DataExport, chooserTitle: String) {
    val file = withContext(Dispatchers.IO) {
        val dir = File(context.cacheDir, EXPORT_DIR).apply { mkdirs() }
        File(dir, EXPORT_FILE).apply { writeText(export.json, Charsets.UTF_8) }
    }
    val uri = FileProvider.getUriForFile(context, context.packageName + EXPORT_AUTHORITY_SUFFIX, file)
    val send = Intent(Intent.ACTION_SEND)
        .setType("application/json")
        .putExtra(Intent.EXTRA_STREAM, uri)
        .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    runCatching {
        context.startActivity(Intent.createChooser(send, chooserTitle).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }
}

private const val EXPORT_DIR = "exports"
private const val EXPORT_FILE = "rova-data-export.json"

/** Must match the provider authority in this module's AndroidManifest.xml. */
internal const val EXPORT_AUTHORITY_SUFFIX = ".rova.dataexport"
