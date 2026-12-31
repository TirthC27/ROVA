package com.rova.feature.creator

import com.rova.feature.creator.art.Painter
import com.rova.feature.creator.art.plank
import com.rova.feature.creator.art.rememberMood
import com.rova.feature.creator.art.signSpecs
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.layout.onSizeChanged
import com.rova.feature.creator.art.painting
import kotlin.math.PI
import kotlin.math.atan
import kotlin.math.roundToInt
import androidx.compose.animation.*
import androidx.compose.animation.core.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.*
import androidx.compose.ui.window.Popup
import androidx.compose.ui.window.PopupPositionProvider
import androidx.compose.ui.window.PopupProperties
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme

/** Where each title is centred along its board. */
private val titleAt = floatArrayOf(246f, 552f, 376f)

@Composable
internal fun Scene.TrailSigns(threshold: String, active: Int, reveal: State<Float>, select: (Int) -> Unit) {
    val names = listOf(stringResource(R.string.creator_begin), stringResource(R.string.creator_introduce),
        stringResource(R.string.creator_reach))
    val hints = listOf(stringResource(R.string.creator_begin_hint), stringResource(R.string.creator_introduce_hint),
        stringResource(R.string.creator_threshold, threshold))
    val baseInk = if (alpine) Color(0xFF171D0D) else Color(0xFF301306)
    signSpecs.forEachIndexed { index, b ->
        val source = remember { MutableInteractionSource() }
        val pressed by source.collectIsPressedAsState()
        val ink by animateColorAsState(
            if (pressed) lerp(baseInk, Color.Black, .65f) else baseInk,
            tween(RovaTheme.motion.durationMillis(85)), label = "Sign press",
        )
        val press = pressScale(pressed)
        val title = names[index]
        val angle = -atan(b.slope) * 180f / PI.toFloat()
        // The board tilts, so its centre line depends on where along it we write.
        fun line(x: Float) = b.y + b.h / 2 + (b.x + b.w / 2 - x) * b.slope
        val y = line(b.x + b.w / 2)
        val label = titleAt[index]
        // The timber stays put; its lettering gives slightly under the finger.
        Box(Modifier.fillMaxSize().graphicsLayer {
            alpha = reveal.value
            scaleX = press.value
            scaleY = press.value
            transformOrigin = TransformOrigin((b.x + b.w / 2) / 891f, u(y) / this@TrailSigns.height)
        }) {
            @Composable
            fun write(text: String, x: Float, dy: Float, w: Int, size: Int) =
                Lettering(text, x.roundToInt(), (line(x) + dy).roundToInt(), w, size, ink, angle)
            write((index + 1).toString(), b.coin, -1f, if (index == 2) 38 else 29, if (index == 2) 60 else 47)
            if (index == 2) {
                write(title.substringBeforeLast(' '), label, -25f, 215, 46)
                write(title.substringAfterLast(' '), label, 23f, 215, 46)
            } else write(title, label, -2f, if (index == 0) 130 else 221, if (index == 0) 52 else 45)
        }
        val height = maxOf(48.dp, u(b.h))
        val centered = u(y) - height / 2
        val top = if (night) maxOf(centered, boardLampBottom(index)) else centered
        // Compose expands a short clickable to the minimum touch size where there is room.
        val available = if (night && !alpine) hangingLampTop(index) - top else height
        Box(Modifier.offset(u(b.x), top)
            .size(u(b.w), minOf(height, available))
            .clickable(source, indication = null, role = Role.Button) {
                select(if (active == index) -1 else index)
            }.semantics { contentDescription = "${index + 1}. $title" }) {
            Instruction(active == index, title, hints[index], width, index) { if (active == index) select(-1) }
        }
    }
}

@Composable
private fun pressScale(pressed: Boolean): State<Float> {
    val still = RovaTheme.motion.reducedMotion
    return animateFloatAsState(
        if (pressed && !still) .985f else 1f,
        if (still) snap() else spring(dampingRatio = .6f, stiffness = Spring.StiffnessMediumLow),
        label = "Press",
    )
}

private class BesideBoard(private val gap: Int, private val index: Int) : PopupPositionProvider {
    override fun calculatePosition(
        anchorBounds: IntRect, windowSize: IntSize, layoutDirection: LayoutDirection, popupContentSize: IntSize,
    ): IntOffset {
        val top = anchorBounds.top - gap - popupContentSize.height
        val bottom = anchorBounds.bottom + gap
        val left = if (index == 1) windowSize.width - gap - popupContentSize.width else anchorBounds.center.x - popupContentSize.width / 2
        val y = if ((index != 2 && top >= gap) || bottom + popupContentSize.height > windowSize.height - gap) top else bottom
        return IntOffset(
            left.coerceIn(gap, maxOf(gap, windowSize.width - popupContentSize.width - gap)),
            y.coerceIn(gap, maxOf(gap, windowSize.height - popupContentSize.height - gap)),
        )
    }
}

