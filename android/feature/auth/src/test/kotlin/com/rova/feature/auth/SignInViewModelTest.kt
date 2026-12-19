package com.rova.feature.auth

import android.content.Context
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
import com.rova.core.model.DemoAccountOption
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.UserPreferences
import com.rova.core.model.UserProfile
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.ExploreRoute
import com.rova.core.navigation.IntroRoute
import com.rova.core.navigation.SetupNameRoute
import com.rova.core.session.DemoAccountDirectory
import com.rova.core.session.GoogleIdTokenProvider
import com.rova.core.session.GoogleIdTokenResult
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flowOf
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import java.util.Optional
import androidx.test.core.app.ApplicationProvider
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36])
class SignInViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private val signedIn = SessionState.SignedIn("u1", "Asha", null)

    private fun vm(
        session: FakeSession = FakeSession(),
        google: GoogleIdTokenResult = GoogleIdTokenResult.Success("token"),
        demo: DemoAccountDirectory? = null,
        profile: UserProfile? = profile(),
        onboarding: OnboardingProgress = OnboardingProgress.Initial.copy(introCompleted = true),
    ) = SignInViewModel(
        session,
        object : GoogleIdTokenProvider { override suspend fun requestIdToken(activityContext: Context) = google },
        Optional.ofNullable(demo),
        FakeProfiles(profile),
        FakePreferences(onboarding),
    )

    private fun profile(setupRequired: Boolean = false) =
        UserProfile("u1", "Asha", null, null, null, setupRequired = setupRequired)

    private fun googleCall(model: SignInViewModel) = model.signInWithGoogle(ApplicationProvider.getApplicationContext<Context>())

    @Test fun liveHasNoDemoList() = assertNull(vm().state.value.demoAccounts)

    @Test fun demoListLoadsAccounts() {
        val accounts = listOf(DemoAccountOption("traveller", "Free tier"), DemoAccountOption("newcomer", "First run"))
        val model = vm(demo = object : DemoAccountDirectory { override suspend fun accounts() = DataResult.Success(accounts) })
        assertEquals(DemoAccountsState.Ready(accounts), model.state.value.demoAccounts)
    }

    @Test fun demoListOfflineIsUnavailable() {
        val model = vm(demo = object : DemoAccountDirectory { override suspend fun accounts() = DataResult.Failure(RovaError.Offline) })
        assertEquals(DemoAccountsState.Unavailable(offline = true), model.state.value.demoAccounts)
    }

    @Test fun demoSignInNewUserGoesToSetup() {
        val session = FakeSession(demoResult = DataResult.Success(signedIn))
        val model = vm(session = session, demo = object : DemoAccountDirectory { override suspend fun accounts() = DataResult.Success(emptyList<DemoAccountOption>()) },
            profile = profile(setupRequired = true))
        model.signInWithDemoAccount("newcomer")
        assertEquals("newcomer", session.demoKey)
        assertEquals(SetupNameRoute, model.state.value.destination)
    }

    @Test fun googleReturningUserWithSetupDoneGoesToExplore() {
        val model = vm(session = FakeSession(googleResult = DataResult.Success(signedIn)), onboarding = OnboardingProgress(true, true, true, true))
        googleCall(model)
        assertEquals(ExploreRoute, model.state.value.destination)
        assertFalse(model.state.value.busy)
    }

    @Test fun googleLocalSetupIncompleteGoesToSetup() {
        val model = vm(session = FakeSession(googleResult = DataResult.Success(signedIn)))
        googleCall(model)
        assertEquals(SetupNameRoute, model.state.value.destination)
    }

    @Test fun firstSignInGoesToIntroBeforeSetup() {
        val model = vm(session = FakeSession(googleResult = DataResult.Success(signedIn)), onboarding = OnboardingProgress.Initial)
        googleCall(model)
        assertEquals(IntroRoute, model.state.value.destination)
    }
    @Test fun cancelledIsSilent() {
        val model = vm(google = GoogleIdTokenResult.Cancelled)
        googleCall(model)
        assertNull(model.state.value.message)
        assertNull(model.state.value.destination)
    }

    @Test fun notConfiguredIsReported() {
        val model = vm(google = GoogleIdTokenResult.NotConfigured)
        googleCall(model)
        assertEquals(SignInMessage.NOT_CONFIGURED, model.state.value.message)
    }

    @Test fun offlineIsReported() {
        val model = vm(session = FakeSession(googleResult = DataResult.Failure(RovaError.Offline)))
        googleCall(model)
        assertEquals(SignInMessage.OFFLINE, model.state.value.message)
    }

    @Test fun serverNotConfiguredIsReported() {
        val error = RovaError.Server(503, "google_sign_in_not_configured", null, "r1")
        val model = vm(session = FakeSession(googleResult = DataResult.Failure(error)))
        googleCall(model)
        assertEquals(SignInMessage.NOT_CONFIGURED, model.state.value.message)
    }

    @Test fun serverErrorIsReported() {
        val model = vm(session = FakeSession(googleResult = DataResult.Failure(RovaError.Server(500, "internal_error", null, "r1"))))
        googleCall(model)
        assertEquals(SignInMessage.SERVER_ERROR, model.state.value.message)
    }

    @Test fun unauthorizedTokenIsRejected() {
        val model = vm(session = FakeSession(googleResult = DataResult.Failure(RovaError.SessionExpired)))
        googleCall(model)
        assertEquals(SignInMessage.REJECTED, model.state.value.message)
        val model401 = vm(session = FakeSession(googleResult = DataResult.Failure(RovaError.Validation("bad", code = "invalid_id_token", httpStatus = 401))))
        googleCall(model401)
        assertEquals(SignInMessage.REJECTED, model401.state.value.message)
    }
}

private class FakeSession(
    private val googleResult: DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.Unknown(null)),
    private val demoResult: DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.Unknown(null)),
) : SessionRepository {
    var demoKey: String? = null
    override val state: StateFlow<SessionState> = MutableStateFlow(SessionState.SignedOut)
    override suspend fun restore() = Unit
    override suspend fun signInWithGoogle(idToken: String) = googleResult
    override suspend fun signInWithDemoAccount(accountKey: String): DataResult<SessionState.SignedIn> {
        demoKey = accountKey
        return demoResult
    }
    override suspend fun logout(): DataResult<Unit> = DataResult.Success(Unit)
    override suspend fun onAccountDeleted() = Unit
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

private class FakePreferences(onboarding: OnboardingProgress) : UserPreferencesRepository {
    override val preferences: Flow<UserPreferences> = flowOf(UserPreferences(VisualTheme.BEACH, Appearance.SYSTEM, false))
    override val onboarding: Flow<OnboardingProgress> = flowOf(onboarding)
    override val areaSelection: Flow<AreaSelection> = flowOf(AreaSelection.None)
    override suspend fun setVisualTheme(theme: VisualTheme) = Unit
    override suspend fun setAppearance(appearance: Appearance) = Unit
    override suspend fun setCrowdContributionConsent(granted: Boolean) = Unit
    override suspend fun setManualArea(area: Area?) = Unit
    override suspend fun markIntroCompleted() = Unit
    override suspend fun markNameConfirmed() = Unit
    override suspend fun markThemeChosen() = Unit
    override suspend fun markPermissionsExplained() = Unit
    override suspend fun resetIntro() = Unit
    override suspend fun clearAll() = Unit
}
