package com.rova.feature.creator

import com.rova.core.designsystem.component.RovaArtwork
import androidx.compose.foundation.background
import androidx.compose.animation.*
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.sp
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
import com.rova.core.navigation.CreatorApplicationRoute
import com.rova.core.navigation.CreatorDashboardRoute
import com.rova.core.navigation.CreatorProgramRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import com.rova.core.common.ui.UiState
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
            pushStyle(androidx.compose.ui.text.SpanStyle(color = if (RovaTheme.colors.isDark) RovaTheme.colors.textPrimary else RovaTheme.colors.primaryStrong))
            append(second)
            pop()
        },
        style = RovaTheme.typography.headline.copy(fontSize = 30.sp, lineHeight = 37.sp), color = RovaTheme.colors.textPrimary,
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
    CreatorProgramContent(
        state, navigator::back, viewModel::load, { navigator.navigate(SignInRoute) },
        { navigator.navigate(CreatorApplicationRoute) }, viewModel::withdraw, { openUrl(context, it) },
    )
}

@Composable
internal fun CreatorProgramContent(
    state: CreatorProgramUiState,
    back: () -> Unit,
    retry: () -> Unit,
    signIn: () -> Unit,
    apply: () -> Unit,
    withdraw: () -> Unit,
    terms: (String) -> Unit,
) {
    RovaBackground {
        Column(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top + WindowInsetsSides.Horizontal))) {
            val overview = state.overview
            // Start the artwork and the overview together. Keep the same composition when data arrives.
            val programme = when (overview) {
                is UiState.Content -> overview.data.programme
                is UiState.Offline -> overview.cached?.programme
                else -> null
            }
            if (programme == null && overview !is UiState.Loading) {
                CreatorHeader(false, back)
                UiStateContent(state = overview, onRetry = retry, onSignIn = signIn, freshnessBanner = false) {}
            } else {
                ProgrammeStory(
                    programme?.let { grouped(it.capacity) }, programme?.let { grouped(it.tripThreshold) }, back,
                    showApply = state.action == ProgramAction.APPLY || state.action == ProgramAction.REJECTED,
                    canApply = state.canApply, apply = apply, terms = programme?.termsUrl?.let { { terms(it) } },
                ) {
                    when (state.action) {
                        ProgramAction.PENDING -> {
                            Line(stringResource(R.string.creator_status_pending))
                            RovaSecondaryButton(
                                stringResource(R.string.creator_withdraw), onClick = withdraw,
                                enabled = !state.withdrawing, modifier = Modifier.fillMaxWidth(),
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
                    }
                }
            }
        }
    }
}

// ---- INV-CR-02 ------------------------------------------------------------------------------------

@Composable
fun CreatorApplicationSheet(
    navigator: RovaNavigator,
    viewModel: CreatorApplicationViewModel = hiltViewModel(),
    reveal: () -> Float = { 1f },
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    LaunchedEffect(state.submitted) { if (state.submitted) navigator.back() }
    CreatorApplicationFormContent(
        state = state,
        viewModel = viewModel,
        reveal = reveal,
        close = navigator::back,
        openTerms = { openUrl(context, it) },
    )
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
                                listOf(RovaTheme.colors.photoShade.copy(.82f), Color.Transparent),
                            )))
                            Column(Modifier.align(Alignment.CenterStart).padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                                Text(
                                    stringResource(R.string.creator_progress_count, grouped(d.activePayingSubscribers), grouped(d.tripEligibilityThreshold)),
                                    style = RovaTheme.typography.headline,
                                    color = RovaTheme.colors.onScrim,
                                )
                                Text(stringResource(R.string.creator_paid_subscribers), color = RovaTheme.colors.onScrim)
                                LinearProgressIndicator(progress = { state.progress }, modifier = Modifier.fillMaxWidth(.7f).height(10.dp))
                                state.remaining?.let { remaining ->
                                    if (d.tripEligibleForReview || remaining <= 0) {
                                        Text(stringResource(R.string.creator_eligible_for_review), color = RovaTheme.colors.onScrim)
                                    } else {
                                        Text(stringResource(R.string.creator_to_go, grouped(remaining)), color = RovaTheme.colors.onScrim)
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
