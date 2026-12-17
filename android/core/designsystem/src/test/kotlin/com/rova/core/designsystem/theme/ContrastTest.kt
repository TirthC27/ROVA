package com.rova.core.designsystem.theme

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import com.rova.core.model.VisualTheme
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * WCAG 2.x contrast verification for all four palettes (Task 5.2).
 * Body text >= 4.5:1; large text, icons and semantic colours >= 3:1.
 */
class ContrastTest {

    private val palettes = mapOf(
        "Beach light" to RovaPalettes.BeachLight,
        "Beach dark" to RovaPalettes.BeachDark,
        "Mountain light" to RovaPalettes.MountainLight,
        "Mountain dark" to RovaPalettes.MountainDark,
    )

    @Test
    fun ratioMatchesWcagReferenceValues() {
        assertEquals(21.0, RovaContrast.ratio(Color.Black, Color.White), 0.01)
        assertEquals(1.0, RovaContrast.ratio(Color(0xFF777777), Color(0xFF777777)), 0.0001)
        // #767676 on white is the well-known 4.54:1 AA boundary grey.
        assertEquals(4.54, RovaContrast.ratio(Color(0xFF767676), Color.White), 0.01)
    }

    @Test
    fun everyPaletteMeetsTextAndGraphicsRequirements() {
        palettes.forEach { (name, colors) ->
            val violations = RovaContrastRules.paletteViolations(colors)
            assertTrue("$name: $violations", violations.isEmpty())
        }
    }

    @Test
    fun bodyTextRolesReachFourPointFiveOnAllSurfaces() {
        palettes.forEach { (name, c) ->
            listOf(c.background, c.surface, c.surfaceCard).forEach { bg ->
                listOf(c.textPrimary, c.textSecondary).forEach { fg ->
                    val ratio = RovaContrast.ratio(fg, bg)
                    assertTrue("$name: ${fg.hex()} on ${bg.hex()} = $ratio", ratio >= RovaContrast.BODY_TEXT_MIN)
                }
            }
            val button = RovaContrast.ratio(c.onPrimary, c.primaryStrong)
            assertTrue("$name: onPrimary on primaryStrong = $button", button >= RovaContrast.BODY_TEXT_MIN)
        }
    }

    @Test
    fun semanticColoursAreVisibleOnCardsInEveryPalette() {
        palettes.forEach { (name, colors) ->
            val semantic = RovaPalettes.semantic(colors.isDark)
            val violations = RovaContrastRules.semanticViolations(colors, semantic)
            assertTrue("$name: $violations", violations.isEmpty())
        }
    }

    @Test
    fun semanticColoursAreThemeIndependent() {
        listOf(false, true).forEach { dark ->
            val beach = RovaThemeTokens.BuiltIn.colors(VisualTheme.BEACH, dark)
            val mountain = RovaThemeTokens.BuiltIn.colors(VisualTheme.MOUNTAIN, dark)
            // Same semantic set is used for both themes; only light/dark selects it.
            assertEquals(RovaPalettes.semantic(beach.isDark), RovaPalettes.semantic(mountain.isDark))
        }
    }

    @Test
    fun approvedBeachPaletteIsUnchanged() {
        val c = RovaPalettes.BeachLight
        assertEquals(0xFF432719.toInt(), c.textPrimary.toArgb()) // Espresso
        assertEquals(0xFFBD623E.toInt(), c.primary.toArgb()) // Burnt Terracotta
        assertEquals(0xFFFAF3E7.toInt(), c.background.toArgb()) // Warm Ivory
        assertEquals(0xFFA9433E.toInt(), c.primaryStrong.toArgb()) // deep terracotta
        assertEquals(0xFFF5E9E6.toInt(), c.surface.toArgb()) // blush
        assertEquals(0xFF8C9572.toInt(), c.illustrationFoliage.toArgb()) // sage
        assertEquals(0xFF80ABA7.toInt(), c.illustrationWater.toArgb()) // dusty teal
        assertEquals(TokenApproval.APPROVED, RovaPalettes.approval(VisualTheme.BEACH, dark = false))
    }

    /**
     * Documented finding (ADR-A101): approved Burnt Terracotta fails body-text contrast on Warm
     * Ivory, so it is kept for graphics and large text only and body text routes to #A9433E.
     */
    @Test
    fun burntTerracottaIsGraphicsOnlyAndTextRoutesToDeepTerracotta() {
        val c = RovaPalettes.BeachLight
        val terracottaOnIvory = RovaContrast.ratio(c.primary, c.background)
        assertTrue("expected < 4.5, was $terracottaOnIvory", terracottaOnIvory < RovaContrast.BODY_TEXT_MIN)
        assertTrue("expected >= 3.0, was $terracottaOnIvory", terracottaOnIvory >= RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN)
        val whiteOnTerracotta = RovaContrast.ratio(c.onPrimary, c.primary)
        assertTrue("white on #BD623E expected < 4.5, was $whiteOnTerracotta", whiteOnTerracotta < RovaContrast.BODY_TEXT_MIN)
        assertEquals(0xFFA9433E.toInt(), c.textAccent.toArgb())
        assertTrue(RovaContrast.ratio(c.textAccent, c.background) >= RovaContrast.BODY_TEXT_MIN)
        assertTrue(RovaContrast.ratio(c.onPrimary, c.primaryStrong) >= RovaContrast.BODY_TEXT_MIN)
    }

    @Test
    fun textOverPhotosStaysReadableOnTheScrim() {
        palettes.forEach { (name, colors) ->
            assertTrue("$name: ${RovaContrastRules.scrimViolations(colors)}", RovaContrastRules.scrimViolations(colors).isEmpty())
        }
    }

    @Test
    fun contrastRulesRejectAnUnreadablePalette() {
        val unreadable = RovaPalettes.MountainLight.copy(textSecondary = Color(0xFFB0B8B0))
        val violations = RovaContrastRules.paletteViolations(unreadable)
        assertTrue(violations.any { it.description.startsWith("textSecondary on background") })
    }

    private fun Color.hex(): String = "#%08X".format(toArgb())
}
