package com.rova.core.designsystem.theme

import androidx.test.core.app.ApplicationProvider
import com.rova.core.model.VisualTheme
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** Loads the real merged asset through the Android asset manager. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36])
class TokenSourceTest {

    @Before
    fun setUp() = RovaTokenSource.clearCache()

    @After
    fun tearDown() = RovaTokenSource.clearCache()

    @Test
    fun loadsTheBundledTokenFile() {
        val result = RovaTokenSource.load(ApplicationProvider.getApplicationContext())
        assertEquals(emptyList<String>(), result.warnings)
        assertEquals(TokenOrigin.TOKEN_FILE, result.tokens.palette(VisualTheme.MOUNTAIN, dark = false).origin)
        assertEquals(TokenOrigin.TOKEN_FILE, result.tokens.palette(VisualTheme.BEACH, dark = true).origin)
        assertEquals(TokenApproval.APPROVED, result.tokens.approval(VisualTheme.BEACH, dark = false))
        assertEquals(TokenApproval.PROPOSED_PENDING_APPROVAL, result.tokens.approval(VisualTheme.MOUNTAIN, dark = true))
    }

    @Test
    fun resultIsCachedForTheProcess() {
        val context = ApplicationProvider.getApplicationContext<android.content.Context>()
        assertSame(RovaTokenSource.load(context), RovaTokenSource.load(context))
    }
}
