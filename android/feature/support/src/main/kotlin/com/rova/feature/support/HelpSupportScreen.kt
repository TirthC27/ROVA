package com.rova.feature.support

import com.rova.core.designsystem.component.CoastalHeader
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Business
import androidx.compose.material.icons.outlined.Email
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaFilterChip
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.SupportCategory
import com.rova.core.model.SupportContact
import com.rova.core.navigation.RovaNavigator

/** INV-PRF-07 Help and Support (settings board panel 3) plus the support request form. */
@Composable
fun HelpSupportScreen(navigator: RovaNavigator, viewModel: HelpSupportViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val subject = stringResource(R.string.support_email_subject)
    HelpSupportContent(
        state = state,
        onBack = navigator::back,
        onQueryChange = viewModel::onQueryChange,
        onRetry = viewModel::load,
        onEmail = { address -> openEmail(context, address, subject) },
        onCategory = viewModel::onCategoryChange,
        onSubject = viewModel::onSubjectChange,
        onMessage = viewModel::onMessageChange,
        onContactEmail = viewModel::onEmailChange,
        onSubmit = viewModel::submit,
    )
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun HelpSupportContent(
    state: HelpSupportUiState,
    onBack: () -> Unit,
    onQueryChange: (String) -> Unit,
    onRetry: () -> Unit,
    onEmail: (String) -> Unit,
    onCategory: (SupportCategory) -> Unit,
    onSubject: (String) -> Unit,
    onMessage: (String) -> Unit,
    onContactEmail: (String) -> Unit,
    onSubmit: () -> Unit,
) {
    val spacing = RovaTheme.spacing
    RovaBackground {
        Column(Modifier.fillMaxSize().imePadding()) {
            CoastalHeader(coast = R.drawable.help_coast, title = stringResource(R.string.support_title).uppercase(), onBack = onBack)
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = spacing.md)) {
                Text(
                    stringResource(R.string.support_headline),
                    style = RovaTheme.typography.headline,
                    color = RovaTheme.colors.textPrimary,
                    modifier = Modifier.padding(top = spacing.md).semantics { heading() },
                )
                Spacer(Modifier.size(spacing.sm))
                when (val contact = state.contact) {
                    UiState.Loading -> CircularProgressIndicator(Modifier.size(24.dp))
                    is UiState.Content -> ContactSection(contact.data, state, onQueryChange, onEmail)
                    else -> {
                        Text(
                            stringResource(if (contact is UiState.Offline) R.string.support_contact_offline else R.string.support_contact_error),
                            style = RovaTheme.typography.bodySmall,
                            color = RovaTheme.colors.textSecondary,
                        )
                        RovaSecondaryButton(text = stringResource(R.string.support_retry), onClick = onRetry)
                    }
                }

                HorizontalDivider(Modifier.padding(vertical = spacing.md), color = RovaTheme.colors.outline)
                Text(
                    stringResource(R.string.support_form_title),
                    style = RovaTheme.typography.title,
                    color = RovaTheme.colors.textPrimary,
                    modifier = Modifier.semantics { heading() },
                )
                Spacer(Modifier.size(spacing.xs))
                FlowRow(horizontalArrangement = Arrangement.spacedBy(spacing.xs), verticalArrangement = Arrangement.spacedBy(spacing.xs)) {
                    SupportCategory.entries.forEach { category ->
                        RovaFilterChip(
                            text = stringResource(categoryLabel(category)),
                            selected = state.form.category == category,
                            onClick = { onCategory(category) },
                        )
                    }
                }
                Spacer(Modifier.size(spacing.sm))
                val errors = state.formErrors
                OutlinedTextField(
                    value = state.form.subject,
                    onValueChange = onSubject,
                    label = { Text(stringResource(R.string.support_form_subject)) },
                    isError = SupportFormError.SUBJECT in errors,
                    supportingText = { if (SupportFormError.SUBJECT in errors) Text(stringResource(R.string.support_form_subject_error)) },
                    singleLine = true,
                    enabled = !state.submitting,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = state.form.message,
                    onValueChange = onMessage,
                    label = { Text(stringResource(R.string.support_form_message)) },
                    isError = SupportFormError.MESSAGE in errors,
                    supportingText = { if (SupportFormError.MESSAGE in errors) Text(stringResource(R.string.support_form_message_error)) },
                    minLines = 4,
                    enabled = !state.submitting,
                    modifier = Modifier.fillMaxWidth(),
                )
                if (!state.signedIn) {
                    OutlinedTextField(
                        value = state.form.contactEmail,
                        onValueChange = onContactEmail,
                        label = { Text(stringResource(R.string.support_form_email)) },
                        isError = SupportFormError.EMAIL in errors,
                        supportingText = { if (SupportFormError.EMAIL in errors) Text(stringResource(R.string.support_form_email_error)) },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
                        enabled = !state.submitting,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
                Spacer(Modifier.size(spacing.sm))
                RovaPrimaryButton(
                    text = stringResource(if (state.submitting) R.string.support_form_sending else R.string.support_form_send),
                    onClick = onSubmit,
                    enabled = !state.submitting,
                    modifier = Modifier.fillMaxWidth(),
                )
                state.result?.let { result ->
                    Text(
                        when (result) {
                            SubmitResult.SENT -> stringResource(R.string.support_form_sent, state.ticketId.orEmpty())
                            SubmitResult.OFFLINE -> stringResource(R.string.support_form_offline)
                            SubmitResult.RATE_LIMITED -> stringResource(R.string.support_form_rate_limited)
                            SubmitResult.FAILED -> stringResource(R.string.support_form_failed)
                        },
                        style = RovaTheme.typography.bodySmall,
                        color = if (result == SubmitResult.SENT) RovaTheme.colors.textPrimary else RovaTheme.semantic.error,
                        modifier = Modifier.padding(top = spacing.xs).semantics { liveRegion = LiveRegionMode.Polite },
                    )
                }
                Text(
                    stringResource(R.string.support_version, state.versionName),
                    style = RovaTheme.typography.labelSmall,
                    color = RovaTheme.colors.textSecondary,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.fillMaxWidth().padding(vertical = spacing.lg),
                )
            }
        }
    }
}

@Composable
private fun ContactSection(
    contact: SupportContact,
    state: HelpSupportUiState,
    onQueryChange: (String) -> Unit,
    onEmail: (String) -> Unit,
) {
    val spacing = RovaTheme.spacing
    if (contact.helpTopics.isNotEmpty()) {
        OutlinedTextField(
            value = state.query,
            onValueChange = onQueryChange,
            singleLine = true,
            leadingIcon = { Icon(Icons.Outlined.Search, contentDescription = null) },
            placeholder = { Text(stringResource(R.string.support_search_hint)) },
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.size(spacing.sm))
        val topics = state.topics
        if (topics.isEmpty()) {
            Text(stringResource(R.string.support_no_topic_matches), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
        }
        // Topics are server strings without answers (CC-17): shown as plain rows, not expandable.
        topics.forEach { topic ->
            Text(
                topic,
                style = RovaTheme.typography.body,
                color = RovaTheme.colors.textPrimary,
                modifier = Modifier.fillMaxWidth()
                    .padding(vertical = 5.dp)
                    .heightIn(min = 56.dp)
                    .border(BorderStroke(1.dp, RovaTheme.colors.outline), RoundedCornerShape(12.dp))
                    .padding(horizontal = spacing.md, vertical = spacing.md),
            )
        }
    } else {
        Text(stringResource(R.string.support_no_topics), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
    }
    Spacer(Modifier.size(spacing.lg))
    val supportEmail = contact.supportEmail
    RovaPrimaryButton(
        text = stringResource(R.string.support_contact),
        onClick = { supportEmail?.let(onEmail) },
        enabled = supportEmail != null,
        leadingIcon = Icons.Outlined.Email,
        modifier = Modifier.fillMaxWidth(),
    )
    if (supportEmail == null) {
        Text(stringResource(R.string.support_contact_not_configured), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
    }
    Spacer(Modifier.size(spacing.md))
    Text(stringResource(R.string.support_agency_title), style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
    Text(stringResource(R.string.support_agency_body), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
    val agencyEmail = contact.travelAgencyEmail
    if (agencyEmail != null) {
        RovaSecondaryButton(
            text = stringResource(R.string.support_agency_email, agencyEmail),
            onClick = { onEmail(agencyEmail) },
            leadingIcon = Icons.Outlined.Business,
        )
    } else {
        Text(stringResource(R.string.support_agency_not_configured), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
    }
}

private fun categoryLabel(category: SupportCategory): Int = when (category) {
    SupportCategory.ACCOUNT -> R.string.support_category_account
    SupportCategory.BILLING -> R.string.support_category_billing
    SupportCategory.MAPS -> R.string.support_category_maps
    SupportCategory.CROWDS -> R.string.support_category_crowds
    SupportCategory.CONTENT -> R.string.support_category_content
    SupportCategory.PRIVACY -> R.string.support_category_privacy
    SupportCategory.CREATOR -> R.string.support_category_creator
    SupportCategory.OTHER -> R.string.support_category_other
}

/** Email intent to an owner-configured address only. */
private fun openEmail(context: Context, address: String, subject: String) {
    val intent = Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:"))
        .putExtra(Intent.EXTRA_EMAIL, arrayOf(address))
        .putExtra(Intent.EXTRA_SUBJECT, subject)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    runCatching { context.startActivity(intent) }
}
