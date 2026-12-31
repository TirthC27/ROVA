package com.rova.feature.creator

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.CreatorRepository
import com.rova.core.model.AudienceRange
import com.rova.core.model.CreatorApplication
import com.rova.core.model.CreatorApplicationDraft
import com.rova.core.model.CreatorApplicationStatus
import com.rova.core.model.CreatorDashboard
import com.rova.core.model.CreatorOverview
import com.rova.core.model.CreatorProfile
import com.rova.core.model.CreatorProgramme
import com.rova.core.model.CreatorRewards
import com.rova.core.model.CreatorStatus
import com.rova.core.model.EntityId
import com.rova.core.model.ReferralAttribution
import com.rova.core.model.ReferralStats
import com.rova.core.testing.MainDispatcherRule
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant

private fun programme(terms: String? = "2026-12", full: Boolean = false) =
    CreatorProgramme(capacity = 100, activeCreators = 12, isFull = full, termsVersion = terms, termsUrl = terms?.let { "https://rova.example/terms" }, tripThreshold = 2_500)

private fun overview(
    status: CreatorApplicationStatus = CreatorApplicationStatus.NONE,
    creator: CreatorProfile? = null,
    terms: String? = "2026-12",
    full: Boolean = false,
) = CreatorOverview(
    applicationStatus = status,
    application = if (status == CreatorApplicationStatus.NONE) null else CreatorApplication("app-1", status, Instant.EPOCH, null, null),
    creator = creator,
    programme = programme(terms, full),
)

private fun dashboard(active: Int, remaining: Int?, eligible: Boolean = false) = CreatorDashboard(
    status = CreatorApplicationStatus.APPROVED, referralCode = "ROVA-TIRTH", referralLink = null,
    verifiedReferrals = 684, pendingReferrals = 276, reversedReferrals = null,
    activePayingSubscribers = active, tripEligibilityThreshold = 2_500, tripEligibleForReview = eligible,
    points = 6_840, complimentaryPlusUntil = null, remainingToThreshold = remaining,
)

private class Creators(
    var overviewResult: DataResult<CreatorOverview> = DataResult.Success(overview()),
    var applyResult: DataResult<CreatorApplication> = DataResult.Success(CreatorApplication("app-1", CreatorApplicationStatus.PENDING, Instant.EPOCH, null, null)),
    var dashboardResult: DataResult<CreatorDashboard> = DataResult.Success(dashboard(684, 1_816)),
) : CreatorRepository {
    val applied = mutableListOf<Pair<CreatorApplicationDraft, String?>>()
    val withdrawn = mutableListOf<EntityId>()
    override suspend fun myApplication(): DataResult<CreatorApplication?> = DataResult.Success(null)
    override suspend fun apply(draft: CreatorApplicationDraft, idempotencyKey: String?): DataResult<CreatorApplication> {
        applied += draft to idempotencyKey
        return applyResult
    }
    override suspend fun applications(): DataResult<List<CreatorApplication>> = DataResult.Success(emptyList())
    override suspend fun withdraw(applicationId: EntityId): DataResult<CreatorApplication> {
        withdrawn += applicationId
        overviewResult = DataResult.Success(overview(CreatorApplicationStatus.WITHDRAWN))
        return DataResult.Success(CreatorApplication(applicationId, CreatorApplicationStatus.WITHDRAWN, Instant.EPOCH, null, null))
    }
    override suspend fun overview(): DataResult<CreatorOverview> = overviewResult
    override suspend fun dashboard(): DataResult<CreatorDashboard> = dashboardResult
    override suspend fun referrals(cursor: String?): DataResult<ReferralStats> = DataResult.Failure(RovaError.NotFound)
    override suspend fun rewards(cursor: String?): DataResult<CreatorRewards> = DataResult.Failure(RovaError.NotFound)
    override suspend fun applyReferralCode(code: String): DataResult<ReferralAttribution> = DataResult.Failure(RovaError.NotFound)
}

class CreatorViewModelsTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private fun filled(vm: CreatorApplicationViewModel) {
        vm.onFullName("Asha Rao")
        vm.onEmail("asha@example.org")
        vm.onInstagram("@asha.travels")
        vm.onX("@asha_r")
        vm.onAudience(AudienceRange.FROM_10K_TO_50K)
        vm.onTermsAccepted(true)
    }

    @Test
    fun programmeStates() {
        assertEquals(ProgramAction.APPLY, CreatorProgramViewModel(Creators()).state.value.action)
        assertTrue(CreatorProgramViewModel(Creators()).state.value.canApply)
        assertEquals(ProgramAction.PENDING, CreatorProgramViewModel(Creators(DataResult.Success(overview(CreatorApplicationStatus.PENDING)))).state.value.action)
        assertEquals(ProgramAction.REJECTED, CreatorProgramViewModel(Creators(DataResult.Success(overview(CreatorApplicationStatus.REJECTED)))).state.value.action)
        val approved = CreatorProgramViewModel(
            Creators(DataResult.Success(overview(CreatorApplicationStatus.APPROVED, CreatorProfile("c1", "ROVA-TIRTH", CreatorStatus.ACTIVE, Instant.EPOCH, true)))),
        )
        assertTrue("approved creators go to the dashboard", approved.state.value.openDashboard)
        val suspended = CreatorProgramViewModel(
            Creators(DataResult.Success(overview(CreatorApplicationStatus.APPROVED, CreatorProfile("c1", "ROVA-TIRTH", CreatorStatus.SUSPENDED, Instant.EPOCH, false)))),
        )
        assertEquals(ProgramAction.SUSPENDED, suspended.state.value.action)
        assertFalse(suspended.state.value.openDashboard)
    }

    @Test
    fun applyDisabledUntilTermsPublishedOrWhenFull() {
        val noTerms = CreatorProgramViewModel(Creators(DataResult.Success(overview(terms = null))))
        assertFalse(noTerms.state.value.termsPublished)
        assertFalse(noTerms.state.value.canApply)
        assertFalse(CreatorProgramViewModel(Creators(DataResult.Success(overview(full = true)))).state.value.canApply)
    }

    @Test
    fun withdrawPendingApplicationReloads() {
        val repo = Creators(DataResult.Success(overview(CreatorApplicationStatus.PENDING)))
        val vm = CreatorProgramViewModel(repo)
        vm.withdraw()
        assertEquals(listOf("app-1"), repo.withdrawn)
        assertEquals(ProgramAction.APPLY, vm.state.value.action)
    }

    @Test
    fun formValidationFollowsContract() {
        val empty = CreatorApplicationForm()
        assertTrue(ApplicationField.SOCIAL_REQUIRED in empty.errors())
        assertTrue(ApplicationField.TERMS in empty.errors())
        val ok = CreatorApplicationForm("Asha Rao", "asha@example.org", "asha", "https://x.com/asha_r", AudienceRange.UNDER_1K, true)
        assertTrue(ok.errors().isEmpty())
        assertTrue(ApplicationField.X in ok.copy(x = "").errors())
        assertTrue(ApplicationField.X in ok.copy(x = "https://instagram.com/asha").errors())
        assertTrue(ApplicationField.INSTAGRAM in ok.copy(instagram = "https://x.com/asha").errors())
        assertTrue(ApplicationField.INSTAGRAM in ok.copy(instagram = "not a handle!").errors())
        assertTrue(CreatorApplicationForm.isHandle("@asha.travels"))
        assertFalse(CreatorApplicationForm.isHandle("@" + "a".repeat(31)))
    }

    @Test
    fun interruptedDraftRestoresAllFieldsAndRequiresFreshConsent() {
        val saved = SavedStateHandle()
        val original = CreatorApplicationViewModel(Creators(), saved)
        filled(original)
        val restored = CreatorApplicationViewModel(Creators(), saved)
        assertEquals(original.state.value.form.copy(termsAccepted = false), restored.state.value.form)
    }

    @Test
    fun submitSendsTermsVersionAndIdempotencyKey() {
        val repo = Creators()
        val vm = CreatorApplicationViewModel(repo, SavedStateHandle())
        vm.submit()
        assertTrue("invalid form is not sent", repo.applied.isEmpty())
        assertTrue(vm.state.value.showErrors)
        filled(vm)
        vm.submit()
        val (draft, key) = repo.applied.single()
        assertEquals("2026-12", draft.acceptedTermsVersion)
        assertEquals("@asha.travels", draft.instagramHandle)
        assertEquals("@asha_r", draft.xHandle)
        assertNotNull(key)
        assertTrue(vm.state.value.submitted)
    }

    @Test
    fun termsNotPublishedIsHandledHonestly() {
        val repo = Creators(
            applyResult = DataResult.Failure(RovaError.Server(503, "creator_terms_not_published", "Terms not published", null)),
        )
        val vm = CreatorApplicationViewModel(repo, SavedStateHandle())
        filled(vm)
        vm.submit()
        assertEquals(SubmitError.TERMS_NOT_PUBLISHED, vm.state.value.submitError)
        assertFalse(vm.state.value.canSubmit)

        val noTerms = CreatorApplicationViewModel(Creators(DataResult.Success(overview(terms = null))), SavedStateHandle())
        filled(noTerms)
        noTerms.submit()
        assertFalse(noTerms.state.value.canSubmit)
    }

    @Test
    fun retryReusesKeyAndEditsMakeANewOne() {
        val repo = Creators(applyResult = DataResult.Failure(RovaError.Offline))
        val vm = CreatorApplicationViewModel(repo, SavedStateHandle())
        filled(vm)
        vm.submit()
        assertEquals(SubmitError.OFFLINE, vm.state.value.submitError)
        vm.submit()
        assertEquals(repo.applied[0].second, repo.applied[1].second)
        vm.onX("@asha")
        vm.submit()
        assertFalse(repo.applied[1].second == repo.applied[2].second)
    }

    @Test
    fun conflictAndTermsMismatchErrors() {
        val repo = Creators(applyResult = DataResult.Failure(RovaError.Validation("exists", code = "application_exists", httpStatus = 409)))
        val vm = CreatorApplicationViewModel(repo, SavedStateHandle())
        filled(vm)
        vm.submit()
        assertEquals(SubmitError.ALREADY_APPLIED, vm.state.value.submitError)

        repo.applyResult = DataResult.Failure(RovaError.Validation("mismatch", code = "terms_version_mismatch", httpStatus = 422))
        vm.onTermsAccepted(true)
        vm.submit()
        assertEquals(SubmitError.TERMS_CHANGED, vm.state.value.submitError)
        assertFalse("new terms must be accepted again", vm.state.value.form.termsAccepted)
    }

    @Test
    fun dashboardShowsServerCountsAndProgress() {
        val vm = CreatorDashboardViewModel(Creators())
        val s = vm.state.value
        val d = (s.dashboard as UiState.Content).data
        assertEquals(684, d.verifiedReferrals)
        assertEquals(6_840, d.points)
        assertEquals(960, s.joined)
        assertEquals(1_816, s.remaining)
        assertEquals(684f / 2_500f, s.progress, 0.0001f)
    }

    @Test
    fun dashboardEligibilityAndClamping() {
        val vm = CreatorDashboardViewModel(Creators(dashboardResult = DataResult.Success(dashboard(2_700, 0, eligible = true))))
        assertEquals(1f, vm.state.value.progress, 0f)
        assertEquals(0, vm.state.value.remaining)
        assertTrue((vm.state.value.dashboard as UiState.Content).data.tripEligibleForReview)
    }

    @Test
    fun notACreatorGoesBackToProgramme() {
        val vm = CreatorDashboardViewModel(Creators(dashboardResult = DataResult.Failure(RovaError.Forbidden("not_a_creator", "Not a creator"))))
        assertTrue(vm.state.value.notACreator)
        vm.onNotACreatorHandled()
        assertFalse(vm.state.value.notACreator)
    }
}
