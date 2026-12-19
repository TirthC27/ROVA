package com.rova.core.designsystem.component

import android.graphics.Canvas
import android.graphics.DashPathEffect
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PathMeasure
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.nativeCanvas
import com.rova.core.designsystem.theme.RovaTheme
import kotlin.math.sin

enum class TravelScene { QUIET, DISCOVERY, OFFLINE, BEACH, MOUNTAIN, NAME, PERMISSIONS }

@Composable
fun TravelIllustration(scene: TravelScene, modifier: Modifier = Modifier) {
    val page = scene in setOf(TravelScene.QUIET, TravelScene.DISCOVERY, TravelScene.OFFLINE)
    val clock = if (page && !RovaTheme.motion.reducedMotion) {
        rememberInfiniteTransition(label = "journey").animateFloat(
            0f, 1f, infiniteRepeatable(tween(3800, easing = LinearEasing)), label = "route",
        )
    } else null
    val artwork = remember { TravelDrawing() }
    Canvas(modifier) {
        val canvas = drawContext.canvas.nativeCanvas
        val scale = if (page) minOf(size.width / 320, size.height / 440) else maxOf(size.width / 320, size.height / 144)
        canvas.save()
        canvas.clipRect(0f, 0f, size.width, size.height)
        canvas.translate(size.width / 2, size.height / 2)
        canvas.scale(scale, scale)
        canvas.translate(-160f, if (page) -220f else -72f)
        artwork.draw(canvas, scene, clock?.value ?: 0.85f)
        canvas.restore()
    }
}

