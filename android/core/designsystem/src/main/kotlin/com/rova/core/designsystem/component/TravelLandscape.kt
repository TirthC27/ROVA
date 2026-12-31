package com.rova.core.designsystem.component

import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.*
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import kotlin.math.*

private fun polygon(vararg points: Int) = Path().apply {
    moveTo(points[0].toFloat(), points[1].toFloat())
    for (i in 2 until points.size step 2) lineTo(points[i].toFloat(), points[i+1].toFloat())
    close()
}

@Composable
fun TravelLandscape(modifier: Modifier, flight: Boolean = false) {
    val mountain = RovaTheme.visualTheme == VisualTheme.MOUNTAIN
    val c = RovaTheme.colors
    val forest = if (mountain) Color(0xff598b73) else Color(0xff51958b)
    val ink = if (c.isDark) Color(0xff92b7a2) else Color(0xff225952)
    Canvas(modifier) {
        val scale = min(size.width / 240, size.height / 100)
        translate(size.width - 240 * scale, 0f) {
            scale(scale, scale, Offset.Zero) {
                val sun = Offset(167f, 42f)
                drawCircle(Brush.radialGradient(listOf(c.primary.copy(.32f), Color.Transparent), sun, 58f), 58f, sun)
                drawCircle(if (mountain) c.primary.copy(.55f) else Color(0xffed995c), 20f, sun)
                repeat(9) { i ->
                    val y = 20f + i * 4
                    drawPath(Path().apply {
                        moveTo(74f, y + 40)
                        cubicTo(130f, y + 38, 112f, y, 158f, y + 8)
                        cubicTo(210f, y + 18, 202f, y - 20, 248f, y - 6)
                    }, c.primary.copy(.25f), style = Stroke(.6f))
                }
                if (mountain) {
                    drawPath(polygon(40,84,109,41,127,49,154,24,179,51,216,27,251,56,249,86), forest.copy(.52f))
                    drawPath(polygon(128,48,154,24,171,42,154,35,149,41,146,36), Color.White.copy(.7f))
                    drawPath(polygon(79,88,127,57,171,68,223,42,250,59,248,90), forest.copy(.84f))
                    repeat(27) { i ->
                        val x = 88f + 6*i
                        val h = 10f + i%5*3 + i*i*.05f
                        translate(x, 90f - h) {
                            drawLine(ink, Offset.Zero, Offset(0f,h), 1f)
                            repeat(4) { j ->
                                val y = h * j * .17f
                                val d = h * (.1f + .035f * j)
                                drawPath(Path().apply {
                                    moveTo(0f,y); lineTo(d,y+h*.33f); lineTo(-d,y+h*.33f); close()
                                }, ink.copy(.8f))
                            }
                        }
                    }
                } else {
                    drawPath(polygon(52,68,92,60,115,49,132,54,147,65,194,61,246,42,244,76), forest.copy(.67f))
                    drawPath(polygon(27,93,95,65,240,64,240,97), forest.copy(.37f))
                    repeat(17) { i ->
                        val x = 70f + (i*43)%130
                        val y = 66f + i*1.45f
                        drawPath(Path().apply {
                            moveTo(x,y); quadraticBezierTo(x + 11,y-3,x+29,y)
                        }, Color.White.copy(.7f), style = Stroke(.9f))
                    }
                    drawPath(polygon(117,95,181,81,207,69,240,68,240,97), c.primary.copy(.8f))
                    for ((x,h) in listOf(201f to 46f, 224f to 62f)) {
                        val y = 81f-h
                        drawPath(Path().apply {
                            moveTo(x+12,83f); quadraticBezierTo(x+2,62f,x,y)
                        }, ink, style = Stroke(3f))
                        repeat(9) { i ->
                            rotate(36f*i-135, Offset(x,y)) {
                                drawPath(Path().apply {
                                    moveTo(x,y); quadraticBezierTo(x+18,y-16,x+31,y+4)
                                    quadraticBezierTo(x+18,y-5,x,y)
                                }, ink.copy(.93f))
                            }
                        }
                    }
                }
                if (flight) {
                    drawPath(Path().apply {
                        moveTo(-100f,76f); cubicTo(-32f,86f,67f,0f,28f,33f)
                        cubicTo(-6f,68f,57f,50f,74f,36f)
                    }, c.primary, style = Stroke(1.4f, pathEffect = PathEffect.dashPathEffect(floatArrayOf(4f,4f))))
                    drawPath(polygon(73,28,121,9,97,44,91,32), c.primary)
                    drawPath(polygon(85,31,121,9,91,32,85,41), c.primaryStrong)
                }
            }
        }
        val base = if (flight) c.surfaceCard else c.background
        drawRect(Brush.verticalGradient(.76f to Color.Transparent, 1f to base))
        if (!flight) drawRect(Brush.horizontalGradient(.44f to base, .82f to Color.Transparent))
    }
}

@Composable
fun FoldedMap(modifier: Modifier) {
    val c = RovaTheme.colors
    Canvas(modifier) {
        val u = size.minDimension / 120
        translate((size.width - u*120)/2, (size.height - u*120)/2) {
            scale(u,u,Offset.Zero) {
                val paper = polygon(6,47,42,31,75,44,106,31,116,90,77,105,41,93,1,108)
                clipPath(paper) {
                    drawPath(paper, c.accentMuted)
                    drawPath(polygon(2,29,27,30,66,78,33,108,0,115), Color(0xff86ad91))
                    drawPath(polygon(52,106,105,42,124,55,115,110), Color(0xff70b5be))
                    repeat(16) { i ->
                        val y = 22f + i*4
                        drawPath(Path().apply {
                            moveTo(0f,y); cubicTo(32f,y+25,49f,y-32,120f,y+5)
                        }, c.textPrimary.copy(.22f), style = Stroke(.6f))
                    }
                    drawPath(polygon(42,31,75,44,77,105,41,93), Color.Black.copy(.14f))
                    drawPath(Path().apply {
                        moveTo(17f,91f); cubicTo(21f,50f,51f,99f,78f,57f)
                    }, c.textPrimary, style = Stroke(2f, pathEffect = PathEffect.dashPathEffect(floatArrayOf(4f,3f))))
                }
                drawCircle(c.primaryStrong, 5f, Offset(17f,91f))
                drawPath(Path().apply {
                    moveTo(78f,62f); cubicTo(69f,52f,55f,37f,55f,26f)
                    cubicTo(55f,-4f,101f,-4f,101f,26f)
                    cubicTo(101f,37f,87f,52f,78f,62f)
                }, c.primaryStrong)
                drawCircle(c.surfaceCard, 9f, Offset(78f,26f))
            }
        }
    }
}
