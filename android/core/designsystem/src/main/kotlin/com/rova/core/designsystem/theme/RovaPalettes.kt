package com.rova.core.designsystem.theme

import androidx.compose.ui.graphics.Color
import com.rova.core.model.VisualTheme

/**
 * Built-in palette constants.
 *
 * - Beach light: APPROVED brand palette (Espresso #432719, Burnt Terracotta #BD623E,
 *   Warm Ivory #FAF3E7) plus the documented accessible accents (deep terracotta #A9433E,
 *   blush #F5E9E6) and illustration tokens (sage #8C9572, dusty teal #80ABA7). Compiled in
 *   and never overridable by the token file.
 * - Mountain light: PROPOSED Misty Pine tokens from ROVA_MOUNTAIN_THEME_RULES.md, pending owner
 *   approval (docs/BLOCKERS.md A-BRAND-02).
 * - Beach dark, Mountain dark: PROPOSED, derived by Kiro Local, pending owner approval (A-BRAND-02).
 *
 * The PROPOSED palettes are loaded at runtime from `assets/theme/tokens.json`
 * ([RovaTokenSource], ADR-A100); the constants below are the fallback when the file is missing
 * or invalid. Keep both in sync (`TokenParserTest` fails when they drift).
 */
object RovaPalettes {
    val BeachLight = RovaColors(
        background = Color(0xFFFAF3E7), // Warm Ivory (approved)
        surface = Color(0xFFF5E9E6), // Blush (documented accent)
        surfaceSecondary = Color(0xFFF5E9E6),
        surfaceCard = Color(0xFFFFFBF6),
        primary = Color(0xFFBD623E), // Burnt Terracotta (approved; graphics and large text only)
        onPrimary = Color(0xFFFFFFFF),
        primaryStrong = Color(0xFFA9433E), // Deep terracotta (documented accessible accent)
        textPrimary = Color(0xFF432719), // Espresso (approved)
        textSecondary = Color(0xFF6E5245),
        accentMuted = Color(0xFFD9B8A8),
        outline = Color(0xFFE4D2C8),
        illustrationFoliage = Color(0xFF8C9572), // Sage
        illustrationWater = Color(0xFF80ABA7), // Dusty teal
        scrim = Color(0x99000000),
        isDark = false,
        textAccent = Color(0xFFA9433E), // #BD623E fails 4.5:1 as body text, see ADR-A101
    )

    val BeachDark = RovaColors(
        background = Color(0xFF1D1411),
        surface = Color(0xFF291B17),
        surfaceSecondary = Color(0xFF3C2921),
        surfaceCard = Color(0xFF2C1E19),
        primary = Color(0xFFFFA47E),
        onPrimary = Color(0xFF27120D),
        primaryStrong = Color(0xFFFF9C78),
        textPrimary = Color(0xFFFFFAF3),
        textSecondary = Color(0xFFF1E7DC),
        accentMuted = Color(0xFF6E5245),
        outline = Color(0xFF7D5A49),
        illustrationFoliage = Color(0xFFA9B28E),
        illustrationWater = Color(0xFF9CC3BF),
        scrim = Color(0xB3000000),
        textAccent = Color(0xFFFFFAF3),
        onScrim = Color(0xFFFFFAF3),
        isDark = true,
    )

    val MountainLight = RovaColors(
        background = Color(0xFFEEF1ED),
        surface = Color(0xFFDEE5DB),
        surfaceSecondary = Color(0xFFDEE5DB),
        surfaceCard = Color(0xFFF7F8F3),
        primary = Color(0xFF25493F),
        onPrimary = Color(0xFFFFFFFF),
        primaryStrong = Color(0xFF1C3A32),
        textPrimary = Color(0xFF263D32),
        textSecondary = Color(0xFF4F6357),
        accentMuted = Color(0xFFA5B299),
        outline = Color(0xFFC9D3C6),
        illustrationFoliage = Color(0xFF6F8A6A),
        illustrationWater = Color(0xFF7FA3A0),
        scrim = Color(0x99000000),
        isDark = false,
    )

    val MountainDark = RovaColors(
        background = Color(0xFF111915),
        surface = Color(0xFF1A241F),
        surfaceSecondary = Color(0xFF223029),
        surfaceCard = Color(0xFF1E2A24),
        primary = Color(0xFF8FC1AF),
        onPrimary = Color(0xFF0B231B),
        primaryStrong = Color(0xFFA7D3C3),
        textPrimary = Color(0xFFFFFAF3),
        textSecondary = Color(0xFFE5ECE6),
        accentMuted = Color(0xFF52624F),
        outline = Color(0xFF34443B),
        illustrationFoliage = Color(0xFF9DB494),
        illustrationWater = Color(0xFF9CC3BF),
        scrim = Color(0xB3000000),
        textAccent = Color(0xFFFFFAF3),
        onScrim = Color(0xFFFFFAF3),
        isDark = true,
    )

    /** Theme-independent semantic colours for light appearance (Beach and Mountain). */
    val SemanticLight = RovaSemanticColors(
        crowdLow = Color(0xFF2E7D4F),
        crowdModerate = Color(0xFFA86A00),
        crowdHigh = Color(0xFFC0392B),
        crowdUnknown = Color(0xFF6F6A66),
        onCrowd = Color(0xFFFFFFFF),
        success = Color(0xFF2E7D4F),
        error = Color(0xFFB3261E),
        onError = Color(0xFFFFFFFF),
        warning = Color(0xFFA86A00),
    )

    /** Theme-independent semantic colours for dark appearance (Beach and Mountain). */
    val SemanticDark = RovaSemanticColors(
        crowdLow = Color(0xFF7CC896),
        crowdModerate = Color(0xFFF0B85A),
        crowdHigh = Color(0xFFF2897B),
        crowdUnknown = Color(0xFFB2ACA7),
        onCrowd = Color(0xFF1A1A1A),
        success = Color(0xFF7CC896),
        error = Color(0xFFF2B8B5),
        onError = Color(0xFF601410),
        warning = Color(0xFFF0B85A),
    )

    /** Built-in colours. Runtime code should prefer [RovaThemeTokens.colors]. */
    fun colors(theme: VisualTheme, dark: Boolean): RovaColors = when (theme) {
        VisualTheme.BEACH -> if (dark) BeachDark else BeachLight
        VisualTheme.MOUNTAIN -> if (dark) MountainDark else MountainLight
    }

    fun semantic(dark: Boolean): RovaSemanticColors = if (dark) SemanticDark else SemanticLight

    /** Built-in approval status. Runtime code should prefer [RovaThemeTokens.approval]. */
    fun approval(theme: VisualTheme, dark: Boolean): TokenApproval =
        if (theme == VisualTheme.BEACH && !dark) TokenApproval.APPROVED else TokenApproval.PROPOSED_PENDING_APPROVAL
}
