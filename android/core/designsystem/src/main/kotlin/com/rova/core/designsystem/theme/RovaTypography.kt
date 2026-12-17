package com.rova.core.designsystem.theme

import androidx.compose.runtime.Immutable
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

/**
 * Typography tokens. Font families are configurable; no unapproved font is final and no
 * font file is bundled (docs/BLOCKERS.md A-BRAND-03, ADR-A007). All sizes are in `sp`, so
 * system font scaling up to 200% applies; components grow with the text instead of clipping it.
 *
 * INTERIM: [technicalFamily] uses the platform monospace until the owner approves a font
 * (IBM Plex Mono is a recorded candidate only). [displayFamily]/[bodyFamily] use the
 * platform sans-serif.
 *
 * To switch fonts once approved, pass `RovaTypography.Interim.copy(technicalFamily = ...)` (or a
 * new instance) to `RovaTheme(typography = ...)`; every style below is derived from the families.
 */
@Immutable
data class RovaTypography(
    val displayFamily: FontFamily,
    val bodyFamily: FontFamily,
    val technicalFamily: FontFamily,
) {
    val display = TextStyle(fontFamily = displayFamily, fontWeight = FontWeight.SemiBold, fontSize = 34.sp, lineHeight = 40.sp)
    val headline = TextStyle(fontFamily = displayFamily, fontWeight = FontWeight.SemiBold, fontSize = 26.sp, lineHeight = 32.sp)
    val title = TextStyle(fontFamily = displayFamily, fontWeight = FontWeight.SemiBold, fontSize = 20.sp, lineHeight = 26.sp)
    val titleSmall = TextStyle(fontFamily = displayFamily, fontWeight = FontWeight.SemiBold, fontSize = 16.sp, lineHeight = 22.sp)
    val body = TextStyle(fontFamily = bodyFamily, fontWeight = FontWeight.Normal, fontSize = 16.sp, lineHeight = 22.sp)
    val bodySmall = TextStyle(fontFamily = bodyFamily, fontWeight = FontWeight.Normal, fontSize = 14.sp, lineHeight = 20.sp)
    val label = TextStyle(fontFamily = bodyFamily, fontWeight = FontWeight.Medium, fontSize = 14.sp, lineHeight = 18.sp)

    /** Small label for tags and badges (regular-weight family, no extra letter spacing). */
    val labelSmall = TextStyle(fontFamily = bodyFamily, fontWeight = FontWeight.Medium, fontSize = 12.sp, lineHeight = 16.sp)

    /** Technical monospace label (regular weight, no excessive letter spacing). */
    val technical = TextStyle(fontFamily = technicalFamily, fontWeight = FontWeight.Normal, fontSize = 13.sp, lineHeight = 18.sp)

    companion object {
        val Interim = RovaTypography(
            displayFamily = FontFamily.SansSerif,
            bodyFamily = FontFamily.SansSerif,
            technicalFamily = FontFamily.Monospace,
        )
    }
}
