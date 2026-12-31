package com.rova.core.designsystem.theme

import android.content.Context
import android.provider.Settings
import androidx.compose.animation.core.SnapSpec
import androidx.compose.animation.core.TweenSpec
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Text
import androidx.compose.runtime.State
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshots.Snapshot
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.width
import androidx.test.core.app.ApplicationProvider
import com.rova.core.designsystem.component.ProgressDotReachedWidth
import com.rova.core.designsystem.component.ProgressDotUpcomingWidth
import com.rova.core.designsystem.component.RovaProgressDots
import com.rova.core.designsystem.component.RovaSkeleton
import com.rova.core.designsystem.component.progressDotTestTag
import com.rova.core.designsystem.component.skeletonAlpha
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
        assertEquals(REACHED, activeDotWidthAfterFewFrames(reducedMotion = true), 0.01f)
    }

    @Test
    fun skeletonPulseIsStaticUnderReducedMotion() {
        assertEquals(1f, skeletonAlphaAfter(reducedMotion = true, millis = 450), 0.0001f)
    }

    @Test
    fun skeletonPulsesWithoutReducedMotion() {
        val alpha = skeletonAlphaAfter(reducedMotion = false, millis = 450)
        assertTrue("expected the pulse to have moved, alpha was $alpha", alpha < 0.99f)
    }

    private fun skeletonAlphaAfter(reducedMotion: Boolean, millis: Long): Float {
        // Paused clock: an infinite transition must not be auto-advanced by the idle wait.
        composeRule.mainClock.autoAdvance = false
        var alpha: State<Float>? = null
        composeRule.setContent {
            RovaTheme(appearance = Appearance.LIGHT, reducedMotion = reducedMotion) {
                alpha = skeletonAlpha(RovaTheme.motion.reducedMotion)
                RovaSkeleton(Modifier.size(40.dp))
            }
        }
        composeRule.mainClock.advanceTimeBy(millis)
        return requireNotNull(alpha).value
    }

    @Test
    fun progressDotsAnimateWithoutReducedMotion() {
        val widthAfterFewFrames = activeDotWidthAfterFewFrames(reducedMotion = false)
        assertTrue(
            "expected an in-progress width strictly between $UPCOMING and $REACHED dp, was $widthAfterFewFrames",
            widthAfterFewFrames > UPCOMING + 0.01f && widthAfterFewFrames < REACHED - 0.01f,
        )
        composeRule.mainClock.advanceTimeBy(1_000)
        val settled = composeRule.onNodeWithTag(progressDotTestTag(1), useUnmergedTree = true).getUnclippedBoundsInRoot().width
        assertEquals(REACHED, settled.value, 0.01f)
    }

    private companion object {
        // End-state widths of the node that becomes active (index 1): upcoming before, reached after.
        // They come from the component because the node design is owned by the setup stepper spec
        // (screen-specs/auth-setup.md, changed from a 8/24 dp pill in 7849aaa); this test checks
        // ADR-A106 (snap under reduced motion, tween otherwise), not the node size.
        val UPCOMING = ProgressDotUpcomingWidth.value
        val REACHED = ProgressDotReachedWidth.value
    }

    /**
     * Changes the active dot with the clock paused and returns its width six frames (about
     * 96 ms) later: frame 1 recomposes, frame 2 starts the animation, later frames advance it.
     * The 200 ms tween is then mid-way; a snap has already finished.
     */
    private fun activeDotWidthAfterFewFrames(reducedMotion: Boolean): Float {
        var active by mutableIntStateOf(0)
        composeRule.setContent {
            RovaTheme(appearance = Appearance.LIGHT, reducedMotion = reducedMotion) {
                RovaProgressDots(count = 3, activeIndex = active)
            }
        }
        composeRule.waitForIdle()
        val before = composeRule.onNodeWithTag(progressDotTestTag(1), useUnmergedTree = true)
            .getUnclippedBoundsInRoot().width.value
        assertEquals("node 1 starts as upcoming", UPCOMING, before, 0.01f)
        composeRule.mainClock.autoAdvance = false
        active = 1
        // The test thread writes outside a composition; publish the change to the recomposer.
        Snapshot.sendApplyNotifications()
        repeat(6) { composeRule.mainClock.advanceTimeByFrame() }
        return composeRule.onNodeWithTag(progressDotTestTag(1), useUnmergedTree = true)
            .getUnclippedBoundsInRoot().width.value
    }
}
