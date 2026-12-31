package com.rova.core.designsystem.theme

import android.util.DisplayMetrics
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import kotlin.math.roundToInt

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36], qualifiers = "w360dp-h800dp-mdpi")
class RovaWindowTest {
    @get:Rule val compose = createComposeRule()

    @Test
    fun themeUsesOneDensityForWindowBreakpointsAndMeasuredContent() {
        var incoming by mutableStateOf(Density(1.5f))
        var fontScale = 0f
        var measuredWidth = 0
        var windowWidthPx = 0
        var windowWidthDp = 0f
        compose.setContent {
            CompositionLocalProvider(LocalDensity provides incoming) {
                RovaTheme(reducedMotion = true) {
                    fontScale = LocalDensity.current.fontScale
                    windowWidthPx = LocalWindowInfo.current.containerSize.width
                    windowWidthDp = RovaTheme.windowSize.width.value
                    Box(Modifier.size(48.dp).onSizeChanged { measuredWidth = it.width })
                }
            }
        }
        val stable = DisplayMetrics.DENSITY_DEVICE_STABLE.toFloat() / DisplayMetrics.DENSITY_DEFAULT
        fun verify() = compose.runOnIdle {
            assertEquals(incoming.fontScale, fontScale, 0f)
            assertEquals((48 * stable).roundToInt(), measuredWidth)
            assertEquals(windowWidthPx / stable, windowWidthDp, 0.001f)
        }
        verify()
        compose.runOnIdle { incoming = Density(2.5f, 1.5f) }
        verify()
    }
}
