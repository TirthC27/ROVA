package com.rova.feature.profile

import com.rova.core.designsystem.component.RovaArtwork
import androidx.compose.foundation.layout.height
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import com.rova.core.designsystem.displayCopy
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.outlined.HelpOutline
import androidx.compose.material.icons.automirrored.outlined.Logout
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material.icons.automirrored.outlined.DirectionsWalk
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.brand.RovaPlusLockup
import com.rova.core.designsystem.component.RovaAvatar
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.UserProfile
import com.rova.core.navigation.EditProfileRoute
import com.rova.core.navigation.HelpSupportRoute
import com.rova.core.navigation.MyFootprintsRoute
import com.rova.core.navigation.NotificationsRoute
import com.rova.core.navigation.PlusPlansRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.SettingsRoute
import com.rova.core.navigation.WishlistRoute
import com.rova.core.ui.UiStateContent

/** INV-PRF-01. */
@Composable
fun ProfileScreen(navigator: RovaNavigator, viewModel: ProfileViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    LaunchedEffect(state.replaceAllWith) {
        val target = state.replaceAllWith ?: return@LaunchedEffect
        viewModel.onNavigated()
        navigator.replaceAll(target)
    }
    ProfileContent(
        state = state,
        onBack = navigator::back,
        onNavigate = navigator::navigate,
        onRetry = viewModel::refresh,
        onSignIn = viewModel::onSignInRequested,
        onSignOut = viewModel::signOut,
    )
}

@Composable
internal fun ProfileContent(
    state: ProfileUiState,
    onBack: () -> Unit,
    onNavigate: (RovaRoute) -> Unit,
    onRetry: () -> Unit,
    onSignIn: () -> Unit,
    onSignOut: () -> Unit,
) {
    RovaBackground(illustrated = true) {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(title = stringResource(R.string.profile_title).uppercase(), onBack = onBack) {
                androidx.compose.material3.IconButton(onClick = { onNavigate(SettingsRoute) }) {
                    Icon(Icons.Outlined.Settings, stringResource(R.string.profile_menu_settings))
                }
            }
            UiStateContent(
                state = state.profile,
                modifier = Modifier.fillMaxSize(),
                onRetry = onRetry,
                onSignIn = onSignIn,
            ) { profile ->
                ProfileBody(profile, state, onNavigate, onSignOut)
            }
        }
    }
}

@Composable
private fun ProfileBody(
    profile: UserProfile,
    state: ProfileUiState,
    onNavigate: (RovaRoute) -> Unit,
    onSignOut: () -> Unit,
) {
    val spacing = RovaTheme.spacing
    Column(
        Modifier.fillMaxSize().padding(horizontal = spacing.lg, vertical = spacing.sm),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        // No photo in the contract (B-18): initials only.
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            RovaAvatar(displayName = profile.displayName?.displayCopy(), size = 80.dp)
            Spacer(Modifier.width(spacing.md))
            Column(Modifier.weight(1f)) {
                Text(
                    profile.displayName?.displayCopy() ?: stringResource(R.string.profile_name_missing),
                    style = RovaTheme.typography.title.copy(fontFamily = RovaTheme.typography.technical.fontFamily),
                    color = RovaTheme.colors.textPrimary,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.semantics { heading() },
                )
                profile.email?.let {
                    Text(it, style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary, textAlign = TextAlign.Center)
                }
                Spacer(Modifier.size(spacing.sm))
                RovaSecondaryButton(
                    text = stringResource(R.string.profile_edit),
                    onClick = { onNavigate(EditProfileRoute) },
                    leadingIcon = Icons.Outlined.Edit,
                )
            }
        }
        Spacer(Modifier.size(spacing.md))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(spacing.xs)) {
            StatCard(
                icon = Icons.AutoMirrored.Outlined.DirectionsWalk,
                count = state.footprintCount,
                label = stringResource(R.string.profile_stat_footprints),
                onClick = { onNavigate(MyFootprintsRoute) },
                modifier = Modifier.weight(1f),
            )
            StatCard(
                icon = Icons.Outlined.BookmarkBorder,
                count = state.savedCount,
                label = stringResource(R.string.profile_stat_saved),
                onClick = { onNavigate(WishlistRoute) },
                modifier = Modifier.weight(1f),
            )
        }
        Spacer(Modifier.size(spacing.sm))
        PlusBanner(isPlus = state.isPlus, onClick = { onNavigate(PlusPlansRoute) })
        Spacer(Modifier.size(spacing.sm))
        Column(Modifier.fillMaxWidth().weight(1f)) {
            MenuRow(Icons.AutoMirrored.Outlined.DirectionsWalk, stringResource(R.string.profile_menu_footprints)) { onNavigate(MyFootprintsRoute) }
            HorizontalDivider(color = RovaTheme.colors.outline)
            MenuRow(Icons.Outlined.BookmarkBorder, stringResource(R.string.profile_menu_wishlist)) { onNavigate(WishlistRoute) }
            HorizontalDivider(color = RovaTheme.colors.outline)
            MenuRow(Icons.Outlined.Notifications, stringResource(R.string.profile_menu_notifications)) { onNavigate(NotificationsRoute) }
            HorizontalDivider(color = RovaTheme.colors.outline)
            MenuRow(Icons.Outlined.Settings, stringResource(R.string.profile_menu_settings)) { onNavigate(SettingsRoute) }
            HorizontalDivider(color = RovaTheme.colors.outline)
            MenuRow(Icons.AutoMirrored.Outlined.HelpOutline, stringResource(R.string.profile_menu_help)) { onNavigate(HelpSupportRoute) }
            HorizontalDivider(color = RovaTheme.colors.outline)
            MenuRow(
                Icons.AutoMirrored.Outlined.Logout,
                stringResource(if (state.signingOut) R.string.profile_signing_out else R.string.profile_menu_sign_out),
                enabled = !state.signingOut,
                onClick = onSignOut,
            )
        }
    }
}

