package com.rova.core.designsystem.theme

import androidx.compose.runtime.Immutable
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Outline
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp

/**
 * Curved organic clip from the approved hero cards: a rounded rectangle whose top edge
 * steps up through a soft S-curve, so the start side sits [waveDepth] lower than the end
 * side. Every point stays inside the bounds, so nothing outside the layout is drawn.
 * The curve follows the layout direction (it mirrors in RTL) and [mirrored] flips it again.
 */
@Immutable
data class RovaOrganicShape(
    val cornerRadius: Dp = 28.dp,
    val waveDepth: Dp = 22.dp,
    /** Where the curve starts, as a fraction of the width from the start edge. */
    val waveStartFraction: Float = 0.42f,
    val mirrored: Boolean = false,
) : Shape {

    /** Top inset that keeps start-side content inside the lowered part of the shape. */
    val startTopInset: Dp get() = if (mirrored) 0.dp else waveDepth
    val endTopInset: Dp get() = if (mirrored) waveDepth else 0.dp

    override fun createOutline(size: Size, layoutDirection: LayoutDirection, density: Density): Outline {
        val w = size.width
        val h = size.height
        if (w <= 0f || h <= 0f) return Outline.Rectangle(androidx.compose.ui.geometry.Rect(0f, 0f, w, h))
        val r = with(density) { cornerRadius.toPx() }.coerceAtMost(minOf(w, h) / 2f)
        val d = with(density) { waveDepth.toPx() }.coerceIn(0f, (h - 2 * r).coerceAtLeast(0f) / 2f)
        val dip = d * 0.6f
        val flip = mirrored != (layoutDirection == LayoutDirection.Rtl)
        fun x(value: Float) = if (flip) w - value else value
        val k = 0.5523f * r // cubic approximation of a quarter circle

        val x1 = (w * waveStartFraction).coerceIn(r, w - r)
        val x3 = (x1 + (w - x1) * 0.6f).coerceAtMost(w - r)
        val x2 = x1 + (x3 - x1) * 0.4f

        val path = Path().apply {
            moveTo(x(0f), d + r)
            cubicTo(x(0f), d + r - k, x(r - k), d, x(r), d)
            lineTo(x(x1), d)
            cubicTo(x(x1 + (x2 - x1) * 0.55f), d, x(x2 - (x2 - x1) * 0.45f), d + dip, x(x2), d + dip)
            cubicTo(x(x2 + (x3 - x2) * 0.45f), d + dip, x(x3 - (x3 - x2) * 0.55f), 0f, x(x3), 0f)
            lineTo(x(w - r), 0f)
            cubicTo(x(w - r + k), 0f, x(w), r - k, x(w), r)
            lineTo(x(w), h - r)
            cubicTo(x(w), h - r + k, x(w - r + k), h, x(w - r), h)
            lineTo(x(r), h)
            cubicTo(x(r - k), h, x(0f), h - r + k, x(0f), h - r)
            close()
        }
        return Outline.Generic(path)
    }
}
