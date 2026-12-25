package com.rova.feature.hiddengems

import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.Attribution
import com.rova.core.model.DestinationSummary
import com.rova.core.model.HiddenGem
import com.rova.core.model.Photo
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** Gem photos are shown only with their credit, as on the destination page (A-INV-04, CC-20). */
@RunWith(RobolectricTestRunner::class)
@Config(qualifiers = "w411dp-h891dp")
class HiddenGemsPhotoCreditTest {

    @get:Rule
    val compose = createComposeRule()

    private val commons = Attribution(
        sourceName = "Wikimedia Commons", licenseName = "CC BY-SA 4.0", licenseUrl = "https://creativecommons.org/licenses/by-sa/4.0/",
        text = "Photo: A. Photographer, Wikimedia Commons", sourceUrl = null,
    )
    private val credited = Photo("https://upload.wikimedia.org/x.jpg", 800, 600, commons.text, commons.licenseName, null, credit = commons)
    private val bare = Photo("https://example.org/x.jpg", 800, 600, attribution = null, license = null, altText = null)

    private fun gem(photo: Photo?) = HiddenGem(
        id = "g1",
        destination = DestinationSummary("g1", "Gem", null, null, photo, null, 1_000.0, null, isHiddenGem = true),
        summary = null,
        whyHidden = null,
    )

    @Test
    fun `credit lines are attribution then licence, without repeating it`() {
        assertEquals(listOf("Photo: A. Photographer, Wikimedia Commons", "CC BY-SA 4.0"), credited.creditLines())
        val inText = credited.copy(credit = commons.copy(text = "© A. Photographer, CC BY-SA 4.0"))
        assertEquals(listOf("© A. Photographer, CC BY-SA 4.0"), inText.creditLines())
        assertEquals(emptyList<String>(), bare.creditLines())
    }

    @Test
    fun `an uncredited photo is never shown`() {
        assertNull(gem(bare).creditedPhoto())
        assertNull(gem(null).creditedPhoto())
        assertEquals(credited, gem(credited).creditedPhoto())
    }

    @Test
    fun `the credit button opens the attribution and licence`() {
        compose.setContent { RovaTheme { PhotoCreditButton(credited) } }
        compose.onNodeWithTag(PHOTO_CREDIT_TAG).assertIsDisplayed().assertHasClickAction()
        compose.onNodeWithContentDescription("Photo credit").performClick()
        compose.onNodeWithText("Photo: A. Photographer, Wikimedia Commons\nCC BY-SA 4.0").assertIsDisplayed()
    }

    @Test
    fun `no credit draws no button`() {
        compose.setContent { RovaTheme { PhotoCreditButton(bare) } }
        assertTrue(compose.onAllNodes(hasTestTag(PHOTO_CREDIT_TAG)).fetchSemanticsNodes().isEmpty())
    }
}
