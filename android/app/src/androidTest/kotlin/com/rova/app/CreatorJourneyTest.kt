@file:Suppress("INVISIBLE_MEMBER", "INVISIBLE_REFERENCE")

package com.rova.app

import android.graphics.Bitmap
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.lifecycle.ViewModelProvider
import androidx.test.platform.app.InstrumentationRegistry
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.*
import com.rova.feature.creator.*
import com.rova.feature.explore.*
import org.junit.Rule
import org.junit.Test
import java.io.File

/** Uses local state, never creates a real application or changes eligibility. */
class CreatorJourneyTest {
    @get:Rule val ui = createAndroidComposeRule<MainActivity>()
    private val args = InstrumentationRegistry.getArguments()
    private val inst = InstrumentationRegistry.getInstrumentation()
    private val capture = args.getString("creatorCapture")
    private var screen by mutableStateOf("program")
    private var theme by mutableStateOf(VisualTheme.MOUNTAIN)
    private var appearance by mutableStateOf(Appearance.DARK)
    private val overview = CreatorOverview(CreatorApplicationStatus.NONE, null, null,
        CreatorProgramme(100, 17, false, "published", null, 2500))

    private fun shot(label: String) {
        if (capture == null) return
        ui.waitForIdle()
        // The scenery is painted in the background the first time each theme is seen.
        ui.waitUntil(60_000) { com.rova.feature.creator.art.stagesInProgress.get() == 0 }
        ui.waitForIdle()
        Thread.sleep(if (label == "program") 1300 else 550)
        val bitmap = checkNotNull(inst.uiAutomation.takeScreenshot())
        val dir = File(inst.targetContext.getExternalFilesDir(null), "journey").apply { mkdirs() }
        File(dir, "${capture}_${theme}_${appearance}_$label.png").outputStream().use {
            check(bitmap.compress(Bitmap.CompressFormat.PNG, 100, it))
        }
        bitmap.recycle()
    }

    private fun capturePress(cta: SemanticsNodeInteraction) {
        cta.performScrollTo().performTouchInput { down(center) }
        // A scrollable parent defers the pressed indication until the drag timeout.
        ui.mainClock.advanceTimeBy(420)
        shot("pressed")
        cta.performTouchInput { cancel() }
    }

