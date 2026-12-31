package com.rova.core.designsystem.theme

import android.view.Display
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Test

class RovaDensityTest {
    @Test
    fun displaySizeDoesNotChangeTouchTargetsOrOverrideFontScale() {
        for (zoomDpi in listOf(320, 420, 520, 640)) {
            for (scale in listOf(1f, 1.3f, 2f)) {
                val system = Density(zoomDpi / 160f, scale)
                val density = rovaDensity(system, Display.DEFAULT_DISPLAY, stableDpi = 420)
                assertEquals(126, with(density) { 48.dp.roundToPx() })
                assertEquals(scale, density.fontScale, 0f)
            }
        }
    }

    @Test
    fun windowAndDeviceDifferencesStillAffectAvailableSpace() {
        val system = Density(3f)
        val phone = rovaDensity(system, Display.DEFAULT_DISPLAY, stableDpi = 480)
        val tablet = rovaDensity(system, Display.DEFAULT_DISPLAY, stableDpi = 240)
        assertEquals(360.dp, with(phone) { 1080.toDp() })
        assertEquals(720.dp, with(tablet) { 1080.toDp() })
        assertEquals(400.dp, with(tablet) { 600.toDp() })
    }

    @Test
    fun secondaryOrUnknownDisplaysAndMissingBaselinesUsePlatformMetrics() {
        val system = Density(2.75f, 1.5f)
        assertSame(system, rovaDensity(system, 1, stableDpi = 420))
        assertSame(system, rovaDensity(system, null, stableDpi = 420))
        assertSame(system, rovaDensity(system, Display.DEFAULT_DISPLAY, stableDpi = 0))
    }
}
