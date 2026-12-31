package com.rova.feature.auth

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.BoxWithConstraints

import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.layout.ContentScale
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.window.Dialog
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.minimumInteractiveComponentSize
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.style.TextDecoration
import com.rova.core.navigation.LegalLinks
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaArtwork
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.navigation.RovaNavigator

/**
 * INV-AUTH-01 Google sign-in (`SignInRoute`). Artwork, brand overlay and Google button are
 * separate layers; the approved wordmark is a separate image resource.
 * The private variant opens the seeded account picker from the sign-in action.
 */
@Composable
fun SignInScreen(navigator: RovaNavigator, viewModel: SignInViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    LaunchedEffect(state.destination) {
        state.destination?.let {
            viewModel.onNavigated()
            navigator.replaceAll(it)
        }
    }
    val context = LocalContext.current
    SignInContent(
        state = state,
        onGoogle = { viewModel.signInWithGoogle(context) },
        onDemoAccount = viewModel::signInWithDemoAccount,
        onRetryDemoAccounts = viewModel::loadDemoAccounts,
    )
}

private val OnArt @Composable get() = RovaTheme.colors.onScrim

@Composable
internal fun SignInContent(
    state: SignInUiState,
    onGoogle: () -> Unit,
    onDemoAccount: (String) -> Unit,
    onRetryDemoAccounts: () -> Unit,
) {
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val u = maxWidth / 853
        val h = maxHeight
        var open by remember { mutableStateOf(false) }
        val buttonInk = RovaTheme.colors.textPrimary
        RovaArtwork(R.drawable.signin_sunset, Modifier.fillMaxSize(), contentScale = ContentScale.FillBounds)
        Image(
            painterResource(R.drawable.signin_wordmark), "ROVA",
            Modifier.align(Alignment.TopCenter).padding(top = h * .035f).size(u * 256, u * 46),
        )
        Column(
            Modifier.fillMaxWidth().align(Alignment.BottomCenter).padding(bottom = h * .183f),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(
                stringResource(R.string.auth_headline), fontFamily = RovaTheme.typography.displayFamily,
                fontWeight = FontWeight.Bold, fontSize = (u.value * 70).sp, lineHeight = (u.value * 74).sp,
                color = OnArt, textAlign = TextAlign.Center,
                modifier = Modifier.semantics { heading() }.padding(bottom = h * .033f),
            )
            Row(
                Modifier.width(u * 630).background(RovaTheme.colors.surfaceCard, CircleShape)
                    .border(u * 5, RovaTheme.colors.primary, CircleShape)
                    .clickable(enabled = !state.busy, role = Role.Button) {
                        if (state.demoAccounts != null) open = true else onGoogle()
                    }
                    .padding(vertical = u * 23),
                horizontalArrangement = Arrangement.spacedBy(u * 34, Alignment.CenterHorizontally),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Image(painterResource(R.drawable.google_g), null, Modifier.size(u * 59))
                Text(
                    stringResource(if (state.busyTarget == SignInViewModel.GOOGLE) R.string.auth_signing_in else R.string.auth_continue_google),
                    fontFamily = RovaTheme.typography.bodyFamily, fontWeight = FontWeight.Bold,
                    fontSize = (u.value * 32).sp, color = buttonInk,
                )
            }
            val uriHandler = LocalUriHandler.current
            Row(
                Modifier.padding(top = h * .011f),
                horizontalArrangement = Arrangement.spacedBy(u * 20),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                // Terms and Privacy open the published pages on the website (no account needed).
                val legal = listOf(
                    R.string.auth_terms to LegalLinks.TERMS,
                    R.string.auth_legal_separator to null,
                    R.string.auth_privacy to LegalLinks.PRIVACY,
                )
                for ((id, url) in legal) {
                    Text(
                        stringResource(id), fontFamily = RovaTheme.typography.bodyFamily, fontSize = (u.value * 29).sp, color = OnArt,
                        textDecoration = if (url != null) TextDecoration.Underline else null,
                        modifier = if (url == null) Modifier else Modifier
                            .clickable(role = Role.Button) { runCatching { uriHandler.openUri(url) } }
                            .minimumInteractiveComponentSize(),
                    )
                }
            }
        }
        Column(
            // The shell draws sign-in edge to edge, so keep this column above the system navigation bar.
            Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(horizontal = 20.dp, vertical = 32.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            state.message?.let { message ->
                Text(
                    stringResource(message.textRes()), color = OnArt, textAlign = TextAlign.Center,
                    modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                )
            }
            state.demoAccounts?.let { demo ->
                // DEMO only (demoAccounts is null in LIVE): a visible entry to the demo account list.
                Box(
                    Modifier.padding(top = 12.dp).width(u * 630).border(u * 4, OnArt, CircleShape)
                        .clickable(enabled = !state.busy, role = Role.Button) { open = true }
                        .padding(vertical = u * 20),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        stringResource(R.string.auth_demo_accounts_title), color = OnArt,
                        fontFamily = RovaTheme.typography.bodyFamily, fontWeight = FontWeight.Bold, fontSize = (u.value * 30).sp,
                    )
                }
                if (open) Dialog(onDismissRequest = { open = false }) {
                    Box(Modifier.verticalScroll(rememberScrollState())) {
                        DemoAccountList(demo, state, { open = false; onDemoAccount(it) }, onRetryDemoAccounts)
                    }
                }
            }
        }
    }
}

@Composable
private fun DemoAccountList(
    demo: DemoAccountsState,
    state: SignInUiState,
    onDemoAccount: (String) -> Unit,
    onRetry: () -> Unit,
) {
    RovaCard(Modifier.fillMaxWidth().padding(top = RovaTheme.spacing.lg)) {
        Column(
            Modifier.padding(RovaTheme.spacing.md),
            verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.xs),
        ) {
            Text(
                stringResource(R.string.auth_demo_accounts_title),
                style = RovaTheme.typography.titleSmall,
                color = RovaTheme.colors.textPrimary,
                modifier = Modifier.semantics { heading() },
            )
            when (demo) {
                DemoAccountsState.Loading -> CircularProgressIndicator(Modifier.align(Alignment.CenterHorizontally))
                is DemoAccountsState.Unavailable -> {
                    Text(
                        stringResource(if (demo.offline) R.string.auth_offline else R.string.auth_demo_accounts_unavailable),
                        style = RovaTheme.typography.bodySmall,
                        color = RovaTheme.colors.textPrimary,
                    )
                    RovaSecondaryButton(text = stringResource(R.string.auth_try_again), onClick = onRetry, modifier = Modifier.fillMaxWidth())
                }
                is DemoAccountsState.Ready -> demo.accounts.forEach { account ->
                    RovaSecondaryButton(
                        text = if (state.busyTarget == account.key) stringResource(R.string.auth_signing_in) else account.key,
                        onClick = { onDemoAccount(account.key) },
                        enabled = !state.busy,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }
        }
    }
}

private fun SignInMessage.textRes(): Int = when (this) {
    SignInMessage.NOT_CONFIGURED -> R.string.auth_not_configured
    SignInMessage.OFFLINE -> R.string.auth_offline
    SignInMessage.SERVER_ERROR -> R.string.auth_server_error
    SignInMessage.REJECTED -> R.string.auth_rejected
    SignInMessage.NO_ACCOUNT -> R.string.auth_no_account
}
