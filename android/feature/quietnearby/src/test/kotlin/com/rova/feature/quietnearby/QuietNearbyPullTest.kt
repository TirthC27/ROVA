package com.rova.feature.quietnearby

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performTouchInput
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.Freshness
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36], qualifiers = "w360dp-h720dp-mdpi")
class QuietNearbyPullTest {
    @get:Rule val compose = createComposeRule()

    private val context = RuntimeEnvironment.getApplication()
    private val content = buildContent(
        areaName = "Kushavati",
        simulated = false,
        hero = summary("hero", "Palolem Beach"),
        favourites = listOf(summary("b", "Butterfly Beach"), summary("c", "Cola Beach")),
        quiet = DataResult.Failure(RovaError.Offline),
    )
    private var refreshes by mutableIntStateOf(0)
    private var state by mutableStateOf(QuietNearbyUiState(content = UiState.Content(content, Freshness.Unknown)))

    private fun show() = compose.setContent {
        RovaTheme(reducedMotion = true) {
            QuietNearbyBody(
                state, QuietNearbyActions({}, {}, {}, {}, {}, {}, {}), {},
                { refreshes++; state = state.copy(isRefreshing = true) }, {}, {}, {},
            )
        }
    }

    private fun drag(from: Offset, by: Offset) {
        compose.onRoot().performTouchInput {
            down(from)
            repeat(20) { moveBy(by / 20f) }
            up()
        }
        compose.waitForIdle()
    }

    private val heading get() = compose.onNodeWithText("Nearby Alternatives")
    private fun navigate(name: String) =
        compose.onNodeWithContentDescription(context.getString(R.string.qn_navigate, name))

    @Test
    fun pullOnTheCardRefreshesOnceAndMovesNothing() {
        show()
        val before = heading.fetchSemanticsNode().boundsInRoot
        compose.onRoot().performTouchInput {
            down(Offset(180f, 200f))
            repeat(20) { moveBy(Offset(0f, 20f)) }
        }
        compose.waitForIdle()
        assertEquals(before, heading.fetchSemanticsNode().boundsInRoot)
        compose.onRoot().performTouchInput { up() }
        compose.waitForIdle()
        assertEquals(1, refreshes)

        drag(Offset(180f, 200f), Offset(0f, 400f))
        assertEquals(1, refreshes)
        // The content stays while the refresh runs.
        navigate("Palolem Beach").assertIsDisplayed()
    }

    @Test
    fun mostlyHorizontalDragsNeverRefresh() {
        show()
        // Over the title, which has no horizontal row to take the drag, with a large vertical part.
        drag(Offset(20f, 10f), Offset(330f, 300f))
        // Over the card: the pager takes it.
        drag(Offset(330f, 200f), Offset(-300f, 250f))

        assertEquals(0, refreshes)
    }

    @Test
    fun aHorizontalSwipeStillPagesTheCard() {
        show()

        drag(Offset(330f, 200f), Offset(-280f, 30f))

        navigate("Butterfly Beach").assertIsDisplayed()
        assertEquals(0, refreshes)
    }

    @Test
    fun settleVelocityNeverOvershoots() {
        assertEquals(0f, settleVelocity(-3f, 0.5f), 0f)
        assertEquals(2f, settleVelocity(2f, 0.5f), 0f)
        assertEquals(kotlin.math.sqrt(340f) * 0.5f, settleVelocity(50f, 0.5f), 0.001f)
        assertEquals(-2f, settleVelocity(-2f, -0.5f), 0f)
        assertEquals(0f, settleVelocity(4f, 0f), 0f)
    }
}
