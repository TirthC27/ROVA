package com.rova.core.designsystem.theme

import androidx.compose.ui.graphics.Color
import com.rova.core.model.VisualTheme
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class TokenParserTest {

    private val shippedFile = File("src/main/assets/theme/tokens.json")

    @Test
    fun shippedTokenFileParsesWithoutWarningsAndMatchesBuiltInFallback() {
        val result = RovaTokenParser.parse(shippedFile.readText())
        assertEquals(emptyList<String>(), result.warnings)
        listOf(RovaPaletteId.BEACH_DARK, RovaPaletteId.MOUNTAIN_LIGHT, RovaPaletteId.MOUNTAIN_DARK).forEach { id ->
            val palette = result.tokens.palettes.getValue(id)
            assertEquals(TokenOrigin.TOKEN_FILE, palette.origin)
            assertEquals(TokenApproval.PROPOSED_PENDING_APPROVAL, palette.approval)
            // The built-in constants are the fallback; they must not drift from the file.
            assertEquals("$id drifted from RovaPalettes", RovaPalettes.colors(id.visualTheme, id.dark), palette.colors)
        }
        val beach = result.tokens.palettes.getValue(RovaPaletteId.BEACH_LIGHT)
        assertEquals(TokenOrigin.BUILT_IN, beach.origin)
        assertEquals(TokenApproval.APPROVED, beach.approval)
    }

    @Test
    fun approvedBeachLightCannotBeOverriddenByTheFile() {
        val json = tokenFile(
            "beach_light" to palette(colors = validMountainLight().replace("#EEF1ED", "#000000")),
        )
        val result = RovaTokenParser.parse(json)
        assertEquals(RovaPalettes.BeachLight, result.tokens.colors(VisualTheme.BEACH, dark = false))
        assertTrue(result.warnings.single().contains("beach_light"))
    }

    @Test
    fun validPaletteFromFileReplacesTheFallback() {
        val json = tokenFile("mountain_light" to palette(colors = validMountainLight().replace("#F7F8F3", "#FFFFFF")))
        val result = RovaTokenParser.parse(json)
        assertEquals(emptyList<String>(), result.warnings)
        assertEquals(Color(0xFFFFFFFF), result.tokens.colors(VisualTheme.MOUNTAIN, dark = false).surfaceCard)
        // Palettes absent from the file keep the fallback.
        assertEquals(TokenOrigin.BUILT_IN, result.tokens.palettes.getValue(RovaPaletteId.MOUNTAIN_DARK).origin)
    }

    @Test
    fun missingRoleRejectsThePaletteAndKeepsTheFallback() {
        val json = tokenFile("mountain_light" to palette(colors = validMountainLight().replace("\"primary\": \"#25493F\",", "")))
        val result = RovaTokenParser.parse(json)
        assertEquals(RovaPalettes.MountainLight, result.tokens.colors(VisualTheme.MOUNTAIN, dark = false))
        assertTrue(result.warnings.single(), result.warnings.single().contains("missing \"primary\""))
    }

    @Test
    fun invalidColourRejectsThePalette() {
        val json = tokenFile("mountain_light" to palette(colors = validMountainLight().replace("#25493F", "green")))
        val result = RovaTokenParser.parse(json)
        assertEquals(TokenOrigin.BUILT_IN, result.tokens.palettes.getValue(RovaPaletteId.MOUNTAIN_LIGHT).origin)
        assertTrue(result.warnings.single().contains("invalid colour"))
    }

    @Test
    fun lowContrastPaletteIsRejected() {
        val json = tokenFile("mountain_light" to palette(colors = validMountainLight().replace("#4F6357", "#C0C8C0")))
        val result = RovaTokenParser.parse(json)
        assertEquals(RovaPalettes.MountainLight, result.tokens.colors(VisualTheme.MOUNTAIN, dark = false))
        assertTrue(result.warnings.single(), result.warnings.single().contains("contrast too low"))
    }

    @Test
    fun approvedRequiresApproverAndDate() {
        val withoutApprover = RovaTokenParser.parse(tokenFile("mountain_light" to palette(approval = "APPROVED")))
        assertEquals(TokenApproval.PROPOSED_PENDING_APPROVAL, withoutApprover.tokens.approval(VisualTheme.MOUNTAIN, dark = false))
        assertTrue(withoutApprover.warnings.single().contains("approvedBy"))

        val approved = RovaTokenParser.parse(
            tokenFile("mountain_light" to palette(approval = "APPROVED", extra = "\"approvedBy\": \"Owner\", \"approvedOn\": \"2027-01-05\",")),
        )
        assertEquals(TokenApproval.APPROVED, approved.tokens.approval(VisualTheme.MOUNTAIN, dark = false))
    }

    @Test
    fun malformedOrUnsupportedFilesFallBackCompletely() {
        listOf("not json", "[]", "{\"schemaVersion\": 2, \"palettes\": {}}", "{\"schemaVersion\": 1}").forEach { text ->
            val result = RovaTokenParser.parse(text)
            assertEquals(text, RovaThemeTokens.BuiltIn, result.tokens)
            assertEquals(text, 1, result.warnings.size)
        }
    }

    @Test
    fun unknownPaletteAndRoleProduceWarningsOnly() {
        val json = tokenFile(
            "forest_light" to palette(),
            "mountain_light" to palette(colors = validMountainLight().replace("\"scrim\"", "\"sparkle\": \"#FFFFFF\", \"scrim\"")),
        )
        val result = RovaTokenParser.parse(json)
        assertEquals(TokenOrigin.TOKEN_FILE, result.tokens.palettes.getValue(RovaPaletteId.MOUNTAIN_LIGHT).origin)
        assertEquals(2, result.warnings.size)
    }

    @Test
    fun parseColorAcceptsRgbAndArgbOnly() {
        assertEquals(Color(0xFF25493F), RovaTokenParser.parseColor("#25493F"))
        assertEquals(Color(0x99000000), RovaTokenParser.parseColor("#99000000"))
        assertNull(RovaTokenParser.parseColor("25493F"))
        assertNull(RovaTokenParser.parseColor("#2549"))
        assertNull(RovaTokenParser.parseColor("#GG493F"))
    }

    private fun tokenFile(vararg palettes: Pair<String, String>): String =
        "{ \"schemaVersion\": 1, \"palettes\": { " +
            palettes.joinToString(", ") { (key, body) -> "\"$key\": $body" } + " } }"

    private fun palette(
        approval: String = "PROPOSED_PENDING_APPROVAL",
        extra: String = "",
        colors: String = validMountainLight(),
    ): String = "{ \"approval\": \"$approval\", $extra \"source\": \"test\", \"colors\": $colors }"

    private fun validMountainLight(): String = """
        {
          "background": "#EEF1ED", "surface": "#DEE5DB", "surfaceSecondary": "#DEE5DB",
          "surfaceCard": "#F7F8F3", "primary": "#25493F", "onPrimary": "#FFFFFF",
          "primaryStrong": "#1C3A32", "textPrimary": "#263D32", "textSecondary": "#4F6357",
          "accentMuted": "#A5B299", "outline": "#C9D3C6", "illustrationFoliage": "#6F8A6A",
          "illustrationWater": "#7FA3A0", "scrim": "#99000000"
        }
    """.trimIndent()
}
