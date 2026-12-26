package com.rova.feature.settings

import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.model.AccountDeletion
import com.rova.core.model.Appearance
import com.rova.core.model.Consent
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.IntroRoute
import com.rova.core.navigation.PlusPlansRoute
import com.rova.core.navigation.SignInRoute
import com.rova.core.navigation.SubscriptionRoute
import com.rova.core.testing.MainDispatcherRule
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant
import java.util.Optional

class SettingsViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()
    private val log = CallLog()

    private fun model(
        demo: DemoControls? = null,
        plus: Boolean = false,
        profiles: FakeProfiles = FakeProfiles(log),
        prefs: FakePreferences = FakePreferences(log),
    ) = SettingsViewModel(prefs, profiles, FakeSession(log), FakePlusGate(plus), Optional.ofNullable(demo), config("1.4.0"))

    @Test fun showsStoredThemeAppearanceAndVersion() {
        val vm = model()
        assertEquals(VisualTheme.BEACH, vm.state.value.theme)
        assertEquals(Appearance.SYSTEM, vm.state.value.appearance)
        assertEquals("1.4.0", vm.state.value.versionName)
    }

    @Test fun themeAppliesLocallyThenSyncs() {
        val prefs = FakePreferences(log)
        val profiles = FakeProfiles(log)
        val vm = model(prefs = prefs, profiles = profiles)
        vm.setTheme(VisualTheme.MOUNTAIN)
        assertEquals(VisualTheme.MOUNTAIN, prefs.prefs.value.visualTheme)
        assertEquals(VisualTheme.MOUNTAIN, vm.state.value.theme)
        assertEquals(listOf("setVisualTheme:MOUNTAIN", "syncPreferences"), log.calls)
        assertEquals(VisualTheme.MOUNTAIN, profiles.synced.single().visualTheme)
    }

    @Test fun appearanceSyncFailureKeepsTheLocalChoice() {
        val prefs = FakePreferences(log)
        val vm = model(prefs = prefs, profiles = FakeProfiles(log, syncResult = DataResult.Failure(RovaError.Offline)))
        vm.setAppearance(Appearance.DARK)
        assertEquals(Appearance.DARK, prefs.prefs.value.appearance)
        assertEquals(Appearance.DARK, vm.state.value.appearance)
    }

    @Test fun noDemoSectionWithoutDemoControls() {
        assertNull(model().state.value.demo)
    }

    @Test fun demoSectionShowsLabelAndSimulatedLocation() {
        val vm = model(demo = FakeDemoControls(log))
        val demo = vm.state.value.demo!!
        assertEquals("Goa demo dataset v1", demo.datasetLabel)
        assertTrue(demo.simulatedLocation)
        vm.setSimulatedLocation(false)
        assertFalse(vm.state.value.demo!!.simulatedLocation)
        assertEquals(listOf("simulated:false"), log.calls)
    }

    @Test fun demoResetThenSignIn() {
        val vm = model(demo = FakeDemoControls(log))
        vm.resetDemoData()
        assertEquals(listOf("resetDemoData"), log.calls)
        assertEquals(SignInRoute, vm.state.value.replaceAllWith)
    }

    @Test fun replayIntroResetsThenOpensIntro() {
        val vm = model()
        vm.replayIntro()
        assertEquals(listOf("resetIntro"), log.calls)
        assertEquals(IntroRoute, vm.state.value.navigateTo)
        vm.onNavigated()
        assertNull(vm.state.value.navigateTo)
    }

    @Test fun manageSubscriptionDependsOnTier() {
        val free = model()
        free.manageSubscription()
        assertEquals(PlusPlansRoute, free.state.value.navigateTo)
        val plus = model(plus = true)
        plus.manageSubscription()
        assertEquals(SubscriptionRoute, plus.state.value.navigateTo)
    }

    @Test fun signOutLogsOutThenSignIn() {
        val vm = model()
        vm.signOut()
        assertEquals(listOf("logout"), log.calls)
        assertEquals(SignInRoute, vm.state.value.replaceAllWith)
    }
}

class PrivacyViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()
    private val log = CallLog()

    private fun model(profiles: FakeProfiles = FakeProfiles(log), prefs: FakePreferences = FakePreferences(log)) =
        PrivacyViewModel(profiles, prefs, FakeSession(log), FakeVenuePresence())

    @Test fun showsConsentsFromMe() {
        val granted = profile(listOf(Consent(ConsentPurpose.COMMUNITY_SHARING, true, "v1", Instant.EPOCH)))
        val vm = model(FakeProfiles(log, refreshed = DataResult.Success(granted)))
        assertTrue(vm.state.value.granted(ConsentPurpose.COMMUNITY_SHARING))
        assertFalse(vm.state.value.granted(ConsentPurpose.CROWD_ALERTS))
    }

    @Test fun grantUsesTheInterimPolicyVersionAndUpdatesTheLocalCopy() {
        val profiles = FakeProfiles(log)
        val prefs = FakePreferences(log)
        val vm = model(profiles, prefs)
        vm.setConsent(ConsentPurpose.LOCATION_CONTRIBUTION, true)
        assertEquals(Triple(ConsentPurpose.LOCATION_CONTRIBUTION, true, PrivacyViewModel.PENDING_POLICY_VERSION), profiles.consents.single())
        assertTrue(prefs.prefs.value.crowdContributionConsent)
        assertTrue(vm.state.value.granted(ConsentPurpose.LOCATION_CONTRIBUTION))
    }

    @Test fun revokeReusesTheStoredPolicyVersion() {
        val granted = profile(listOf(Consent(ConsentPurpose.CROWD_ALERTS, true, "2026-11", Instant.EPOCH)))
        val profiles = FakeProfiles(log, refreshed = DataResult.Success(granted))
        val vm = model(profiles)
        vm.setConsent(ConsentPurpose.CROWD_ALERTS, false)
        assertEquals(Triple(ConsentPurpose.CROWD_ALERTS, false, "2026-11"), profiles.consents.single())
        assertFalse(vm.state.value.granted(ConsentPurpose.CROWD_ALERTS))
    }

    @Test fun consentFailureKeepsTheServerStateAndReports() {
        val profiles = FakeProfiles(log, consentResult = { _, _ -> DataResult.Failure(RovaError.Server(500, null, null, null)) })
        val vm = model(profiles)
        vm.setConsent(ConsentPurpose.PUSH_NOTIFICATIONS, true)
        assertFalse(vm.state.value.granted(ConsentPurpose.PUSH_NOTIFICATIONS))
        assertEquals(PrivacyMessage.CONSENT_FAILED, vm.state.value.message)
        assertTrue(vm.state.value.updating.isEmpty())
    }

    @Test fun anOfflineWithdrawalShowsOffHereAndPendingOnTheServer() {
        val granted = profile(listOf(Consent(ConsentPurpose.LOCATION_CONTRIBUTION, true, "2026-11", Instant.EPOCH)))
        val presence = FakeVenuePresence()
        val prefs = FakePreferences(log)
        val profiles = FakeProfiles(log, refreshed = DataResult.Success(granted), consentResult = { _, _ ->
            presence.withdrawalPending.value = true
            DataResult.Failure(RovaError.Offline)
        })
        val vm = PrivacyViewModel(profiles, prefs, FakeSession(log), presence)
        vm.setConsent(ConsentPurpose.LOCATION_CONTRIBUTION, false)
        assertEquals(PrivacyMessage.WITHDRAWAL_PENDING, vm.state.value.message)
        assertTrue(vm.state.value.withdrawalPending)
        assertFalse(vm.state.value.granted(ConsentPurpose.LOCATION_CONTRIBUTION))
        assertTrue(log.calls.contains("localConsent:false"))

        presence.withdrawalPending.value = false
        assertFalse(vm.state.value.withdrawalPending)
    }

    @Test fun offlineShowsCachedConsentsReadOnly() {
        val vm = model(FakeProfiles(log, refreshed = DataResult.Failure(RovaError.Offline)))
        assertTrue(vm.state.value.profile is UiState.Offline)
        vm.setConsent(ConsentPurpose.CROWD_ALERTS, true)
        assertTrue(log.calls.none { it.startsWith("setConsent") })
    }

    @Test fun exportKeepsTheResultForTheSummaryAndShare() {
        val vm = model()
        vm.exportData()
        assertNotNull(vm.state.value.export)
        assertEquals("{\"me\":{}}", vm.state.value.export!!.json)
    }

    @Test fun exportFailureReports() {
        val vm = model(FakeProfiles(log, exportResult = DataResult.Failure(RovaError.Offline)))
        vm.exportData()
        assertNull(vm.state.value.export)
        assertEquals(PrivacyMessage.OFFLINE, vm.state.value.message)
    }

    @Test fun deletionNeedsConfirmationThenClearsTheSessionAndSignsIn() {
        val vm = model()
        vm.requestDelete()
        assertTrue(vm.state.value.confirmingDelete)
        assertFalse("deleteAccount" in log.calls)
        vm.confirmDelete()
        assertEquals(listOf("deleteAccount", "onAccountDeleted"), log.calls)
        assertEquals(SignInRoute, vm.state.value.replaceAllWith)
    }

    @Test fun cancelledDeletionSendsNothing() {
        val vm = model()
        vm.requestDelete()
        vm.cancelDelete()
        assertFalse(vm.state.value.confirmingDelete)
        assertTrue(log.calls.isEmpty())
    }

    @Test fun subscriptionNoticeIsShownBeforeSignIn() {
        val vm = model(FakeProfiles(log, deleteResult = DataResult.Success(AccountDeletion("Cancel ROVA Plus in Google Play."))))
        vm.requestDelete()
        vm.confirmDelete()
        assertEquals("Cancel ROVA Plus in Google Play.", vm.state.value.deletionNotice)
        assertNull(vm.state.value.replaceAllWith)
        vm.onDeletionNoticeAcknowledged()
        assertEquals(SignInRoute, vm.state.value.replaceAllWith)
    }

    @Test fun deletionFailureStaysSignedIn() {
        val vm = model(FakeProfiles(log, deleteResult = DataResult.Failure(RovaError.Server(500, null, null, null))))
        vm.requestDelete()
        vm.confirmDelete()
        assertFalse("onAccountDeleted" in log.calls)
        assertNull(vm.state.value.replaceAllWith)
        assertEquals(PrivacyMessage.DELETE_FAILED, vm.state.value.message)
    }
}
