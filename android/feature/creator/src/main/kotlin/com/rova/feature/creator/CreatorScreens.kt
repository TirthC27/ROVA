package com.rova.feature.creator

import com.rova.core.designsystem.component.RovaArtwork
import androidx.compose.foundation.background
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.WorkspacePremium
import androidx.compose.material.icons.outlined.FlightTakeoff
import androidx.compose.material3.Icon
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.AudienceRange
import com.rova.core.navigation.CreatorApplicationRoute
import com.rova.core.navigation.CreatorDashboardRoute
import com.rova.core.navigation.CreatorProgramRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import com.rova.core.ui.UiStateContent
import java.text.NumberFormat

private fun openUrl(context: Context, url: String) {
    runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
}

private fun grouped(n: Int): String = NumberFormat.getIntegerInstance().format(n)

@Composable
private fun TwoColourTitle(first: String, second: String) {
    Text(
        androidx.compose.ui.text.buildAnnotatedString {
            append(first)
            append(" ")
            pushStyle(androidx.compose.ui.text.SpanStyle(color = RovaTheme.colors.primaryStrong))
            append(second)
            pop()
        },
        style = RovaTheme.typography.headline, color = RovaTheme.colors.textPrimary,
        modifier = Modifier.padding(horizontal = 20.dp).semantics { heading() },
    )
}

@Composable
private fun Line(text: String, secondary: Boolean = false) {
    Text(
        text,
        style = RovaTheme.typography.body,
        color = if (secondary) RovaTheme.colors.textSecondary else RovaTheme.colors.textPrimary,
        modifier = Modifier.fillMaxWidth(),
    )
}

// ---- INV-CR-01 ------------------------------------------------------------------------------------

@Composable
fun CreatorProgramScreen(navigator: RovaNavigator, viewModel: CreatorProgramViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    LifecycleResumeEffect(Unit) {
        viewModel.onResumed()
        onPauseOrDispose { }
    }
    LaunchedEffect(state.openDashboard) {
        if (state.openDashboard) {
            viewModel.onDashboardOpened()
            navigator.back()
            navigator.navigate(CreatorDashboardRoute)
        }
    }
    RovaBackground(illustrated = true) {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(title = "", onBack = navigator::back)
            UiStateContent(state = state.overview, onRetry = viewModel::load, onSignIn = { navigator.navigate(SignInRoute) }) { overview ->
                Column(
                    Modifier.fillMaxSize().padding(bottom = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    TwoColourTitle(stringResource(R.string.creator_title_line1), stringResource(R.string.creator_title_line2))
                    Column(Modifier.weight(1f).padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically)) {
                        Box(Modifier.fillMaxWidth().heightIn(max = 310.dp).weight(1f, fill = false).clip(RovaTheme.shapes.organic)) {
                            RovaArtwork(R.drawable.creator_village, Modifier.fillMaxSize())
                            Text(
                                stringResource(R.string.creator_spots, grouped(overview.programme.capacity)),
                                color = Color.White, style = RovaTheme.typography.label,
                                modifier = Modifier.align(Alignment.TopEnd).padding(top = 42.dp, end = 16.dp)
                                    .background(Color(0x80391A14), RovaTheme.shapes.pill).padding(14.dp, 8.dp),
                            )
                        }
                        RovaCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                                    listOf(
                                    Icons.Outlined.WorkspacePremium to R.string.creator_benefit_plus,
                                    Icons.Outlined.FlightTakeoff to R.string.creator_benefit_trip,
                                ).forEach { (icon, label) ->
                                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                                        Icon(icon, null, tint = RovaTheme.colors.primaryStrong, modifier = Modifier.size(26.dp))
                                        Text(stringResource(label), style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
                                    }
                                }
                                }
                            }
                        }
                        Text(stringResource(R.string.creator_threshold, grouped(overview.programme.tripThreshold)), modifier = Modifier.fillMaxWidth().padding(vertical = 10.dp), textAlign = androidx.compose.ui.text.style.TextAlign.Center, style = RovaTheme.typography.label, color = RovaTheme.colors.textPrimary)
                        Spacer(Modifier.height(8.dp))
                        when (state.action) {
                            ProgramAction.PENDING -> {
                                Line(stringResource(R.string.creator_status_pending))
                                RovaSecondaryButton(
                                    stringResource(R.string.creator_withdraw),
                                    onClick = viewModel::withdraw,
                                    enabled = !state.withdrawing,
                                    modifier = Modifier.fillMaxWidth(),
                                )
                                if (state.withdrawFailed) Line(stringResource(R.string.creator_withdraw_failed), secondary = true)
                            }
                            ProgramAction.REJECTED -> Line(stringResource(R.string.creator_status_rejected))
                            ProgramAction.SUSPENDED -> Line(stringResource(R.string.creator_status_suspended))
                            else -> Unit
                        }
                        if (state.action == ProgramAction.APPLY || state.action == ProgramAction.REJECTED) {
                            when {
                                !state.termsPublished -> Line(stringResource(R.string.creator_terms_not_published), secondary = true)
                                state.isFull -> Line(stringResource(R.string.creator_programme_full), secondary = true)
                            }
                            RovaPrimaryButton(
                                stringResource(R.string.creator_apply),
                                onClick = { navigator.navigate(CreatorApplicationRoute) },
                                enabled = state.canApply,
                                modifier = Modifier.fillMaxWidth(),
                            )
                        }
                        overview.programme.termsUrl?.let { url ->
                            TextButton(onClick = { openUrl(context, url) }, modifier = Modifier.heightIn(min = 48.dp)) {
                                Text(stringResource(R.string.creator_terms_link), textDecoration = TextDecoration.Underline, color = RovaTheme.colors.textAccent)
                            }
                        }
                    }
                }
            }
        }
    }
}

