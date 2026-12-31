package com.rova.core.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.UriHandler
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.Attribution
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class SourceCreditsTest {

    @get:Rule
    val compose = createComposeRule()

    private val opened = mutableListOf<String>()

    private fun show(content: @Composable () -> Unit) = compose.setContent {
        CompositionLocalProvider(LocalUriHandler provides object : UriHandler {
            override fun openUri(uri: String) { opened += uri }
        }) { RovaTheme { content() } }
    }

    @Test
    fun `static venue credit opens the OSM copyright page`() {
        show { VenueDataCredit() }
        compose.onNodeWithText("Venue data © OpenStreetMap contributors").assertIsDisplayed().performClick()
        assertEquals(listOf("https://www.openstreetmap.org/copyright"), opened)
    }

    @Test
    fun `server attributions replace the static line`() {
        val wikidata = Attribution("Wikidata", "CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/", "Data: Wikidata", null)
        show { VenueDataCredit(attributions = listOf(wikidata, wikidata)) }
        compose.onNodeWithText("Data: Wikidata · CC0 1.0").assertIsDisplayed().performClick()
        assertEquals(0, compose.onAllNodes(androidx.compose.ui.test.hasText("Venue data", substring = true)).fetchSemanticsNodes().size)
        assertEquals(listOf("https://creativecommons.org/publicdomain/zero/1.0/"), opened)
    }

    @Test
    fun `server OpenStreetMap entries show once and open the copyright page`() {
        val osm = Attribution(
            "OpenStreetMap", "ODbL 1.0", "https://opendatacommons.org/licenses/odbl/1-0/", "© OpenStreetMap contributors", null,
            attributionUrl = "https://www.openstreetmap.org/copyright",
        )
        val wikidata = Attribution("Wikidata", "CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/", "Data from Wikidata", null)
        show { VenueDataCredit(attributions = listOf(osm, wikidata, osm.copy(text = "OpenStreetMap"))) }
        assertEquals(1, compose.onAllNodes(androidx.compose.ui.test.hasText("OpenStreetMap", substring = true)).fetchSemanticsNodes().size)
        compose.onNodeWithText("© OpenStreetMap contributors · ODbL 1.0").assertIsDisplayed().performClick()
        compose.onNodeWithText("Data from Wikidata · CC0 1.0").assertIsDisplayed()
        assertEquals(listOf("https://www.openstreetmap.org/copyright"), opened)
    }

    @Test
    fun `open data notice shows the licence notice and links the server database URL`() {
        val osm = Attribution(
            "OpenStreetMap", "ODbL 1.0", null, "© OpenStreetMap contributors", null,
            licenseNotice = "Contains information from OpenStreetMap, available under the ODbL.",
            databaseUrl = "https://github.com/TirthC27/ROVA-OpenData",
        )
        show { OpenDataNotice(listOf(osm)) }
        compose.onNodeWithText("Contains information from OpenStreetMap, available under the ODbL.").assertIsDisplayed()
        compose.onNodeWithText("https://github.com/TirthC27/ROVA-OpenData", substring = true).assertIsDisplayed().performClick()
        assertEquals(listOf("https://github.com/TirthC27/ROVA-OpenData"), opened)
    }

    @Test
    fun `open data notice is empty without notice or database URL`() {
        val osm = Attribution("OpenStreetMap", "ODbL 1.0", null, "© OpenStreetMap contributors", null)
        assertEquals(false, hasOpenDataNotice(listOf(osm)))
        show { OpenDataNotice(listOf(osm.copy(databaseUrl = "javascript:alert(1)"))) }
        assertEquals(0, compose.onAllNodes(androidx.compose.ui.test.hasText("database", substring = true)).fetchSemanticsNodes().size)
    }
}
