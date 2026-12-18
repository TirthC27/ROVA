package com.rova.feature.onboarding

import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.UserPreferences
import com.rova.core.model.VisualTheme
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOf
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class IntroViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    @Test fun completeMarksIntroOnceAndSignalsNavigation() {
        val prefs = CountingPreferences()
        val model = IntroViewModel(prefs)
        assertFalse(model.completed.value)
        model.complete()
        model.complete()
        assertTrue(model.completed.value)
        assertEquals(1, prefs.introMarks)
    }

    @Test fun threePagesWithApprovedCopyOrder() {
        assertEquals(IntroViewModel.PAGE_COUNT, introPages.size)
        assertEquals(R.string.intro_1_headline, introPages[0].headline)
        assertEquals(R.string.intro_3_body, introPages[2].body)
    }
}

private class CountingPreferences : UserPreferencesRepository {
    var introMarks = 0
    override val preferences: Flow<UserPreferences> = flowOf(UserPreferences(VisualTheme.BEACH, Appearance.SYSTEM, false))
    override val onboarding: Flow<OnboardingProgress> = flowOf(OnboardingProgress.Initial)
    override val areaSelection: Flow<AreaSelection> = flowOf(AreaSelection.None)
    override suspend fun setVisualTheme(theme: VisualTheme) = Unit
    override suspend fun setAppearance(appearance: Appearance) = Unit
    override suspend fun setCrowdContributionConsent(granted: Boolean) = Unit
    override suspend fun setManualArea(area: Area?) = Unit
    override suspend fun markIntroCompleted() { introMarks++ }
    override suspend fun markNameConfirmed() = Unit
    override suspend fun markThemeChosen() = Unit
    override suspend fun markPermissionsExplained() = Unit
    override suspend fun resetIntro() = Unit
    override suspend fun clearAll() = Unit
}
