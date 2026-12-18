package com.rova.feature.profile

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.model.DestinationSummary
import com.rova.core.model.Page
import com.rova.core.model.WishlistItem
import com.rova.core.navigation.SignInRoute
import com.rova.core.session.ExpiryReason
import com.rova.core.session.SessionState
import com.rova.core.testing.MainDispatcherRule
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant

class ProfileViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private fun item(id: String) = WishlistItem(
        DestinationSummary(id, "Place $id", "South Goa", null, null, null, null, null),
        Instant.EPOCH,
        pendingSync = false,
    )

    private fun model(
        profiles: FakeProfiles = FakeProfiles(),
        wishlist: FakeWishlist = FakeWishlist(),
        footprints: FakeFootprints = FakeFootprints(),
        plus: FakePlusGate = FakePlusGate(),
        session: FakeSession = FakeSession(),
    ) = ProfileViewModel(profiles, wishlist, footprints, plus, session)

    @Test fun showsProfileAndSavedCountFromRoom() {
        val vm = model(wishlist = FakeWishlist(listOf(item("a"), item("b"))))
        val state = vm.state.value
        assertEquals("Asha Kumar", (state.profile as UiState.Content).data.displayName)
        assertEquals(2, state.savedCount)
        assertFalse(state.isPlus)
    }

    @Test fun footprintCountOnlyWhenTheFirstPageIsComplete() {
        assertEquals(0, model(footprints = FakeFootprints(DataResult.Success(Page(emptyList(), null)))).state.value.footprintCount)
        assertNull(model(footprints = FakeFootprints(DataResult.Success(Page(emptyList(), "next")))).state.value.footprintCount)
        assertNull(model(footprints = FakeFootprints(DataResult.Failure(RovaError.Offline))).state.value.footprintCount)
    }

    @Test fun plusBannerFollowsEntitlements() {
        assertTrue(model(plus = FakePlusGate(plus = true)).state.value.isPlus)
    }

    @Test fun offlineKeepsTheCachedProfile() {
        val vm = model(profiles = FakeProfiles(refreshed = DataResult.Failure(RovaError.Offline)))
        val state = vm.state.value.profile as UiState.Offline
        assertEquals("Asha Kumar", state.cached?.displayName)
    }

    @Test fun offlineWithoutCacheIsOfflineWithoutData() {
        val vm = model(profiles = FakeProfiles(cached = null, refreshed = DataResult.Failure(RovaError.Offline)))
        assertNull((vm.state.value.profile as UiState.Offline).cached)
    }

    @Test fun expiredSessionShowsSessionExpiredAndSignInReplacesTheStack() {
        val session = FakeSession(SessionState.Expired(ExpiryReason.REVOKED))
        val vm = model(profiles = FakeProfiles(refreshed = DataResult.Failure(RovaError.SessionExpired)), session = session)
        assertEquals(UiState.SessionExpired, vm.state.value.profile)
        vm.onSignInRequested()
        assertEquals(SignInRoute, vm.state.value.replaceAllWith)
    }

    @Test fun signOutLogsOutThenReplacesAllWithSignIn() {
        val session = FakeSession()
        val vm = model(session = session)
        vm.signOut()
        assertEquals(1, session.logouts)
        assertEquals(SignInRoute, vm.state.value.replaceAllWith)
        vm.onNavigated()
        assertNull(vm.state.value.replaceAllWith)
    }
}

class EditProfileViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    @Test fun prefillsTheNameAndMasksTheEmail() {
        val vm = EditProfileViewModel(FakeProfiles(), SavedStateHandle())
        assertEquals("Asha Kumar", vm.state.value.name)
        assertEquals("ash***@gmail.com", vm.state.value.maskedEmail)
        assertFalse(vm.state.value.canSave)
    }

    @Test fun maskingRules() {
        assertEquals("ti***@x.org", maskEmail("ti@x.org"))
        assertNull(maskEmail(null))
        assertNull(maskEmail("no-at-sign"))
    }

    @Test fun saveIsDisabledWhenBlankOrUnchanged() {
        val vm = EditProfileViewModel(FakeProfiles(), SavedStateHandle())
        vm.onNameChange("   ")
        assertFalse(vm.state.value.canSave)
        vm.onNameChange("Asha Kumar ")
        assertFalse(vm.state.value.canSave)
        vm.onNameChange("A".repeat(80))
        assertEquals(60, vm.state.value.name.length)
    }

    @Test fun savesTheTrimmedNameAndFinishes() {
        val profiles = FakeProfiles()
        val vm = EditProfileViewModel(profiles, SavedStateHandle())
        vm.onNameChange("  Tirth C ")
        vm.save()
        assertEquals(listOf("Tirth C"), profiles.savedNames)
        assertTrue(vm.state.value.saved)
    }

    @Test fun validationErrorIsShownOnTheField() {
        val profiles = FakeProfiles(updateResult = { DataResult.Failure(RovaError.Validation("bad", mapOf("display_name" to "Too long"))) })
        val vm = EditProfileViewModel(profiles, SavedStateHandle())
        vm.onNameChange("New name")
        vm.save()
        assertEquals("Too long", vm.state.value.fieldError)
        assertFalse(vm.state.value.saved)
    }

    @Test fun offlineSaveShowsTheOfflineError() {
        val profiles = FakeProfiles(updateResult = { DataResult.Failure(RovaError.Offline) })
        val vm = EditProfileViewModel(profiles, SavedStateHandle())
        vm.onNameChange("New name")
        vm.save()
        assertEquals(EditProfileError.OFFLINE, vm.state.value.error)
    }

    @Test fun restoresTheDraftAfterProcessDeath() {
        val vm = EditProfileViewModel(FakeProfiles(), SavedStateHandle(mapOf(EditProfileViewModel.KEY_DRAFT to "Draft name")))
        assertEquals("Draft name", vm.state.value.name)
        assertTrue(vm.state.value.canSave)
    }
}
