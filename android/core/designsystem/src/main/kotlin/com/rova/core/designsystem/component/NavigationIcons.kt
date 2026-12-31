package com.rova.core.designsystem.component

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathBuilder
import androidx.compose.ui.graphics.vector.path
import androidx.compose.ui.unit.dp

/**
 * Thin-line 24 dp vector icons for the three approved tabs (approved bottom-navigation mockup):
 * compass (Explore), a pair of pine trees (Quiet Nearby) and a folded map with a down arrow
 * (Offline Maps). Drawn in black; callers tint them.
 */
object RovaNavigationIcons {
    val Explore: ImageVector by lazy {
        icon("RovaNavExplore") {
            line {
                // Bezel.
                moveTo(21f, 12f)
                arcTo(9f, 9f, 0f, true, true, 3f, 12f)
                arcTo(9f, 9f, 0f, true, true, 21f, 12f)
                close()
                // Needle.
                moveTo(15.6f, 8.4f)
                lineTo(13.4f, 13.4f)
                lineTo(8.4f, 15.6f)
                lineTo(10.6f, 10.6f)
                close()
            }
            // North half of the needle is filled so the icon still reads as a compass at 24 dp.
            path(fill = SolidColor(Color.Black)) {
                moveTo(15.6f, 8.4f)
                lineTo(13.4f, 13.4f)
                lineTo(10.6f, 10.6f)
                close()
            }
        }
    }

    val QuietNearby: ImageVector by lazy {
        icon("RovaNavQuietNearby") {
            line {
                // Tall pine.
                moveTo(8.5f, 3f)
                lineTo(5f, 8.5f)
                horizontalLineTo(6.8f)
                lineTo(4f, 14f)
                horizontalLineTo(13f)
                lineTo(10.2f, 8.5f)
                horizontalLineTo(12f)
                close()
                moveTo(8.5f, 14f)
                verticalLineTo(20f)
                // Small pine.
                moveTo(18f, 7f)
                lineTo(15.5f, 11f)
                horizontalLineTo(16.8f)
                lineTo(14.8f, 15.5f)
                horizontalLineTo(21.2f)
                lineTo(19.2f, 11f)
                horizontalLineTo(20.5f)
                close()
                moveTo(18f, 15.5f)
                verticalLineTo(20f)
                // Ground.
                moveTo(3f, 20f)
                horizontalLineTo(21f)
            }
        }
    }

    val OfflineMaps: ImageVector by lazy {
        icon("RovaNavOfflineMaps") {
            line {
                // Tri-fold map.
                moveTo(3f, 6f)
                lineTo(8.5f, 4f)
                lineTo(15.5f, 6f)
                lineTo(21f, 4f)
                verticalLineTo(18f)
                lineTo(15.5f, 20f)
                lineTo(8.5f, 18f)
                lineTo(3f, 20f)
                close()
                moveTo(8.5f, 4f)
                verticalLineTo(18f)
                moveTo(15.5f, 6f)
                verticalLineTo(20f)
                // Down arrow on the middle panel.
                moveTo(12f, 8.6f)
                verticalLineTo(14.6f)
                moveTo(9.9f, 12.5f)
                lineTo(12f, 14.6f)
                lineTo(14.1f, 12.5f)
            }
        }
    }
}

private inline fun icon(name: String, block: ImageVector.Builder.() -> Unit): ImageVector =
    ImageVector.Builder(name, 24.dp, 24.dp, 24f, 24f).apply(block).build()

private fun ImageVector.Builder.line(pathBuilder: PathBuilder.() -> Unit) {
    path(
        stroke = SolidColor(Color.Black),
        strokeLineWidth = 1.6f,
        strokeLineCap = StrokeCap.Round,
        strokeLineJoin = StrokeJoin.Round,
        pathBuilder = pathBuilder,
    )
}
