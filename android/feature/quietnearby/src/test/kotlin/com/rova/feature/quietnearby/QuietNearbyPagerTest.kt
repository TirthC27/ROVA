package com.rova.feature.quietnearby

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertHeightIsAtLeast
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertWidthIsAtLeast
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.performClick
import androidx.compose.ui.unit.dp
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.Freshness
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36], qualifiers = "w360dp-h720dp-mdpi")
class QuietNearbyPagerTest {
    @get:Rule val compose = createComposeRule()

    @Test
    fun selectedPageSurvivesGoingOffline() {
        val context = RuntimeEnvironment.getApplication()
        val content = buildContent(
            areaName = "Kushavati",
            simulated = false,
            hero = summary("hero", "Palolem Beach"),
            favourites = listOf(summary("b", "Butterfly Beach")),
            quiet = com.rova.core.common.result.DataResult.Failure(com.rova.core.common.result.RovaError.Offline),
        )
        var state by mutableStateOf(QuietNearbyUiState(content = UiState.Content(content, Freshness.Unknown)))
        compose.setContent {
            RovaTheme(reducedMotion = true) {
                QuietNearbyBody(state, QuietNearbyActions({}, {}, {}, {}, {}, {}, {}), {}, {}, {}, {}, {})
            }
        }
        val secondDot = SemanticsMatcher("page 2 dot") {
            it.config.getOrNull(SemanticsActions.OnClick)?.label == context.getString(R.string.qn_show_page, 2)
        }
        compose.onAllNodesWithContentDescription(context.getString(R.string.qn_save)).onFirst()
            .assertWidthIsAtLeast(48.dp).assertHeightIsAtLeast(48.dp)
        compose.onAllNodes(secondDot).onFirst().assertHeightIsAtLeast(48.dp).performClick()
        val navigate = context.getString(R.string.qn_navigate, "Butterfly Beach")
        compose.onNodeWithContentDescription(navigate).assertIsDisplayed()

        compose.runOnIdle { state = state.copy(content = UiState.Offline(content, Freshness.Unknown)) }

        compose.onNodeWithContentDescription(navigate).assertIsDisplayed()
    }

    @Test
    fun selectedPlaceSurvivesAReorderingRefresh() {
        val context = RuntimeEnvironment.getApplication()
        val hero = summary("hero", "Palolem Beach")
        val butterfly = summary("b", "Butterfly Beach")
        val cola = summary("c", "Cola Beach")
        fun content(first: com.rova.core.model.DestinationSummary, vararg others: com.rova.core.model.DestinationSummary) =
            UiState.Content(
                buildContent(
                    areaName = "Kushavati",
                    simulated = false,
                    hero = first,
                    favourites = others.toList(),
                    quiet = com.rova.core.common.result.DataResult.Failure(com.rova.core.common.result.RovaError.Offline),
                ),
                Freshness.Unknown,
            )
        var state by mutableStateOf(QuietNearbyUiState(content = content(hero, butterfly, cola)))
        compose.setContent {
            RovaTheme(reducedMotion = true) {
                QuietNearbyBody(state, QuietNearbyActions({}, {}, {}, {}, {}, {}, {}), {}, {}, {}, {}, {})
            }
        }
        compose.onAllNodes(            SemanticsMatcher("page 2 dot") {
                it.config.getOrNull(SemanticsActions.OnClick)?.label == context.getString(R.string.qn_show_page, 2)
            },
        ).onFirst().performClick()
        val navigate = context.getString(R.string.qn_navigate, "Butterfly Beach")
        compose.onNodeWithContentDescription(navigate).assertIsDisplayed()
        // The selected place moves to the last page, then becomes the first.
        compose.runOnIdle { state = state.copy(content = content(hero, cola, butterfly)) }
        compose.onNodeWithContentDescription(navigate).assertIsDisplayed()
        compose.runOnIdle { state = state.copy(content = content(butterfly, hero, cola)) }
        compose.onNodeWithContentDescription(navigate).assertIsDisplayed()
    }
}
