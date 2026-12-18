package com.rova.feature.setup

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.model.Appearance
import com.rova.core.model.UserPreferences
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.SetupPermissionsRoute
import com.rova.core.testing.MainDispatcherRule
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class SetupThemeViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private val log = CallLog()

    @Test fun preselectsTheCurrentTheme() {
        val prefs = FakePreferences(log, UserPreferences(VisualTheme.MOUNTAIN, Appearance.SYSTEM, false))
        val model = SetupThemeViewModel(prefs, FakeProfiles(log))
        assertEquals(VisualTheme.MOUNTAIN, model.state.value.selected)
    }

    @Test fun firstRunPreselectsBeach() {
        val model = SetupThemeViewModel(FakePreferences(log), FakeProfiles(log))
        assertEquals(VisualTheme.BEACH, model.state.value.selected)
    }

    @Test fun selectionPersistsImmediatelyWithoutFinishingTheStep() {
        val prefs = FakePreferences(log)
        val profiles = FakeProfiles(log)
        val model = SetupThemeViewModel(prefs, profiles)
        model.select(VisualTheme.MOUNTAIN)
        assertEquals(VisualTheme.MOUNTAIN, prefs.prefs.value.visualTheme)
        assertEquals(VisualTheme.MOUNTAIN, model.state.value.selected)
        assertEquals(listOf("setVisualTheme:MOUNTAIN"), log.calls)
        assertFalse(prefs.progress.value.themeChosen)
        assertTrue(profiles.synced.isEmpty())
        assertNull(model.state.value.destination)
    }

    @Test fun continueSyncsThenMarksThemeChosenThenGoesToPermissions() {
        val prefs = FakePreferences(log)
        val profiles = FakeProfiles(log)
        val model = SetupThemeViewModel(prefs, profiles)
        model.select(VisualTheme.MOUNTAIN)
        model.onContinue()
        assertEquals(VisualTheme.MOUNTAIN, profiles.synced.single().visualTheme)
        assertEquals(listOf("setVisualTheme:MOUNTAIN", "syncPreferences", "markThemeChosen"), log.calls)
        assertTrue(prefs.progress.value.themeChosen)
        assertEquals(SetupPermissionsRoute, model.state.value.destination)
        model.onNavigated()
        assertNull(model.state.value.destination)
    }

    @Test fun syncFailureOfflineDoesNotBlockSetup() {
        val prefs = FakePreferences(log)
        val model = SetupThemeViewModel(prefs, FakeProfiles(log, syncResult = DataResult.Failure(RovaError.Offline)))
        model.onContinue()
        assertTrue(prefs.progress.value.themeChosen)
        assertEquals(VisualTheme.BEACH, prefs.prefs.value.visualTheme)
        assertEquals(SetupPermissionsRoute, model.state.value.destination)
        assertFalse(model.state.value.continuing)
    }
}
