package com.rova.core.designsystem.theme

import android.content.Context
import android.provider.Settings
import androidx.compose.animation.core.SnapSpec
import androidx.compose.animation.core.TweenSpec
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.unit.width
import androidx.test.core.app.ApplicationProvider
import com.rova.core.designsystem.component.RovaProgressDots
import com.rova.core.designsystem.component.progressDotTestTag
import com.rova.core.model.Appearance
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36])
class ReducedMotionTest {

    @get:Rule
    val composeRule = createComposeRule()

    private val context: Context get() = ApplicationProvider.getApplicationContext()

    private fun setAnimatorScale(scale: Float) {
        Settings.Global.putFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, scale)
    }

    @After
    fun resetScale() = setAnimatorScale(1f)

    @Test
    fun animatorScaleZeroMeansReducedMotion() {
        setAnimatorScale(0f)
        assertTrue(isReducedMotionEnabled(context))
        setAnimatorScale(0.5f)
        assertFalse(isReducedMotionEnabled(context))
        setAnimatorScale(1f)
        assertFalse(isReducedMotionEnabled(context))
    }

    @Test
    fun rememberReducedMotionReadsTheSystemSetting() {
        setAnimatorScale(0f)
        composeRule.setContent { Text(if (rememberReducedMotion()) "reduced" else "full") }
        composeRule.onNodeWithText("reduced").assertExists()
    }

    @Test
    fun rovaThemeDefaultsToTheSystemSetting() {
        setAnimatorScale(0f)
        composeRule.setContent {
            RovaTheme(appearance = Appearance.LIGHT) { Text("reduced=${RovaTheme.motion.reducedMotion}") }
        }
        composeRule.onNodeWithText("reduced=true").assertExists()
    }

    @Test
    fun motionSpecSnapsUnderReducedMotion() {
        val reduced = RovaMotion(reducedMotion = true)
        val normal = RovaMotion(reducedMotion = false)
        assertTrue(reduced.spec<Float>() is SnapSpec)
        assertTrue(normal.spec<Float>() is TweenSpec)
        assertEquals(0, reduced.durationMillis(300))
        assertEquals(300, normal.durationMillis(300))
    }

    @Test
    fun progressDotsJumpToTheEndStateUnderReducedMotion() {
        assertEquals(24f, activeDotWidthAfterOneFrame(reducedMotion = true), 0.01f)
    }

    @Test
    fun progressDotsAnimateWithoutReducedMotion() {
        val widthAfterOneFrame = activeDotWidthAfterOneFrame(reducedMotion = false)
        assertTrue("expected an in-progress width, was $widthAfterOneFrame", widthAfterOneFrame < 24f)
        composeRule.mainClock.advanceTimeBy(1_000)
        val settled = composeRule.onNodeWithTag(progressDotTestTag(1), useUnmergedTree = true).getUnclippedBoundsInRoot().width
        assertEquals(24f, settled.value, 0.01f)
    }

    private fun activeDotWidthAfterOneFrame(reducedMotion: Boolean): Float {
        var active by mutableIntStateOf(0)
        composeRule.setContent {
            RovaTheme(appearance = Appearance.LIGHT, reducedMotion = reducedMotion) {
                RovaProgressDots(count = 3, activeIndex = active)
            }
        }
        composeRule.waitForIdle()
        composeRule.mainClock.autoAdvance = false
        active = 1
        composeRule.mainClock.advanceTimeByFrame()
        composeRule.mainClock.advanceTimeByFrame()
        return composeRule.onNodeWithTag(progressDotTestTag(1), useUnmergedTree = true)
            .getUnclippedBoundsInRoot().width.value
    }
}
