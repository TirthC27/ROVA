package com.rova.app.ui

import com.rova.core.model.OnboardingProgress
import com.rova.core.model.UserProfile
import com.rova.core.navigation.ExploreRoute
import com.rova.core.navigation.IntroRoute
import com.rova.core.navigation.SetupNameRoute
import com.rova.core.navigation.SignInRoute
import com.rova.core.session.ExpiryReason
import com.rova.core.session.SessionState
import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.Instant

class StartGateTest {
    private val signedIn = SessionState.SignedIn("u1", "Asha", null)
    private val introDone = OnboardingProgress.Initial.copy(introCompleted = true)
    private val allDone = OnboardingProgress(true, true, true, true)
    private fun profile(setupRequired: Boolean = false, completedAt: Instant? = null) =
        UserProfile("u1", "Asha", null, null, null, setupRequired = setupRequired, onboardingCompletedAt = completedAt)

    @Test fun introNotDone_goesToIntro() =
        assertEquals(IntroRoute, StartGate.decide(OnboardingProgress.Initial, signedIn, profile()))

    @Test fun firstLaunchSignedOut_goesToSignInBeforeIntro() =
        assertEquals(SignInRoute, StartGate.decide(OnboardingProgress.Initial, SessionState.SignedOut, null))
    @Test fun signedOut_goesToSignIn() =
        assertEquals(SignInRoute, StartGate.decide(introDone, SessionState.SignedOut, null))

    @Test fun expired_goesToSignIn() =
        assertEquals(SignInRoute, StartGate.decide(allDone, SessionState.Expired(ExpiryReason.REVOKED), null))

    @Test fun setupRequiredOnServer_goesToSetupName() =
        assertEquals(SetupNameRoute, StartGate.decide(allDone, signedIn, profile(setupRequired = true)))

    @Test fun localSetupIncomplete_goesToSetupName() =
        assertEquals(SetupNameRoute, StartGate.decide(introDone, signedIn, profile()))

    @Test fun serverOnboardingCompleted_goesToExplore() =
        assertEquals(ExploreRoute, StartGate.decide(introDone, signedIn, profile(completedAt = Instant.EPOCH)))

    @Test fun everythingDone_goesToExplore() =
        assertEquals(ExploreRoute, StartGate.decide(allDone, signedIn, profile()))

    @Test fun everythingDoneOfflineWithoutProfile_goesToExplore() =
        assertEquals(ExploreRoute, StartGate.decide(allDone, signedIn, null))
}
