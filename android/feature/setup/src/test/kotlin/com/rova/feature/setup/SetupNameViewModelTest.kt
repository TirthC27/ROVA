package com.rova.feature.setup

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.navigation.SetupThemeRoute
import com.rova.core.navigation.SignInRoute
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.CompletableDeferred
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class SetupNameViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private val log = CallLog()
    private val prefs = FakePreferences(log)

    private fun vm(profiles: FakeProfiles = FakeProfiles(log), saved: SavedStateHandle = SavedStateHandle()) =
        SetupNameViewModel(profiles, prefs, saved)

    @Test fun prefillsFromCachedProfile() {
        val model = vm(FakeProfiles(log, cached = profile("Asha Rao")))
        assertEquals("Asha Rao", model.state.value.name)
        assertNull(model.state.value.problem)
        assertTrue(model.state.value.canSave)
    }

    @Test fun prefillFallsBackToRefreshWhenNothingCached() {
        val model = vm(FakeProfiles(log, cached = null, refreshed = DataResult.Success(profile("Ravi"))))
        assertEquals("Ravi", model.state.value.name)
    }

    @Test fun noProfileNameLeavesFieldEmptyAndContinueDisabled() {
        val model = vm(FakeProfiles(log, cached = profile(name = null), refreshed = DataResult.Failure(RovaError.Offline)))
        assertEquals("", model.state.value.name)
        assertEquals(NameProblem.Empty, model.state.value.problem)
        assertFalse(model.state.value.canSave)
    }

    @Test fun blankNameIsNotSaved() {
        val profiles = FakeProfiles(log)
        val model = vm(profiles)
        model.onNameChange("   ")
        model.save()
        assertEquals(NameProblem.Empty, model.state.value.problem)
        assertTrue(profiles.savedNames.isEmpty())
    }

    @Test fun lengthLimitIsSixtyCharacters() {
        val profiles = FakeProfiles(log)
        val model = vm(profiles)
        model.onNameChange("a".repeat(61))
        assertEquals(NameProblem.TooLong, model.state.value.problem)
        model.save()
        assertTrue(profiles.savedNames.isEmpty())
        model.onNameChange("a".repeat(60))
        assertNull(model.state.value.problem)
    }

    @Test fun saveTrimsThenMarksNameConfirmedThenGoesToTheme() {
        val profiles = FakeProfiles(log)
        val model = vm(profiles)
        model.onNameChange("  Meera  ")
        model.save()
        assertEquals(listOf("Meera"), profiles.savedNames)
        assertEquals(listOf("updateDisplayName", "markNameConfirmed"), log.calls)
        assertEquals(SetupThemeRoute, model.state.value.destination)
        assertFalse(model.state.value.replaceAll)
        model.onNavigated()
        assertNull(model.state.value.destination)
    }

    @Test fun savingStateShownWhileRequestRuns() {
        val gate = CompletableDeferred<Unit>()
        val profiles = FakeProfiles(log).apply { this.gate = gate }
        val model = vm(profiles)
        model.save()
        assertTrue(model.state.value.saving)
        assertFalse(model.state.value.canSave)
        model.save()
        assertEquals(1, profiles.savedNames.size)
        gate.complete(Unit)
        assertFalse(model.state.value.saving)
        assertEquals(SetupThemeRoute, model.state.value.destination)
    }

    @Test fun serverValidationShowsFieldErrorAndStays() {
        val profiles = FakeProfiles(log, updateResult = {
            DataResult.Failure(RovaError.Validation("bad", fieldErrors = mapOf("display_name" to "Name not allowed"), httpStatus = 422))
        })
        val model = vm(profiles)
        model.save()
        assertEquals(NameProblem.Invalid("Name not allowed"), model.state.value.problem)
        assertNull(model.state.value.destination)
        assertFalse("markNameConfirmed" in log.calls)
        model.onNameChange("Asha R")
        assertNull(model.state.value.problem)
    }

    @Test fun offlineShowsErrorThenRetrySucceeds() {
        var offline = true
        val profiles = FakeProfiles(log, updateResult = { if (offline) DataResult.Failure(RovaError.Offline) else DataResult.Success(profile(it)) })
        val model = vm(profiles)
        model.save()
        assertEquals(NameSaveError.OFFLINE, model.state.value.saveError)
        assertFalse(model.state.value.saving)
        assertFalse("markNameConfirmed" in log.calls)
        offline = false
        model.save()
        assertNull(model.state.value.saveError)
        assertEquals(SetupThemeRoute, model.state.value.destination)
    }

    @Test fun serverFailureShowsGenericError() {
        val model = vm(FakeProfiles(log, updateResult = { DataResult.Failure(RovaError.Server(500, null, null, null)) }))
        model.save()
        assertEquals(NameSaveError.FAILED, model.state.value.saveError)
        assertNull(model.state.value.destination)
    }

    @Test fun sessionExpiredReturnsToSignIn() {
        val model = vm(FakeProfiles(log, updateResult = { DataResult.Failure(RovaError.SessionExpired) }))
        model.save()
        assertEquals(SignInRoute, model.state.value.destination)
        assertTrue(model.state.value.replaceAll)
    }

    @Test fun restoredTypedNameIsNotOverwrittenByPrefill() {
        val model = vm(FakeProfiles(log, cached = profile("Asha")), SavedStateHandle(mapOf("setup_name" to "Typed")))
        assertEquals("Typed", model.state.value.name)
    }
}
