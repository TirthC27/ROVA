package com.rova.feature.destination

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.UriHandler
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.Attribution
import com.rova.core.model.CrowdCondition
import com.rova.core.model.Destination
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** B-31: the server provenance is visible on the destination page itself, not only in a dialog. */
@RunWith(RobolectricTestRunner::class)
@Config(qualifiers = "w411dp-h891dp")
class DestinationProvenanceTest {

    @get:Rule
    val compose = createComposeRule()

    private val opened = mutableListOf<String>()

    // Location null keeps the MapLibre preview (Hilt entry point) out of the JVM test.
    private val destination = Destination(
        id = "d1", name = "Cola Beach", regionName = "South Goa", description = null, location = null, photos = emptyList(),
        crowd = CrowdCondition.Unavailable, bestTimeText = null, isWishlisted = false, related = emptyList(), updatedAt = null,
    )
    private val osm = Attribution(
        sourceName = "OpenStreetMap", licenseName = "ODbL 1.0", licenseUrl = "https://opendatacommons.org/licenses/odbl/1-0/",
        text = "© OpenStreetMap contributors", sourceUrl = null,
    )
    private val actions = DestinationActions({}, {}, {}, {}, {}, {})

    private fun show(destination: Destination) = compose.setContent {
        CompositionLocalProvider(LocalUriHandler provides object : UriHandler {
            override fun openUri(uri: String) { opened += uri }
        }) {
            RovaTheme { DestinationContent(preview = null, destination = destination, actions = actions, onNavigate = {}) }
        }
    }

    @Test
    fun `OpenStreetMap provenance is visible and opens the copyright page`() {
        show(destination.copy(provenance = osm))
        compose.onNodeWithTag(PROVENANCE_CREDIT_TAG)
            .assertIsDisplayed()
            .assertTextEquals("© OpenStreetMap contributors · ODbL 1.0")
            .assertHasClickAction()
            .performClick()
        assertEquals(listOf("https://www.openstreetmap.org/copyright"), opened)
    }

    @Test
    fun `no provenance shows no credit`() {
        show(destination)
        assertTrue(compose.onAllNodes(androidx.compose.ui.test.hasTestTag(PROVENANCE_CREDIT_TAG)).fetchSemanticsNodes().isEmpty())
    }

    private val wikidata = Attribution(
        sourceName = "Wikidata", licenseName = "CC0 1.0", licenseUrl = "https://creativecommons.org/publicdomain/zero/1.0/",
        text = "Data from Wikidata", sourceUrl = null, attributionUrl = "https://www.wikidata.org/wiki/Wikidata:Licensing",
    )

    @Test
    fun `server attributions add the other sources once, OpenStreetMap is not repeated`() {
        show(destination.copy(provenance = osm, attributions = listOf(osm, wikidata, wikidata)))
        compose.onNodeWithTag(PROVENANCE_CREDIT_TAG).assertTextEquals("© OpenStreetMap contributors · ODbL 1.0")
        compose.onNodeWithTag(ATTRIBUTION_CREDIT_TAG)
            .assertIsDisplayed()
            .assertTextEquals("Data from Wikidata · CC0 1.0")
            .performClick()
        assertEquals(listOf("https://www.wikidata.org/wiki/Wikidata:Licensing"), opened)
    }

    @Test
    fun `without provenance the server attributions are the page credit`() {
        show(destination.copy(attributions = listOf(osm)))
        assertTrue(compose.onAllNodes(androidx.compose.ui.test.hasTestTag(PROVENANCE_CREDIT_TAG)).fetchSemanticsNodes().isEmpty())
        compose.onNodeWithTag(ATTRIBUTION_CREDIT_TAG).assertTextEquals("© OpenStreetMap contributors · ODbL 1.0").performClick()
        assertEquals(listOf("https://www.openstreetmap.org/copyright"), opened)
    }

    @Test
    fun `the credit dialog shows the ODbL notice and links the server database URL`() {
        val notice = "Contains information from OpenStreetMap, which is made available here under the Open Database License (ODbL)."
        show(destination.copy(provenance = osm.copy(licenseNotice = notice, databaseUrl = "https://github.com/TirthC27/ROVA-OpenData")))
        compose.onNodeWithText("Place information").performClick()
        compose.onNodeWithTag(OPEN_DATA_NOTICE_TAG).assertIsDisplayed()
        compose.onNodeWithText(notice).assertIsDisplayed()
        compose.onNodeWithText("https://github.com/TirthC27/ROVA-OpenData", substring = true).performClick()
        assertEquals(listOf("https://github.com/TirthC27/ROVA-OpenData"), opened)
    }

    @Test
    fun `no notice and no database URL add no information entry`() {
        show(destination.copy(provenance = osm))
        assertTrue(compose.onAllNodes(androidx.compose.ui.test.hasText("Place information")).fetchSemanticsNodes().isEmpty())
    }
}
