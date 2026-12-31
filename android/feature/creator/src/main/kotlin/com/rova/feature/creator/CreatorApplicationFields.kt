package com.rova.feature.creator

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.Mail
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusDirection
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.AudienceRange

@Composable
internal fun PersonalFields(
    state: CreatorApplicationUiState,
    viewModel: CreatorApplicationViewModel,
    errors: Set<ApplicationField>,
    advance: () -> Unit,
) {
    val focus = LocalFocusManager.current
    ApplicationInput(
        label = R.string.creator_field_name,
        hint = R.string.creator_field_name_hint,
        value = state.form.fullName,
        change = viewModel::onFullName,
        issue = state.serverFieldErrors["full_name"]
            ?: if (ApplicationField.FULL_NAME in errors) stringResource(R.string.creator_form_name_error) else null,
        keyboard = KeyboardOptions(capitalization = KeyboardCapitalization.Words, imeAction = ImeAction.Next),
        actions = KeyboardActions(onNext = { focus.moveFocus(FocusDirection.Next) }),
    ) { Icon(Icons.Outlined.Person, null) }
    Spacer(Modifier.height(14.dp))
    ApplicationInput(
        label = R.string.creator_field_email,
        hint = R.string.creator_field_email_hint,
        value = state.form.email,
        change = viewModel::onEmail,
        issue = state.serverFieldErrors["contact_email"]
            ?: if (ApplicationField.EMAIL in errors) stringResource(R.string.creator_form_email_error) else null,
        keyboard = KeyboardOptions(keyboardType = KeyboardType.Email, imeAction = ImeAction.Done),
        actions = KeyboardActions(onDone = { advance() }),
    ) { Icon(Icons.Outlined.Mail, null) }
}

