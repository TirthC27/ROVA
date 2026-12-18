package com.rova.feature.setup

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.location.LocationPermissionState
import com.rova.core.location.LocationPermissions
import com.rova.core.model.Appearance
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.UserPreferences
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.ExploreRoute
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.flow.update
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class SetupPermissionsViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private val log = CallLog()
    private val prefs = FakePreferences(log)
    private val location = FakeLocationController()

    private fun vm(profiles: FakeProfiles = FakeProfiles(log)) = SetupPermissionsViewModel(prefs, profiles, location)

    @Test fun crowdContributionIsOffByDefault() {
        assertFalse(vm().state.value.crowdContribution)
    }

    @Test fun grantingLocationNeverGrantsCrowdConsent() {
        val profiles = FakeProfiles(log)
        val model = vm(profiles)
        model.onLocationResult(mapOf(LocationPermissions.FINE to true, LocationPermissions.COARSE to true), shouldShowRationale = false)
        assertEquals(LocationPermissionState.Granted(precise = true), model.state.value.location)
        assertFalse(model.state.value.crowdContribution)
        assertTrue(profiles.consents.isEmpty())
    }

    @Test fun approximateOnlyGrantIsReportedAsNotPrecise() {
        val model = vm()
        model.onLocationResult(mapOf(LocationPermissions.FINE to false, LocationPermissions.COARSE to true), shouldShowRationale = true)
        assertEquals(Triple(true, false, true), location.lastResult)
        assertEquals(LocationPermissionState.Granted(precise = false), model.state.value.location)
    }

    @Test fun optInSendsPendingPolicyVersionThenStoresLocally() {
        val profiles = FakeProfiles(log)
        val model = vm(profiles)
        model.setCrowdContribution(true)
        assertEquals(Triple(ConsentPurpose.LOCATION_CONTRIBUTION, true, PENDING_POLICY_VERSION), profiles.consents.single())
        assertEquals(listOf("setConsent", "setCrowdContributionConsent:true"), log.calls)
        assertTrue(model.state.value.crowdContribution)
        assertTrue(prefs.prefs.value.crowdContributionConsent)
    }

    @Test fun optInFailureKeepsConsentOffAndExplains() {
        val profiles = FakeProfiles(log, consentResult = DataResult.Failure(RovaError.Offline))
        val model = vm(profiles)
        model.setCrowdContribution(true)
        assertFalse(model.state.value.crowdContribution)
        assertFalse(prefs.prefs.value.crowdContributionConsent)
        assertEquals(ConsentSaveError.OFFLINE, model.state.value.consentError)
        assertFalse(model.state.value.consentSaving)
    }

    @Test fun consentCanBeRevoked() {
        prefs.prefs.update { UserPreferences(VisualTheme.BEACH, Appearance.SYSTEM, crowdContributionConsent = true) }
        val profiles = FakeProfiles(log)
        val model = vm(profiles)
        assertTrue(model.state.value.crowdContribution)
        model.setCrowdContribution(false)
        assertEquals(Triple(ConsentPurpose.LOCATION_CONTRIBUTION, false, PENDING_POLICY_VERSION), profiles.consents.single())
        assertFalse(model.state.value.crowdContribution)
    }

    @Test fun finishMarksStepThenCompletesOnboardingThenGoesToExplore() {
        prefs.progress.update { it.copy(nameConfirmed = true, themeChosen = true) }
        val model = vm()
        model.finish()
        assertEquals(listOf("markPermissionsExplained", "completeOnboarding"), log.calls)
        assertTrue(prefs.progress.value.setupCompleted)
        assertEquals(ExploreRoute, model.state.value.destination)
        model.onNavigated()
        assertNull(model.state.value.destination)
    }

    @Test fun finishStillNavigatesWhenCompleteOnboardingFails() {
        val model = vm(FakeProfiles(log, completeResult = DataResult.Failure(RovaError.Offline)))
        model.finish()
        assertTrue(prefs.progress.value.permissionsExplained)
        assertEquals(ExploreRoute, model.state.value.destination)
        assertFalse(model.state.value.finishing)
    }

    @Test fun deniedPermissionsDoNotBlockFinishing() {
        val model = vm()
        model.onLocationResult(mapOf(LocationPermissions.FINE to false, LocationPermissions.COARSE to false), shouldShowRationale = true)
        model.onNotificationResult(false)
        assertEquals(LocationPermissionState.Denied, model.state.value.location)
        assertEquals(NotificationPermission.DENIED, model.state.value.notifications)
        model.finish()
        assertEquals(ExploreRoute, model.state.value.destination)
    }

    @Test fun resumeRefreshesLocationAndPicksUpNotificationGrant() {
        val model = vm()
        model.refresh(notificationsGranted = true)
        assertEquals(1, location.refreshes)
        assertEquals(NotificationPermission.GRANTED, model.state.value.notifications)
    }
}