    @Test fun trailAndApplication() {
        org.junit.Assume.assumeTrue(BuildConfig.APP_MODE == "DEMO")
        ui.activityRule.scenario.onActivity { activity ->
            val vm = ViewModelProvider(activity)[CreatorApplicationViewModel::class.java]
            vm.onFullName("Mira Sen")
            vm.onEmail("mira@example.com")
            vm.onInstagram("@mira.travels")
            vm.onX("@miratravels")
            vm.onAudience(AudienceRange.entries[1])
            activity.setContent {
                RovaTheme(visualTheme = theme, appearance = appearance) {
                    Box(if (screen == "explore") Modifier.fillMaxSize().safeDrawingPadding() else Modifier.fillMaxSize()) {
                        if (screen == "explore") {
                            ExploreScreen(ExploreUiState(feed = UiState.Content(ExploreHome(null, null, false, emptyList()))),
                                ExploreActions({}, {}, {}, {}, {}, {}, {}, {}, {}), {}, {})
                        } else CreatorPalette {
                            if (screen == "form") {
                                val state by vm.state.collectAsState()
                                CreatorApplicationFormContent(state.copy(terms = UiState.Content(overview)), vm, 1f, {}, {})
                            } else {
                                val data = overview.copy(programme = overview.programme.copy(isFull = screen == "full"))
                                CreatorProgramContent(CreatorProgramUiState(UiState.Content(data)), {}, {}, {},
                                    { screen = "form" }, {}, {})
                            }
                        }
                    }
                }
            }
        }
        val themes = listOf(VisualTheme.MOUNTAIN, VisualTheme.BEACH)
        for (landscape in themes) for (mode in listOf(Appearance.DARK, Appearance.LIGHT)) {
            if (capture != "all" && capture != "press" && (landscape != VisualTheme.MOUNTAIN || mode != Appearance.DARK)) continue
            ui.runOnIdle { theme = landscape; appearance = mode; screen = "program" }
            ui.waitUntil(15_000) {
                ui.onAllNodesWithContentDescription("1. Apply").fetchSemanticsNodes().isNotEmpty()
            }
            if (capture == "press") {
                capturePress(ui.onNodeWithText("Apply now"))
                continue
            }
            shot("program")
            if (capture == "matrix") return
            val steps = listOf("1. Apply", "2. Share ROVA", "3. Reach the milestone")
            val hints = listOf("Tell us about you", "Introduce ROVA", "After reaching 2,500")
            for (i in steps.indices) {
                val sign = ui.onNodeWithContentDescription(steps[i])
                sign.performScrollTo().performTouchInput { click() }
                ui.onNodeWithText(hints[i], substring = true).assertIsDisplayed()
                shot("sign${i+1}")
                ui.onNodeWithContentDescription("Close").performClick()
                ui.onNodeWithText(hints[i], substring = true).assertDoesNotExist()
            }
            if (capture == "all") {
                // A touch outside a non-modal popup must pass through to the next sign.
                ui.onNodeWithContentDescription(steps[0]).performTouchInput { click() }
                ui.onNodeWithContentDescription(steps[1]).performTouchInput { click() }
                ui.onNodeWithText(hints[0], substring = true).assertDoesNotExist()
                ui.onNodeWithText(hints[1], substring = true).assertIsDisplayed()
                ui.onNodeWithText("Creator Program").performTouchInput { click() }
                ui.onNodeWithText(hints[1], substring = true).assertDoesNotExist()
            }
            val cabin = if (landscape == VisualTheme.MOUNTAIN) "Cabin windows" else "Beach hut windows"
            val lights = mutableListOf(cabin)
            if (mode == Appearance.DARK) {
                lights += "Travel lantern"
                lights += (1..3).map { "Sign $it lamp" }
                if (landscape == VisualTheme.BEACH) {
                    lights += "Lighthouse beam"
                    lights += (1..3).map { "Sign $it hanging lantern" }
                }
            }
            lights.forEach {
                val control = ui.onNodeWithContentDescription(it)
                control.performScrollTo().performTouchInput { click() }
                if (mode == Appearance.LIGHT && landscape == VisualTheme.BEACH) control.assertIsOn() else control.assertIsOff()
            }
            shot("lights")
            if (capture == "movie") return
            val cta = ui.onNodeWithText("Apply now")
            cta.performScrollTo()
            shot("apply")
            if (capture == "all") capturePress(cta)
            ui.runOnIdle { screen = "full" }
            cta.assertIsNotEnabled()
            shot("full")
            ui.runOnIdle { screen = "program" }
            cta.assertIsEnabled().performClick()
            shot("details")
            if (capture == "keyboard") {
                ui.onAllNodes(hasSetTextAction())[1].performTouchInput { click() }
                Thread.sleep(2300)
                shot("keyboard")
                return
            }
            ui.onNodeWithText("Continue").performClick()
            shot("social")
            ui.onNodeWithText("Continue").performClick()
            ui.onNodeWithText("Submit application").assertIsNotEnabled()
            shot("review")
            ui.onNodeWithContentDescription("Edit social profiles").performScrollTo().performClick()
            ui.onNodeWithText("@miratravels").assertExists()
            ui.onNodeWithText("Continue").performClick()
            ui.onNodeWithContentDescription("Edit personal details").performScrollTo().performClick()
            ui.onNodeWithText("Mira Sen").assertExists()
            repeat(2) { ui.onNodeWithText("Continue").performClick() }
            ui.onNode(isToggleable()).performScrollTo().performClick()
            ui.onNodeWithText("Submit application").assertIsEnabled()
            shot("ready")
            ui.onNode(isToggleable()).performClick()
            ui.runOnIdle { screen = "explore" }
            shot("explore")
        }
    }
}
