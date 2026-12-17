package com.rova.core.designsystem.component

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.sin

/**
 * Dot-matrix accent (approved references: next to headlines and in card corners).
 * Decorative: hidden from accessibility services. Sized by its grid, so it never stretches.
 */
@Composable
fun RovaDotMatrix(
    modifier: Modifier = Modifier,
    columns: Int = 6,
    rows: Int = 4,
    dotSize: Dp = 3.dp,
    spacing: Dp = 10.dp,
    color: Color = RovaTheme.colors.primary.copy(alpha = 0.45f),
) {
    require(columns > 0 && rows > 0) { "columns and rows must be positive" }
    val width = spacing * (columns - 1) + dotSize
    val height = spacing * (rows - 1) + dotSize
    Canvas(modifier = modifier.size(width, height).clearAndSetSemantics { }) {
        val radius = dotSize.toPx() / 2f
        val step = spacing.toPx()
        for (row in 0 until rows) {
            for (column in 0 until columns) {
                drawCircle(color = color, radius = radius, center = Offset(radius + column * step, radius + row * step))
            }
        }
    }
}

/**
 * Topographic contour-line pattern (approved references: header and empty-state backgrounds).
 * Deterministic for a given [seed] and size, theme-tinted, clipped to its bounds and
 * decorative (hidden from accessibility services). The caller sizes it.
 */
@Composable
fun RovaTopographicPattern(
    modifier: Modifier = Modifier,
    lineCount: Int = 7,
    color: Color = RovaTheme.colors.accentMuted,
    strokeWidth: Dp = 1.dp,
    seed: Int = 0,
) {
    Spacer(
        modifier = modifier
            .clipToBounds()
            .clearAndSetSemantics { }
            .drawWithCache {
                val paths = topographicContours(size, lineCount, seed)
                val stroke = Stroke(width = strokeWidth.toPx())
                onDrawBehind {
                    paths.forEach { drawPath(it, color = color, style = stroke) }
                }
            },
    )
}

/** Closed, gently wobbling contours around an off-centre peak. Pure geometry, no randomness. */
internal fun topographicContours(size: Size, lineCount: Int, seed: Int): List<Path> {
    if (size.width <= 0f || size.height <= 0f || lineCount <= 0) return emptyList()
    val centre = Offset(size.width * (0.68f + 0.04f * (seed % 3)), size.height * 0.58f)
    val reach = max(size.width, size.height)
    val phaseA = seed * 1.7f
    val phaseB = seed * 0.9f + 0.6f
    val steps = 96
    return (1..lineCount).map { ring ->
        val base = reach * (0.06f + ring * 0.085f)
        Path().apply {
            for (i in 0..steps) {
                val theta = (i.toFloat() / steps) * 2f * PI.toFloat()
                val wobble = 1f +
                    0.09f * sin(3f * theta + phaseA + ring * 0.35f) +
                    0.05f * sin(5f * theta + phaseB - ring * 0.2f)
                val radius = base * wobble
                val x = centre.x + radius * 1.35f * cos(theta)
                val y = centre.y + radius * sin(theta)
                if (i == 0) moveTo(x, y) else lineTo(x, y)
            }
            close()
        }
    }
}