// ---- INV-CR-02 ------------------------------------------------------------------------------------

@Composable
private fun audienceLabel(range: AudienceRange): String = stringResource(
    when (range) {
        AudienceRange.UNDER_1K -> R.string.creator_audience_under_1k
        AudienceRange.FROM_1K_TO_10K -> R.string.creator_audience_1k_10k
        AudienceRange.FROM_10K_TO_50K -> R.string.creator_audience_10k_50k
        AudienceRange.FROM_50K_TO_100K -> R.string.creator_audience_50k_100k
        AudienceRange.FROM_100K_TO_500K -> R.string.creator_audience_100k_500k
        AudienceRange.OVER_500K -> R.string.creator_audience_500k_plus
    },
)

@Composable
fun CreatorApplicationSheet(navigator: RovaNavigator, viewModel: CreatorApplicationViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    LaunchedEffect(state.submitted) { if (state.submitted) navigator.back() }
    val errors = state.fieldErrors
    Surface(shape = RovaTheme.shapes.large, color = RovaTheme.colors.surfaceCard, modifier = Modifier.fillMaxWidth().padding(12.dp)) {
        Column(Modifier.padding(horizontal = 20.dp, vertical = 12.dp)) {
            Column(
                Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f).semantics(mergeDescendants = true) { heading() }) {
                        Text(stringResource(R.string.creator_apply_title_line1), style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary)
                        Text(stringResource(R.string.creator_apply_title_line2), style = RovaTheme.typography.title, color = RovaTheme.colors.primary)
                    }
                    TextButton(onClick = navigator::back, modifier = Modifier.heightIn(min = 48.dp)) { Text(stringResource(R.string.creator_close)) }
                }
            RovaArtwork(R.drawable.creator_flight, Modifier.fillMaxWidth().height(86.dp).clip(RovaTheme.shapes.large), fit = false)
                if (state.termsVersion == null && state.terms !is com.rova.core.common.ui.UiState.Loading) {
                    Line(stringResource(R.string.creator_terms_not_published))
                }
                OutlinedTextField(
                    value = state.form.fullName, onValueChange = viewModel::onFullName, singleLine = true,
                    label = { Text(stringResource(R.string.creator_field_name)) },
                    placeholder = { Text(stringResource(R.string.creator_field_name_hint)) },
                    isError = ApplicationField.FULL_NAME in errors || "full_name" in state.serverFieldErrors,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = state.form.email, onValueChange = viewModel::onEmail, singleLine = true,
                    label = { Text(stringResource(R.string.creator_field_email)) },
                    placeholder = { Text(stringResource(R.string.creator_field_email_hint)) },
                    isError = ApplicationField.EMAIL in errors || "contact_email" in state.serverFieldErrors,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = state.form.instagram, onValueChange = viewModel::onInstagram, singleLine = true,
                    label = { Text(stringResource(R.string.creator_field_instagram)) },
                    placeholder = { Text(stringResource(R.string.creator_field_handle_hint)) },
                    isError = ApplicationField.INSTAGRAM in errors || "instagram_handle" in state.serverFieldErrors,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = state.form.x, onValueChange = viewModel::onX, singleLine = true,
                    label = { Text(stringResource(R.string.creator_field_x)) },
                    placeholder = { Text(stringResource(R.string.creator_field_handle_hint)) },
                    isError = ApplicationField.X in errors || "x_handle" in state.serverFieldErrors,
                    modifier = Modifier.fillMaxWidth(),
                )
                Text(
                    stringResource(R.string.creator_social_required),
                    style = RovaTheme.typography.bodySmall,
                    color = if (ApplicationField.SOCIAL_REQUIRED in errors) RovaTheme.semantic.error else RovaTheme.colors.textSecondary,
                )
                var expanded by remember { mutableStateOf(false) }
                Text(
                    stringResource(R.string.creator_field_audience),
                    style = RovaTheme.typography.label,
                    color = if (ApplicationField.AUDIENCE in errors) RovaTheme.semantic.error else RovaTheme.colors.textPrimary,
                )
                Box {
                    RovaSecondaryButton(
                        state.form.audience?.let { audienceLabel(it) } ?: stringResource(R.string.creator_field_audience_hint),
                        onClick = { expanded = true },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                        AudienceRange.entries.forEach { range ->
                            DropdownMenuItem(text = { Text(audienceLabel(range)) }, onClick = {
                                viewModel.onAudience(range)
                                expanded = false
                            })
                        }
                    }
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(checked = state.form.termsAccepted, onCheckedChange = viewModel::onTermsAccepted)
                    Text(
                        stringResource(R.string.creator_terms_agree),
                        style = RovaTheme.typography.body,
                        color = if (ApplicationField.TERMS in errors) RovaTheme.semantic.error else RovaTheme.colors.textPrimary,
                        modifier = Modifier.weight(1f),
                    )
                }
                state.termsUrl?.let { url ->
                    TextButton(onClick = { openUrl(context, url) }, modifier = Modifier.heightIn(min = 48.dp)) {
                        Text(stringResource(R.string.creator_terms_link), textDecoration = TextDecoration.Underline, color = RovaTheme.colors.textAccent)
                    }
                }
                state.submitError?.let { error ->
                    Text(
                        stringResource(
                            when (error) {
                                SubmitError.TERMS_NOT_PUBLISHED -> R.string.creator_terms_not_published
                                SubmitError.ALREADY_APPLIED -> R.string.creator_error_already_applied
                                SubmitError.ALREADY_CREATOR -> R.string.creator_error_already_creator
                                SubmitError.PROGRAMME_FULL -> R.string.creator_programme_full
                                SubmitError.TERMS_CHANGED -> R.string.creator_error_terms_changed
                                SubmitError.OFFLINE -> R.string.creator_error_offline
                                SubmitError.FAILED -> R.string.creator_error_failed
                            },
                        ),
                        color = RovaTheme.semantic.error,
                        style = RovaTheme.typography.bodySmall,
                    )
                }
            }
            RovaPrimaryButton(
                stringResource(R.string.creator_submit),
                onClick = viewModel::submit,
                enabled = state.canSubmit,
                modifier = Modifier.fillMaxWidth(),
            )
        }
    }
}

