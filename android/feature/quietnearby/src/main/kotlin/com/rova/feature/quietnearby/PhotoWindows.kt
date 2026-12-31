package com.rova.feature.quietnearby

import androidx.compose.animation.core.animate
import androidx.compose.animation.core.spring
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme
import kotlinx.coroutines.launch
import kotlin.math.*

/** Position is measured in card pitches. Only crossing an integer changes the composed set. */
@Composable
internal fun <T> PhotoWindows(
    items: List<T>, slots: Int, id: (T) -> String, name: (T) -> String,
    onOpen: (String) -> Unit, content: @Composable (T, () -> Float) -> Unit,
) {
    val limit = (items.size - slots).coerceAtLeast(0)
    val reduced = RovaTheme.motion.reducedMotion
    val scope = rememberCoroutineScope()
    val colors = RovaTheme.colors
    val shape = RoundedCornerShape(12.dp)
    var position by rememberSaveable(items.firstOrNull()?.let(id), limit) { mutableFloatStateOf(0f) }
    val first by remember(items.firstOrNull()?.let(id), limit) { derivedStateOf { position.toInt() } }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val height = maxHeight
        val gap = 6.dp
        val width = (maxWidth - gap * (slots - 1)) / slots
        val pitch = with(androidx.compose.ui.platform.LocalDensity.current) { (width + gap).toPx() }
        val scroll = rememberScrollableState { delta ->
            val old = position
            position = (old + delta / pitch).coerceIn(0f, limit.toFloat())
            (position - old) * pitch
        }
        val settle = remember(pitch, limit, reduced) {
            object : FlingBehavior {
                override suspend fun ScrollScope.performFling(initialVelocity: Float): Float {
                    val speed = initialVelocity / pitch
                    val target = (position + (speed * .14f).coerceIn(-1.8f, 1.8f))
                        .roundToInt().coerceIn(0, limit).toFloat()
                    if (reduced) scrollBy((target - position) * pitch)
                    else animate(position, target, settleVelocity(speed, target - position),
                        spring(dampingRatio = 1f, stiffness = SETTLE_STIFFNESS)) { x, _ ->
                        scrollBy((x - position) * pitch)
                    }
                    return 0f
                }
            }
        }
        Layout(
            modifier = Modifier.fillMaxSize()
                .scrollable(scroll, Orientation.Horizontal, reverseDirection = true, flingBehavior = settle)
                .semantics {
                    collectionInfo = CollectionInfo(1, items.size)
                    horizontalScrollAxisRange = ScrollAxisRange({ position }, { limit.toFloat() })
                    scrollBy { x, _ ->
                        val next = (position.roundToInt() + x.sign.toInt()).coerceIn(0, limit)
                        if (next.toFloat() == position) false else {
                            scope.launch { scroll.scroll { scrollBy((next - position) * pitch) } }
                            true
                        }
                    }
                },
            content = {
                for (i in first until min(items.size, first + slots + 1)) {
                    val item = items[i]
                    key(id(item)) {
                        val end = i == first + slots
                        Box(Modifier.clip(shape).background(colors.surfaceCard)
                            .border(1.dp, colors.primaryStrong.copy(alpha = .58f), shape)
                            .clickable { onOpen(id(item)) }
                            .semantics { contentDescription = name(item) }) {
                            // The inner layout stays at full width, even in a one-pixel window.
                            Box(Modifier.wrapContentSize(if (end) Alignment.CenterEnd else Alignment.CenterStart,
                                unbounded = true).width(width).height(height)) {
                                content(item) {
                                    val fraction = (position - first).coerceIn(0f, 1f)
                                    val visible = when {
                                        end -> fraction
                                        i == first -> 1f - fraction
                                        else -> 1f
                                    }
                                    ((visible - .25f) / .45f).coerceIn(0f, 1f)
                                }
                            }
                        }
                    }
                }
            },
        ) { children, constraints ->
            val w = width.toPx()
            val g = gap.toPx()
            val p = (position - first).coerceIn(0f, 1f)
            val h = constraints.maxHeight
            // The next card has no width at rest. It is still measured, so its photo is loaded before a swipe.
            val windows = children.mapIndexed { i, child ->
                val left = windowLeft(i, slots, w, g, p, constraints.maxWidth)
                val right = windowRight(i, slots, w, g, p, constraints.maxWidth)
                Triple(left, right > left, child.measure(Constraints.fixed((right - left).coerceAtLeast(0), h)))
            }
            layout(constraints.maxWidth, h) {
                windows.forEach { (x, visible, placeable) -> if (visible) placeable.place(x, 0) }
            }
        }
    }
}

private const val SETTLE_STIFFNESS = 340f

/**
 * The finger's speed carried into the settle spring, so the row does not stop dead on release.
 * A critically damped spring passes its target only when it starts faster than sqrt(stiffness)
 * times the distance, so the speed is capped there: no bounce.
 */
internal fun settleVelocity(speed: Float, distance: Float): Float {
    val cap = sqrt(SETTLE_STIFFNESS) * distance
    return speed.coerceIn(min(0f, cap), max(0f, cap))
}

// Both edges stay pinned. The two fractional gaps add up to a single full gap.
internal fun windowLeft(i: Int, slots: Int, w: Float, gap: Float, p: Float, total: Int): Int =
    when (i) {
        0 -> 0
        slots -> total - (w * p).roundToInt()
        else -> ((w + gap) * (i - p)).roundToInt()
    }

internal fun windowRight(i: Int, slots: Int, w: Float, gap: Float, p: Float, total: Int): Int =
    when (i) {
        0 -> w.roundToInt() - (w * p).roundToInt()
        slots -> total
        else -> windowLeft(i, slots, w, gap, p, total) + w.roundToInt()
    }
