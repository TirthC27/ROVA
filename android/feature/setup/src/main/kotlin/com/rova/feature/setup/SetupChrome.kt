package com.rova.feature.setup

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.rova.core.brand.RovaWordmark
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaProgressDots
import com.rova.core.designsystem.component.RovaTopographicPattern
import com.rova.core.designsystem.theme.RovaTheme

internal const val SETUP_STEP_COUNT = 3

/**
 * Shared setup chrome (auth-setup.md "Setup screens: shared chrome"): back arrow, centred
 * canonical wordmark, step progress with the reference label, scrollable body and a primary
 * pill anchored at the bottom. [footer] sits under the primary button (permissions "Not now").
 */
@Composable
internal fun SetupScaffold(
    stepIndex: Int,
    stepLabel: String,
    onBack: () -> Unit,
    primaryLabel: String,
    onPrimary: () -> Unit,
    primaryEnabled: Boolean,
    busy: Boolean,
    modifier: Modifier = Modifier,
    footer: @Composable ColumnScope.() -> Unit = {},
    content: @Composable ColumnScope.() -> Unit,
) {
    RovaBackground(modifier) {
        Column(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing)) {
            SetupHeader(onBack = onBack)
            Column(
                Modifier.fillMaxWidth().padding(top = RovaTheme.spacing.xs),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                RovaProgressDots(count = SETUP_STEP_COUNT, activeIndex = stepIndex)
                Text(
                    stepLabel,
                    style = RovaTheme.typography.labelSmall,
                    color = RovaTheme.colors.textPrimary,
                    modifier = Modifier.padding(top = RovaTheme.spacing.xs),
                )
            }
            Column(
                Modifier
                    .weight(1f)
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = RovaTheme.spacing.screenHorizontal),
                content = content,
            )
            Column(
                Modifier
                    .fillMaxWidth()
                    .padding(horizontal = RovaTheme.spacing.md, vertical = RovaTheme.spacing.md),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.xs),
            ) {
                if (busy) {
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .heightIn(min = 52.dp)
                            .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
                        horizontalArrangement = Arrangement.Center,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        CircularProgressIndicator(color = RovaTheme.colors.primary, modifier = Modifier.size(24.dp))
                        Text(
                            stringResource(R.string.setup_saving),
                            style = RovaTheme.typography.label,
                            color = RovaTheme.colors.textPrimary,
                            modifier = Modifier.padding(start = RovaTheme.spacing.sm),
                        )
                    }
                } else {
                    RovaPrimaryButton(
                        text = primaryLabel,
                        onClick = onPrimary,
                        enabled = primaryEnabled,
                        modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
                    )
                }
                footer()
            }
        }
    }
}

@Composable
private fun SetupHeader(onBack: () -> Unit) {
    Box(
        Modifier
            .fillMaxWidth()
            .heightIn(min = 56.dp)
            .padding(horizontal = RovaTheme.spacing.xs),
    ) {
        IconButton(onClick = onBack, modifier = Modifier.align(Alignment.CenterStart)) {
            Icon(
                Icons.AutoMirrored.Filled.ArrowBack,
                contentDescription = stringResource(R.string.setup_back),
                tint = RovaTheme.colors.textPrimary,
            )
        }
        RovaWordmark(Modifier.align(Alignment.Center), decorative = false)
    }
}

/**
 * Decorative stand-in for the setup illustrations, which are not available as assets (A-INV-04).
 * Hidden from accessibility services.
 */
@Composable
internal fun SetupIllustrationPlaceholder(modifier: Modifier = Modifier, seed: Int = 0) {
    Box(modifier.fillMaxWidth().height(120.dp)) {
        RovaTopographicPattern(Modifier.fillMaxSize(), seed = seed)
    }
}