// ---- INV-CR-03 ------------------------------------------------------------------------------------

@Composable
fun CreatorDashboardScreen(navigator: RovaNavigator, viewModel: CreatorDashboardViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    LaunchedEffect(state.notACreator) {
        if (state.notACreator) {
            viewModel.onNotACreatorHandled()
            navigator.back()
            navigator.navigate(CreatorProgramRoute)
        }
    }
    RovaBackground(illustrated = true) {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(title = "", onBack = navigator::back)
            UiStateContent(state = state.dashboard, onRetry = viewModel::load, onSignIn = { navigator.navigate(SignInRoute) }) { d ->
                Column(Modifier.fillMaxSize().padding(bottom = 12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    TwoColourTitle(stringResource(R.string.creator_dashboard_line1), stringResource(R.string.creator_dashboard_line2))
                    Column(Modifier.weight(1f).padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        if (d.overview?.creator?.plusIncluded == true) Line(stringResource(R.string.creator_plus_active))
                        Box(Modifier.fillMaxWidth().heightIn(max = 286.dp).weight(1f, fill = false).clip(RovaTheme.shapes.organic)) {
                            RovaArtwork(R.drawable.creator_coast, Modifier.fillMaxSize())
                            Box(Modifier.matchParentSize().background(androidx.compose.ui.graphics.Brush.horizontalGradient(
                                listOf(Color(0xBB381917), Color.Transparent),
                            )))
                            Column(Modifier.align(Alignment.CenterStart).padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                                Text(
                                    stringResource(R.string.creator_progress_count, grouped(d.activePayingSubscribers), grouped(d.tripEligibilityThreshold)),
                                    style = RovaTheme.typography.headline,
                                    color = Color.White,
                                )
                                Text(stringResource(R.string.creator_paid_subscribers), color = Color.White)
                                LinearProgressIndicator(progress = { state.progress }, modifier = Modifier.fillMaxWidth(.7f).height(10.dp))
                                state.remaining?.let { remaining ->
                                    if (d.tripEligibleForReview || remaining <= 0) {
                                        Text(stringResource(R.string.creator_eligible_for_review), color = Color.White)
                                    } else {
                                        Text(stringResource(R.string.creator_to_go, grouped(remaining)), color = Color.White)
                                    }
                                }
                            }
                        }
                        d.referralCode?.let { code ->
                            RovaCard(Modifier.fillMaxWidth()) {
                                Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                                    Column(Modifier.weight(1f)) {
                                        Line(stringResource(R.string.creator_referral_code), secondary = true)
                                        Text(code, style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary)
                                    }
                                    val copyLabel = stringResource(R.string.creator_copy_code)
                                    TextButton(onClick = {
                                        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                                        clipboard.setPrimaryClip(ClipData.newPlainText(copyLabel, code))
                                    }, modifier = Modifier.heightIn(min = 48.dp)) { Text(copyLabel) }
                                }
                            }
                            RovaPrimaryButton(stringResource(R.string.creator_share_code), onClick = {
                                val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, code)
                                runCatching { context.startActivity(Intent.createChooser(send, null).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
                            }, modifier = Modifier.fillMaxWidth())
                        }
                        RovaCard(Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                    state.joined?.let { Box(Modifier.weight(1f)) { Line(stringResource(R.string.creator_joined, grouped(it))) } }
                                    Box(Modifier.weight(1f)) { Line(stringResource(R.string.creator_paid_conversions, grouped(d.verifiedReferrals))) }
                                }
                                Line(stringResource(R.string.creator_points, grouped(d.points)))
                            }
                        }
                        Line(stringResource(R.string.creator_review_note), secondary = true)
                        d.overview?.programme?.termsUrl?.let { url ->
                            TextButton(onClick = { openUrl(context, url) }, modifier = Modifier.heightIn(min = 48.dp)) {
                                Text(stringResource(R.string.creator_terms_link), textDecoration = TextDecoration.Underline, color = RovaTheme.colors.textAccent)
                            }
                        }
                    }
                }
            }
        }
    }
}
