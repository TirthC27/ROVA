package com.rova.core.datastore

import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.VisualTheme

/**
 * Snapshot of `rova_preferences.preferences_pb`. Defaults apply to missing, unknown or corrupted
 * values: Beach theme, system appearance, no crowd-contribution consent, nothing completed and
 * no area (the UI must ask; a location is never assumed).
 */
data class LocalPreferences(
    val visualTheme: VisualTheme = VisualTheme.BEACH,
    val appearance: Appearance = Appearance.SYSTEM,
    val crowdContributionConsent: Boolean = false,
    val onboarding: OnboardingProgress = OnboardingProgress.Initial,
    /** Last manually chosen area as returned by the server. Never a device location. */
    val lastManualArea: Area? = null,
    /** Location contribution was withdrawn on this device and not granted on it since. */
    val contributionRevoked: Boolean = false,
) {
    companion object {
        val Defaults = LocalPreferences()
    }
}
