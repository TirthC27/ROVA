package com.rova.core.designsystem.screenshot

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import com.github.takahirom.roborazzi.captureRoboImage
import com.rova.core.designsystem.catalog.CatalogCards
import com.rova.core.designsystem.catalog.CatalogControls
import com.rova.core.designsystem.catalog.CatalogNavigationAndSettings
import com.rova.core.designsystem.catalog.CatalogPaletteHeader
import com.rova.core.designsystem.catalog.CatalogPaletteTheme
import com.rova.core.designsystem.catalog.CatalogStates
import com.rova.core.designsystem.catalog.CatalogSwatches
import com.rova.core.designsystem.theme.RovaPaletteId
import com.rova.core.designsystem.theme.RovaTheme
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.ParameterizedRobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * Roborazzi goldens for the key components in Beach/Mountain x light/dark at font scale 1.0
 * and 2.0 (ADR-A102). Goldens: core/designsystem/src/test/screenshots.
 * Record: ./scripts/gw.ps1 :core:designsystem:recordRoborazziDebug
 * Verify: ./scripts/gw.ps1 :core:designsystem:verifyRoborazziDebug
 */
@RunWith(ParameterizedRobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36], qualifiers = "w360dp-h2400dp-mdpi")
class ComponentScreenshotTest(
    private val palette: RovaPaletteId,
    private val fontScale: Float,
) {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun tokensAndControls() = capture("controls") {
        CatalogPaletteHeader(palette)
        CatalogSwatches()
        CatalogControls()
    }

    @Test
    fun cards() = capture("cards") { CatalogCards() }

    @Test
    fun navigationAndSettings() = capture("navigation_settings") { CatalogNavigationAndSettings() }

    @Test
    fun states() = capture("states") { CatalogStates() }

    private fun capture(group: String, content: @Composable () -> Unit) {
        composeRule.setContent {
            val density = LocalDensity.current
            CompositionLocalProvider(LocalDensity provides Density(density.density, fontScale)) {
                // Reduced motion: skeletons and transitions are static, so goldens are deterministic.
                CatalogPaletteTheme(id = palette, reducedMotion = true) {
                    Column(
                        modifier = Modifier
                            .testTag(SHOT)
                            .fillMaxWidth()
                            .background(RovaTheme.colors.background)
                            .padding(vertical = 16.dp),
                        verticalArrangement = Arrangement.spacedBy(16.dp),
                    ) { content() }
                }
            }
        }
        composeRule.onNodeWithTag(SHOT).captureRoboImage(screenshotPath("${palette.key}_font${fontLabel()}_$group"))
    }

    private fun fontLabel(): String = if (fontScale == 1f) "100" else "${(fontScale * 100).toInt()}"

    companion object {
        private const val SHOT = "screenshot_root"

        @JvmStatic
        @ParameterizedRobolectricTestRunner.Parameters(name = "{0}_font{1}")
        fun parameters(): List<Array<Any>> = RovaPaletteId.entries.flatMap { id ->
            listOf(1f, 2f).map { scale -> arrayOf<Any>(id, scale) }
        }
    }
}

/** Goldens live in the module's committed `src/test/screenshots` (Gradle runs tests from the module dir). */
internal fun screenshotPath(name: String): String = "src/test/screenshots/$name.png"
