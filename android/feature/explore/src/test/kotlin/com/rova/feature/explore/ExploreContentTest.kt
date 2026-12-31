package com.rova.feature.explore

import androidx.compose.material3.Text
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.hasProgressBarRangeInfo
import androidx.compose.ui.test.hasScrollAction
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.unit.Density
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.Appearance
import com.rova.core.model.CrowdCondition
import com.rova.core.model.DestinationSummary
import com.rova.core.model.VisualTheme
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.time.Instant

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36], qualifiers = "w320dp-h540dp-mdpi")
class ExploreContentTest {
    @get:Rule val compose = createComposeRule()

    @Test
    fun searchFieldIsGoneAndNavigationRemainsReachable() {
        val clicks = mutableListOf<String>()
        val actions = ExploreActions(
            onNotifications = {}, onProfile = {}, onHero = {}, onDestination = {},
            onLocalAwareness = {}, onCommunityFootprints = {},
            onReferral = { clicks += "referral" },
            onChooseArea = { clicks += "area" },
            onSearch = { clicks += "search" },
        )
        var theme by mutableStateOf(VisualTheme.BEACH)
        var mode by mutableStateOf(Appearance.LIGHT)
        var fontScale by mutableStateOf(1f)
        compose.setContent {
            CompositionLocalProvider(LocalDensity provides Density(LocalDensity.current.density, fontScale)) {
                RovaTheme(visualTheme = theme, appearance = mode, reducedMotion = true) {
                    ExploreContent(ExploreHome(null, null, false, emptyList()), ExploreUiState(), actions)
                }
            }
        }

        for (landscape in VisualTheme.entries) {
            for (appearance in listOf(Appearance.LIGHT, Appearance.DARK)) {
                compose.runOnIdle {
                    theme = landscape
                    mode = appearance
                }
                compose.onNodeWithText("Search").assertDoesNotExist()
                compose.onNode(hasSetTextAction()).assertDoesNotExist()
                compose.onNodeWithText("Hidden Gems").assertIsDisplayed()
            }
        }
        compose.onNodeWithContentDescription("Search").performClick()
        compose.onNodeWithContentDescription("Choose area").performClick()

        compose.runOnIdle { fontScale = 2f }
        compose.onNodeWithText("Refer a Friend").performScrollTo().assertIsDisplayed().performClick()
        compose.runOnIdle { assertEquals(listOf("search", "area", "referral"), clicks) }
    }

    private val noActions = ExploreActions({}, {}, {}, {}, {}, {}, {}, {}, {})

    private fun content(placeId: String, gem: String, savedAt: Instant? = null) = ExploreUiState(
        feed = UiState.Content(ExploreHome(placeId, placeId, false, emptyList())),
        heroAccess = HeroAccess.GRANTED,
        featured = DestinationSummary(
            id = gem, name = gem, regionName = null, location = null, coverPhoto = null,
            crowd = CrowdCondition.Unavailable, distanceMeters = null, travelMinutes = null,
        ),
        savedAt = savedAt,
    )

    private var ui by mutableStateOf(content("p1", "Cola Beach"))
    private var unrelated by mutableStateOf(0)

    private fun setScreen(fontScale: Float = 2f) {
        compose.setContent {
            CompositionLocalProvider(LocalDensity provides Density(LocalDensity.current.density, fontScale)) {
                RovaTheme(visualTheme = VisualTheme.BEACH, appearance = Appearance.LIGHT, reducedMotion = true) {
                    ExploreScreen(state = ui, actions = noActions, onRetry = {}, onRefresh = {}, header = {})
                    Text("tick $unrelated")
                }
            }
        }
    }

    private fun scrollOffset(): Float = compose.onNode(hasScrollAction())
        .fetchSemanticsNode().config[SemanticsProperties.VerticalScrollAxisRange].value()

    @Test
    fun refreshIndicatorSurvivesRecomposition() {
        ui = ui.copy(isRefreshing = true)
        setScreen(fontScale = 1f)
        val indicator = hasProgressBarRangeInfo(ProgressBarRangeInfo.Indeterminate)
        compose.onNode(indicator).assertExists()
        compose.runOnIdle { unrelated++ }
        compose.onNodeWithText("tick 1").assertExists()
        compose.onNode(indicator).assertExists()
    }

    // Short enough that the content scrolls.
    @Test
    @Config(qualifiers = "w320dp-h360dp-mdpi")
    fun scrollOffsetSurvivesContentAndOfflineUpdates() {
        setScreen()
        compose.onNode(hasScrollAction()).performSemanticsAction(SemanticsActions.ScrollBy) { it(0f, 40f) }
        compose.waitForIdle()
        val offset = scrollOffset()
        assertTrue(offset > 0f)
        val next = content("p2", "Agonda")
        val updates = listOf(
            next,
            next.copy(feed = UiState.Offline((next.feed as UiState.Content).data)),
            next.copy(savedAt = Instant.now()),
            next,
        )
        for (update in updates) {
            compose.runOnIdle { ui = update }
            compose.waitForIdle()
            assertEquals(offset, scrollOffset(), 0.5f)
        }
    }

    @Test
    fun savedTimeOverlayDoesNotShiftContent() {
        setScreen(fontScale = 1f)
        val before = compose.onNodeWithText("Local\nAwareness").getUnclippedBoundsInRoot()
        compose.runOnIdle { ui = content("p1", "Cola Beach", savedAt = Instant.now()) }
        compose.onNodeWithText("Saved ", substring = true).assertIsDisplayed()
        assertEquals(before, compose.onNodeWithText("Local\nAwareness").getUnclippedBoundsInRoot())
        compose.runOnIdle { ui = content("p1", "Cola Beach") }
        compose.onNodeWithText("Saved ", substring = true).assertDoesNotExist()
        assertEquals(before, compose.onNodeWithText("Local\nAwareness").getUnclippedBoundsInRoot())
    }

    @Test
    @Config(qualifiers = "w320dp-h360dp-mdpi")
    fun updateDuringADragKeepsTheDraggedOffset() {
        setScreen()
        compose.onNode(hasScrollAction()).performTouchInput {
            down(center)
            moveBy(Offset(0f, -200f))
        }
        compose.waitForIdle()
        val offset = scrollOffset()
        assertTrue(offset > 0f)
        compose.runOnIdle { ui = content("p2", "Agonda") }
        compose.onNode(hasScrollAction()).performTouchInput {
            advanceEventTime(500)
            moveBy(Offset.Zero)
            up()
        }
        compose.onNodeWithText("Agonda").assertExists()
        assertEquals(offset, scrollOffset(), 0.5f)
    }
}
