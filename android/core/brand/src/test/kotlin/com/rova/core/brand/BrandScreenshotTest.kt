package com.rova.core.brand

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.unit.dp
import com.github.takahirom.roborazzi.captureRoboImage
import com.rova.core.designsystem.theme.RovaPaletteId
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.Appearance
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.ParameterizedRobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * Roborazzi goldens of the brand components in Beach/Mountain x light/dark plus the reversed
 * treatment (ADR-A102). Until A-BRAND-01 is resolved they show the labelled placeholders in the
 * treatment colours. Goldens: core/brand/src/test/screenshots.
 * Record: ./scripts/gw.ps1 :core:brand:recordRoborazziDebug
 * Verify: ./scripts/gw.ps1 :core:brand:verifyRoborazziDebug
 */
@RunWith(ParameterizedRobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36], qualifiers = "w360dp-h800dp-mdpi")
class BrandScreenshotTest(private val palette: RovaPaletteId) {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun brandTreatments() {
        composeRule.setContent {
            RovaTheme(
                visualTheme = palette.visualTheme,
                appearance = if (palette.dark) Appearance.DARK else Appearance.LIGHT,
                reducedMotion = true,
            ) {
                Column(
                    modifier = Modifier
                        .testTag(SHOT)
                        .fillMaxWidth()
                        .background(RovaTheme.colors.background)
                        .padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    RovaBrandMark()
                    RovaWordmark()
                    RovaBrandLockup()
                    RovaPlusLockup()
                    // Compact fallback: the lockup does not fit 100 dp.
                    Box(Modifier.width(100.dp)) { RovaBrandLockup() }
                    // Reversed treatment over a dark stand-in for photographic artwork (no photo is used).
                    Box(Modifier.fillMaxWidth().background(PhotoStandIn).background(RovaTheme.colors.scrim).padding(8.dp)) {
                        RovaBrandLockup(treatment = RovaBrandTreatment.Reversed)
                    }
                }
            }
        }
        composeRule.onNodeWithTag(SHOT).captureRoboImage("src/test/screenshots/brand_${palette.key}.png")
    }

    companion object {
        private const val SHOT = "brand_root"
        private val PhotoStandIn = Color(0xFF6B5A4E)

        @JvmStatic
        @ParameterizedRobolectricTestRunner.Parameters(name = "{0}")
        fun parameters(): List<Array<Any>> = RovaPaletteId.entries.map { arrayOf<Any>(it) }
    }
}
