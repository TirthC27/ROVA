package com.rova.feature.creator

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme

@Composable
internal fun ApplicationReview(
    state: CreatorApplicationUiState,
    narrow: Boolean,
    openTerms: (String) -> Unit,
    acceptTerms: (Boolean) -> Unit,
    editDetails: () -> Unit,
    editSocial: () -> Unit,
) {
    val form = state.form
    ReviewGroup(
        heading = R.string.creator_form_personal,
        editLabel = R.string.creator_form_edit_personal,
        edit = editDetails,
        enabled = !state.submitting,
    ) {
        ReviewValue(R.string.creator_field_name, form.fullName, narrow)
        ReviewValue(R.string.creator_field_email, form.email, narrow)
    }
    Spacer(Modifier.height(12.dp))
    ReviewGroup(
        heading = R.string.creator_form_social,
        editLabel = R.string.creator_form_edit_social,
        edit = editSocial,
        enabled = !state.submitting,
    ) {
        ReviewValue(R.string.creator_field_instagram, form.instagram, narrow)
        ReviewValue(R.string.creator_field_x, form.x, narrow)
        ReviewValue(R.string.creator_field_audience, form.audience?.let { audienceLabel(it) }.orEmpty(), narrow)
    }
    Spacer(Modifier.height(10.dp))
    Row(
        Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(
            value = form.termsAccepted,
            enabled = !state.submitting,
            role = Role.Checkbox,
            onValueChange = acceptTerms,
        ).padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Checkbox(
            checked = form.termsAccepted, onCheckedChange = null,
            enabled = !state.submitting,
            colors = CheckboxDefaults.colors(
                checkedColor = RovaTheme.colors.primaryStrong,
                checkmarkColor = RovaTheme.colors.onPrimary,
                uncheckedColor = RovaTheme.colors.textSecondary,
            ),
        )
        Spacer(Modifier.width(10.dp))
        Text(
            stringResource(R.string.creator_terms_agree),
            style = RovaTheme.typography.body,
            color = RovaTheme.colors.textPrimary,
        )
    }
    state.termsUrl?.let { url ->
        TextButton(onClick = { openTerms(url) }, modifier = Modifier.heightIn(min = 48.dp)) {
            Text(
                stringResource(R.string.creator_terms_link),
                textDecoration = TextDecoration.Underline,
                color = RovaTheme.colors.textAccent,
            )
        }
    }
    state.submitError?.let { issue ->
        FormError(
            stringResource(
                when (issue) {
                    SubmitError.TERMS_NOT_PUBLISHED -> R.string.creator_terms_not_published
                    SubmitError.ALREADY_APPLIED -> R.string.creator_error_already_applied
                    SubmitError.ALREADY_CREATOR -> R.string.creator_error_already_creator
                    SubmitError.PROGRAMME_FULL -> R.string.creator_programme_full
                    SubmitError.TERMS_CHANGED -> R.string.creator_error_terms_changed
                    SubmitError.OFFLINE -> R.string.creator_error_offline
                    SubmitError.FAILED -> R.string.creator_error_failed
                },
            ),
        )
    }
}

@Composable
private fun ReviewGroup(
    heading: Int,
    editLabel: Int,
    edit: () -> Unit,
    enabled: Boolean,
    content: @Composable ColumnScope.() -> Unit,
) {
    val colors = RovaTheme.colors
    val editDescription = stringResource(editLabel)
    Column(
        Modifier.fillMaxWidth().padding(bottom = 6.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                stringResource(heading),
                modifier = Modifier.weight(1f).semantics { heading() },
                style = RovaTheme.typography.titleSmall,
                color = colors.textPrimary,
            )
            TextButton(
                onClick = edit, enabled = enabled,
                modifier = Modifier.semantics { contentDescription = editDescription },
                contentPadding = PaddingValues(horizontal = 4.dp),
            ) {
                Icon(Icons.Outlined.Edit, null, Modifier.size(16.dp), tint = colors.textAccent)
                Spacer(Modifier.width(4.dp))
                Text(stringResource(R.string.creator_form_edit), style = RovaTheme.typography.label, color = colors.textAccent)
            }
        }
        HorizontalDivider(color = colors.primaryStrong.copy(alpha = .28f))
        content()
    }
}

@Composable
private fun ReviewValue(label: Int, value: String, narrow: Boolean) {
    val colors = RovaTheme.colors
    val modifier = Modifier.fillMaxWidth().padding(top = 8.dp).semantics(mergeDescendants = true) {}
    val name = stringResource(label)
    if (narrow) {
        Column(modifier) {
            Text(name, style = RovaTheme.typography.labelSmall, color = colors.textSecondary)
            Text(value, style = RovaTheme.typography.body, color = colors.textPrimary)
        }
    } else {
        Row(modifier, verticalAlignment = Alignment.Top) {
            Text(
                name, Modifier.weight(.42f).padding(top = 2.dp, end = 6.dp),
                style = RovaTheme.typography.bodySmall, color = colors.textSecondary,
            )
            Text(value, Modifier.weight(.58f), style = RovaTheme.typography.body, color = colors.textPrimary)
        }
    }
}
