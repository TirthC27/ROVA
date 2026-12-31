package com.rova.core.designsystem.component

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.UriHandler
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertHasNoClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.rova.core.designsystem.theme.RovaTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class CreditLinkTest {

    @get:Rule
    val compose = createComposeRule()

    private val opened = mutableListOf<String>()
    private val uriHandler = object : UriHandler {
        override fun openUri(uri: String) { opened += uri }
    }

    private fun show(url: String?, label: String? = null) = compose.setContent {
        CompositionLocalProvider(LocalUriHandler provides uriHandler) {
            RovaTheme { RovaCreditLink("© OpenStreetMap contributors", url, linkLabel = label) }
        }
    }

    @Test
    fun `link credit is visible, labelled and opens its URL`() {
        show("https://www.openstreetmap.org/copyright", "Open copyright and licence details")
        compose.onNodeWithText("© OpenStreetMap contributors")
            .assertIsDisplayed()
            .assertHasClickAction()
            .assert(SemanticsMatcher("click label") { it.config.getOrNull(SemanticsActions.OnClick)?.label == "Open copyright and licence details" })
            .performClick()
        assertEquals(listOf("https://www.openstreetmap.org/copyright"), opened)
    }

    @Test
    fun `credit without a URL is plain text`() {
        show(null)
        compose.onNodeWithText("© OpenStreetMap contributors").assertIsDisplayed().assertHasNoClickAction()
    }
}
