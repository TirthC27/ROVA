package com.rova.core.designsystem.theme

import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color

/**
 * Brand/surface colour roles shared by Beach and Mountain themes. Screens use these roles,
 * never hard-coded colours, so a theme switch never changes layout.
 *
 * Text roles: [textPrimary], [textSecondary] and [textAccent] meet WCAG 4.5:1 on
 * [background], [surface], [surfaceSecondary] and [surfaceCard] (verified by
 * `ContrastTest`). [primary] is a graphics/large-text colour only (3:1); body text that
 * should look "accented" uses [textAccent]. See ADR-A101.
 */
@Immutable
data class RovaColors(
    val background: Color,
    val surface: Color,
    val surfaceSecondary: Color,
    val surfaceCard: Color,
    /** Brand accent for icons, large text, selected outlines and the brand symbol (>= 3:1). */
    val primary: Color,
    /** Content on [primaryStrong] (>= 4.5:1) and icons on [primary] (>= 3:1). */
    val onPrimary: Color,
    /** Stronger primary for buttons when contrast requires it (Beach: deep terracotta). */
    val primaryStrong: Color,
    val textPrimary: Color,
    val textSecondary: Color,
    val accentMuted: Color,
    val outline: Color,
    val illustrationFoliage: Color,
    val illustrationWater: Color,
    val scrim: Color,
    val isDark: Boolean,
    /**
     * Accent colour for body-size text and links (>= 4.5:1). Beach light routes this to the
     * documented accessible deep terracotta #A9433E because the approved Burnt Terracotta
     * #BD623E measures 3.82:1 on Warm Ivory and fails body-text contrast (ADR-A101).
     */
    val textAccent: Color = primaryStrong,
    /** Text and icons drawn over [scrim] on photographs (>= 4.5:1 over the scrim). */
    val onScrim: Color = Color.White,
) {
    /** Dark ink beneath reversed text, including in light appearance. */
    val photoShade: Color get() = if (isDark) background else textPrimary
}

/**
 * Semantic status colours. Identical roles in both themes and never replaced by brand
 * accents. Always paired with text or an icon (colour is never the only signal).
 */
@Immutable
data class RovaSemanticColors(
    val crowdLow: Color,
    val crowdModerate: Color,
    val crowdHigh: Color,
    val crowdUnknown: Color,
    val onCrowd: Color,
    val success: Color,
    val error: Color,
    val onError: Color,
    val warning: Color,
    /** Text and icons on [success] (points badge, verified states). */
    val onSuccess: Color = onCrowd,
)

/** Token approval status, surfaced in the debug component catalog. */
enum class TokenApproval { APPROVED, PROPOSED_PENDING_APPROVAL }
