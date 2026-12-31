package com.rova.feature.quietnearby

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.*
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme

@Composable
internal fun HeaderContours() {
    val copper = RovaTheme.colors.primary
    Canvas(Modifier.fillMaxWidth().height(76.dp)) {
        val ink = Brush.horizontalGradient(.53f to Color.Transparent, .82f to copper.copy(.46f), 1f to copper.copy(.07f))
        repeat(5) { i ->
            val h = size.height
            val w = size.width
            drawPath(Path().apply {
                moveTo(w * .51f, h * (.59f + i * .043f))
                cubicTo(w * .66f, h * .89f, w * .69f, h * (.23f + i * .13f), w * .74f, h * (.39f + i * .074f))
                cubicTo(w * .80f, h * (.48f + i * .088f), w * .79f, h * (.06f + i * .17f), w * .85f, h * (.20f + i * .138f))
                cubicTo(w * .92f, h * (.37f + i * .12f), w * .93f, h * (-.05f + i * .18f), w, h * (.08f + i * .18f))
            }, ink, style = Stroke(.48.dp.toPx()))
        }
    }
}
