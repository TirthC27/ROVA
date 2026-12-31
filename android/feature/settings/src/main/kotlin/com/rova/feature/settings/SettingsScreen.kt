package com.rova.feature.settings

import com.rova.core.designsystem.component.RovaArtwork
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.background
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import com.rova.core.designsystem.component.CoastalHeader
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Logout
import androidx.compose.material.icons.outlined.Copyright
import androidx.compose.material.icons.outlined.DarkMode
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.Download
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.MailOutline
import androidx.compose.material.icons.outlined.Payments
import androidx.compose.material.icons.outlined.Policy
import androidx.compose.material.icons.outlined.LightMode
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Monitor
import androidx.compose.material.icons.outlined.MyLocation
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.RestartAlt
import androidx.compose.material.icons.outlined.Replay
import androidx.compose.material.icons.outlined.Science
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material.icons.outlined.StarBorder
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaChoiceCard
import com.rova.core.designsystem.component.RovaCompactDialog
import com.rova.core.designsystem.component.RovaSegmentOption
import com.rova.core.designsystem.component.RovaSegmentedControl
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.component.TravelIllustration
import com.rova.core.designsystem.component.TravelScene
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.Appearance
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.LegalLinks
import com.rova.core.navigation.NotificationPreferencesRoute
import com.rova.core.navigation.OfflineStorageRoute
import com.rova.core.navigation.OpenDataLicencesRoute
import com.rova.core.navigation.PrivacyRoute
import com.rova.core.navigation.RovaNavigator

/** INV-PRF-06 Settings and Privacy (settings board panel 2). */
@Composable
fun SettingsScreen(navigator: RovaNavigator, viewModel: SettingsViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    LaunchedEffect(state.navigateTo, state.replaceAllWith) {
        val push = state.navigateTo
        val reset = state.replaceAllWith
        if (push == null && reset == null) return@LaunchedEffect
        viewModel.onNavigated()
        if (reset != null) navigator.replaceAll(reset) else if (push != null) navigator.navigate(push)
    }
    val spacing = RovaTheme.spacing
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            CoastalHeader(title = stringResource(R.string.settings_title).uppercase(), onBack = navigator::back)
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = spacing.md)) {
                SectionLabel(stringResource(R.string.settings_appearance))
                Row(Modifier.fillMaxWidth().selectableGroup(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    RovaChoiceCard(
                        title = stringResource(R.string.settings_theme_beach),
                        selected = state.theme == VisualTheme.BEACH,
                        media = { RovaArtwork(com.rova.core.designsystem.R.drawable.scene_beach, Modifier.fillMaxSize()) },
                        mediaAspectRatio = 2.8f,
                        onClick = { viewModel.setTheme(VisualTheme.BEACH) },
                        modifier = Modifier.weight(1f),
                    )
                    RovaChoiceCard(
                        title = stringResource(R.string.settings_theme_mountain),
                        selected = state.theme == VisualTheme.MOUNTAIN,
                        media = { RovaArtwork(com.rova.core.designsystem.R.drawable.scene_mountain, Modifier.fillMaxSize()) },
                        mediaAspectRatio = 2.8f,
                        onClick = { viewModel.setTheme(VisualTheme.MOUNTAIN) },
                        modifier = Modifier.weight(1f),
                    )
                }
                Spacer(Modifier.size(spacing.sm))
                state.appearance?.let { appearance ->
                    RovaSegmentedControl(
                        options = listOf(
                            RovaSegmentOption(Appearance.LIGHT, stringResource(R.string.settings_appearance_light), Icons.Outlined.LightMode),
                            RovaSegmentOption(Appearance.DARK, stringResource(R.string.settings_appearance_dark), Icons.Outlined.DarkMode),
                            RovaSegmentOption(Appearance.SYSTEM, stringResource(R.string.settings_appearance_system), Icons.Outlined.Monitor),
                        ),
                        selected = appearance,
                        onSelect = viewModel::setAppearance,
                    )
                }
                Spacer(Modifier.size(spacing.sm))
                SettingsRow(Icons.Outlined.Notifications, stringResource(R.string.settings_notifications)) {
                    navigator.navigate(NotificationPreferencesRoute)
                }
                SettingsRow(Icons.Outlined.LocationOn, stringResource(R.string.settings_location)) { openAppDetails(context) }
                SettingsRow(Icons.Outlined.Shield, stringResource(R.string.settings_privacy)) {
                    navigator.navigate(PrivacyRoute)
                }
                SettingsRow(Icons.Outlined.Download, stringResource(R.string.settings_storage)) { navigator.navigate(OfflineStorageRoute) }
                SettingsRow(Icons.Outlined.Replay, stringResource(R.string.settings_replay_intro), onClick = viewModel::replayIntro)

                SectionLabel(stringResource(R.string.settings_account))
                SettingsRow(Icons.Outlined.StarBorder, stringResource(R.string.settings_manage_subscription), onClick = viewModel::manageSubscription)
                SettingsRow(Icons.Outlined.Delete, stringResource(R.string.settings_delete_account)) { navigator.navigate(PrivacyRoute) }
                SettingsRow(
                    Icons.AutoMirrored.Outlined.Logout,
                    stringResource(if (state.signingOut) R.string.settings_signing_out else R.string.settings_sign_out),
                    enabled = !state.signingOut,
                    onClick = viewModel::signOut,
                )
                // Published legal pages on the website; they open in the browser and need no sign-in.
                val uriHandler = LocalUriHandler.current
                val open = { url: String -> runCatching { uriHandler.openUri(url) }; Unit }
                SectionLabel(stringResource(R.string.settings_legal))
                SettingsRow(Icons.Outlined.Description, stringResource(R.string.settings_terms)) { open(LegalLinks.TERMS) }
                SettingsRow(Icons.Outlined.Policy, stringResource(R.string.settings_privacy_policy)) { open(LegalLinks.PRIVACY) }
                SettingsRow(Icons.Outlined.Payments, stringResource(R.string.settings_refunds)) { open(LegalLinks.REFUNDS) }
                SettingsRow(Icons.Outlined.Groups, stringResource(R.string.settings_community_guidelines)) {
                    open(LegalLinks.COMMUNITY_GUIDELINES)
                }
                SettingsRow(Icons.Outlined.MailOutline, stringResource(R.string.settings_contact)) { open(LegalLinks.CONTACT) }

                SectionLabel(stringResource(R.string.settings_about))
                SettingsRow(
                    Icons.Outlined.Copyright,
                    stringResource(R.string.settings_open_data),
                    subtitle = stringResource(R.string.settings_open_data_hint),
                ) { navigator.navigate(OpenDataLicencesRoute) }

                Text(
                    stringResource(R.string.settings_version, state.versionName.substringBefore("-")),
                    style = RovaTheme.typography.labelSmall,
                    color = RovaTheme.colors.textSecondary,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.fillMaxWidth().padding(vertical = spacing.sm),
                )
            }
        }
    }
}

/** App details page in system settings, where the location permission is managed. */
private fun openAppDetails(context: Context) {
    val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null))
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    runCatching { context.startActivity(intent) }
}
