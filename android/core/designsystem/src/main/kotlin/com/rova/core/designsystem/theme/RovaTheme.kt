package com.rova.core.designsystem.theme

import androidx.compose.animation.core.AnimationSpec
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.tween
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import com.rova.core.model.Appearance
import com.rova.core.model.VisualTheme

@Immutable
data class RovaSpacing(
    val xxs: Dp = 4.dp,
    val xs: Dp = 8.dp,
    val sm: Dp = 12.dp,
    val md: Dp = 16.dp,
    val lg: Dp = 24.dp,
    val xl: Dp = 32.dp,
    val xxl: Dp = 48.dp,
    /** Shared horizontal screen inset. */
    val screenHorizontal: Dp = 24.dp,
    val minTouchTarget: Dp = 48.dp,
)

@Immutable
data class RovaShapes(
    val small: RoundedCornerShape = RoundedCornerShape(12.dp),
    val medium: RoundedCornerShape = RoundedCornerShape(20.dp),
    val large: RoundedCornerShape = RoundedCornerShape(28.dp),
    val pill: RoundedCornerShape = RoundedCornerShape(50),
    /** Curved organic clip used by hero image cards (approved Quiet Nearby / Footprints cards). */
    val organic: RovaOrganicShape = RovaOrganicShape(),
)

/**
 * Motion tokens. When [reducedMotion] is true every Rova component snaps to its end state
 * (no tweens, no loops); use [spec] / [durationMillis] in feature animations too.
 */
@Immutable
data class RovaMotion(
    /** True when the user asked the system to remove animations. */
    val reducedMotion: Boolean,
    val pageTransitionMillis: Int = 280,
) {
    /** [standardMillis], or 0 under reduced motion. */
    fun durationMillis(standardMillis: Int = SHORT_MILLIS): Int = if (reducedMotion) 0 else standardMillis

    /** A tween of [standardMillis], or [snap] under reduced motion. */
    fun <T> spec(standardMillis: Int = SHORT_MILLIS): AnimationSpec<T> =
        if (reducedMotion) snap() else tween(durationMillis = standardMillis)

    companion object {
        const val SHORT_MILLIS: Int = 200
    }
}

val LocalRovaColors = staticCompositionLocalOf { RovaPalettes.BeachLight }
val LocalRovaSemanticColors = staticCompositionLocalOf { RovaPalettes.SemanticLight }
val LocalRovaTypography = staticCompositionLocalOf { RovaTypography.Default }
val LocalRovaSpacing = staticCompositionLocalOf { RovaSpacing() }
val LocalRovaShapes = staticCompositionLocalOf { RovaShapes() }
val LocalRovaMotion = staticCompositionLocalOf { RovaMotion(reducedMotion = false) }
val LocalVisualTheme = staticCompositionLocalOf { VisualTheme.BEACH }
val LocalRovaTokenApproval = staticCompositionLocalOf { TokenApproval.APPROVED }

/** Accessors: `RovaTheme.colors.primary`, `RovaTheme.semantic.crowdHigh`, ... */
object RovaTheme {
    /** Whole-window breakpoints in the same dp as our layouts. Use constraints for content. */
    val windowSize: DpSize
        @Composable get() {
            val pixels = LocalWindowInfo.current.containerSize
            return with(LocalDensity.current) { DpSize(pixels.width.toDp(), pixels.height.toDp()) }
        }

    val colors: RovaColors @Composable @ReadOnlyComposable get() = LocalRovaColors.current
    val semantic: RovaSemanticColors @Composable @ReadOnlyComposable get() = LocalRovaSemanticColors.current
    val typography: RovaTypography @Composable @ReadOnlyComposable get() = LocalRovaTypography.current
    val spacing: RovaSpacing @Composable @ReadOnlyComposable get() = LocalRovaSpacing.current
    val shapes: RovaShapes @Composable @ReadOnlyComposable get() = LocalRovaShapes.current
    val motion: RovaMotion @Composable @ReadOnlyComposable get() = LocalRovaMotion.current
    val visualTheme: VisualTheme @Composable @ReadOnlyComposable get() = LocalVisualTheme.current

    /** Approval status of the active palette (APPROVED only for Beach light today). */
    val approval: TokenApproval @Composable @ReadOnlyComposable get() = LocalRovaTokenApproval.current
}

