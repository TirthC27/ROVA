package com.rova.core.designsystem.theme

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import java.util.Locale
import kotlin.math.pow

/**
 * WCAG 2.x relative luminance and contrast ratio.
 * https://www.w3.org/TR/WCAG21/#dfn-contrast-ratio
 */
object RovaContrast {
    /** Body text (WCAG 1.4.3 AA). */
    const val BODY_TEXT_MIN: Double = 4.5

    /** Large text (>= 18 pt, or >= 14 pt bold), icons and graphical objects (WCAG 1.4.3 / 1.4.11). */
    const val LARGE_TEXT_AND_GRAPHICS_MIN: Double = 3.0

    fun relativeLuminance(color: Color): Double {
        val argb = color.toArgb()
        fun channel(value: Int): Double {
            val c = value / 255.0
            return if (c <= 0.03928) c / 12.92 else ((c + 0.055) / 1.055).pow(2.4)
        }
        val r = channel((argb shr 16) and 0xFF)
        val g = channel((argb shr 8) and 0xFF)
        val b = channel(argb and 0xFF)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    }

    /**
     * Contrast ratio between [foreground] and an opaque [background]. A translucent
     * foreground is composited over the background first; a translucent background is
     * composited over [backdrop].
     */
    fun ratio(foreground: Color, background: Color, backdrop: Color = Color.White): Double {
        val opaqueBackground = compositeOver(background, backdrop)
        val opaqueForeground = compositeOver(foreground, opaqueBackground)
        val l1 = relativeLuminance(opaqueForeground)
        val l2 = relativeLuminance(opaqueBackground)
        val lighter = maxOf(l1, l2)
        val darker = minOf(l1, l2)
        return (lighter + 0.05) / (darker + 0.05)
    }

    /** Source-over compositing in sRGB, as the renderer does for solid fills. */
    fun compositeOver(top: Color, bottom: Color): Color {
        val a = top.alpha
        if (a >= 1f) return top
        val opaqueBottom = if (bottom.alpha >= 1f) bottom else compositeOver(bottom, Color.White)
        return Color(
            red = top.red * a + opaqueBottom.red * (1 - a),
            green = top.green * a + opaqueBottom.green * (1 - a),
            blue = top.blue * a + opaqueBottom.blue * (1 - a),
            alpha = 1f,
        )
    }
}

/**
 * The colour pairs every palette must satisfy. Used by unit tests and by [RovaTokenParser]
 * to reject a token file that would ship unreadable text.
 */
object RovaContrastRules {
    data class Requirement(
        val description: String,
        val minimum: Double,
        val foreground: (RovaColors) -> Color,
        val background: (RovaColors) -> Color,
    )

    data class Violation(val description: String, val ratio: Double, val minimum: Double) {
        override fun toString(): String =
            String.format(Locale.ROOT, "%s: %.2f:1 < %.1f:1", description, ratio, minimum)
    }

    private val textSurfaces: List<Pair<String, (RovaColors) -> Color>> = listOf(
        "background" to { c -> c.background },
        "surface" to { c -> c.surface },
        "surfaceSecondary" to { c -> c.surfaceSecondary },
        "surfaceCard" to { c -> c.surfaceCard },
    )

    val palette: List<Requirement> = buildList {
        val bodyText: List<Pair<String, (RovaColors) -> Color>> = listOf(
            "textPrimary" to { c -> c.textPrimary },
            "textSecondary" to { c -> c.textSecondary },
            "textAccent" to { c -> c.textAccent },
        )
        bodyText.forEach { (fgName, fg) ->
            textSurfaces.forEach { (bgName, bg) ->
                add(Requirement("$fgName on $bgName (body text)", RovaContrast.BODY_TEXT_MIN, fg, bg))
            }
        }
        add(Requirement("onPrimary on primaryStrong (button text)", RovaContrast.BODY_TEXT_MIN, { it.onPrimary }, { it.primaryStrong }))
        add(Requirement("onPrimary on primary (icons)", RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN, { it.onPrimary }, { it.primary }))
        listOf<Pair<String, (RovaColors) -> Color>>(
            "background" to { c -> c.background },
            "surfaceCard" to { c -> c.surfaceCard },
            "surfaceSecondary" to { c -> c.surfaceSecondary },
        ).forEach { (bgName, bg) ->
            add(Requirement("primary on $bgName (icons, large text, brand symbol)", RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN, { it.primary }, bg))
            add(Requirement("primaryStrong on $bgName (selected indicators)", RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN, { it.primaryStrong }, bg))
        }
    }

    /** Semantic colours must stay visible (>= 3:1) on cards; their "on" colours are text. */
    fun semanticViolations(colors: RovaColors, semantic: RovaSemanticColors): List<Violation> {
        val card = colors.surfaceCard
        val checks = listOf(
            Triple("crowdLow on surfaceCard", semantic.crowdLow to card, RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN),
            Triple("crowdModerate on surfaceCard", semantic.crowdModerate to card, RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN),
            Triple("crowdHigh on surfaceCard", semantic.crowdHigh to card, RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN),
            Triple("crowdUnknown on surfaceCard", semantic.crowdUnknown to card, RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN),
            Triple("success on surfaceCard", semantic.success to card, RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN),
            Triple("error on surfaceCard", semantic.error to card, RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN),
            Triple("warning on surfaceCard", semantic.warning to card, RovaContrast.LARGE_TEXT_AND_GRAPHICS_MIN),
            Triple("onSuccess on success (badge text)", semantic.onSuccess to semantic.success, RovaContrast.BODY_TEXT_MIN),
            Triple("onError on error (text)", semantic.onError to semantic.error, RovaContrast.BODY_TEXT_MIN),
        )
        return checks.mapNotNull { (name, pair, min) ->
            val ratio = RovaContrast.ratio(pair.first, pair.second)
            if (ratio + EPSILON < min) Violation(name, ratio, min) else null
        }
    }

    /** Text over photographs sits on [RovaColors.scrim]; checked against a white photo (worst case). */
    fun scrimViolations(colors: RovaColors): List<Violation> {
        val scrimOverWhite = RovaContrast.compositeOver(colors.scrim, Color.White)
        val ratio = RovaContrast.ratio(colors.onScrim, scrimOverWhite)
        return if (ratio + EPSILON < RovaContrast.BODY_TEXT_MIN) {
            listOf(Violation("onScrim on scrim over a white photo", ratio, RovaContrast.BODY_TEXT_MIN))
        } else {
            emptyList()
        }
    }

    fun paletteViolations(colors: RovaColors): List<Violation> =
        palette.mapNotNull { requirement ->
            val ratio = RovaContrast.ratio(requirement.foreground(colors), requirement.background(colors))
            if (ratio + EPSILON < requirement.minimum) Violation(requirement.description, ratio, requirement.minimum) else null
        } + scrimViolations(colors)

    private const val EPSILON = 1e-9
}
