package com.rova.core.ui

import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.vector.PathParser
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import kotlin.random.Random

/** Cached paper fibres and contour paths. This decoration never enters geographic map layers. */
fun Modifier.atlasPaper(ink: Color) = drawWithCache {
    val random = Random(14)
    val fibres = List((size.width * size.height / 38).toInt().coerceAtMost(45000)) {
        Offset(random.nextFloat() * size.width, random.nextFloat() * size.height)
    }
    val contours = Path()
    val w = size.width
    for (i in -4..50) {
        val y = i * w * .05f
        val d = kotlin.math.sin(i * .45f) * w * .06f
        contours.moveTo(0f, y)
        contours.cubicTo(w * .34f, y - w * .31f + d, w * .32f, y + w * .25f + d, w * .61f, y)
        contours.cubicTo(w * .85f, y - w * .22f - d, w * .86f, y - w * .14f, w, y - w * .19f)
    }
    onDrawBehind {
        drawPoints(fibres, androidx.compose.ui.graphics.PointMode.Points, ink.copy(.037f), 1.1f)
        drawPath(contours, ink.copy(.075f), style = Stroke(.9f))
    }
}

private fun artwork(data: String) = PathParser().parsePathString(data).toPath()
private val face = artwork("M0 105 Q68 84 120 93 L160 79 183 63 197 65 226 37 235 37 251 18 259 19 273 4 290 19 298 20 314 37 323 34 341 49 360 46 V120 H0Z")
private val shade = artwork("M65 104 L171 79 197 65 184 80 215 69 250 34 241 52 265 28 273 4 280 32 299 53 281 46 310 80 324 57 334 65 360 46 V120 H65Z")
private val snow = artwork("M166 77 L183 63 195 66 178 69  L176 74Z M194 76 L226 37 234 38 225 46 220 57 214 55Z M227 52 L251 18 259 20 273 4 267 22 252 39 259 23 250 26 243 42 244 32Z M273 4 L291 20 298 20 312 35 295 26 300 37 284 19 288 32Z M312 44 L324 34 341 50 326 44 324 38Z")
private val ridge = artwork("M0 100 Q88 117 176 94 L207 86 222 75 243 77 259 65 255 73 278 62 296 67 308 57 320 62 340 49 360 54 V120 H0Z")
private val hill = artwork("M0 64 C68 25 87 78 155 86 S237 81 269 88 Q310 91 360 67 V120 H0Z")
private val shore = artwork("M0 86 Q45 55 101 80 T215 82 Q264 64 360 70 V120 H0Z")
private val wave = artwork("M0 87 Q80 68 149 91 T295 85 Q318 76 360 77 Q298 77 271 95 T141 96 Q50 73 0 95Z")
private val pine = artwork("M0 0 L-3 8 -1 7 -5 13 -2 12 -7 18 -3 17 -9 24 -5 23 -11 30 -1 28 -1 34 1 34 1 28 11 30 5 23 9 24 3 17 7 18 2 12 5 13 1 7 3 8Z")
private val palm = artwork("M0 36 Q-2 16 4 5 Q-5 4 -11 14 Q-10 4 1 3 Q-7 0 -16 5 Q-9 -4 3 1 Q-2 -6 -10 -6 Q0 -9 5 1 Q13 -8 21 -4 Q11 -3 8 2 Q19 0 22 10 Q14 3 7 5 Q14 8 13 18 Q10 9 5 6 Q0 18 3 36Z")
private val footerHill = artwork("M0 43 C68 65 88 116 173 83 S260 50 301 52 Q329 52 360 21 V120 H0Z")
private val foot = artwork("M6 31 C-1 22 5 11 16 10 C24 9 24 16 20 22 Q18 27 12 28 L8 34 Q6 39 2 38 C-2 36 0 30 4 29 L7 31 10 24 7 18 11 22 16 14 14 21 19 20 13 23Z")

@Composable
fun LeafPrint(modifier: Modifier, ink: Color = RovaTheme.colors.primary) {
    Canvas(modifier) {
        scale(size.width / 26f, size.height / 40f, Offset.Zero) {
            drawPath(foot, ink)
            val vein = Color(0xfffaf3e7)
            drawLine(vein, Offset(5f,34f), Offset(17f,14f), 1.2f)
            drawLine(vein, Offset(12f,22f), Offset(10f,16f), 1.1f)
            drawLine(vein, Offset(13f,20f), Offset(19f,18f), 1.1f)
            drawLine(vein, Offset(10f,26f), Offset(7f,21f), 1.1f)
            drawLine(vein, Offset(10f,26f), Offset(16f,24f), 1.1f)
            listOf(6f to 9f, 10f to 5f, 15f to 3f, 20f to 3f, 24f to 7f).forEachIndexed { i, p ->
                drawOval(ink, Offset(p.first - 1.5f, p.second - 2), androidx.compose.ui.geometry.Size(2.4f + .34f*i, 4f + .32f*i))
            }
        }
    }
}

@Composable
fun AtlasLandscape(modifier: Modifier, footer: Boolean = false, panorama: Boolean = false) {
    val coast = RovaTheme.visualTheme == VisualTheme.BEACH
    val dark = RovaTheme.colors.primaryStrong
    val sage = if (coast) Color(0xffe5b796) else Color(0xffabb986)
    val mid = if (coast) Color(0xffbd7454) else Color(0xff72906a)
    Canvas(modifier) {
        scale(size.width / 360, size.height / 120, Offset.Zero) {
            if (!footer) {
                fun mountains() {
                    drawPath(face, mid)
                    drawPath(shade, dark.copy(.64f))
                    drawPath(snow, Color(0xfff5ebcf))
                    drawPath(ridge, dark.copy(.78f))
                }
                if (coast) {
                    drawPath(shore, Color(0xff82bbb4))
                    drawPath(wave, Color(0xfffff6dd))
                } else {
                    mountains()
                    if (panorama) translate(360f) { scale(-.88f, .9f, Offset.Zero) { mountains() } }
                }
            }
            if (!coast || footer) drawPath(if (footer) footerHill else hill, sage)
            val trees = if (footer) listOf(225,238,246,290,303,312,323,337,345,357)
                else if (panorama) listOf(8,16,23,34,48,316,329,343,356) else listOf(12,22,29,41,53,62)
            trees.forEachIndexed { i, x ->
                if (!coast || (if (panorama) i == 1 || i == 7 else i % 3 == 0)) {
                    val k = if (coast) 1.4f else .68f + (i * 7 % 5) * .25f
                    val y = if (footer && x > 275) 74f else 106f
                    translate(x.toFloat(), y - 32*k) {
                        scale(k, k, Offset.Zero) { drawPath(if (coast) palm else pine, dark.copy(.85f)) }
                    }
                }
            }
            if (footer) translate(0f, 29f) { drawPath(footerHill, mid.copy(.65f)) }
        }
    }
}
