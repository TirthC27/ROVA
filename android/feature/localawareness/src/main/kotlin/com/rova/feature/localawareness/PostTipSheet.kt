package com.rova.feature.localawareness

import androidx.compose.runtime.*
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.component.RovaFilterChip
import com.rova.core.designsystem.component.RovaPillTag
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaStatusBanner
import com.rova.core.designsystem.component.RovaTagStyle
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.LocalAwarenessCategory
import com.rova.core.model.LocalAwarenessCategoryCode

/**
 * Post a tip. Signed out: sign-in prompt. No `community_sharing` consent: the consent prompt
 * (saved with `PUT /me/consents/community_sharing`). Otherwise the form. Categories are the
 * server's labels from the current feed; the form is unavailable until a feed has loaded them.
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
internal fun PostTipSheet(
    state: PostTipUiState,
    categories: List<LocalAwarenessCategory>?,
    onDismiss: () -> Unit,
    onCategory: (LocalAwarenessCategoryCode) -> Unit,
    onTitle: (String) -> Unit,
    onBody: (String) -> Unit,
    onMedia: (String?, String?) -> Unit,
    onLocationLabel: (String) -> Unit,
    onGrantConsent: () -> Unit,
    onSignIn: () -> Unit,
    onSubmit: () -> Unit,
) {
    ModalBottomSheet(onDismissRequest = onDismiss, containerColor = RovaTheme.colors.background,
        sheetState = androidx.compose.material3.rememberModalBottomSheetState(skipPartiallyExpanded = true)) {
        Column(Modifier.navigationBarsPadding().imePadding()) {
        Column(
            Modifier
                .fillMaxWidth()
                .weight(1f, fill = false)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(stringResource(R.string.la_post_title), style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary)
            when (state.gate) {
                PostGate.SIGN_IN -> {
                    Text(stringResource(R.string.la_post_sign_in), style = RovaTheme.typography.body)
                    RovaPrimaryButton(stringResource(R.string.la_sign_in), onClick = onSignIn, modifier = Modifier.fillMaxWidth())
                }
                PostGate.CONSENT -> {
                    Text(stringResource(R.string.la_consent_title), style = RovaTheme.typography.titleSmall)
                    Text(stringResource(R.string.la_consent_message), style = RovaTheme.typography.body)
                    state.error?.let { RovaStatusBanner(it.text(), kind = StateViewKind.ERROR) }
                    RovaPrimaryButton(
                        stringResource(R.string.la_consent_agree),
                        onClick = onGrantConsent,
                        enabled = !state.consentSaving,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
                null -> PostForm(state, categories.orEmpty(), onCategory, onTitle, onBody, onMedia, onLocationLabel)
            }
        }
        if (state.gate == null) RovaPrimaryButton(
            stringResource(R.string.la_post_submit), onClick = onSubmit,
            enabled = !state.submitting && !categories.isNullOrEmpty() && (state.stickerId != null || state.photoUploadId != null),
            modifier = Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 8.dp),
        )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun PostForm(
    state: PostTipUiState,
    categories: List<LocalAwarenessCategory>,
    onCategory: (LocalAwarenessCategoryCode) -> Unit,
    onTitle: (String) -> Unit,
    onBody: (String) -> Unit,
    onMedia: (String?, String?) -> Unit,
    onLocationLabel: (String) -> Unit,
) {
    val invalid = state.invalidFields
    var photo by androidx.compose.runtime.saveable.rememberSaveable { mutableStateOf<String?>(null) }
    com.rova.core.ui.ContributionPreview(
        categories.firstOrNull { it.code == state.category }?.label ?: "Category",
        state.body.ifBlank { state.title }, state.stickerId, photo,
        when (state.category) {
            LocalAwarenessCategoryCode.TRANSPORT -> "bus"
            LocalAwarenessCategoryCode.EXPENSES -> "cash_payment"
            LocalAwarenessCategoryCode.FOOD -> "local_food"
            else -> "trail_sign"
        }, state.locationLabel, local = true
    )
    Text(stringResource(R.string.la_post_category), style = RovaTheme.typography.label)
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        categories.forEach { category ->
            RovaFilterChip(
                text = category.label,
                selected = state.category == category.code,
                onClick = { onCategory(category.code) },
                leadingIcon = category.code.icon(),
            )
        }
    }
    if (TipField.CATEGORY in invalid) FieldError()
    OutlinedTextField(
        value = state.title,
        onValueChange = onTitle,
        label = { Text(stringResource(R.string.la_post_title_field)) },
        singleLine = true,
        isError = TipField.TITLE in invalid,
        supportingText = { Counter(state.title.length, PostTipViewModel.TITLE_MAX) },
        modifier = Modifier.fillMaxWidth(),
    )
    OutlinedTextField(
        value = state.body,
        onValueChange = onBody,
        label = { Text(stringResource(R.string.la_post_body_field)) },
        minLines = 3,
        isError = TipField.BODY in invalid,
        supportingText = { Counter(state.body.length, PostTipViewModel.BODY_MAX) },
        modifier = Modifier.fillMaxWidth(),
    )
    OutlinedTextField(
        value = state.locationLabel,
        onValueChange = onLocationLabel,
        label = { Text(stringResource(R.string.la_post_label_field)) },
        singleLine = true,
        isError = TipField.LOCATION_LABEL in invalid,
        supportingText = { Counter(state.locationLabel.length, PostTipViewModel.LABEL_MAX) },
        modifier = Modifier.fillMaxWidth(),
    )
    com.rova.core.ui.ContributionMedia("local_awareness", state.stickerId, state.photoUploadId, !state.submitting, onMedia, onPreview = { photo = it })
    Text(stringResource(R.string.la_post_location_note), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
    state.locationProblem?.let { problem ->
        RovaStatusBanner(
            stringResource(
                when (problem) {
                    LocationProblem.PERMISSION -> R.string.la_location_permission
                    LocationProblem.SERVICES_OFF -> R.string.la_location_services_off
                    LocationProblem.UNAVAILABLE -> R.string.la_location_unavailable
                    LocationProblem.LOW_ACCURACY -> R.string.la_location_low_accuracy
                },
            ),
            kind = StateViewKind.PERMISSION_DENIED,
        )
    }
    state.error?.let { RovaStatusBanner(it.text(), kind = StateViewKind.ERROR) }
}

@Composable
private fun Counter(length: Int, max: Int) {
    Text("${max - length} remaining")
}

@Composable
private fun FieldError() {
    Text(stringResource(R.string.la_field_required), color = RovaTheme.semantic.error, style = RovaTheme.typography.bodySmall)
}
