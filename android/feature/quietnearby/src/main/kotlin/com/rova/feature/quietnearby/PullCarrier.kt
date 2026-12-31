package com.rova.feature.quietnearby

import androidx.compose.foundation.gestures.Orientation
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.rememberScrollableState
import androidx.compose.foundation.gestures.scrollable
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.input.nestedscroll.NestedScrollConnection
import androidx.compose.ui.input.nestedscroll.NestedScrollSource
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import kotlin.math.abs

/**
 * Lets a screen that does not scroll be pulled to refresh. Vertical drags are passed to the
 * `PullToRefreshBox` above and nothing here moves. A drag that starts out mostly horizontal never
 * reaches it, including over areas without a horizontal row.
 */
@Composable
internal fun Modifier.pullCarrier(): Modifier {
    val horizontal = remember { BooleanArray(1) }
    val guard = remember {
        object : NestedScrollConnection {
            override fun onPostScroll(consumed: Offset, available: Offset, source: NestedScrollSource) =
                if (horizontal[0]) Offset(0f, available.y) else Offset.Zero
        }
    }
    val still = rememberScrollableState { 0f }
    return pointerInput(Unit) {
        // Only watches: the direction is fixed when the finger first leaves the touch slop.
        awaitEachGesture {
            val down = awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial)
            horizontal[0] = false
            var decided = false
            while (true) {
                val change = awaitPointerEvent(PointerEventPass.Initial).changes.firstOrNull { it.id == down.id }
                if (change == null || !change.pressed) break
                val moved = change.position - down.position
                if (!decided && moved.getDistance() > viewConfiguration.touchSlop) {
                    horizontal[0] = abs(moved.x) >= abs(moved.y)
                    decided = true
                }
            }
        }
    }.nestedScroll(guard).scrollable(still, Orientation.Vertical)
}
