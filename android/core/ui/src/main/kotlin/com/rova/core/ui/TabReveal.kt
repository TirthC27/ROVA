package com.rova.core.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme

private val Arrival = compositionLocalOf<State<Float>?> { null }

/**
 * Timing of the tab reveal: elements start [STAGGER_MILLIS] apart, each settles in [ELEMENT_MILLIS],
 * and orders above [MAX_ORDER] share the last slot, so the whole reveal ends at [TIMELINE_MILLIS].
 */
internal object TabRevealTiming {
    const val STAGGER_MILLIS = 24
    const val ELEMENT_MILLIS = 150
    const val MAX_ORDER = 4
    const val TIMELINE_MILLIS = MAX_ORDER * STAGGER_MILLIS + ELEMENT_MILLIS
    /** Content is already this visible on the first frame after the tap. */
    const val START_ALPHA = 0.4f
    /** Linear progress (0..1) of the element at [order] when the timeline is at [timeline] (0..1). */
    fun progress(timeline: Float, order: Int): Float =
        ((timeline * TIMELINE_MILLIS - order.coerceIn(0, MAX_ORDER) * STAGGER_MILLIS) / ELEMENT_MILLIS).coerceIn(0f, 1f)
    fun alpha(visible: Float): Float = START_ALPHA + (1f - START_ALPHA) * visible
    /** No reveal on the first composition or with reduced motion (system animator scale 0): content shows at once. */
    fun enabled(selection: Int, reducedMotion: Boolean): Boolean = selection > 0 && !reducedMotion
}

/**
 * One short timeline per actual tab selection. Lazy items arriving later are already settled.
 * A new [selection] starts a fresh timeline and the running one is cancelled, so rapid switching never queues.
 */
@Composable
fun TabReveal(selection: Int, content: @Composable () -> Unit) {
    val enabled = TabRevealTiming.enabled(selection, RovaTheme.motion.reducedMotion)
    val progress = remember(selection, enabled) { if (enabled) Animatable(0f) else null }
    LaunchedEffect(progress) {
        progress?.animateTo(1f, tween(TabRevealTiming.TIMELINE_MILLIS, easing = LinearEasing))
    }
    CompositionLocalProvider(Arrival provides progress?.asState(), content = content)
}

/** A small staggered rise from alternate sides. No screen transforms or layout changes. */
@Composable
fun Modifier.tabReveal(order: Int): Modifier {
    val time = Arrival.current ?: return this
    return graphicsLayer {
        val visible = FastOutSlowInEasing.transform(TabRevealTiming.progress(time.value, order))
        alpha = TabRevealTiming.alpha(visible)
        translationX = (1f - visible) * (if (order % 2 == 0) -4 else 4).dp.toPx()
        translationY = (1f - visible) * (7 + order).dp.toPx()
    }
}