@Composable
private fun Instruction(shown: Boolean, title: String, message: String, width: Dp, index: Int, dismiss: () -> Unit) {
    val visible = remember { MutableTransitionState(false) }
    visible.targetState = shown
    if (!shown && !visible.currentState && visible.isIdle) return
    val colors = RovaTheme.colors
    val gap = with(LocalDensity.current) { 12.dp.roundToPx() }
    val duration = RovaTheme.motion.durationMillis(150)
    Popup(remember(gap, index) { BesideBoard(gap, index) }, onDismissRequest = dismiss,
        properties = PopupProperties(focusable = false, dismissOnClickOutside = true)) {
        AnimatedVisibility(visible, enter = fadeIn(tween(duration)), exit = fadeOut(tween(duration))) {
            Surface(Modifier.width(minOf(if (index == 1) 212.dp else 300.dp, width - 44.dp)).semantics { liveRegion = LiveRegionMode.Polite },
                shape = RoundedCornerShape(18.dp), shadowElevation = 5.dp, color = colors.surfaceCard) {
                Row(Modifier.verticalScroll(rememberScrollState()).padding(start = 16.dp, top = 4.dp, end = 2.dp, bottom = 8.dp)) {
                    Column(Modifier.weight(1f).padding(top = 9.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(title, style = MaterialTheme.typography.titleSmall, color = colors.textAccent)
                        Text(message, style = MaterialTheme.typography.bodyMedium, color = colors.textPrimary)
                    }
                    IconButton(onClick = dismiss) {
                        Icon(Icons.Default.Close, stringResource(R.string.creator_close), tint = colors.textPrimary)
                    }
                }
            }
        }
    }
}

@Composable
internal fun WoodenApply(enabled: Boolean, apply: () -> Unit) {
    val mood = rememberMood()
    val source = remember { MutableInteractionSource() }
    val pressed by source.collectIsPressedAsState()
    val scale by pressScale(pressed)
    val cream = if (mood.night) RovaTheme.colors.textPrimary else Color(0xFFFFF6E0)
    // Stained dark enough for the label in every theme; grain only lightens it slightly.
    val stain = when {
        !enabled -> 0xFF4E4A42.toInt() to 0xFF6B665C.toInt()
        mood.alpine -> 0xFF3F5320.toInt() to 0xFF687C38.toInt()
        else -> 0xFF8E3718.toInt() to 0xFFB9592F.toInt()
    }
    var size by remember { mutableStateOf(IntSize.Zero) }
    val density = LocalDensity.current.density
    val timber by produceState<ImageBitmap?>(null, size, stain, mood) {
        if (size.width > 0) value = painting {
            Painter(size.width / density, size.height / density, density, mood).apply { plank(stain.first, stain.second) }.bitmap.asImageBitmap()
        }
    }
    Row(Modifier.graphicsLayer {
        scaleX = scale
        scaleY = scale
    }.widthIn(min = 214.dp).heightIn(min = 58.dp).onSizeChanged { size = it }.drawBehind {
        timber?.let { drawImage(it) } ?: drawPath(Path().apply {
            // The same outline in plain colour for the moment before the timber is ready.
            val h = this@drawBehind.size.height * .93f; val w = this@drawBehind.size.width; val r = 5.dp.toPx()
            moveTo(r, h * .04f); lineTo(w - 22.dp.toPx(), h * .04f); lineTo(w - r, h / 2); lineTo(w - 22.dp.toPx(), h); lineTo(r, h); close()
        }, Color(stain.first))
    }.clickable(source, indication = null, enabled = enabled, role = Role.Button, onClick = apply)
        .padding(start = 38.dp, end = 24.dp, top = 8.dp, bottom = 13.dp),
        horizontalArrangement = Arrangement.spacedBy(14.dp, Alignment.CenterHorizontally),
        verticalAlignment = Alignment.CenterVertically) {
        Text(stringResource(R.string.creator_apply), color = cream, fontSize = 19.sp,
            fontWeight = androidx.compose.ui.text.font.FontWeight.Bold, modifier = Modifier.weight(1f, fill = false))
        Icon(Icons.AutoMirrored.Filled.ArrowForward, null, tint = cream, modifier = Modifier.size(23.dp))
    }
}
