package com.rova.feature.quietnearby

import com.rova.core.model.CrowdLevel
import org.junit.Assert.*
import org.junit.Test

class QuietPresentationTest {
    @Test fun revealKeepsBothEdgesAndFullMiddleCards() {
        for (slots in 2..3) {
            val total = 200 * slots + 10 * (slots - 1)
            for (step in (0..100) + (100 downTo 0)) {
                val p = step / 100f
                fun left(i: Int) = windowLeft(i, slots, 200f, 10f, p, total)
                fun right(i: Int) = windowRight(i, slots, 200f, 10f, p, total)
                assertEquals(0, left(0))
                assertEquals(total, right(slots))
                assertEquals(200 - step * 2, right(0))
                assertEquals(step * 2, total - left(slots))
                for (i in 1 until slots) assertEquals(200, right(i) - left(i))
                assertEquals(10 * (slots - 1), (1..slots).sumOf { left(it) - right(it - 1) })
            }
        }
    }

    @Test fun crowdLevelsAndUnknown() {
        assertEquals(0, segmentCount(null))
        assertEquals(0, segmentCount(CrowdLevel.UNKNOWN))
        assertEquals(2, segmentCount(CrowdLevel.LOW))
        assertEquals(3, segmentCount(CrowdLevel.MODERATE))
        assertEquals(4, segmentCount(CrowdLevel.HIGH))
        for (i in -2..2) assertEquals(i + 3, segmentCount(null, i))
        assertEquals(0, segmentCount(null, 3))
    }

    @Test fun postcardSubjects() {
        assertEquals(0, postcardIndex("beach", "Talpona Beach"))
        assertEquals(1, postcardIndex("viewpoint", "Agonda rock sunset viewpoint"))
        assertEquals(2, postcardIndex("hill", "Barsen hill"))
        assertEquals(3, postcardIndex("forest", "Grove"))
        assertEquals(4, postcardIndex("waterfall", "Falls"))
        assertEquals(5, postcardIndex("fort", "Cabo de Rama"))
        assertNull(postcardIndex(null, "Cafe"))
    }
}