@Composable
fun isDarkAppearance(appearance: Appearance): Boolean = when (appearance) {
    Appearance.SYSTEM -> isSystemInDarkTheme()
    Appearance.LIGHT -> false
    Appearance.DARK -> true
}

/**
 * Root theme. [visualTheme] (Beach/Mountain) and [appearance] (system/light/dark) are
 * independent settings. Layout, spacing and typography are identical across themes.
 *
 * [reducedMotion] defaults to the system animator duration scale ([rememberReducedMotion]).
 * [tokens] defaults to the token file with built-in fallback ([rememberRovaThemeTokens]).
 */
@Composable
fun RovaTheme(
    visualTheme: VisualTheme = VisualTheme.BEACH,
    appearance: Appearance = Appearance.SYSTEM,
    reducedMotion: Boolean = rememberReducedMotion(),
    typography: RovaTypography = RovaTypography.Default,
    tokens: RovaThemeTokens = rememberRovaThemeTokens(),
    content: @Composable () -> Unit,
) {
    val dark = isDarkAppearance(appearance)
    val palette = tokens.palette(visualTheme, dark)
    val colors = palette.colors
    val semantic = RovaPalettes.semantic(dark)
    val materialType = remember(typography) { typography.material() }
    val materialScheme = remember(colors, semantic) { materialColorScheme(colors, semantic) }
    CompositionLocalProvider(
        LocalDensity provides rememberRovaDensity(),
        LocalRovaColors provides colors,
        LocalRovaSemanticColors provides semantic,
        LocalRovaTypography provides typography,
        LocalRovaSpacing provides RovaSpacing(),
        LocalRovaShapes provides RovaShapes(),
        LocalRovaMotion provides RovaMotion(reducedMotion = reducedMotion),
        LocalVisualTheme provides visualTheme,
        LocalRovaTokenApproval provides palette.approval,
    ) {
        MaterialTheme(colorScheme = materialScheme, typography = materialType) {
            CompositionLocalProvider(androidx.compose.material3.LocalContentColor provides colors.textPrimary, content = content)
        }
    }
}

/** Maps Rova roles onto Material 3 so Material primitives never fall back to baseline purple. */
fun materialColorScheme(colors: RovaColors, semantic: RovaSemanticColors): ColorScheme = with(colors) {
    val base = if (isDark) darkColorScheme() else lightColorScheme()
    base.copy(
        primary = primary, onPrimary = onPrimary,
        primaryContainer = surfaceSecondary, onPrimaryContainer = textPrimary,
        secondary = primaryStrong, onSecondary = onPrimary,
        secondaryContainer = surfaceSecondary, onSecondaryContainer = textPrimary,
        tertiary = textAccent, onTertiary = onPrimary,
        tertiaryContainer = surfaceSecondary, onTertiaryContainer = textPrimary,
        background = background, onBackground = textPrimary,
        surface = surface, onSurface = textPrimary, surfaceTint = primary,
        surfaceVariant = surfaceSecondary, onSurfaceVariant = textSecondary,
        surfaceContainerLowest = if (isDark) background else surfaceCard,
        surfaceContainerLow = surfaceCard, surfaceContainer = surfaceCard,
        surfaceContainerHigh = surface, surfaceContainerHighest = surfaceSecondary,
        surfaceBright = if (isDark) surfaceSecondary else surfaceCard,
        surfaceDim = if (isDark) background else surfaceSecondary,
        inverseSurface = textPrimary, inverseOnSurface = background, inversePrimary = surfaceCard,
        outline = outline, outlineVariant = outline, scrim = scrim,
        error = semantic.error, onError = semantic.onError,
        errorContainer = androidx.compose.ui.graphics.lerp(surface, semantic.error, .12f),
        onErrorContainer = textPrimary,
        primaryFixed = surfaceCard, primaryFixedDim = surfaceSecondary,
        onPrimaryFixed = textPrimary, onPrimaryFixedVariant = textSecondary,
        secondaryFixed = surfaceCard, secondaryFixedDim = surfaceSecondary,
        onSecondaryFixed = textPrimary, onSecondaryFixedVariant = textSecondary,
        tertiaryFixed = surfaceCard, tertiaryFixedDim = surfaceSecondary,
        onTertiaryFixed = textPrimary, onTertiaryFixedVariant = textSecondary,
    )
}
