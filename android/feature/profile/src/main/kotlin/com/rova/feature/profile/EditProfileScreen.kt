package com.rova.feature.profile

import com.rova.core.designsystem.displayCopy
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaAvatar
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.navigation.RovaNavigator

/** INV-PRF-02. No "Change photo": no photo in the contract and no upload (B-18). */
@Composable
fun EditProfileScreen(navigator: RovaNavigator, viewModel: EditProfileViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    LaunchedEffect(state.saved) {
        if (state.saved) {
            viewModel.onSavedHandled()
            navigator.back()
        }
    }
    EditProfileContent(state, onBack = navigator::back, onNameChange = viewModel::onNameChange, onSave = viewModel::save)
}

@Composable
internal fun EditProfileContent(
    state: EditProfileUiState,
    onBack: () -> Unit,
    onNameChange: (String) -> Unit,
    onSave: () -> Unit,
) {
    val spacing = RovaTheme.spacing
    RovaBackground {
        Column(Modifier.fillMaxSize().imePadding()) {
            RovaToolbar(title = stringResource(R.string.edit_profile_title).uppercase(), onBack = onBack)
            Column(
                Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = spacing.md),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Spacer(Modifier.size(spacing.lg))
                RovaAvatar(displayName = state.name.ifBlank { state.original }.displayCopy(), size = 166.dp)
                Spacer(Modifier.size(spacing.xl))
                Text(
                    stringResource(R.string.edit_profile_name_label),
                    style = RovaTheme.typography.label,
                    color = RovaTheme.colors.textPrimary,
                    modifier = Modifier.fillMaxWidth(),
                )
                Spacer(Modifier.size(spacing.xs))
                OutlinedTextField(
                    value = if (state.name == state.original) state.name.displayCopy() else state.name,
                    onValueChange = onNameChange,
                    enabled = state.loaded && !state.saving,
                    singleLine = true,
                    isError = state.fieldError != null || (state.loaded && !state.isValid),
                    supportingText = {
                        val text = state.fieldError
                            ?: if (state.loaded && !state.isValid) stringResource(R.string.edit_profile_name_invalid) else null
                        if (text != null) Text(text)
                    },
                    keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Words, imeAction = ImeAction.Done),
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier.fillMaxWidth(),
                )
                if (state.maskedEmail != null) {
                    Spacer(Modifier.size(spacing.md))
                    Text(
                        stringResource(R.string.edit_profile_google_label),
                        style = RovaTheme.typography.label,
                        color = RovaTheme.colors.textPrimary,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.size(spacing.xs))
                    Text(
                        state.maskedEmail,
                        style = RovaTheme.typography.body,
                        color = RovaTheme.colors.textSecondary,
                        modifier = Modifier.fillMaxWidth()
                            .heightIn(min = 56.dp)
                            .background(RovaTheme.colors.surfaceSecondary, RoundedCornerShape(12.dp))
                            .padding(horizontal = spacing.md, vertical = spacing.md),
                    )
                }
                state.error?.let { error ->
                    Spacer(Modifier.size(spacing.md))
                    Text(
                        stringResource(
                            when (error) {
                                EditProfileError.OFFLINE -> R.string.edit_profile_error_offline
                                EditProfileError.SESSION_EXPIRED -> R.string.edit_profile_error_session
                                EditProfileError.GENERIC -> R.string.edit_profile_error_generic
                            },
                        ),
                        style = RovaTheme.typography.bodySmall,
                        color = RovaTheme.semantic.error,
                        modifier = Modifier.fillMaxWidth().semantics { liveRegion = LiveRegionMode.Polite },
                    )
                }
            }
            Column(Modifier.fillMaxWidth().padding(spacing.md), horizontalAlignment = Alignment.CenterHorizontally) {
                if (state.saving) CircularProgressIndicator(Modifier.size(24.dp))
                RovaPrimaryButton(
                    text = stringResource(R.string.edit_profile_save),
                    onClick = onSave,
                    enabled = state.canSave,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }
    }
}
