package com.rova.core.designsystem.theme

import androidx.compose.ui.graphics.Color
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test

class ThemeMappingTest {
    @Test fun materialControlsUseTheActivePalette() {
        with(RovaPalettes) {
            for (colors in listOf(BeachDark, BeachLight, MountainDark, MountainLight)) {
                val scheme = materialColorScheme(colors, semantic(colors.isDark))
                assertEquals(colors.textPrimary, scheme.onBackground)
                assertEquals(colors.textPrimary, scheme.onSurface)
                assertEquals(colors.textSecondary, scheme.onSurfaceVariant)
                assertEquals(colors.surfaceCard, scheme.surfaceContainer)
                assertEquals(colors.surfaceSecondary, scheme.secondaryContainer)
                assertEquals(colors.primary, scheme.surfaceTint)
                assertEquals(colors.textAccent, scheme.tertiary)
                assertEquals(colors.background, scheme.inverseOnSurface)
            }
            for (dark in listOf(BeachDark, MountainDark)) {
                assertEquals(Color(0xFFFFFAF3), dark.textPrimary)
                assertEquals(dark.textPrimary, dark.onScrim)
                assertEquals(dark.textPrimary, dark.textAccent)
                assertNotEquals(dark.primaryStrong, dark.textPrimary)
            }
        }
    }

    @Test fun titlesAndBodyUseDistinctBundledFamilies() {
        val type = RovaTypography.Default
        val material = type.material()
        assertNotEquals(type.displayFamily, type.bodyFamily)
        assertEquals(type.displayFamily, type.headline.fontFamily)
        assertEquals(type.displayFamily, material.titleSmall.fontFamily)
        assertEquals(type.displayFamily, material.displayLarge.fontFamily)
        assertEquals(type.bodyFamily, material.bodyMedium.fontFamily)
        assertEquals(type.bodyFamily, material.labelSmall.fontFamily)
    }
}
