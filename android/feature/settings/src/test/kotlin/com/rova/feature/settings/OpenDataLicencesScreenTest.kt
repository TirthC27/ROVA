package com.rova.feature.settings

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.UriHandler
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertHasNoClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import com.rova.core.common.attribution.OpenDataAttribution
import com.rova.core.designsystem.theme.RovaTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

/** B-31 "Open data & licences". */
@RunWith(RobolectricTestRunner::class)
class OpenDataLicencesScreenTest {

    @get:Rule
    val compose = createComposeRule()

    private val opened = mutableListOf<String>()

    private fun show(openDataUrl: String?) = compose.setContent {
        CompositionLocalProvider(LocalUriHandler provides object : UriHandler {
            override fun openUri(uri: String) { opened += uri }
        }) { RovaTheme { OpenDataLicencesScreen(onBack = {}, openDataUrl = openDataUrl) } }
    }

    @Test
    fun `default configuration shows publication pending`() {
        // ROVA_OPEN_DATA_URL is empty until the ROVA-OpenData repository is published.
        show(OpenDataAttribution.openDataUrl())
        compose.onNodeWithTag(OPEN_DATA_PUBLICATION_TAG).performScrollTo()
            .assertIsDisplayed().assertTextEquals("Publication pending").assertHasNoClickAction()
    }

    @Test
    fun `published URL is shown as a link`() {
        val url = "https://github.com/TirthC27/ROVA-OpenData"
        show(OpenDataAttribution.openDataUrl(url))
        compose.onNodeWithTag(OPEN_DATA_PUBLICATION_TAG).performScrollTo()
            .assertTextEquals(url).assertHasClickAction().performClick()
        assertEquals(listOf(url), opened)
    }

    @Test
    fun `ODbL notice and licence links are present`() {
        show(null)
        compose.onNodeWithText(
            "Venue and map data © OpenStreetMap contributors, available under the Open Database License (ODbL).",
        ).assertIsDisplayed()
        compose.onNodeWithText("OpenStreetMap copyright and licence").performScrollTo().performClick()
        compose.onNodeWithText("Open Database License (ODbL)").performScrollTo().performClick()
        compose.onNodeWithText("Timezone boundaries: timezone-boundary-builder (ODbL)").performScrollTo().performClick()
        compose.onNodeWithText("ROVA publishes its OpenStreetMap-derived venue database at:").performScrollTo().assertIsDisplayed()
        assertEquals(
            listOf(
                "https://www.openstreetmap.org/copyright",
                "https://opendatacommons.org/licenses/odbl/",
                "https://github.com/evansiroky/timezone-boundary-builder",
            ),
            opened,
        )
    }
}
