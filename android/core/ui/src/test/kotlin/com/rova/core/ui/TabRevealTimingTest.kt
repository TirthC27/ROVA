package com.rova.core.ui
import org.junit.Assert.*
import org.junit.Test
class TabRevealTimingTest {
    @Test fun timelineIs246Millis() {
        assertEquals(246, TabRevealTiming.TIMELINE_MILLIS)
    }
    @Test fun everyOrderSettlesAtTheEndOfTheTimeline() {
        (0..8).forEach { order -> assertEquals("order $order", 1f, TabRevealTiming.progress(1f, order), 0f) }
    }
    @Test fun ordersAboveTheClampShareTheLastSlot() {
        val t = (TabRevealTiming.MAX_ORDER * TabRevealTiming.STAGGER_MILLIS + 1f) / TabRevealTiming.TIMELINE_MILLIS
        assertTrue(TabRevealTiming.progress(t, 4) > 0f)
        (5..8).forEach { assertEquals(TabRevealTiming.progress(t, 4), TabRevealTiming.progress(t, it), 0f) }
    }
    @Test fun contentIsPartlyVisibleOnTheFirstFrame() {
        (0..8).forEach { assertEquals(0f, TabRevealTiming.progress(0f, it), 0f) }
        assertEquals(0.4f, TabRevealTiming.alpha(0f), 0f)
        assertEquals(1f, TabRevealTiming.alpha(1f), 0f)
    }
    @Test fun firstElementSettlesAfterOneElementDuration() {
        val t = TabRevealTiming.ELEMENT_MILLIS.toFloat() / TabRevealTiming.TIMELINE_MILLIS
        assertEquals(1f, TabRevealTiming.progress(t, 0), 1e-6f)
        assertTrue(TabRevealTiming.progress(t, 1) < 1f)
    }
    @Test fun reducedMotionAndFirstCompositionSkipTheReveal() {
        assertFalse(TabRevealTiming.enabled(selection = 3, reducedMotion = true))
        assertFalse(TabRevealTiming.enabled(selection = 0, reducedMotion = false))
        assertTrue(TabRevealTiming.enabled(selection = 1, reducedMotion = false))
    }
}
