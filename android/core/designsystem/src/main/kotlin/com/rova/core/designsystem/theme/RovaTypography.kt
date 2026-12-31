package com.rova.core.designsystem.theme

import androidx.compose.runtime.Immutable
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

import androidx.compose.ui.text.ExperimentalTextApi
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontVariation
import com.rova.core.designsystem.R

@OptIn(ExperimentalTextApi::class)
private fun variableFamily(resource: Int) = FontFamily(
    *listOf(400, 500, 600, 700).map { weight ->
        Font(resource, weight = FontWeight(weight),
            variationSettings = FontVariation.Settings(FontVariation.weight(weight)))
    }.toTypedArray(),
)

/** Locally bundled OFL faces. Android supplies fallback glyphs and accessibility scaling. */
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

    /** Compact metadata stays legible at small sizes. */
    val technical = TextStyle(fontFamily = technicalFamily, fontWeight = FontWeight.Normal, fontSize = 13.sp, lineHeight = 18.sp)

    internal fun material(): androidx.compose.material3.Typography {
        val defaults = androidx.compose.material3.Typography()
        fun TextStyle.heading() = copy(fontFamily = displayFamily, fontWeight = FontWeight.SemiBold)
        fun TextStyle.copyFace() = copy(fontFamily = bodyFamily)
        return with(defaults) {
            copy(
                displayLarge = displayLarge.heading(), displayMedium = displayMedium.heading(), displaySmall = displaySmall.heading(),
                headlineLarge = headlineLarge.heading(), headlineMedium = headlineMedium.heading(), headlineSmall = headlineSmall.heading(),
                titleLarge = titleLarge.heading(), titleMedium = titleMedium.heading(), titleSmall = titleSmall.heading(),
                bodyLarge = bodyLarge.copyFace(), bodyMedium = bodyMedium.copyFace(), bodySmall = bodySmall.copyFace(),
                labelLarge = labelLarge.copyFace(), labelMedium = labelMedium.copyFace(), labelSmall = labelSmall.copyFace(),
            )
        }
    }

    companion object {
        private val bodyFace = variableFamily(R.font.manrope)
        val Default = RovaTypography(
            displayFamily = variableFamily(R.font.spacegrotesk),
            bodyFamily = bodyFace,
            technicalFamily = bodyFace,
        )
    }
}
