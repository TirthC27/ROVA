package com.rova.core.designsystem.component

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.DarkMode
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.LightMode
import androidx.compose.material.icons.outlined.PhoneAndroid
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertContentDescriptionEquals
import androidx.compose.ui.test.assertHeightIsAtLeast
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotSelected
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.assertWidthIsAtLeast
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaSemanticColors
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.Appearance
import com.rova.core.model.VisualTheme
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36], qualifiers = "w360dp-h800dp-mdpi")
class ComponentBehaviourTest {

    @get:Rule
    val composeRule = createComposeRule()

    private fun setThemed(fontScale: Float = 1f, content: @Composable () -> Unit) {
        composeRule.setContent {
            val density = LocalDensity.current
            CompositionLocalProvider(LocalDensity provides Density(density.density, fontScale)) {
                RovaTheme(appearance = Appearance.LIGHT, reducedMotion = true, content = content)
            }
        }
    }

    @Test
    fun notificationButtonAnnouncesUnreadState() {
        setThemed { RovaNotificationButton(hasUnread = true, onClick = {}) }
        composeRule.onNodeWithContentDescription("Notifications")
            .assert(SemanticsMatcher.expectValue(SemanticsProperties.StateDescription, "Unread notifications"))
            .assert(SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Button))
            .assertHeightIsAtLeast(48.dp)
            .assertWidthIsAtLeast(48.dp)
    }

    @Test
    fun notificationButtonWithoutUnreadHasNoStateDescription() {
        setThemed { RovaNotificationButton(hasUnread = false, onClick = {}) }
        composeRule.onNodeWithContentDescription("Notifications")
            .assert(SemanticsMatcher.keyNotDefined(SemanticsProperties.StateDescription))
    }

    @Test
    fun filterChipExposesSelectionAndToggles() {
        setThemed {
            var selected by remember { mutableStateOf(false) }
            RovaFilterChip(text = "Nearby", selected = selected, onClick = { selected = !selected })
        }
        val chip = composeRule.onNodeWithText("Nearby")
        chip.assertIsNotSelected().assertHeightIsAtLeast(48.dp)
        chip.performClick()
        chip.assertIsSelected()
    }

    @Test
    fun navigationItemsAlwaysShowLabelsAndExposeSelection() {
        setThemed {
            var tab by remember { mutableStateOf(0) }
            RovaNavigationBar {
                RovaNavigationItem(selected = tab == 0, onClick = { tab = 0 }, icon = Icons.Outlined.Home, label = "Explore")
                RovaNavigationItem(selected = tab == 1, onClick = { tab = 1 }, icon = Icons.Outlined.Explore, label = "Quiet Nearby")
            }
        }
        composeRule.onNodeWithText("Explore").assertIsDisplayed().assertIsSelected()
        composeRule.onNodeWithText("Quiet Nearby").assertIsDisplayed().assertIsNotSelected()
            .assert(SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Tab))
            .assertHeightIsAtLeast(48.dp)
            .performClick()
        composeRule.onNodeWithText("Quiet Nearby").assertIsSelected()
        composeRule.onNodeWithText("Explore").assertIsNotSelected()
    }

    @Test
    fun choiceCardIsARadioButton() {
        setThemed { RovaChoiceCard(title = "Beach", selected = true, onClick = {}) }
        composeRule.onNodeWithText("Beach")
            .assertIsSelected()
            .assert(SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.RadioButton))
    }

    @Test
    fun segmentedControlStacksAtLargeFontScale() {
        val options = listOf(
            RovaSegmentOption("light", "Light", Icons.Outlined.LightMode),
            RovaSegmentOption("dark", "Dark", Icons.Outlined.DarkMode),
            RovaSegmentOption("system", "System", Icons.Outlined.PhoneAndroid),
        )
        fun tops(fontScale: Float): List<Float> {
            setThemed(fontScale) { RovaSegmentedControl(options = options, selected = "light", onSelect = {}, modifier = Modifier.width(328.dp)) }
            return listOf("Light", "Dark", "System").map { composeRule.onNodeWithText(it).getUnclippedBoundsInRoot().top.value }
        }
        val stacked = tops(2f)
        assertTrue("segments should stack at 200%: $stacked", stacked[0] < stacked[1] && stacked[1] < stacked[2])
    }

    @Test
    fun segmentedControlIsOneRowAtDefaultFontScale() {
        val options = listOf(RovaSegmentOption(1, "Light"), RovaSegmentOption(2, "Dark"), RovaSegmentOption(3, "System"))
        setThemed { RovaSegmentedControl(options = options, selected = 1, onSelect = {}, modifier = Modifier.width(328.dp)) }
        val tops = listOf("Light", "Dark", "System").map { composeRule.onNodeWithText(it).getUnclippedBoundsInRoot().top.value }
        assertEquals(tops[0], tops[1], 0.5f)
        assertEquals(tops[1], tops[2], 0.5f)
        composeRule.onNodeWithText("Light").assertIsSelected()
    }

    @Test
    fun pointsBadgeDescribesThePoints() {
        setThemed {
            androidx.compose.foundation.layout.Column {
                RovaPointsBadge(points = 1)
                RovaPointsBadge(points = 10)
            }
        }
        composeRule.onNodeWithContentDescription("+1 point").assertExists()
        composeRule.onNodeWithContentDescription("+10 points").assertExists()
    }

    @Test
    fun decorationsAreHiddenFromAccessibility() {
        setThemed {
            androidx.compose.foundation.layout.Column {
                RovaDotMatrix(modifier = Modifier.testTag("dots"))
                RovaTopographicPattern(modifier = Modifier.testTag("topo").fillMaxWidth())
            }
        }
        listOf("dots", "topo").forEach { tag ->
            composeRule.onNodeWithTag(tag)
                .assert(SemanticsMatcher.keyNotDefined(SemanticsProperties.ContentDescription))
                .assert(SemanticsMatcher.keyNotDefined(SemanticsProperties.Text))
        }
    }

    @Test
    fun avatarFallsBackToInitialsAndCarriesItsLabel() {
        setThemed { RovaAvatar(displayName = "Asha Rao", onClick = {}) }
        composeRule.onNodeWithContentDescription("Profile")
            .assert(SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Button))
            .assertHeightIsAtLeast(48.dp)
    }

    @Test
    fun skeletonCardIsAnnouncedAsLoading() {
        setThemed { RovaSkeletonCard(Modifier.fillMaxWidth()) }
        composeRule.onNodeWithContentDescription("Loading").assertExists()
    }

    @Test
    fun organicCardGrowsWithTextAtTwiceTheFontSize() {
        setThemed(fontScale = 2f) {
            RovaOrganicImageCard(
                title = "Sample place with a long name",
                subtitle = "A subtitle long enough to wrap onto several lines at large text sizes.",
                modifier = Modifier.fillMaxWidth().testTag("card"),
                minHeight = 120.dp,
            ) { Box(Modifier.fillMaxSize()) }
        }
        val card = composeRule.onNodeWithTag("card").getUnclippedBoundsInRoot()
        val subtitle = composeRule.onNodeWithText("A subtitle", substring = true, useUnmergedTree = true).getUnclippedBoundsInRoot()
        assertTrue("subtitle $subtitle must sit inside card $card", subtitle.bottom <= card.bottom && subtitle.top >= card.top)
        assertTrue("card should grow beyond its minimum height", card.bottom - card.top > 120.dp)
    }

    @Test
    fun avatarInitialsAreHonest() {
        assertEquals("AR", avatarInitials("Asha Rao"))
        assertEquals("AR", avatarInitials("  asha   kumari  rao "))
        assertEquals("T", avatarInitials("tirth"))
        assertEquals("", avatarInitials(null))
        assertEquals("", avatarInitials("   "))
        assertEquals("", avatarInitials("@@ !!"))
        assertEquals("J", avatarInitials("@jay"))
    }

    /** Mountain theme rules §4: crowd, success and error colours are identical in both themes. */
    @Test
    fun semanticColoursProvidedByTheThemeAreIdenticalInBeachAndMountain() {
        val seen = mutableMapOf<String, RovaSemanticColors>()
        composeRule.setContent {
            androidx.compose.foundation.layout.Column {
                listOf(VisualTheme.BEACH, VisualTheme.MOUNTAIN).forEach { theme ->
                    listOf(Appearance.LIGHT, Appearance.DARK).forEach { appearance ->
                        RovaTheme(visualTheme = theme, appearance = appearance, reducedMotion = true) {
                            seen["$theme/$appearance"] = RovaTheme.semantic
                        }
                    }
                }
            }
        }
        composeRule.waitForIdle()
        assertEquals(4, seen.size)
        assertEquals(seen.getValue("BEACH/LIGHT"), seen.getValue("MOUNTAIN/LIGHT"))
        assertEquals(seen.getValue("BEACH/DARK"), seen.getValue("MOUNTAIN/DARK"))
    }

    @Test
    fun demoRibbonShowsTheDemoLabel() {
        setThemed { RovaDemoRibbon(windowInsets = androidx.compose.foundation.layout.WindowInsets(0, 0, 0, 0)) }
        composeRule.onNodeWithText("DEMO · simulated data").assertIsDisplayed()
    }

    @Test
    fun choiceCardWithMediaKeepsTitleAndRadioSemantics() {
        setThemed {
            RovaChoiceCard(
                title = "Mountain",
                selected = false,
                onClick = {},
                modifier = Modifier.width(300.dp),
                media = { Box(Modifier.fillMaxSize()) },
            )
        }
        composeRule.onNodeWithText("Mountain")
            .assertIsNotSelected()
            .assert(SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.RadioButton))
            .assertHeightIsAtLeast(150.dp) // 300 dp wide at 2:1 media plus the title row
    }

    @Test
    fun clickableOrganicCardIsOneNodeWithItsTitle() {
        var clicks = 0
        setThemed {
            RovaOrganicImageCard(
                title = "Sample place",
                subtitle = "Layout sample",
                onClick = { clicks++ },
                modifier = Modifier.fillMaxWidth(),
            ) { Box(Modifier.fillMaxSize()) }
        }
        composeRule.onNodeWithText("Sample place", substring = true).performClick()
        assertEquals(1, clicks)
        composeRule.onNodeWithText("Layout sample", substring = true)
            .assert(SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.Button))
    }

    @Test
    fun headerIconButtonUsesCustomBadgeDescription() {
        setThemed {
            RovaHeaderIconButton(
                icon = Icons.Outlined.Home,
                contentDescription = "Home",
                onClick = {},
                showBadge = true,
                badgeDescription = "New",
            )
        }
        composeRule.onNodeWithContentDescription("Home")
            .assertContentDescriptionEquals("Home")
            .assert(SemanticsMatcher.expectValue(SemanticsProperties.StateDescription, "New"))
    }
}