private class TravelDrawing {
    private val ink = 0xFF432719.toInt()
    private val sand = 0xFFF8E5C8.toInt()
    private val coral = 0xFFB55735.toInt()
    private val leaf = 0xFF889358.toInt()
    private val pine = 0xFF425F46.toInt()
    private val water = 0xFF80ABA7.toInt()
    private val paper = 0xFFFFF5E6.toInt()
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        strokeJoin = Paint.Join.ROUND
        strokeCap = Paint.Cap.ROUND
    }
    private val dots = DashPathEffect(floatArrayOf(1f, 7f), 0f)

    private fun Canvas.shape(color: Int, border: Boolean = true, block: Path.() -> Unit) {
        val path = Path().apply(block)
        paint.color = color
        paint.style = Paint.Style.FILL
        drawPath(path, paint)
        if (border) line(path, ink, 1.7f)
    }

    private fun Canvas.line(path: Path, color: Int, width: Float, dotted: Boolean = false) {
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = width
        paint.pathEffect = if (dotted) dots else null
        paint.color = color
        drawPath(path, paint)
        paint.pathEffect = null
    }

    private fun Canvas.disc(x: Float, y: Float, radius: Float, color: Int, border: Boolean = false) =
        shape(color, border) { addCircle(x, y, radius, Path.Direction.CW) }

    private fun Canvas.pin(x: Float, y: Float) {
        shape(coral, false) {
            moveTo(x, y)
            cubicTo(x - 7, y - 10, x - 24, y - 29, x, y - 33)
            cubicTo(x + 24, y - 29, x + 7, y - 10, x, y)
        }
        disc(x, y - 21, 5f, paper)
    }

    private fun Canvas.palm(x: Float, y: Float, scale: Float) {
        save()
        translate(x, y)
        scale(scale, scale)
        shape(ink, false) { moveTo(-5f, 0f); quadTo(-10f, -55f, 10f, -101f); quadTo(0f, -44f, 5f, 0f) }
        translate(10f, -98f)
        for (angle in listOf(-152f, -120f, -36f, 4f, 40f, 155f)) {
            save()
            rotate(angle)
            shape(if (angle > 0) pine else leaf, false) {
                moveTo(0f, 0f); quadTo(35f, -26f, 69f, 14f); quadTo(42f, 0f, 0f, 0f)
            }
            restore()
        }
        restore()
    }

    private fun Canvas.coast(phase: Float) {
        drawColor(sand)
        disc(210f, 46f, 29f, 0xFFF6A263.toInt())
        shape(leaf, false) { moveTo(0f, 65f); quadTo(116f, 22f, 173f, 64f); quadTo(240f, 47f, 320f, 61f) }
        shape(water, false) {
            moveTo(0f, 62f); lineTo(320f, 60f); lineTo(320f, 145f)
            cubicTo(174f, 92f, 0f, 117f, 102f, 62f)
        }
        repeat(4) {
            val h = 65f + it * 7f + sin(phase * 6.28f) * 2
            line(Path().apply { moveTo(310f, h + it * 7); quadTo(53f, h + 6, 105f, h) }, paper, 1.4f)
        }
        palm(31f, 137f, 1.08f)
        palm(62f, 108f, 0.65f)
    }

    private fun Canvas.mountains() {
        drawColor(0xFFBEDDE0.toInt())
        shape(water, false) {
            moveTo(0f, 99f); lineTo(65f, 38f); lineTo(101f, 66f); lineTo(181f, 6f)
            lineTo(232f, 55f); lineTo(274f, 22f); lineTo(320f, 68f); lineTo(320f, 144f); lineTo(0f, 144f)
        }
        shape(paper, false) {
            moveTo(122f, 51f); lineTo(181f, 6f); lineTo(220f, 44f); lineTo(186f, 27f)
            lineTo(177f, 42f); lineTo(162f, 33f)
        }
        shape(leaf, false) {
            moveTo(0f, 71f); quadTo(176f, 153f, 320f, 59f); lineTo(320f, 144f); lineTo(0f, 144f)
        }
        repeat(18) {
            val x = if (it % 2 == 0) it * 6f else 320f - it * 5f
            val h = 114f - it * 5
            shape(pine, false) {
                moveTo(x, 122f - h); lineTo(x + h / 5, 135f); lineTo(x - h / 5, 135f)
            }
        }
        shape(0xFFBBC873.toInt(), false) { moveTo(0f, 109f); quadTo(165f, 152f, 320f, 100f); lineTo(320f, 144f); lineTo(0f, 144f) }
    }

    private fun Canvas.island(x: Float, y: Float, r: Float, kind: Int, phase: Float) {
        save()
        translate(x, y)
        scale(r / 100, r / 100)
        val mask = Path().apply { addCircle(0f, 0f, 100f, Path.Direction.CW) }
        save()
        clipPath(mask)
        drawColor(sand)
        if (kind == 0) {
            shape(water, false) { moveTo(68f, -110f); cubicTo(-11f, -29f, 90f, 42f, -39f, 107f); lineTo(110f, 110f); lineTo(110f, -110f) }
            for ((a, b) in listOf(-25f to -55f, -68f to -13f, -24f to 39f)) {
                repeat(8) {
                    save()
                    translate(a, b)
                    rotate(it * 45f)
                    shape(if (it % 2 == 0) coral else paper) { moveTo(0f, 0f); lineTo(25f, 0f); lineTo(17.68f, 17.68f); close() }
                    restore()
                }
            }
            repeat(25) {
                val a = (it * 47 % 105 - 75).toFloat()
                val b = (it * 59 % 161 - 79).toFloat()
                if (a > 0 || b > 65 || b in -26f..6f && a > -42) {
                    disc(a, b, 2.6f, ink)
                    line(Path().apply { moveTo(a, b + 4); lineTo(a, b + 11) }, coral, 4f)
                }
            }
        } else if (kind == 2) {
            repeat(9) { disc(-98f + it * 24, -37f + it % 3 * 10, 39f, leaf, true) }
            shape(water) { moveTo(-40f, -45f); quadTo(4f, -40f, -12f, 44f); lineTo(46f, 46f); quadTo(36f, -52f, 0f, -45f) }
            repeat(6) { disc(-46f + it * 17, 44f, 14f, paper, true) }
        } else if (kind == 3) {
            repeat(4) { disc(-95f + it * 48, 0f, 38f, leaf, true) }
            shape(sand) { addRect(-45f, -20f, 75f, 75f, Path.Direction.CW) }
            repeat(6) {
                val a = -63f + it * 23
                shape(if (it % 2 == 0) coral else paper) {
                    moveTo(a + 20, -52f); lineTo(a + 43, -52f); lineTo(a + 23, -7f); quadTo(a + 11, 11f, a, -7f); close()
                }
                disc(a + 12, 33f, 10f, if (it % 2 == 0) leaf else coral, true)
            }
        } else {
            translate(-151f, -80f)
            scale(1.35f, 1.35f)
            coast(phase)
            if (kind == 1) {
                line(Path().apply { moveTo(90f, 114f); lineTo(63f, 57f) }, ink, 3f)
                shape(coral) { moveTo(21f, 80f); quadTo(23f, 20f, 104f, 49f); close() }
                disc(99f, 102f, 9f, coral, true)
                disc(97f, 91f, 10f, sand, true)
            }
        }
        restore()
        line(mask, ink, 2.2f)
        restore()
    }

    fun draw(canvas: Canvas, scene: TravelScene, phase: Float) = with(canvas) {
        val route = Path()
        when (scene) {
            TravelScene.BEACH -> coast(phase)
            TravelScene.MOUNTAIN -> mountains()
            TravelScene.NAME, TravelScene.PERMISSIONS -> {
                save()
                translate(177f, 10f)
                scale(0.62f, 0.62f)
                palm(0f, 90f, 0.65f)
                disc(80f, 55f, 22f, coral)
                restore()
                route.moveTo(31f, 91f)
                route.cubicTo(92f, 1f, 141f, 150f, 280f, 70f)
                line(route, ink, 1.5f, true)
                if (scene == TravelScene.NAME) {
                    pin(33f, 88f)
                    rotate(-13f, 149f, 86f)
                    shape(sand) { addRoundRect(83f, 61f, 194f, 117f, 10f, 10f, Path.Direction.CW) }
                    disc(184f, 89f, 5f, coral)
                    line(Path().apply { moveTo(184f, 89f); cubicTo(257f, 46f, 251f, 122f, 184f, 89f) }, coral, 3f)
                } else pin(280f, 70f)
            }
            TravelScene.QUIET -> {
                route.moveTo(189f, 80f)
                route.cubicTo(430f, 115f, 231f, 171f, 141f, 211f)
                route.cubicTo(-44f, 260f, -12f, 353f, 125f, 357f)
                line(route, ink, 3f, true)
                island(105f, 109f, 100f, 0, phase)
                island(206f, 325f, 107f, 1, phase)
            }
            TravelScene.DISCOVERY -> {
                route.moveTo(80f, 108f)
                route.cubicTo(-80f, 225f, 250f, 217f, 218f, 325f)
                line(route, ink, 3f, true)
                island(104f, 94f, 89f, 2, phase)
                island(237f, 224f, 78f, 3, phase)
                island(113f, 347f, 89f, 4, phase)
            }
            TravelScene.OFFLINE -> {
                repeat(3) {
                    val r = 19f + it * 12
                    paint.style = Paint.Style.STROKE
                    paint.strokeWidth = 5f
                    paint.color = ink
                    drawArc(160f - r, 75f - r, 160f + r, 75f + r, 220f, 100f, false, paint)
                }
                line(Path().apply { moveTo(130f, 83f); lineTo(190f, 17f) }, ink, 5f)
                val fold = Path().apply {
                    moveTo(4f, 406f); lineTo(32f, 250f); lineTo(116f, 163f); lineTo(145f, 186f)
                    lineTo(206f, 108f); lineTo(288f, 185f); lineTo(316f, 401f); lineTo(212f, 375f)
                    lineTo(155f, 427f); lineTo(82f, 383f); close()
                }
                save()
                clipPath(fold)
                translate(0f, 107f)
                scale(1f, 2.23f)
                mountains()
                restore()
                line(fold, ink, 3f)
                route.moveTo(81f, 380f)
                route.cubicTo(190f, 334f, 50f, 320f, 211f, 260f)
                route.cubicTo(297f, 209f, 123f, 242f, 235f, 143f)
                line(route, paper, 16f)
                line(route, coral, 3f, true)
            }
        }
        if (scene == TravelScene.QUIET || scene == TravelScene.DISCOVERY || scene == TravelScene.OFFLINE) {
            val measure = PathMeasure(route, false)
            val pos = FloatArray(2)
            val t = if (scene == TravelScene.OFFLINE) phase else 0.5f + 0.4f * sin(phase * 6.28f)
            measure.getPosTan(t * measure.length, pos, null)
            pin(pos[0], pos[1])
        }
    }
}
