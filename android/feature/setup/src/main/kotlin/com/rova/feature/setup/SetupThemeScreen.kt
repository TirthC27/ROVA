package com.rova.feature.setup

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaChoiceCard
import com.rova.core.designsystem.component.RovaTopographicPattern
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.RovaNavigator

/** INV-SET-02. */
@Composable
fun SetupThemeScreen(navigator: RovaNavigator, viewModel: SetupThemeViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    LaunchedEffect(state.destination) {
        val target = state.destination ?: return@LaunchedEffect
        viewModel.onNavigated()
        navigator.navigate(target)
    }
    SetupThemeContent(
        state = state,
        onSelect = viewModel::select,
        onContinue = viewModel::onContinue,
        onBack = navigator::back,
    )
}

@Composable
internal fun SetupThemeContent(
    state: SetupThemeUiState,
    onSelect: (VisualTheme) -> Unit,
    onContinue: () -> Unit,
    onBack: () -> Unit,
) {
    SetupScaffold(
        stepIndex = 1,
        stepLabel = stringResource(R.string.setup_step_theme),
        onBack = onBack,
        primaryLabel = stringResource(R.string.setup_continue),
        onPrimary = onContinue,
        primaryEnabled = state.selected != null,
        busy = state.continuing,
    ) {
        Text(
            stringResource(R.string.setup_theme_headline),
            style = RovaTheme.typography.title,
            color = RovaTheme.colors.textPrimary,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(top = RovaTheme.spacing.lg).semantics { heading() },
        )
        Text(
            stringResource(R.string.setup_theme_subtitle),
            style = RovaTheme.typography.bodySmall,
            color = RovaTheme.colors.textSecondary,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(top = RovaTheme.spacing.xs),
        )
        Column(
            Modifier.fillMaxWidth().padding(top = RovaTheme.spacing.lg).selectableGroup(),
            verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.md),
        ) {
            ThemeOption(VisualTheme.BEACH, R.string.setup_theme_beach, state, onSelect, seed = 2)
            ThemeOption(VisualTheme.MOUNTAIN, R.string.setup_theme_mountain, state, onSelect, seed = 3)
        }
        Text(
            stringResource(R.string.setup_theme_helper),
            style = RovaTheme.typography.labelSmall,
            color = RovaTheme.colors.textSecondary,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(vertical = RovaTheme.spacing.lg),
        )
    }
}

@Composable
private fun ThemeOption(
    theme: VisualTheme,
    label: Int,
    state: SetupThemeUiState,
    onSelect: (VisualTheme) -> Unit,
    seed: Int,
) {
    RovaChoiceCard(
        title = stringResource(label),
        selected = state.selected == theme,
        onClick = { onSelect(theme) },
        enabled = !state.continuing,
        // Card artwork is not available as an asset (A-INV-04); decorative pattern until it is.
        media = { RovaTopographicPattern(Modifier.fillMaxSize(), seed = seed) },
        mediaAspectRatio = 2.1f,
        modifier = Modifier.fillMaxWidth(),
    )
}