@Composable
private fun StatCard(icon: ImageVector, count: Int?, label: String, onClick: () -> Unit, modifier: Modifier = Modifier) {
    Row(
        modifier
            .heightIn(min = 56.dp)
            .border(BorderStroke(1.dp, RovaTheme.colors.outline), RoundedCornerShape(12.dp))
            .background(RovaTheme.colors.surfaceCard, RoundedCornerShape(12.dp))
            .clickable(role = Role.Button, onClick = onClick)
            .padding(RovaTheme.spacing.sm),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = RovaTheme.colors.primary, modifier = Modifier.size(26.dp))
        Spacer(Modifier.width(RovaTheme.spacing.sm))
        Column {
            // The count is hidden when it is not known (no total in FootprintPage, CC-17).
            if (count != null) {
                Text(count.toString(), style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary)
            }
            Text(label, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textPrimary)
        }
    }
}

@Composable
private fun PlusBanner(isPlus: Boolean, onClick: () -> Unit) {
    Box(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).clickable(role = Role.Button, onClick = onClick),
    ) {
        RovaArtwork(R.drawable.profile_sunset, Modifier.matchParentSize())
        Box(Modifier.matchParentSize().background(androidx.compose.ui.graphics.Brush.horizontalGradient(
            0f to RovaTheme.colors.photoShade.copy(.94f), .5f to RovaTheme.colors.photoShade.copy(.74f), 1f to Color.Transparent,
        )))
        Column(Modifier.fillMaxWidth(.72f).padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            RovaPlusLockup(height = 18.dp, treatment = com.rova.core.brand.RovaBrandTreatment.Reversed, decorative = false)
            Text(
                stringResource(if (isPlus) R.string.profile_plus_active else R.string.profile_plus_tagline),
                style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.onScrim,
            )
            Text(
                stringResource(if (isPlus) R.string.profile_plus_view else R.string.profile_plus_explore),
                color = RovaTheme.colors.onPrimary, style = RovaTheme.typography.label,
                modifier = Modifier.background(RovaTheme.colors.primaryStrong, RoundedCornerShape(24.dp)).padding(14.dp, 8.dp),
            )
        }
    }
}

@Composable
private fun androidx.compose.foundation.layout.ColumnScope.MenuRow(icon: ImageVector, label: String, enabled: Boolean = true, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth()
            .weight(1f)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .padding(horizontal = RovaTheme.spacing.md, vertical = RovaTheme.spacing.xs),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = RovaTheme.colors.textPrimary, modifier = Modifier.size(22.dp))
        Spacer(Modifier.width(RovaTheme.spacing.md))
        Text(label, style = RovaTheme.typography.technical, color = RovaTheme.colors.textPrimary, modifier = Modifier.weight(1f))
        Box(Modifier.size(22.dp)) {
            Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = RovaTheme.colors.textSecondary)
        }
    }
}
