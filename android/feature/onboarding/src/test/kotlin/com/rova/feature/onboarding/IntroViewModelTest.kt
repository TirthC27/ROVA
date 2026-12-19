package com.rova.feature.onboarding

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.model.AccountDeletion
import com.rova.core.model.AccountPreferences
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.DataExport
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.UserPreferences
import com.rova.core.model.UserProfile
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.ExploreRoute
import com.rova.core.navigation.SetupNameRoute
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOf
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import java.time.Instant

class IntroViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private fun profile(setupRequired: Boolean = false, completedAt: Instant? = null) =
        UserProfile("u1", "Asha", null, null, null, setupRequired = setupRequired, onboardingCompletedAt = completedAt)

    @Test fun completeMarksIntroOnceAndGoesToSetup() {
        val prefs = CountingPreferences()
        val model = IntroViewModel(prefs, FakeProfiles(profile(setupRequired = true)))
        assertNull(model.destination.value)
        model.complete()
        model.complete()
        assertEquals(SetupNameRoute, model.destination.value)
        assertEquals(1, prefs.introMarks)
    }

    @Test fun returningUserWithSetupDoneGoesToExplore() {
        val model = IntroViewModel(CountingPreferences(), FakeProfiles(profile(completedAt = Instant.EPOCH)))
        model.complete()
        assertEquals(ExploreRoute, model.destination.value)
    }

    @Test fun threePagesWithApprovedCopyOrder() {
        assertEquals(IntroViewModel.PAGE_COUNT, introPages.size)
        assertEquals(R.string.intro_1_headline, introPages[0].headline)
        assertEquals(R.string.intro_3_body, introPages[2].body)
    }
}

private class FakeProfiles(private val profile: UserProfile?) : ProfileRepository {
    override fun observeProfile(): Flow<UserProfile?> = flowOf(profile)
    override suspend fun refreshProfile(): DataResult<UserProfile> =
        profile?.let { DataResult.Success(it) } ?: DataResult.Failure(RovaError.Offline)
    override suspend fun updateDisplayName(name: String): DataResult<UserProfile> = error("unused")
    override suspend fun completeOnboarding(): DataResult<UserProfile> = error("unused")
    override suspend fun updatePhoto(localUri: String?): DataResult<UserProfile> = error("unused")
    override suspend fun accountPreferences(): DataResult<AccountPreferences> = error("unused")
    override suspend fun syncPreferences(preferences: UserPreferences): DataResult<UserPreferences> = error("unused")
    override suspend fun setConsent(purpose: ConsentPurpose, granted: Boolean, policyVersion: String): DataResult<UserProfile> = error("unused")
    override suspend fun exportData(): DataResult<DataExport> = error("unused")
    override suspend fun deleteAccount(): DataResult<AccountDeletion> = error("unused")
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
