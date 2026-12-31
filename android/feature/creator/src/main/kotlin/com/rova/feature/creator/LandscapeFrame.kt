package com.rova.feature.creator

import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rova.core.brand.RovaBrandLockup
import com.rova.core.designsystem.theme.LocalRovaColors
import com.rova.core.designsystem.theme.RovaTheme
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.pow
import kotlin.math.sin

// A paper-cut landscape frame: cream, beige and olive ridges above the scenery, cream and beige hills below it.
private val Cream = Color(0xFFF5E8D0)
private val Beige = Color(0xFFE3CFAB)
private val Olive = Color(0xFFA7A67C)
private val Forest = Color(0xFF2E4A2F)

/** The full header, ridges included. About 12% of a 9:19.5 handset. */
internal val FrameHeaderHeight = 90.dp
/** The scenery starts here; the ridges below it lie over the open sky. */
internal val FrameHeaderSolid = 58.dp
/** The footer strip above the navigation bar. About 5% of a 9:19.5 handset. */
internal val FrameFooterHeight = 42.dp

private fun wave(x: Float, f: Float, p: Float) = sin(2 * PI.toFloat() * (f * x + p))

// Contours in dp, measured down from the top of the header, for x across the width from 0 to 1.
private fun creamRidge(x: Float) = 59f + 5f * wave(x, 1.3f, .1f) + 2.5f * wave(x, 3.1f, .4f)
private fun beigeRidge(x: Float) = 69f + 6f * wave(x, 1.1f, .55f) + 2.5f * wave(x, 2.7f, .2f)
private fun oliveRidge(x: Float) = (80f + 6f * wave(x, .9f, .3f) + 2f * wave(x, 2.3f, .7f) + 4f * (2 * x - 1).pow(2)).coerceAtMost(90f)

// Heights in dp above the navigation bar. They stay low under the Apply button and rise in the corners.
private fun corner(x: Float, k: Float) = abs(2 * x - 1).pow(k)
private fun backHill(x: Float) = 6f + 26f * corner(x, 4f) + 1.5f * wave(x, 2.2f, .3f)
private fun frontHill(x: Float) = 3f + 16f * corner(x, 3.5f) + 1.2f * wave(x, 1.7f, .6f)

@Composable
internal fun LandscapeHeader(back: () -> Unit, modifier: Modifier = Modifier) {
    // The cream continues behind the status bar.
    val inset = WindowInsets.safeDrawing.getTop(LocalDensity.current).toFloat()
    // One colour for the mark on cream in every theme, as the single-colour lockup allows.
    val ink = RovaTheme.colors.copy(isDark = true, textPrimary = Forest)
    Box(modifier.fillMaxWidth().height(FrameHeaderHeight).drawBehind { header(inset) }) {
        CompositionLocalProvider(LocalRovaColors provides ink) {
            Row(Modifier.fillMaxWidth().height(48.dp).padding(start = 4.dp, end = 20.dp), verticalAlignment = Alignment.CenterVertically) {
                IconButton(back) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back", tint = Forest)
                }
                // The painted title below is the heading; this compact one is not read twice.
                Text(
                    stringResource(R.string.creator_title_line1) + " " + stringResource(R.string.creator_title_line2),
                    color = Forest, fontSize = 18.sp, fontFamily = FontFamily.Serif, fontWeight = FontWeight.Bold,
                    maxLines = 1, overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f).padding(start = 4.dp).clearAndSetSemantics {},
                )
                RovaBrandLockup(height = 18.dp, clearSpace = 0.dp)
            }
        }
    }
}

/** Rolling hills rising from the bottom edge, behind the Apply button and the navigation bar. */
@Composable
internal fun LandscapeFooter(bar: androidx.compose.ui.unit.Dp, modifier: Modifier = Modifier) {
    Spacer(modifier.fillMaxWidth().height(FrameFooterHeight + bar).drawBehind { footer(bar.toPx()) })
}

private fun DrawScope.contour(top: Float, edge: (Float) -> Float, down: Boolean) = Path().apply {
    val w = size.width
    val steps = (w / 3f).toInt().coerceAtLeast(8)
    moveTo(0f, top)
    for (i in 0..steps) {
        val x = i / steps.toFloat()
        lineTo(x * w, edge(x).dp.toPx().let { if (down) it else size.height - it })
    }
    lineTo(w, top)
    close()
}

private fun DrawScope.pine(x: Float, base: Float, height: Float) {
    val h = height.dp.toPx()
    val w = h * .52f
    drawRect(Forest, androidx.compose.ui.geometry.Offset(x - h * .05f, base - h * .2f), androidx.compose.ui.geometry.Size(h * .1f, h * .2f))
    for (tier in 0..2) {
        val bottom = base - h * (.14f + tier * .26f)
        val half = w / 2 * (1f - tier * .24f)
        drawPath(Path().apply {
            moveTo(x - half, bottom)
            quadraticTo(x - half * .35f, bottom - h * .2f, x, bottom - h * (.44f - tier * .04f))
            quadraticTo(x + half * .35f, bottom - h * .2f, x + half, bottom)
            close()
        }, Forest)
    }
}

private fun DrawScope.header(inset: Float) {
    val top = -inset
    // Back to front. The olive ridge meets the sky and lets a little of it show through near its edge.
    drawPath(contour(top, ::oliveRidge, true), Brush.verticalGradient(
        0f to Olive, 1f to Olive.copy(alpha = .78f), startY = 72.dp.toPx(), endY = 90.dp.toPx(),
    ))
    drawPath(contour(top, ::beigeRidge, true), Beige)
    drawPath(contour(top, ::creamRidge, true), Cream)
    floatArrayOf(.07f, .105f, .135f).forEachIndexed { i, x -> pine(x * size.width, (creamRidge(x) + 1.5f).dp.toPx(), floatArrayOf(9f, 12f, 8f)[i]) }
    floatArrayOf(.80f, .835f, .885f).forEachIndexed { i, x -> pine(x * size.width, (beigeRidge(x) + 1.5f).dp.toPx(), floatArrayOf(8f, 11f, 9f)[i]) }
}

private fun DrawScope.footer(bar: Float) {
    val bottom = size.height
    // Heights are above the navigation bar, which the cream also fills.
    fun lift(edge: (Float) -> Float): (Float) -> Float = { x -> edge(x) + bar.toDp().value }
    drawPath(contour(bottom, lift(::backHill), false), Beige)
    drawPath(contour(bottom, lift(::frontHill), false), Cream)
    val ground = size.height - bar
    // On the front hill, so they stand against the beige rather than the dark scenery.
    floatArrayOf(.03f, .06f, .085f).forEachIndexed { i, x -> pine(x * size.width, ground - (frontHill(x) - 1.5f).dp.toPx(), floatArrayOf(9f, 7f, 5.5f)[i]) }
    floatArrayOf(.925f, .95f, .975f).forEachIndexed { i, x -> pine(x * size.width, ground - (frontHill(x) - 1.5f).dp.toPx(), floatArrayOf(6f, 9f, 7f)[i]) }
}
