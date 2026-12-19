package com.rova.core.designsystem

import androidx.compose.runtime.Composable
import androidx.compose.runtime.staticCompositionLocalOf

/** Applies only to the private build. Never persist the presentation value over a seed. */
val LocalPrivatePreview = staticCompositionLocalOf { false }

@Composable
fun String.displayCopy(): String = if (LocalPrivatePreview.current) privateDisplayCopy(this) else this

internal fun privateDisplayCopy(value: String): String = when (value) {
    "My demo footprint." -> "My footprint."
    "Crowds are lower than usual (simulated demo data)." -> "Crowds are lower than usual."
    "Hidden Gems, 3D terrain and crowd forecasts are unlocked (simulated payment)." ->
        "Hidden Gems, 3D terrain and crowd forecasts are unlocked."
    else -> value.removeSuffix(" (demo)")
}
