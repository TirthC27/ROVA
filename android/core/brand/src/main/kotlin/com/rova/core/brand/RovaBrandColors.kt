package com.rova.core.brand

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.ui.graphics.Color
import com.rova.core.designsystem.theme.RovaColors
import com.rova.core.designsystem.theme.RovaTheme

/** Where the mark sits. The geometry is identical in every treatment; only the colour changes. */
enum class RovaBrandTreatment {
    /**
     * On the theme background. Light appearance: symbol in `primary` (Beach: Burnt Terracotta
     * #BD623E; Mountain: proposed #25493F) and wordmark in `textPrimary` (Beach: Espresso
     * #432719; Mountain: proposed #263D32). Dark appearance: the reversed single-colour
     * treatment in `textPrimary`.
     */
    Auto,

    /**
     * Reversed single-colour treatment for photographs and dark artwork (for example the
     * sign-in sunset artwork), in `onScrim`. Add a scrim behind the mark if the image is light;
     * never add a shadow, stroke or glow to the geometry.
     */
    Reversed,
}

/** Resolved logo colours for one treatment. */
@Immutable
data class RovaBrandColors(val symbol: Color, val wordmark: Color) {
    companion object {
        /** Pure resolution, used by [rovaBrandColors] and by tests. */
        fun resolve(colors: RovaColors, treatment: RovaBrandTreatment): RovaBrandColors = when {
            treatment == RovaBrandTreatment.Reversed -> RovaBrandColors(colors.onScrim, colors.onScrim)
            colors.isDark -> RovaBrandColors(colors.textPrimary, colors.textPrimary)
            else -> RovaBrandColors(colors.primary, colors.textPrimary)
        }
    }
}

/** Logo colours for [treatment] in the current [RovaTheme] (Beach/Mountain × light/dark). */
@Composable
@ReadOnlyComposable
fun rovaBrandColors(treatment: RovaBrandTreatment = RovaBrandTreatment.Auto): RovaBrandColors =
    RovaBrandColors.resolve(RovaTheme.colors, treatment)
