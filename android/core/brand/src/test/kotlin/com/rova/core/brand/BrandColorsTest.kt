package com.rova.core.brand

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import com.rova.core.designsystem.theme.RovaContrast
import com.rova.core.designsystem.theme.RovaPaletteId
import com.rova.core.designsystem.theme.RovaThemeTokens
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** Theme colouring of the brand (brand rules §6). Same geometry everywhere; only colour changes. */
class BrandColorsTest {

    private fun colorsOf(id: RovaPaletteId) = RovaThemeTokens.BuiltIn.palettes.getValue(id).colors

    @Test
    fun beachLightUsesTerracottaSymbolAndEspressoWordmark() {
        val brand = RovaBrandColors.resolve(colorsOf(RovaPaletteId.BEACH_LIGHT), RovaBrandTreatment.Auto)
        assertEquals(0xFFBD623E.toInt(), brand.symbol.toArgb())
        assertEquals(0xFF432719.toInt(), brand.wordmark.toArgb())
    }

    @Test
    fun mountainLightUsesPrimaryAndTextTokens() {
        val colors = colorsOf(RovaPaletteId.MOUNTAIN_LIGHT)
        val brand = RovaBrandColors.resolve(colors, RovaBrandTreatment.Auto)
        assertEquals(colors.primary, brand.symbol)
        assertEquals(colors.textPrimary, brand.wordmark)
        // Proposed Misty Pine tokens (A-BRAND-02).
        assertEquals(0xFF25493F.toInt(), brand.symbol.toArgb())
        assertEquals(0xFF263D32.toInt(), brand.wordmark.toArgb())
    }

    @Test
    fun darkAppearanceUsesTheReversedSingleColourTreatment() {
        listOf(RovaPaletteId.BEACH_DARK, RovaPaletteId.MOUNTAIN_DARK).forEach { id ->
            val colors = colorsOf(id)
            val brand = RovaBrandColors.resolve(colors, RovaBrandTreatment.Auto)
            assertEquals(id.key, colors.textPrimary, brand.symbol)
            assertEquals(id.key, brand.symbol, brand.wordmark)
        }
    }

    @Test
    fun reversedTreatmentOnPhotosUsesOnScrimInEveryPalette() {
        RovaPaletteId.entries.forEach { id ->
            val colors = colorsOf(id)
            val brand = RovaBrandColors.resolve(colors, RovaBrandTreatment.Reversed)
            assertEquals(id.key, colors.onScrim, brand.symbol)
            assertEquals(id.key, colors.onScrim, brand.wordmark)
            val overScrim = RovaContrast.ratio(brand.wordmark, RovaContrast.compositeOver(colors.scrim, Color.White))
            assertTrue("${id.key}: reversed mark over a scrimmed white photo = $overScrim", overScrim >= RovaContrast.BODY_TEXT_MIN)
        }
    }

    @Test
    fun brandColoursAreLegibleOnTheirBackgroundInEveryPalette() {
        RovaPaletteId.entries.forEach { id ->
            val colors = colorsOf(id)
            val brand = RovaBrandColors.resolve(colors, RovaBrandTreatment.Auto)
            val symbol = RovaContrast.ratio(brand.symbol, colors.background)
            val wordmark = RovaContrast.ratio(brand.wordmark, colors.background)
            assertTrue("${id.key}: symbol $symbol", symbol >= RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN)
            assertTrue("${id.key}: wordmark $wordmark", wordmark >= RovaContrast.BODY_TEXT_MIN)
        }
    }
}
