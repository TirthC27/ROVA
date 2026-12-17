package com.rova.core.brand

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertContentDescriptionEquals
import androidx.compose.ui.test.assertHeightIsEqualTo
import androidx.compose.ui.test.assertWidthIsEqualTo
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.width
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.Appearance
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36], qualifiers = "w360dp-h800dp-mdpi")
class BrandComponentTest {

    @get:Rule
    val composeRule = createComposeRule()

    private fun setThemed(content: @Composable () -> Unit) {
        composeRule.setContent { RovaTheme(appearance = Appearance.LIGHT, reducedMotion = true, content = content) }
    }

    private fun widthOf(tag: String): Dp = composeRule.onNodeWithTag(tag).getUnclippedBoundsInRoot().width

    @Test
    fun masterGeometryRendersAtItsNativeAspectRatio() {
        // 300 x 100 rectangle fixture: exercises the drop-in path, not a ROVA mark.
        val fixture = RovaBrandGeometry(300f, 100f, listOf(RovaBrandPathData("M0,0H300V100H0Z")))
        setThemed {
            BrandArtwork(
                geometry = fixture,
                vectorName = "Fixture",
                placeholderAspectRatio = 1f,
                height = 20.dp,
                color = Color.Black,
                placeholderLabel = "",
                modifier = Modifier.testTag("art"),
            )
        }
        composeRule.onNodeWithTag("art").assertWidthIsEqualTo(60.dp).assertHeightIsEqualTo(20.dp)
    }

    @Test
    fun placeholdersReserveTheirDocumentedBoxes() {
        setThemed {
            androidx.compose.foundation.layout.Column {
                RovaBrandMark(Modifier.testTag("mark"), height = 30.dp, clearSpace = 0.dp)
                RovaWordmark(Modifier.testTag("wordmark"), height = 22.dp, clearSpace = 0.dp)
            }
        }
        composeRule.onNodeWithTag("mark").assertWidthIsEqualTo(30.dp).assertHeightIsEqualTo(30.dp)
        composeRule.onNodeWithTag("wordmark").assertWidthIsEqualTo(88.dp).assertHeightIsEqualTo(22.dp)
    }

    @Test
    fun clearSpaceDefaultsToAQuarterOfTheHeightOnEverySide() {
        setThemed { RovaBrandMark(Modifier.testTag("mark"), height = 32.dp) }
        composeRule.onNodeWithTag("mark").assertWidthIsEqualTo(48.dp).assertHeightIsEqualTo(48.dp)
    }

    @Test
    fun lockupFallsBackToTheSymbolWhenItDoesNotFit() {
        setThemed {
            androidx.compose.foundation.layout.Column {
                RovaBrandLockup(Modifier.testTag("full"), height = 30.dp, clearSpace = 0.dp)
                Box(Modifier.width(100.dp)) { RovaBrandLockup(Modifier.testTag("compact"), height = 30.dp, clearSpace = 0.dp) }
            }
        }
        // Full: symbol 30 + gap 30 * 0.27 + wordmark (30 * 0.75) * 4 = 128.1 dp.
        assertEquals(128.1f, widthOf("full").value, 0.6f)
        // Compact: symbol only; the wordmark is never squeezed or wrapped.
        assertEquals(30f, widthOf("compact").value, 0.6f)
    }

    @Test
    fun wordmarkFallsBackToTheSymbolWhenItDoesNotFit() {
        setThemed { Box(Modifier.width(50.dp)) { RovaWordmark(Modifier.testTag("wordmark"), height = 22.dp, clearSpace = 0.dp) } }
        assertEquals(22f, widthOf("wordmark").value, 0.6f)
    }

    @Test
    fun plusLockupFallsBackToSymbolPlusLabel() {
        setThemed {
            androidx.compose.foundation.layout.Column {
                RovaPlusLockup(Modifier.testTag("full"), height = 26.dp, clearSpace = 0.dp)
                Box(Modifier.width(120.dp)) { RovaPlusLockup(Modifier.testTag("compact"), height = 26.dp, clearSpace = 0.dp) }
            }
        }
        val full = widthOf("full").value
        val compact = widthOf("compact").value
        assertTrue("full Plus lockup should exceed 120 dp, was $full", full > 120f)
        assertTrue("compact Plus lockup should be symbol plus label, was $compact", compact <= 120f && compact > 26f)
    }

    @Test
    fun brandIsDecorativeByDefault() {
        setThemed {
            androidx.compose.foundation.layout.Column {
                RovaBrandMark(Modifier.testTag("mark"))
                RovaWordmark(Modifier.testTag("wordmark"))
                RovaBrandLockup(Modifier.testTag("lockup"))
                RovaPlusLockup(Modifier.testTag("plus"))
            }
        }
        listOf("mark", "wordmark", "lockup", "plus").forEach { tag ->
            composeRule.onNodeWithTag(tag)
                .assert(SemanticsMatcher.keyNotDefined(SemanticsProperties.ContentDescription))
                .assert(SemanticsMatcher.keyNotDefined(SemanticsProperties.Text))
        }
    }

    @Test
    fun meaningfulMarksAreAnnouncedWithTheExactProductName() {
        setThemed {
            androidx.compose.foundation.layout.Column {
                RovaBrandLockup(Modifier.testTag("lockup"), decorative = false)
                RovaPlusLockup(Modifier.testTag("plus"), decorative = false)
            }
        }
        composeRule.onNodeWithTag("lockup")
            .assertContentDescriptionEquals("ROVA")
            .assert(SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Image))
        composeRule.onNodeWithTag("plus")
            .assertContentDescriptionEquals("ROVA Plus")
            .assert(SemanticsMatcher.keyNotDefined(SemanticsProperties.Text))
    }
}
