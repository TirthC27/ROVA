package com.rova.feature.localawareness

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.common.demo.DemoControls
import com.rova.core.location.LocationFix
import com.rova.core.model.AreaSelection
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.LocalAwarenessCategoryCode
import com.rova.core.model.TipFlagReason
import com.rova.core.model.TipVotes
import com.rova.core.model.VoteValue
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

class LocalAwarenessViewModelsTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private val repo = FakeLocalAwareness()

    private fun feedVm(
        area: AreaSelection = manualArea(),
        signedIn: Boolean = true,
        location: FakeLocation = FakeLocation(),
        routePlaceId: String? = null,
        demo: Optional<DemoControls> = Optional.empty(),
    ) = LocalAwarenessViewModel(
        repository = repo,
        preferences = FakePreferences(area),
        location = location,
        session = FakeSession(signedIn),
        demoControls = demo,
        savedStateHandle = SavedStateHandle(routePlaceId?.let { mapOf("placeId" to it) } ?: emptyMap()),
    )

    private fun LocalAwarenessViewModel.feed(): TipFeed = (state.value.feed as UiState.Content).data

    @Test
    fun `feed loads the saved manual area with server categories`() {
        repo.page(listOf(tip("a"), tip("b")))
        val vm = feedVm()
        assertEquals(listOf("a", "b"), vm.feed().tips.map { it.id })
        assertEquals("Kushavati", vm.state.value.areaName)
        assertEquals("place-1", vm.state.value.placeId)
        assertEquals(3, vm.state.value.categories.size)
        assertEquals(emptySet<LocalAwarenessCategoryCode>(), repo.feedCalls.single().second)
    }

    @Test
    fun `route place id wins over the saved area`() {
        repo.page(listOf(tip("a")))
        val vm = feedVm(area = AreaSelection.None, routePlaceId = "place-9")
        val area = repo.feedCalls.single().first as AreaSelection.Manual
        assertEquals("place-9", area.area.id)
        assertEquals("place-9", vm.state.value.placeId)
    }

    @Test
    fun `no area and no device fix asks for an area without a request`() {
        val vm = feedVm(area = AreaSelection.None, location = FakeLocation(LocationFix.PermissionMissing))
        assertTrue(vm.state.value.areaRequired)
        assertTrue(repo.feedCalls.isEmpty())
    }

    @Test
    fun `no saved area uses the device fix and labels the simulated demo location`() {
        repo.page(listOf(tip("a")))
        val vm = feedVm(area = AreaSelection.None, demo = Optional.of(FakeDemoControls(simulated = true)))
        assertTrue(repo.feedCalls.single().first is AreaSelection.DeviceLocation)
        assertTrue(vm.state.value.usingDeviceLocation)
        assertTrue(vm.state.value.simulatedLocation)
    }

    @Test
    fun `empty feed is the empty state and offline without cache is offline`() {
        repo.page(emptyList())
        val vm = feedVm()
        assertEquals(UiState.Empty, vm.state.value.feed)
        repo.pages[null] = DataResult.Failure(RovaError.Offline)
        vm.retry()
        assertTrue(vm.state.value.feed is UiState.Offline)
    }

    @Test
    fun `expired cached tips are dropped`() {
        repo.page(listOf(tip("old", validUntil = Instant.now().minusSeconds(60)), tip("live")))
        val vm = feedVm()
        assertEquals(listOf("live"), vm.feed().tips.map { it.id })
    }

    @Test
    fun `category filter is single select and toggles off`() {
        repo.page(listOf(tip("a")))
        val vm = feedVm()
        vm.selectCategory(LocalAwarenessCategoryCode.FOOD)
        assertEquals(setOf(LocalAwarenessCategoryCode.FOOD), repo.feedCalls.last().second)
        assertEquals("Food", vm.state.value.selectedCategoryLabel)
        vm.selectCategory(LocalAwarenessCategoryCode.FOOD)
        assertEquals(emptySet<LocalAwarenessCategoryCode>(), repo.feedCalls.last().second)
        assertNull(vm.state.value.selectedCategory)
    }

    @Test
    fun `load more follows the cursor and appends without duplicates`() {
        repo.page(listOf(tip("a"), tip("b")), next = "c2")
        repo.page(listOf(tip("b"), tip("c")), next = null, cursor = "c2")
        val vm = feedVm()
        vm.loadMore()
        assertEquals("c2", repo.feedCalls.last().third)
        assertEquals(listOf("a", "b", "c"), vm.feed().tips.map { it.id })
        assertNull(vm.feed().nextCursor)
    }

    @Test
    fun `vote while signed out asks for sign in and sends nothing`() {
        repo.page(listOf(tip("a")))
        val vm = feedVm(signedIn = false)
        vm.vote(vm.feed().tips.single(), VoteValue.UP)
        assertTrue(vm.state.value.signInRequested)
        assertTrue(repo.voteCalls.isEmpty())
    }

    @Test
    fun `vote applies server counts and the same value again removes it`() {
        repo.page(listOf(tip("a")))
        val vm = feedVm()
        vm.vote(vm.feed().tips.single(), VoteValue.UP)
        assertEquals(TipVotes(3, 1, VoteValue.UP), vm.feed().tips.single().votes)
        vm.vote(vm.feed().tips.single(), VoteValue.UP)
        assertEquals(listOf("vote:a:UP", "remove:a"), repo.voteCalls)
        assertNull(vm.feed().tips.single().votes.myVote)
    }

    @Test
    fun `failed vote reverts and shows a notice`() {
        repo.page(listOf(tip("a")))
        repo.voteResult = DataResult.Failure(RovaError.Server(500, null, null, null))
        val vm = feedVm()
        vm.vote(vm.feed().tips.single(), VoteValue.DOWN)
        assertEquals(TipVotes(2, 1, null), vm.feed().tips.single().votes)
        assertEquals(TipNoticeKind.VOTE_FAILED, vm.state.value.notice?.kind)
    }

    @Test
    fun `own tip cannot be voted`() {
        repo.page(listOf(tip("a", mine = true)))
        val vm = feedVm()
        vm.vote(vm.feed().tips.single(), VoteValue.UP)
        assertTrue(repo.voteCalls.isEmpty())
        assertEquals(TipNoticeKind.OWN_TIP, vm.state.value.notice?.kind)
    }

    @Test
    fun `sync after the dialog drops deleted tips`() {
        repo.page(listOf(tip("a"), tip("b")))
        val vm = feedVm()
        repo.tips.remove("a")
        vm.syncFromRepository()
        assertEquals(listOf("b"), vm.feed().tips.map { it.id })
    }

    // Detail

    private fun detailVm(id: String, signedIn: Boolean = true) =
        LocalAwarenessDetailViewModel(repo, FakeSession(signedIn), SavedStateHandle(mapOf("reportId" to id)))

    @Test
    fun `detail without a cached tip shows not found, never a made-up card`() {
        val vm = detailVm("missing")
        assertEquals(UiState.Error(RovaError.NotFound), vm.state.value.tip)
    }

    @Test
    fun `detail flags with the chosen reason`() {
        repo.page(listOf(tip("a")))
        val vm = detailVm("a")
        vm.flag(TipFlagReason.OUTDATED)
        assertEquals(listOf("a" to TipFlagReason.OUTDATED), repo.flags)
        assertTrue(vm.state.value.flagged)
        assertEquals(TipNoticeKind.FLAGGED, vm.state.value.notice?.kind)
    }

    @Test
    fun `detail deletes only own tips and closes`() {
        repo.page(listOf(tip("mine", mine = true), tip("other")))
        val other = detailVm("other")
        other.delete()
        assertTrue(repo.deleted.isEmpty())
        val mine = detailVm("mine")
        mine.delete()
        assertEquals(listOf("mine"), repo.deleted)
        assertTrue(mine.state.value.closeRequested)
    }

    @Test
    fun `detail vote removed by moderation closes the dialog`() {
        repo.page(listOf(tip("a")))
        repo.voteResult = DataResult.Failure(RovaError.NotFound)
        val vm = detailVm("a")
        vm.vote(VoteValue.UP)
        assertTrue(vm.state.value.closeRequested)
        assertEquals(TipNoticeKind.REMOVED, vm.state.value.notice?.kind)
    }

    // Posting

    private fun postVm(signedIn: Boolean = true, consent: Boolean = true, location: FakeLocation = FakeLocation(), profiles: FakeProfiles = FakeProfiles(consent)) =
        PostTipViewModel(repo, profiles, location, FakeSession(signedIn), Optional.empty())

    private fun PostTipViewModel.fill() {
        onCategory(LocalAwarenessCategoryCode.TRANSPORT)
        onTitle("Taxi overcharge")
        onBody("Taxi asked 800. The bus was 50.")
        onLocationLabel("Margao station")
    }

    @Test
    fun `posting needs sign in first`() {
        val vm = postVm(signedIn = false)
        assertEquals(PostGate.SIGN_IN, vm.state.value.gate)
        vm.fill()
        vm.submit("place-1")
        assertTrue(repo.posts.isEmpty())
    }

    @Test
    fun `consent prompt saves community sharing consent`() {
        val profiles = FakeProfiles(consent = false)
        val vm = postVm(profiles = profiles)
        assertEquals(PostGate.CONSENT, vm.state.value.gate)
        vm.grantConsent()
        assertEquals(listOf(Triple(ConsentPurpose.COMMUNITY_SHARING, true, "pending-b13")), profiles.consentCalls)
        assertNull(vm.state.value.gate)
    }

    @Test
    fun `submit sends the current fix with its accuracy and an idempotency key`() {
        val vm = postVm()
        vm.fill()
        vm.submit("place-1")
        val (draft, key) = repo.posts.single()
        assertEquals(GOA, draft.currentLocation)
        assertEquals(GOA, draft.subjectLocation)
        assertEquals(20.0, draft.currentAccuracyMeters, 0.0)
        assertEquals("place-1", draft.placeId)
        assertEquals("Taxi overcharge", draft.title)
        assertNotNull(key)
        assertNotNull(vm.state.value.posted)
    }

    @Test
    fun `invalid fields are flagged without a request`() {
        val vm = postVm()
        vm.onTitle("ab")
        vm.submit(null)
        assertEquals(setOf(TipField.CATEGORY, TipField.TITLE, TipField.BODY, TipField.LOCATION_LABEL), vm.state.value.invalidFields)
        assertTrue(repo.posts.isEmpty())
    }

    @Test
    fun `location not verified shows the contract message and keeps the key for retry`() {
        repo.postResult = DataResult.Failure(
            RovaError.Validation("You need to be near the place you are reporting on to post.", code = "location_not_verified", httpStatus = 422),
        )
        val vm = postVm()
        vm.fill()
        vm.submit(null)
        val notice = vm.state.value.error!!
        assertEquals(TipNoticeKind.LOCATION_NOT_VERIFIED, notice.kind)
        assertEquals("You need to be near the place you are reporting on to post.", notice.serverText)
        vm.submit(null)
        assertEquals(repo.posts[0].second, repo.posts[1].second)
    }

    @Test
    fun `missing permission or poor accuracy stops before posting`() {
        val location = FakeLocation(LocationFix.PermissionMissing)
        val vm = postVm(location = location)
        vm.fill()
        vm.submit(null)
        assertEquals(LocationProblem.PERMISSION, vm.state.value.locationProblem)
        location.fix = LocationFix.Available(GOA, 900f, 0L)
        vm.submit(null)
        assertEquals(LocationProblem.LOW_ACCURACY, vm.state.value.locationProblem)
        assertTrue(repo.posts.isEmpty())
        assertFalse(vm.state.value.submitting)
    }

    @Test
    fun `server consent_required brings back the consent prompt`() {
        repo.postResult = DataResult.Failure(RovaError.Forbidden("consent_required", "Community sharing consent is required to post."))
        val vm = postVm()
        vm.fill()
        vm.submit(null)
        assertEquals(PostGate.CONSENT, vm.state.value.gate)
    }

    @Test
    fun stickerReplacementAndPhotoPrecedence() {
        val vm = postVm()
        vm.onMedia("bus", null)
        vm.onMedia("taxi", null)
        assertEquals("taxi", vm.state.value.stickerId)
        vm.onMedia(null, "uploaded-id")
        assertNull(vm.state.value.stickerId)
        assertEquals("uploaded-id", vm.state.value.photoUploadId)
        vm.onBody("x".repeat(81))
        assertEquals(80, vm.state.value.body.length)
    }
}
