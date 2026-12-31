@file:Suppress("INVISIBLE_MEMBER", "INVISIBLE_REFERENCE")

package com.rova.app

import androidx.activity.compose.setContent
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.*
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.*
import com.rova.core.ui.CommunityFootprintStickerCard
import com.rova.core.ui.StickerPicker
import com.rova.feature.footprints.*
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class PhaseTwoInteractionTest {
    @get:Rule val ui = createAndroidComposeRule<MainActivity>()

    @Test fun communityActionsAndFilters() {
        var wallet = false
        var add = false
        var area = false
        var sort by mutableStateOf(CommunityFootprintSort.NEARBY)
        val actions = FootprintsActions({}, {}, { add = true }, { wallet = true }, { area = true }, {}, {})
        ui.activityRule.scenario.onActivity { activity ->
            activity.setContentForPhaseTwo {
                CommunityContent(CommunityFootprintsUiState(sort = sort, areaName = "Canacona",
                    feed = UiState.Empty, signedIn = true, pointsBalance = 73), actions,
                    remember { SnackbarHostState() }, { sort = it }, {}, { _, _ -> }, {})
            }
        }
        ui.onNodeWithText("73 FP").assertExists()
        for (value in listOf(CommunityFootprintSort.RECENT, CommunityFootprintSort.DISCOVERIES, CommunityFootprintSort.NEARBY)) {
            ui.onNodeWithText(value.name, ignoreCase = true).performClick()
            ui.runOnIdle { assertEquals(value, sort) }
        }
        ui.onNodeWithText("Your rewards").performClick()
        ui.onNodeWithText("Canacona").performClick()
        ui.onNodeWithText("Add footprint").performClick()
        ui.runOnIdle { check(wallet && area && add) }
    }

    @Test fun reactionsAndReportStatus() {
        val post = CommunityFootprint("post", DestinationSummary("dest", "Cola Beach", null, null, null, null, null, null),
            emptySet(), "Quiet before breakfast.", null, true, java.time.LocalDate.of(2026, 12, 12),
            14, 7, emptySet(), "beach")
        val events = mutableListOf<ReactionKind>()
        ui.activityRule.scenario.onActivity { activity ->
            activity.setContentForPhaseTwo { CommunityFootprintStickerCard(post, true, {}) { events.add(it) } }
        }
        ui.onNodeWithText("Verified report", substring = true).assertExists()
        ui.onNodeWithText("Anonymous").assertExists()
        ui.onNodeWithText("Same experience").performClick()
        ui.onNodeWithText("Helpful").performClick()
        ui.runOnIdle { assertEquals(listOf(ReactionKind.SAME_EXPERIENCE, ReactionKind.HELPFUL), events) }
    }

    @Test fun openPlaceUsesFootprintDestination() {
        val item = CommunityFootprint("post", DestinationSummary("dest", "Cola Beach", null, null, null, null, null, null),
            emptySet(), null, null, true, java.time.LocalDate.of(2026, 12, 12), 0, 0, emptySet())
        var destination: String? = null
        ui.activityRule.scenario.onActivity { activity ->
            activity.setContentForPhaseTwo { DetailContent(item, true, {}) { destination = it } }
        }
        ui.onNodeWithText("Open place").performScrollTo().performClick()
        ui.runOnIdle { assertEquals("dest", destination) }
    }

    @Test fun liveFootprintDraft() {
        org.junit.Assume.assumeTrue(BuildConfig.APP_MODE == "DEMO" &&
            androidx.test.platform.app.InstrumentationRegistry.getArguments().getString("refine") == "true")
        ui.activityRule.scenario.onActivity { activity ->
            activity.setContentForPhaseTwo { LeaveFootprintScreen({}, {}) }
        }
        ui.waitUntil(20000) { ui.onAllNodesWithText("Preview").fetchSemanticsNodes().isNotEmpty() }
        ui.onNodeWithText("Peaceful").performScrollTo().performClick()
        ui.onNode(hasSetTextAction()).performScrollTo().performClick().performTextInput("Waves at sunset")
        ui.onNodeWithText("Post footprint").assertIsDisplayed().assertIsNotEnabled()
        ui.onNodeWithText("Waves at sunset").assertExists()
        ui.onNodeWithText("Add sticker").performScrollTo().performClick()
        ui.onNodeWithContentDescription("Coffee cup").performClick()
        ui.onNodeWithText("Use sticker").performClick()
        ui.onNodeWithText("Post footprint").assertIsEnabled()
    }

    @Test fun stickerReplacement() {
        var chosen: String? = null
        ui.activityRule.scenario.onActivity { activity ->
            activity.setContentForPhaseTwo { StickerPicker("bus", { chosen = it }, {}) }
        }
        ui.onNodeWithContentDescription("Coffee cup").performClick()
        ui.onNodeWithContentDescription("Reusable bottle").performClick()
        ui.onNodeWithText("Use sticker").performClick()
        ui.runOnIdle { assertEquals("water_bottle", chosen) }
    }

    private fun MainActivity.setContentForPhaseTwo(content: @Composable () -> Unit) {
        setContent { RovaTheme { content() } }
    }
}