@Composable
internal fun SocialFields(
    state: CreatorApplicationUiState,
    viewModel: CreatorApplicationViewModel,
    errors: Set<ApplicationField>,
    advance: () -> Unit,
) {
    val focus = LocalFocusManager.current
    var expanded by remember { mutableStateOf(false) }
    val keyboard = KeyboardOptions(keyboardType = KeyboardType.Uri, autoCorrectEnabled = false)
    ApplicationInput(
        label = R.string.creator_field_instagram,
        hint = R.string.creator_field_handle_hint,
        value = state.form.instagram,
        change = viewModel::onInstagram,
        issue = state.serverFieldErrors["instagram_handle"]
            ?: if (ApplicationField.INSTAGRAM in errors) stringResource(R.string.creator_form_instagram_error) else null,
        keyboard = keyboard.copy(imeAction = ImeAction.Next),
        actions = KeyboardActions(onNext = { focus.moveFocus(FocusDirection.Next) }),
    ) { Icon(painterResource(R.drawable.creator_instagram), null, Modifier.size(21.dp)) }
    Spacer(Modifier.height(14.dp))
    ApplicationInput(
        label = R.string.creator_field_x,
        hint = R.string.creator_field_handle_hint,
        value = state.form.x,
        change = viewModel::onX,
        issue = state.serverFieldErrors["x_handle"]
            ?: if (ApplicationField.X in errors) stringResource(R.string.creator_form_x_error) else null,
        keyboard = keyboard.copy(imeAction = ImeAction.Done),
        actions = KeyboardActions(onDone = {
            if (state.form.audience == null) {
                focus.clearFocus()
                expanded = true
            } else {
                advance()
            }
        }),
    ) { Icon(painterResource(R.drawable.creator_x), null, Modifier.size(19.dp)) }
    Spacer(Modifier.height(14.dp))
    val issue = state.serverFieldErrors["audience_range"]
        ?: if (ApplicationField.AUDIENCE in errors) stringResource(R.string.creator_form_audience_error) else null
    val colors = RovaTheme.colors
    val shape = RoundedCornerShape(16.dp)
    val label = RequiredLabel(R.string.creator_field_audience)
    Box {
        Row(
            Modifier.fillMaxWidth().heightIn(min = 56.dp)
                .background(colors.surfaceCard, shape)
                .border(
                    if (expanded) 2.dp else 1.dp,
                    when {
                        issue != null -> RovaTheme.semantic.error
                        expanded -> colors.primaryStrong
                        else -> colors.outline
                    },
                    shape,
                )
                .clip(shape).clickable(role = Role.DropdownList) {
                    focus.clearFocus()
                    expanded = true
                }.semantics {
                    contentDescription = label
                    if (issue != null) error(issue)
                }.padding(end = 14.dp, top = 10.dp, bottom = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(Modifier.width(48.dp), contentAlignment = Alignment.Center) {
                Icon(Icons.Outlined.Groups, null, tint = colors.primaryStrong)
            }
            Text(
                state.form.audience?.let { audienceLabel(it) } ?: stringResource(R.string.creator_field_audience_hint),
                modifier = Modifier.weight(1f),
                style = RovaTheme.typography.body,
                color = if (state.form.audience == null) colors.textSecondary else colors.textPrimary,
            )
            Icon(Icons.Default.KeyboardArrowDown, null, tint = colors.primaryStrong)
        }
        DropdownMenu(expanded, onDismissRequest = { expanded = false }, containerColor = colors.surfaceCard) {
            AudienceRange.entries.forEach { range ->
                DropdownMenuItem(
                    text = { Text(audienceLabel(range), style = RovaTheme.typography.body, color = colors.textPrimary) },
                    onClick = {
                        viewModel.onAudience(range)
                        expanded = false
                    },
                )
            }
        }
    }
    if (issue != null) FormError(issue)
    state.serverFieldErrors.filterKeys { it !in setOf("instagram_handle", "x_handle", "audience_range") }
        .values.forEach { FormError(it) }
}

@Composable
private fun RequiredLabel(label: Int): String {
    val title = stringResource(label)
    val description = stringResource(R.string.creator_form_required, title)
    Text(
        title,
        style = RovaTheme.typography.label,
        color = RovaTheme.colors.textPrimary,
        modifier = Modifier.padding(bottom = 6.dp).clearAndSetSemantics { },
    )
    return description
}

@Composable
private fun ApplicationInput(
    label: Int,
    hint: Int,
    value: String,
    change: (String) -> Unit,
    issue: String?,
    keyboard: KeyboardOptions,
    actions: KeyboardActions,
    icon: @Composable () -> Unit,
) {
    val colors = RovaTheme.colors
    val description = RequiredLabel(label)
    OutlinedTextField(
        value = value, onValueChange = change,
        modifier = Modifier.fillMaxWidth().semantics {
            contentDescription = description
            if (issue != null) error(issue)
        },
        textStyle = RovaTheme.typography.body,
        singleLine = true,
        placeholder = { Text(stringResource(hint), style = RovaTheme.typography.body) },
        leadingIcon = icon,
        isError = issue != null,
        keyboardOptions = keyboard,
        keyboardActions = actions,
        shape = RoundedCornerShape(16.dp),
        colors = OutlinedTextFieldDefaults.colors(
            unfocusedContainerColor = colors.surfaceCard, focusedContainerColor = colors.surfaceCard,
            errorContainerColor = colors.surfaceCard, errorBorderColor = RovaTheme.semantic.error,
            unfocusedBorderColor = colors.outline, focusedBorderColor = colors.primaryStrong,
            unfocusedLeadingIconColor = colors.primaryStrong, focusedLeadingIconColor = colors.primaryStrong,
            unfocusedTextColor = colors.textPrimary, focusedTextColor = colors.textPrimary,
            focusedPlaceholderColor = colors.textSecondary, unfocusedPlaceholderColor = colors.textSecondary,
            cursorColor = colors.primaryStrong,
        ),
    )
    if (issue != null) FormError(issue)
}

@Composable
internal fun FormError(message: String) {
    Text(
        message,
        style = RovaTheme.typography.bodySmall,
        color = RovaTheme.semantic.error,
        modifier = Modifier.padding(vertical = 4.dp).semantics { liveRegion = LiveRegionMode.Polite },
    )
}

@Composable
internal fun audienceLabel(range: AudienceRange): String = stringResource(
    when (range) {
        AudienceRange.UNDER_1K -> R.string.creator_audience_under_1k
        AudienceRange.FROM_1K_TO_10K -> R.string.creator_audience_1k_10k
        AudienceRange.FROM_10K_TO_50K -> R.string.creator_audience_10k_50k
        AudienceRange.FROM_50K_TO_100K -> R.string.creator_audience_50k_100k
        AudienceRange.FROM_100K_TO_500K -> R.string.creator_audience_100k_500k
        AudienceRange.OVER_500K -> R.string.creator_audience_500k_plus
    },
)
