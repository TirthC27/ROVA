package com.rova.core.designsystem.theme

import android.util.DisplayMetrics
import android.view.Display
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.Density

@Composable
internal fun rememberRovaDensity(): Density {
    val system = LocalDensity.current
    val displayId = LocalView.current.display?.displayId
    return remember(system, displayId) {
        rovaDensity(system, displayId, DisplayMetrics.DENSITY_DEVICE_STABLE)
    }
}

/** Android's stable logical DPI belongs to the device, not to arbitrary attached displays. */
internal fun rovaDensity(system: Density, displayId: Int?, stableDpi: Int): Density {
    if (displayId != Display.DEFAULT_DISPLAY || stableDpi <= 0) return system
    val baseline = stableDpi.toFloat() / DisplayMetrics.DENSITY_DEFAULT
    return if (baseline == system.density) system else Density(baseline, system.fontScale)
}
