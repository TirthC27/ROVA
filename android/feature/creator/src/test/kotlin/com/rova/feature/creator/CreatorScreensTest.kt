package com.rova.feature.creator

import android.graphics.Bitmap
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.unit.Density
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.result.DataResult
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.CreatorRepository
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.*
import com.rova.core.testing.MainDispatcherRule
import com.rova.feature.creator.art.stagesInProgress
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.ParameterizedRobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/** Walks the landing and the three form stages. Set ROVA_SCREENS=<folder> to keep the pictures. */
@RunWith(ParameterizedRobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36], qualifiers = "w1700dp-h2400dp-mdpi")
class CreatorScreensTest(private val theme: VisualTheme, private val appearance: Appearance) {
    @get:Rule(order = 0) val main = MainDispatcherRule()
    @get:Rule(order = 1) val ui = createComposeRule()
    private val folder = System.getenv("ROVA_SCREENS")
    private var form by mutableStateOf(false)
    private var fontScale by mutableStateOf(1f)

    private fun shot(label: String) {
        // Painting happens on background threads that the test clock knows nothing about.
        ui.waitForIdle()
        ui.waitUntil(20_000) { stagesInProgress.get() == 0 }
        ui.waitForIdle()
        if (folder == null) return
        val image = ui.onNodeWithTag("page").captureToImage().asAndroidBitmap()
        File(folder, "${label}_${theme}_$appearance.png").outputStream().use { image.compress(Bitmap.CompressFormat.PNG, 100, it) }
    }

    private fun start(width: Int = 412, height: Int = 892) {
        val overview = CreatorOverview(CreatorApplicationStatus.NONE, null, null, CreatorProgramme(100, 17, false, "published", null, 2500))
        val repository = java.lang.reflect.Proxy.newProxyInstance(javaClass.classLoader, arrayOf(CreatorRepository::class.java)) { _, method, _ ->
            check(method.name == "overview") { "The walk-through must not call ${method.name}" }
            DataResult.Success(overview)
        } as CreatorRepository
        val vm = CreatorApplicationViewModel(repository, SavedStateHandle())
        vm.onFullName("Mira Sen"); vm.onEmail("mira@example.com"); vm.onInstagram("@mira.travels"); vm.onX("@miratravels")
        vm.onAudience(AudienceRange.entries[1])
        ui.setContent {
            CompositionLocalProvider(LocalDensity provides Density(if (width > 600) 2f else 2.625f, fontScale)) {
                RovaTheme(visualTheme = theme, appearance = appearance) {
                    CreatorPalette {
                        Box(Modifier.requiredSize(width.dp, height.dp).testTag("page")) {
                            if (form) {
                                val state by vm.state.collectAsState()
                                CreatorApplicationFormContent(state, vm, { 1f }, {}, {})
                            } else CreatorProgramContent(CreatorProgramUiState(UiState.Content(overview)), {}, {}, {}, { form = true }, {}, {})
                        }
                    }
                }
            }
        }
    }

    private fun walk(prefix: String) {
        shot("${prefix}1_landing")
        ui.onNodeWithText("Apply now").performScrollTo().assertIsEnabled().performClick()
        shot("${prefix}2_details")
        ui.onNodeWithText("Continue").performClick()
        shot("${prefix}3_social")
        ui.onNodeWithText("Continue").performClick()
        ui.onNodeWithText("Submit application").assertIsNotEnabled()
        shot("${prefix}4_review")
        ui.onNode(isToggleable()).performScrollTo().performClick()
        ui.onNodeWithText("Submit application").assertIsEnabled()
    }

    @Test fun referralLoadsWithVisibleHeaderAndNoPhantomButtons() {
        var state by mutableStateOf(CreatorProgramUiState())
        var backs = 0
        val data = CreatorOverview(CreatorApplicationStatus.NONE, null, null,
            CreatorProgramme(100, 17, false, "published", null, 2500))
        ui.setContent {
            RovaTheme(theme, appearance, reducedMotion = appearance == Appearance.LIGHT) {
                CreatorPalette {
                    CreatorProgramContent(state, { backs++ }, { state = CreatorProgramUiState() }, {}, {}, {}, {})
                }
            }
        }
        ui.onNodeWithText("Creator Program").assertIsDisplayed()
        ui.onNodeWithTag("creator-loading").assertIsDisplayed()
        ui.onNodeWithContentDescription("1. Apply").assertDoesNotExist()
        ui.onNodeWithText("Apply now").assertDoesNotExist()
        ui.onNodeWithContentDescription("Back").performClick()
        ui.runOnIdle {
            check(backs == 1)
            state = CreatorProgramUiState(UiState.Content(data))
        }
        ui.waitUntil(60_000) { ui.onAllNodesWithTag("creator-landscape").fetchSemanticsNodes().isNotEmpty() }
        ui.onNodeWithTag("creator-loading").assertDoesNotExist()
        ui.onNodeWithContentDescription("1. Apply").assertExists()
        ui.onNodeWithText("Apply now").assertIsEnabled()
        ui.runOnIdle { state = CreatorProgramUiState(UiState.Offline()) }
        ui.onNodeWithTag("creator-loading").assertDoesNotExist()
        ui.onNodeWithText("Try again").performClick()
        ui.onNodeWithTag("creator-loading").assertIsDisplayed()
        ui.runOnIdle { state = CreatorProgramUiState(UiState.Offline(cached = data)) }
        ui.onNodeWithTag("creator-loading").assertDoesNotExist()
        ui.onNodeWithTag("creator-landscape").assertExists()
        ui.onNodeWithText("Apply now").assertIsNotEnabled()
    }

    @Test fun phone() { start(); walk("") }

    @Test fun smallPhone() { start(360, 640); walk("small_") }

    @Test fun tablet() { start(800, 1100); walk("wide_") }

    @Test fun largeText() { start(); fontScale = 1.6f; walk("large_") }

    @Test fun signsOpenAndLightsSwitch() {
        start()
        shot("0_landing")
        val hints = listOf("Tell us about you", "Introduce ROVA", "After reaching 2,500")
        listOf("1. Apply", "2. Share ROVA", "3. Reach the milestone").forEachIndexed { i, sign ->
            ui.onNodeWithContentDescription(sign).performScrollTo().performClick()
            ui.onNodeWithText(hints[i], substring = true).assertExists()
            ui.onNodeWithContentDescription("Close").performClick()
            ui.onNodeWithText(hints[i], substring = true).assertDoesNotExist()
        }
        val switches = ui.onAllNodes(isToggleable())
        val night = appearance == Appearance.DARK
        switches.assertCountEquals(if (!night) 1 else if (theme == VisualTheme.MOUNTAIN) 5 else 9)
        for (i in switches.fetchSemanticsNodes().indices) {
            val lit = night || theme == VisualTheme.MOUNTAIN
            if (lit) switches[i].assertIsOn() else switches[i].assertIsOff()
            switches[i].performScrollTo().performClick()
            if (lit) switches[i].assertIsOff() else switches[i].assertIsOn()
        }
        shot("5_switched")
    }

    companion object {
        @JvmStatic
        @ParameterizedRobolectricTestRunner.Parameters(name = "{0} {1}")
        fun themes() = listOf(VisualTheme.MOUNTAIN, VisualTheme.BEACH).flatMap { t -> listOf(Appearance.LIGHT, Appearance.DARK).map { arrayOf<Any>(t, it) } }
    }
}
