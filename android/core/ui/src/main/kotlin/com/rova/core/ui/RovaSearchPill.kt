package com.rova.core.ui

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.*
import androidx.compose.ui.unit.sp
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Close
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme

// Fixed shapes in the pill's 920 x 144 design space, built once instead of on every draw.
private val pillFrame by lazy {
    Path().apply {
        moveTo(52f, 140f)
        cubicTo(-13f, 140f, -14f, 55f, 52f, 50f)
        cubicTo(302f, 29f, 465f, 123f, 674f, 53f)
        lineTo(699f, 59f); lineTo(744f, 40f); lineTo(791f, 10f)
        lineTo(842f, 47f); lineTo(871f, 52f)
        cubicTo(934f, 63f, 925f, 140f, 868f, 140f)
        close()
    }
}
private val pillSummit by lazy {
    Path().apply {
        moveTo(625f, 68f); lineTo(674f, 52f); lineTo(700f, 57f); lineTo(755f, 32f)
        lineTo(791f, 9f); lineTo(844f, 48f); lineTo(810f, 27f); lineTo(792f, 12f)
        lineTo(785f, 27f); lineTo(804f, 49f); lineTo(781f, 34f); lineTo(768f, 52f)
        lineTo(769f, 45f); lineTo(726f, 70f); lineTo(753f, 44f); lineTo(675f, 73f)
        lineTo(695f, 60f); lineTo(674f, 55f); close()
    }
}
private val pillContours by lazy {
    List(3) { i ->
        val x = 270f + i * 125
        Path().apply {
            moveTo(x, 137f)
            cubicTo(x + 160, 89f, 557f + i * 70, 138f, 666f + i * 74, 69f + i * 17)
        }
    }
}
private val pillSwift by lazy {
    Path().apply {
        moveTo(-13f, -4f); quadraticTo(-4f, -5f, 0f, 1f)
        quadraticTo(4f, -8f, 12f, -9f); quadraticTo(4f, -5f, 0f, 5f)
        quadraticTo(-6f, -3f, -13f, -4f)
    }
}

@Composable
fun RovaSearchPill(
    text: String,
    onClick: (() -> Unit)? = null,
    query: String = "",
    onQueryChange: ((String) -> Unit)? = null,
    clearLabel: String = "Clear search",
) {
    val c = RovaTheme.colors
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        val compact = maxWidth < 300.dp
        val frame = Modifier.fillMaxWidth()
            .padding(horizontal = if (compact) 0.dp else maxWidth * .045f)
            .height((maxWidth * .146f).coerceIn(48.dp, 72.dp))
        val style = RovaTheme.typography.bodySmall.copy(
            fontSize = if (compact) 12.sp else 15.sp, color = c.textPrimary)
        val decoration: @Composable (@Composable () -> Unit) -> Unit = { input ->
            Box(Modifier.fillMaxSize()) {
                Canvas(Modifier.matchParentSize()) {
                    val sx = size.width / 920f
                    val sy = size.height / 144f
                    drawCircle(c.primaryStrong, minOf(32 * sx, 32 * sy), androidx.compose.ui.geometry.Offset(750 * sx, 35 * sy))
                    scale(sx, sy, pivot = androidx.compose.ui.geometry.Offset.Zero) {
                        drawPath(pillFrame, c.surfaceCard)
                        drawPath(pillFrame, c.primary.copy(.78f), style = Stroke(2.6f))
                        drawPath(pillSummit, if (c.isDark) c.textPrimary else c.primaryStrong)
                        pillContours.forEach {
                            drawPath(it, c.primary.copy(if (query.isEmpty()) .45f else .14f), style = Stroke(1.25f))
                        }
                        // A pair of migrating swifts in the saddle.
                        repeat(2) { i ->
                            translate(540f + i * 30, 57f - i * 16) { drawPath(pillSwift, c.primaryStrong.copy(.76f)) }
                        }
                    }
                }
                Row(Modifier.fillMaxWidth().fillMaxHeight(.68f).align(Alignment.BottomCenter)
                    .padding(start = if (compact) 11.dp else 18.dp, end = 8.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.weight(1f).padding(end = 12.dp), contentAlignment = Alignment.CenterStart) {
                        if (query.isEmpty()) Text(text, style = style, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        input()
                    }
                    if (onQueryChange != null && query.isNotEmpty()) {
                        IconButton(onClick = { onQueryChange("") }, modifier = Modifier.size(36.dp)) {
                            Icon(Icons.Outlined.Close, clearLabel, tint = c.textPrimary)
                        }
                    } else Box(Modifier.size(36.dp), contentAlignment = Alignment.Center) {
                        Icon(Icons.Outlined.Search, null, tint = c.textPrimary, modifier = Modifier.size(21.dp))
                    }
                }
            }
        }
        if (onQueryChange == null) {
            Box(frame.clickable(indication = null, interactionSource = null, onClick = requireNotNull(onClick))) {
                decoration {}
            }
        } else {
            BasicTextField(query, onValueChange = onQueryChange,
                modifier = frame.semantics { contentDescription = text },
                singleLine = true, cursorBrush = SolidColor(c.primary),
                textStyle = style, decorationBox = decoration)
        }
    }
}
