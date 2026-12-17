package com.rova.core.designsystem.theme

import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color

/**
 * Brand/surface colour roles shared by Beach and Mountain themes. Screens use these roles,
 * never hard-coded colours, so a theme switch never changes layout.
 */
@Immutable
data class RovaColors(
    val background: Color,
    val surface: Color,
    val surfaceSecondary: Color,
    val surfaceCard: Color,
    val primary: Color,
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
)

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
)

/** Token approval status, surfaced in the debug component catalog. */
enum class TokenApproval { APPROVED, PROPOSED_PENDING_APPROVAL }
