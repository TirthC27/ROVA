package com.rova.core.data.preferences

import app.cash.turbine.test
import com.rova.core.datastore.RovaPreferencesDataSource
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.UserPreferences
import com.rova.core.model.VisualTheme
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class DataStoreUserPreferencesRepositoryTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private fun TestScope.newRepository() = DataStoreUserPreferencesRepository(
        RovaPreferencesDataSource(
            hostPreferencesDataStore(backgroundScope, File(tmp.root, "rova_preferences.preferences_pb")),
        ),
    )

    private val defaults = UserPreferences(VisualTheme.BEACH, Appearance.SYSTEM, crowdContributionConsent = false)
    private val tirthan = Area(id = "area-tirthan", name = "Tirthan Valley", parentName = "Himachal Pradesh", center = null, bounds = null)

    @Test
    fun startsWithDefaults() = runTest {
        val repository = newRepository()
        repository.preferences.test {
            assertEquals(defaults, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
        repository.onboarding.test {
            assertEquals(OnboardingProgress.Initial, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
        repository.areaSelection.test {
            assertEquals(AreaSelection.None, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun themeAndAppearanceChangesApplyImmediately() = runTest {
        val repository = newRepository()
        repository.preferences.test {
            assertEquals(defaults, awaitItem())

            repository.setVisualTheme(VisualTheme.MOUNTAIN)
            assertEquals(defaults.copy(visualTheme = VisualTheme.MOUNTAIN), awaitItem())

            repository.setAppearance(Appearance.DARK)
            assertEquals(UserPreferences(VisualTheme.MOUNTAIN, Appearance.DARK, false), awaitItem())

            repository.setCrowdContributionConsent(true)
            assertEquals(UserPreferences(VisualTheme.MOUNTAIN, Appearance.DARK, true), awaitItem())

            repository.setCrowdContributionConsent(false)
            assertFalse(awaitItem().crowdContributionConsent)
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun onboardingFlagsProgressToSetupCompleted() = runTest {
        val repository = newRepository()
        repository.onboarding.test {
            assertEquals(OnboardingProgress.Initial, awaitItem())

            repository.markIntroCompleted()
            assertEquals(OnboardingProgress(true, false, false, false), awaitItem())

            repository.markNameConfirmed()
            assertEquals(OnboardingProgress(true, true, false, false), awaitItem())

            repository.markThemeChosen()
            assertEquals(OnboardingProgress(true, true, true, false), awaitItem())

            repository.markPermissionsExplained()
            val done = awaitItem()
            assertEquals(OnboardingProgress(true, true, true, true), done)
            assertTrue(done.setupCompleted)
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun resetIntroOnlyClearsIntroFlag() = runTest {
        val repository = newRepository()
        repository.markIntroCompleted()
        repository.markNameConfirmed()
        repository.onboarding.test {
            assertEquals(OnboardingProgress(true, true, false, false), awaitItem())
            repository.resetIntro()
            assertEquals(OnboardingProgress(false, true, false, false), awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun manualAreaSelectionRoundTrips() = runTest {
        val repository = newRepository()
        repository.areaSelection.test {
            assertEquals(AreaSelection.None, awaitItem())

            repository.setManualArea(tirthan)
            assertEquals(AreaSelection.Manual(tirthan), awaitItem())

            repository.setManualArea(null)
            assertEquals(AreaSelection.None, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun unrelatedChangesDoNotReEmit() = runTest {
        val repository = newRepository()
        repository.onboarding.test {
            assertEquals(OnboardingProgress.Initial, awaitItem())
            // Theme changes must not wake up onboarding collectors.
            repository.setVisualTheme(VisualTheme.MOUNTAIN)
            repository.markThemeChosen()
            assertEquals(OnboardingProgress(false, false, true, false), awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun clearAllResetsEverythingToDefaults() = runTest {
        val repository = newRepository()
        repository.setVisualTheme(VisualTheme.MOUNTAIN)
        repository.setAppearance(Appearance.LIGHT)
        repository.setCrowdContributionConsent(true)
        repository.markIntroCompleted()
        repository.markNameConfirmed()
        repository.markThemeChosen()
        repository.markPermissionsExplained()
        repository.setManualArea(tirthan)

        repository.clearAll()

        repository.preferences.test {
            assertEquals(defaults, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
        repository.onboarding.test {
            assertEquals(OnboardingProgress.Initial, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
        repository.areaSelection.test {
            assertEquals(AreaSelection.None, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
    }
}
