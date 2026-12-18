package com.rova.feature.onboarding

import androidx.activity.compose.BackHandler
import androidx.annotation.StringRes
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.brand.RovaWordmark
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaNextButton
import com.rova.core.designsystem.component.RovaProgressDots
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import kotlinx.coroutines.launch

internal data class IntroPage(@StringRes val headline: Int, @StringRes val body: Int)

internal val introPages = listOf(
    IntroPage(R.string.intro_1_headline, R.string.intro_1_body),
    IntroPage(R.string.intro_2_headline, R.string.intro_2_body),
    IntroPage(R.string.intro_3_headline, R.string.intro_3_body),
)

/** INV-ONB-01..03. User-controlled pager only: no auto-advance (onboarding rules §5). */
@Composable
fun IntroScreen(navigator: RovaNavigator, viewModel: IntroViewModel = hiltViewModel()) {
    val completed by viewModel.completed.collectAsStateWithLifecycle()
    LaunchedEffect(completed) { if (completed) navigator.replaceAll(SignInRoute) }
    IntroContent(onComplete = viewModel::complete)
}

@Composable
internal fun IntroContent(onComplete: () -> Unit) {
    val pagerState = rememberPagerState(pageCount = { introPages.size })
    val scope = rememberCoroutineScope()
    val reducedMotion = RovaTheme.motion.reducedMotion
    fun goTo(page: Int) {
        scope.launch { if (reducedMotion) pagerState.scrollToPage(page) else pagerState.animateScrollToPage(page) }
    }
    // System back on pages 2 and 3 returns to the previous page; on page 1 it exits.
    BackHandler(enabled = pagerState.currentPage > 0) { goTo(pagerState.currentPage - 1) }

    RovaBackground {
        Column(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing)) {
            Box(Modifier.fillMaxWidth().padding(horizontal = RovaTheme.spacing.md, vertical = RovaTheme.spacing.xs)) {
                RovaWordmark(Modifier.align(Alignment.Center), decorative = false)
                TextButton(onClick = onComplete, modifier = Modifier.align(Alignment.CenterEnd)) {
                    Text(
                        stringResource(R.string.intro_skip).uppercase(),
                        style = RovaTheme.typography.label,
                        color = RovaTheme.colors.textPrimary,
                    )
                }
            }
            HorizontalPager(state = pagerState, modifier = Modifier.weight(1f)) { index ->
                IntroPageContent(introPages[index])
            }
            Row(
                Modifier.fillMaxWidth().padding(horizontal = RovaTheme.spacing.screenHorizontal, vertical = RovaTheme.spacing.lg),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                RovaProgressDots(count = introPages.size, activeIndex = pagerState.currentPage)
                val last = pagerState.currentPage == introPages.lastIndex
                RovaNextButton(
                    onClick = { if (last) onComplete() else goTo(pagerState.currentPage + 1) },
                    contentDescription = stringResource(if (last) R.string.intro_next_last_a11y else R.string.intro_next_a11y),
                )
            }
        }
    }
}

@Composable
private fun IntroPageContent(page: IntroPage) {
    Column(
        Modifier.fillMaxSize().padding(horizontal = RovaTheme.spacing.screenHorizontal),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        // Illustration slot (A-ART-01): static placeholder until the approved art exists.
        Box(
            Modifier
                .fillMaxWidth(0.8f)
                .aspectRatio(1f)
                .background(RovaTheme.colors.surfaceSecondary, RovaTheme.shapes.large),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                stringResource(R.string.intro_illustration_pending),
                style = RovaTheme.typography.labelSmall,
                color = RovaTheme.colors.textSecondary,
            )
        }
        Text(
            stringResource(page.headline),
            style = RovaTheme.typography.headline,
            color = RovaTheme.colors.textPrimary,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = RovaTheme.spacing.xl).semantics { heading() },
        )
        Text(
            stringResource(page.body),
            style = RovaTheme.typography.body,
            color = RovaTheme.colors.textSecondary,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = RovaTheme.spacing.sm, bottom = 8.dp),
        )
    }
}
