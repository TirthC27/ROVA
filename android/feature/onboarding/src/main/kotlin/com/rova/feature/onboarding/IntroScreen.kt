package com.rova.feature.onboarding

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size

import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import androidx.compose.ui.semantics.Role
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.unit.Dp
import androidx.activity.compose.BackHandler
import androidx.annotation.StringRes
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaArtwork
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.navigation.RovaNavigator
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
    val destination by viewModel.destination.collectAsStateWithLifecycle()
    LaunchedEffect(destination) { destination?.let { navigator.replaceAll(it) } }
    IntroContent(onComplete = viewModel::complete)
}

@Composable
internal fun IntroContent(onComplete: () -> Unit) {
    val pagerState = rememberPagerState(pageCount = { introPages.size })
    val scope = rememberCoroutineScope()
    val reducedMotion = RovaTheme.motion.reducedMotion
    fun goTo(page: Int) {
        scope.launch { if (reducedMotion) pagerState.scrollToPage(page) else pagerState.animateScrollToPage(page, animationSpec = tween(300)) }
    }
    // System back on pages 2 and 3 returns to the previous page; on page 1 it exits.
    BackHandler(enabled = pagerState.currentPage > 0) { goTo(pagerState.currentPage - 1) }

    val ink = RovaTheme.colors.textPrimary
    val arrow = RovaTheme.colors.onPrimary
    val rust = RovaTheme.colors.primaryStrong
    BoxWithConstraints(Modifier.fillMaxSize().background(RovaTheme.colors.background)) {
        val unit = maxWidth / 504
        val header = maxOf(maxHeight * .078f, 52.dp)
        val footer = maxOf(maxHeight * .135f, 64.dp)
        Column(Modifier.fillMaxSize()) {
            Row(
                Modifier.fillMaxWidth().height(header).padding(start = unit * 39, end = unit * 29),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Image(painterResource(R.drawable.intro_wordmark), "ROVA", Modifier.size(unit * 114, unit * 28), colorFilter = androidx.compose.ui.graphics.ColorFilter.tint(ink))
                Text(
                    stringResource(R.string.intro_skip).uppercase(),
                    modifier = Modifier.clickable(role = Role.Button, onClick = onComplete).padding(8.dp, 12.dp),
                    fontFamily = RovaTheme.typography.bodyFamily, fontSize = (unit.value * 21).sp,
                    letterSpacing = (unit.value * 1.6f).sp, color = ink,
                )
            }
            HorizontalPager(state = pagerState, modifier = Modifier.weight(1f)) { index ->
                IntroPageContent(index, introPages[index], unit, ink)
            }
            Row(
                Modifier.fillMaxWidth().height(footer).padding(start = unit * 41, end = unit * 34),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Row(horizontalArrangement = Arrangement.spacedBy(unit * 18)) {
                    repeat(introPages.size) { i ->
                        val dot = Modifier.size(unit * 18)
                        Box(if (pagerState.currentPage == i) dot.background(rust, CircleShape)
                            else dot.border(unit * 2.3f, ink, CircleShape))
                    }
                }
                val last = pagerState.currentPage == introPages.lastIndex
                val label = stringResource(if (last) R.string.intro_next_last_a11y else R.string.intro_next_a11y)
                Canvas(
                    Modifier.size(unit * 70).background(rust, CircleShape)
                        .semantics { contentDescription = label }
                        .clickable(role = Role.Button) { if (last) onComplete() else goTo(pagerState.currentPage + 1) },
                ) {
                    val k = size.width / 70
                    fun segment(x: Float, y: Float) = drawLine(
                        arrow, Offset(x * k, y * k), Offset(50 * k, 35 * k), 3.6f * k, StrokeCap.Round,
                    )
                    segment(20f, 35f)
                    segment(40f, 25f)
                    segment(40f, 45f)
                }
            }
        }
    }
}

@Composable
private fun IntroPageContent(index: Int, page: IntroPage, unit: Dp, ink: Color) {
    val artwork = when (index) {
        0 -> R.drawable.intro_1
        1 -> R.drawable.intro_2
        else -> R.drawable.intro_3
    }
    Column(Modifier.fillMaxSize()) {
        RovaArtwork(artwork, Modifier.fillMaxWidth().weight(1f), fit = true)
        val titleSize = unit.value * when (index) {
            0 -> 37.5f
            1 -> 33.5f
            else -> 36f
        }
        Text(
            stringResource(page.headline), fontFamily = RovaTheme.typography.displayFamily, fontWeight = FontWeight.Bold,
            fontSize = titleSize.sp, lineHeight = (unit.value * 48).sp, color = ink,
            modifier = Modifier.padding(start = unit * (if (index == 1) 31 else 37)).semantics { heading() },
        )
        Text(
            stringResource(page.body), fontFamily = RovaTheme.typography.bodyFamily, color = ink,
            fontSize = (unit.value * 25).sp, lineHeight = (unit.value * 33).sp,
            modifier = Modifier.padding(horizontal = unit * 40, vertical = unit * 17),
        )
    }
}
