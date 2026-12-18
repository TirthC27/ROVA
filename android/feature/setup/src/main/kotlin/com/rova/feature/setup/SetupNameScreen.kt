package com.rova.feature.setup

import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalActivity
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextAlign
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.navigation.RovaNavigator

/**
 * INV-SET-01. Back on step 1 exits the app (spec leaves it to Lane E): sign-in replaced the
 * stack, so there is no earlier in-flow destination, and exiting matches system back.
 */
@Composable
fun SetupNameScreen(navigator: RovaNavigator, viewModel: SetupNameViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val activity = LocalActivity.current
    LaunchedEffect(state.destination) {
        val target = state.destination ?: return@LaunchedEffect
        val clearStack = state.replaceAll
        viewModel.onNavigated()
        if (clearStack) navigator.replaceAll(target) else navigator.navigate(target)
    }
    BackHandler { activity?.finish() }
    SetupNameContent(
        state = state,
        onNameChange = viewModel::onNameChange,
        onSave = viewModel::save,
        onBack = { activity?.finish() },
    )
}

@Composable
internal fun SetupNameContent(
    state: SetupNameUiState,
    onNameChange: (String) -> Unit,
    onSave: () -> Unit,
    onBack: () -> Unit,
) {
    SetupScaffold(
        stepIndex = 0,
        stepLabel = stringResource(R.string.setup_step_name),
        onBack = onBack,
        primaryLabel = stringResource(R.string.setup_continue),
        onPrimary = onSave,
        primaryEnabled = state.canSave,
        busy = state.saving,
    ) {
        SetupIllustrationPlaceholder(Modifier.padding(top = RovaTheme.spacing.md), seed = 1)
        Text(
            stringResource(R.string.setup_name_headline),
            style = RovaTheme.typography.headline,
            color = RovaTheme.colors.textPrimary,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(top = RovaTheme.spacing.lg).semantics { heading() },
        )
        Text(
            stringResource(R.string.setup_name_subtitle),
            style = RovaTheme.typography.bodySmall,
            color = RovaTheme.colors.textPrimary,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(top = RovaTheme.spacing.xs),
        )
        val fieldError = state.problem.toMessage()
        OutlinedTextField(
            value = state.name,
            onValueChange = onNameChange,
            label = { Text(stringResource(R.string.setup_name_label)) },
            singleLine = true,
            enabled = !state.saving,
            isError = fieldError != null,
            supportingText = if (fieldError != null) {
                { Text(fieldError) }
            } else {
                null
            },
            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words, imeAction = ImeAction.Done),
            keyboardActions = KeyboardActions(onDone = { if (state.canSave) onSave() }),
            shape = RovaTheme.shapes.small,
            colors = OutlinedTextFieldDefaults.colors(
                focusedBorderColor = RovaTheme.colors.primary,
                unfocusedBorderColor = RovaTheme.colors.outline,
                focusedLabelColor = RovaTheme.colors.textSecondary,
                unfocusedLabelColor = RovaTheme.colors.textSecondary,
                cursorColor = RovaTheme.colors.primary,
                focusedTextColor = RovaTheme.colors.textPrimary,
                unfocusedTextColor = RovaTheme.colors.textPrimary,
                focusedContainerColor = RovaTheme.colors.surfaceCard,
                unfocusedContainerColor = RovaTheme.colors.surfaceCard,
                errorBorderColor = RovaTheme.semantic.error,
                errorSupportingTextColor = RovaTheme.semantic.error,
            ),
            modifier = Modifier.fillMaxWidth().padding(top = RovaTheme.spacing.xl),
        )
        Text(
            stringResource(R.string.setup_name_helper),
            style = RovaTheme.typography.labelSmall,
            color = RovaTheme.colors.textPrimary,
            textAlign = TextAlign.Center,
            modifier = Modifier.fillMaxWidth().padding(top = RovaTheme.spacing.lg),
        )
        state.saveError?.let { error ->
            Text(
                stringResource(
                    if (error == NameSaveError.OFFLINE) R.string.setup_name_offline else R.string.setup_name_error,
                ),
                style = RovaTheme.typography.bodySmall,
                color = RovaTheme.semantic.error,
                textAlign = TextAlign.Center,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = RovaTheme.spacing.md)
                    .semantics { liveRegion = LiveRegionMode.Polite },
            )
        }
    }
}

@Composable
private fun NameProblem?.toMessage(): String? = when (this) {
    null, NameProblem.Empty -> null
    NameProblem.TooLong -> stringResource(R.string.setup_name_too_long, DisplayNameRules.MAX_LENGTH)
    is NameProblem.Invalid -> serverMessage ?: stringResource(R.string.setup_name_invalid)
}
