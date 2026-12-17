package com.rova.core.designsystem.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.unit.Dp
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
)

@Immutable
data class RovaMotion(
    /** True when the user asked the system to remove animations. */
    val reducedMotion: Boolean,
    val pageTransitionMillis: Int = 280,
)

val LocalRovaColors = staticCompositionLocalOf { RovaPalettes.BeachLight }
val LocalRovaSemanticColors = staticCompositionLocalOf { RovaPalettes.SemanticLight }
val LocalRovaTypography = staticCompositionLocalOf { RovaTypography.Interim }
val LocalRovaSpacing = staticCompositionLocalOf { RovaSpacing() }
val LocalRovaShapes = staticCompositionLocalOf { RovaShapes() }
val LocalRovaMotion = staticCompositionLocalOf { RovaMotion(reducedMotion = false) }
val LocalVisualTheme = staticCompositionLocalOf { VisualTheme.BEACH }

/** Accessors: `RovaTheme.colors.primary`, `RovaTheme.semantic.crowdHigh`, ... */
object RovaTheme {
    val colors: RovaColors @Composable @ReadOnlyComposable get() = LocalRovaColors.current
    val semantic: RovaSemanticColors @Composable @ReadOnlyComposable get() = LocalRovaSemanticColors.current
    val typography: RovaTypography @Composable @ReadOnlyComposable get() = LocalRovaTypography.current
    val spacing: RovaSpacing @Composable @ReadOnlyComposable get() = LocalRovaSpacing.current
    val shapes: RovaShapes @Composable @ReadOnlyComposable get() = LocalRovaShapes.current
    val motion: RovaMotion @Composable @ReadOnlyComposable get() = LocalRovaMotion.current
    val visualTheme: VisualTheme @Composable @ReadOnlyComposable get() = LocalVisualTheme.current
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
 */
@Composable
fun RovaTheme(
    visualTheme: VisualTheme = VisualTheme.BEACH,
    appearance: Appearance = Appearance.SYSTEM,
    reducedMotion: Boolean = false,
    typography: RovaTypography = RovaTypography.Interim,
    content: @Composable () -> Unit,
) {
    val dark = isDarkAppearance(appearance)
    val colors = RovaPalettes.colors(visualTheme, dark)
    val semantic = RovaPalettes.semantic(dark)
    val materialScheme = if (dark) {
        darkColorScheme(
            primary = colors.primary,
            onPrimary = colors.onPrimary,
            background = colors.background,
            onBackground = colors.textPrimary,
            surface = colors.surface,
            onSurface = colors.textPrimary,
            surfaceVariant = colors.surfaceSecondary,
            onSurfaceVariant = colors.textSecondary,
            outline = colors.outline,
            error = semantic.error,
            onError = semantic.onError,
        )
    } else {
        lightColorScheme(
            primary = colors.primary,
            onPrimary = colors.onPrimary,
            background = colors.background,
            onBackground = colors.textPrimary,
            surface = colors.surface,
            onSurface = colors.textPrimary,
            surfaceVariant = colors.surfaceSecondary,
            onSurfaceVariant = colors.textSecondary,
            outline = colors.outline,
            error = semantic.error,
            onError = semantic.onError,
        )
    }
    CompositionLocalProvider(
        LocalRovaColors provides colors,
        LocalRovaSemanticColors provides semantic,
        LocalRovaTypography provides typography,
        LocalRovaSpacing provides RovaSpacing(),
        LocalRovaShapes provides RovaShapes(),
        LocalRovaMotion provides RovaMotion(reducedMotion = reducedMotion),
        LocalVisualTheme provides visualTheme,
    ) {
        MaterialTheme(colorScheme = materialScheme, content = content)
    }
}
