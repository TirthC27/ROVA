package com.rova.core.brand

import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/** One path of an approved master, copied verbatim from the SVG `d` attribute. */
@Immutable
data class RovaBrandPathData(
    val pathData: String,
    /** True when the master path uses `fill-rule="evenodd"`. */
    val evenOddFill: Boolean = false,
)

/**
 * Geometry of one approved brand asset in its master coordinate space (the SVG viewBox).
 * Values are copied from the master and never edited, scaled or rounded by hand.
 */
@Immutable
data class RovaBrandGeometry(
    val viewportWidth: Float,
    val viewportHeight: Float,
    val paths: List<RovaBrandPathData>,
) {
    init {
        require(viewportWidth > 0f && viewportHeight > 0f) { "The master viewport must be positive" }
        require(paths.isNotEmpty() && paths.all { it.pathData.isNotBlank() }) { "At least one non-blank path is required" }
    }

    /** Native width / height of the master. Every rendering keeps it exactly. */
    val aspectRatio: Float get() = viewportWidth / viewportHeight
}

/**
 * Builds an [ImageVector] that keeps the master's viewport and aspect ratio: [defaultHeight]
 * tall and `defaultHeight * aspectRatio` wide, path coordinates unchanged, never auto-mirrored
 * in RTL. Paths are filled with a single colour; brand components tint them per treatment.
 */
fun RovaBrandGeometry.toImageVector(name: String, defaultHeight: Dp = 24.dp): ImageVector {
    val builder = ImageVector.Builder(
        name = name,
        defaultWidth = defaultHeight * aspectRatio,
        defaultHeight = defaultHeight,
        viewportWidth = viewportWidth,
        viewportHeight = viewportHeight,
        autoMirror = false,
    )
    paths.forEach { path ->
        builder.addPath(
            pathData = PathParser().parsePathString(path.pathData).toNodes(),
            pathFillType = if (path.evenOddFill) PathFillType.EvenOdd else PathFillType.NonZero,
            fill = SolidColor(Color.Black),
        )
    }
    return builder.build()
}
