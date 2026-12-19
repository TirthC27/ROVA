package com.rova.core.designsystem.component

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.ui.unit.sp
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme

/**
 * Main header for Explore / Quiet Nearby / Offline Maps: brand slot upper-left, actions
 * (notifications, profile) on the right, as in the approved main screen references.
 * [brand] receives the canonical brand component from :core:brand (passed by the shell).
 */
@Composable
fun RovaMainHeader(
    brand: @Composable () -> Unit,
    modifier: Modifier = Modifier,
    actions: @Composable RowScope.() -> Unit = {},
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .heightIn(min = 64.dp)
            .padding(horizontal = RovaTheme.spacing.screenHorizontal),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Box(modifier = Modifier.weight(1f, fill = false)) { brand() }
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(RovaTheme.spacing.sm),
            content = actions,
        )
    }
}

/**
 * Permanent "DEMO · simulated data" ribbon for the demo flavour (ADR-A013, DEMO_MODE.md). The
 * app shell (Lane A) decides when to show it; it must never appear in LIVE builds. Full width,
 * deep accent fill with `onPrimary` text (>= 4.5:1 in every palette), the words themselves
 * carry the meaning. Applies [windowInsets] (status bar by default) so it can sit at the top.
 */
@Composable
fun RovaDemoRibbon(
    modifier: Modifier = Modifier,
    text: String = stringResource(R.string.rova_ds_demo_ribbon),
    windowInsets: WindowInsets = WindowInsets.statusBars,
) {
    Text(
        text = text,
        style = RovaTheme.typography.technical,
        color = RovaTheme.colors.onPrimary,
        textAlign = TextAlign.Center,
        modifier = modifier
            .fillMaxWidth()
            .background(RovaTheme.colors.primaryStrong)
            .windowInsetsPadding(windowInsets)
            .padding(horizontal = RovaTheme.spacing.md, vertical = 2.dp),
    )
}

/** Standard inner-screen toolbar (title + back). Inner screens avoid redundant branding. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RovaToolbar(
    title: String,
    onBack: (() -> Unit)?,
    modifier: Modifier = Modifier,
    actions: @Composable RowScope.() -> Unit = {},
) {
    TopAppBar(
        modifier = modifier,
        title = {
            Text(
                text = title,
                style = if (title.isNotEmpty() && title == title.uppercase()) RovaTheme.typography.technical.copy(fontSize = 16.sp, letterSpacing = 1.sp) else RovaTheme.typography.title,
                color = RovaTheme.colors.textPrimary,
                modifier = Modifier.semantics { heading() },
            )
        },
        navigationIcon = {
            if (onBack != null) {
                IconButton(onClick = onBack) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                        contentDescription = stringResource(R.string.rova_ds_back),
                        tint = RovaTheme.colors.textPrimary,
                    )
                }
            }
        },
        actions = actions,
        colors = TopAppBarDefaults.topAppBarColors(containerColor = androidx.compose.ui.graphics.Color.Transparent),
    )
}
