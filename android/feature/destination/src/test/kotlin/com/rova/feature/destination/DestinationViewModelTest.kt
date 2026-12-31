package com.rova.feature.destination

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.model.ConfidenceLevel
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdBasis
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdLevel
import com.rova.core.model.Destination
import com.rova.core.model.DestinationSummary
import com.rova.core.model.Page
import com.rova.core.model.WishlistItem
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant

@OptIn(ExperimentalCoroutinesApi::class)
class DestinationViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private val destination = Destination(
        id = "d1", name = "Cola Beach", regionName = null, description = null, location = null, photos = emptyList(),
        crowd = CrowdCondition.Unavailable, bestTimeText = null, isWishlisted = false, related = emptyList(), updatedAt = null,
    )
    private val repo = FakeDestinations()
    private val wishlist = FakeWishlist()
    private val session = FakeSession()
    private fun vm() = DestinationViewModel(SavedStateHandle(mapOf("destinationId" to "d1")), repo, wishlist, session)

    @Test
    fun `content, not found and offline-with-cache states`() = runTest {
        val vm = vm()
        assertEquals(UiState.Loading, vm.state.value.detail)
        repo.flow.value = DataResult.Success(destination)
        assertEquals("Cola Beach", (vm.state.value.detail as UiState.Content).data.name)
        repo.flow.value = DataResult.Failure(RovaError.Offline)
        assertEquals("Cola Beach", (vm.state.value.detail as UiState.Offline).cached?.name)
        repo.flow.value = DataResult.Failure(RovaError.NotFound)
        assertEquals(UiState.Error(RovaError.NotFound), vm.state.value.detail)
    }

    @Test
    fun `signed out wishlist tap shows sign-in prompt and sends nothing`() = runTest {
        session.state.value = SessionState.SignedOut
        val vm = vm()
        vm.toggleWishlist()
        assertTrue(vm.state.value.signInPrompt)
        assertEquals(0, wishlist.calls)
        vm.dismissSignInPrompt()
        assertFalse(vm.state.value.signInPrompt)
    }

    @Test
    fun `wishlist toggle is optimistic and rolls back on failure`() = runTest {
        val gate = CompletableDeferred<DataResult<Unit>>()
        wishlist.next = gate
        val vm = vm()
        vm.toggleWishlist()
        assertTrue(vm.state.value.wishlisted)
        assertTrue(vm.state.value.wishlistPending)
        gate.complete(DataResult.Failure(RovaError.Server(500, null, null, null)))
        assertFalse(vm.state.value.wishlisted)
        assertFalse(vm.state.value.wishlistPending)
        assertEquals(DestinationMessage.WISHLIST_FAILED, vm.state.value.message)
    }

    @Test
    fun `wishlist success keeps the optimistic value`() = runTest {
        wishlist.next = CompletableDeferred(DataResult.Success(Unit))
        val vm = vm()
        vm.toggleWishlist()
        assertTrue(vm.state.value.wishlisted)
        assertFalse(vm.state.value.wishlistPending)
        assertEquals(listOf("add"), wishlist.ops)
    }

    @Test
    fun `unavailable crowd is never shown as a level`() {
        val d = crowdDisplay(CrowdCondition.unavailable("d1", "insufficient_sample"))
        assertNull(d.level)
        assertEquals("insufficient_sample", d.unavailableReason)
        assertNull(crowdDisplay(null).level)
        // A LOW level with UNAVAILABLE status is still unavailable.
        assertNull(crowdDisplay(CrowdCondition.Unavailable.copy(level = CrowdLevel.LOW)).level)
    }

    @Test
    fun `simulated crowd is labelled and stale is detected`() {
        val now = Instant.parse("2026-12-18T10:00:00Z")
        val c = CrowdCondition(
            classification = CrowdClassification.ESTIMATED, level = CrowdLevel.LOW, confidence = ConfidenceLevel.MEDIUM,
            occupancyPercent = null, asOf = now.minusSeconds(3600), validUntil = now.minusSeconds(60), basis = CrowdBasis.SIMULATED,
        )
        val d = crowdDisplay(c, now)
        // Contract 0.10.0 freeze: an expired value is no longer shown as a current level.
        assertNull(d.level)
        assertTrue(d.simulated)
        assertTrue(d.stale)
        assertFalse(crowdDisplay(c.copy(basis = CrowdBasis.AUTHORIZED_SOURCE), now).simulated)
    }

    // ---- crowd expiry (P1-02, review P-03) ----

    private val base = Instant.parse("2026-12-18T10:00:00Z")

    /** Device time on top of virtual time; [skew] moves the clock without running timers (device sleep). */
    private var skew = 0L

    private fun estimated(validUntil: Instant?, level: CrowdLevel = CrowdLevel.LOW) = CrowdCondition(
        classification = CrowdClassification.ESTIMATED, level = level, confidence = ConfidenceLevel.MEDIUM, occupancyPercent = null,
        asOf = base.minusSeconds(600), validUntil = validUntil, destinationId = "d1", basis = CrowdBasis.ROVA_CONTRIBUTOR_SAMPLE,
    )

    private fun timedVm(): DestinationViewModel = vm().also { vm ->
        vm.now = { base.plusMillis(main.testDispatcher.scheduler.currentTime + skew) }
    }

    private fun DestinationViewModel.shown(): Destination = when (val detail = state.value.detail) {
        is UiState.Content -> detail.data
        is UiState.Offline -> checkNotNull(detail.cached)
        else -> error("no destination shown: $detail")
    }

    private fun DestinationViewModel.crowd(): CrowdDisplay = crowdDisplay(shown().crowd, state.value.crowdNow)

    private fun assertContentKept(vm: DestinationViewModel) {
        val shown = vm.shown()
        assertEquals("Cola Beach", shown.name)
        assertEquals(destination.photos, shown.photos)
        assertEquals(destination.description, shown.description)
        assertEquals(1, repo.observeCalls)
        assertEquals(0, repo.refreshCalls)
    }

    @Test
    fun `valid crowd on entry is shown with its estimate label`() = runTest {
        val vm = timedVm()
        repo.flow.value = DataResult.Success(destination.copy(crowd = estimated(base.plusSeconds(90))))

        val d = vm.crowd()
        assertEquals(CrowdLevel.LOW, d.level)
        assertFalse(d.stale)
        assertEquals(R.string.crowd_estimate, crowdStatusText(d, CrowdClassification.ESTIMATED))
        assertTrue(vm.state.value.detail is UiState.Content)
        assertContentKept(vm)
    }

    @Test
    fun `crowd already expired on entry is out of date`() = runTest {
        val vm = timedVm()
        repo.flow.value = DataResult.Success(destination.copy(crowd = estimated(base.minusSeconds(1))))

        val d = vm.crowd()
        assertNull(d.level)
        assertTrue(d.stale)
        assertEquals(R.string.crowd_stale, crowdStatusText(d, CrowdClassification.ESTIMATED))
        assertContentKept(vm)
    }

    @Test
    fun `crowd expiring while open changes only the crowd evaluation`() = runTest {
        val vm = timedVm()
        val validUntil = base.plusSeconds(90)
        repo.flow.value = DataResult.Success(destination.copy(crowd = estimated(validUntil)))
        val before = vm.state.value.detail
        assertEquals(CrowdLevel.LOW, vm.crowd().level)

        advanceTimeBy(91_000)

        assertTrue(vm.state.value.crowdNow.isAfter(validUntil))
        val d = vm.crowd()
        assertNull(d.level)
        assertTrue(d.stale)
        assertEquals(R.string.crowd_stale, crowdStatusText(d, CrowdClassification.ESTIMATED))
        assertSame(before, vm.state.value.detail)
        assertContentKept(vm)
    }

    @Test
    fun `successful refresh after expiry shows the level again and expires again`() = runTest {
        val vm = timedVm()
        repo.flow.value = DataResult.Success(destination.copy(crowd = estimated(base.plusSeconds(90))))
        advanceTimeBy(91_000)
        assertNull(vm.crowd().level)

        val fresh = vm.state.value.crowdNow.plusSeconds(30 * 60)
        repo.flow.value = DataResult.Success(destination.copy(crowd = estimated(fresh, CrowdLevel.MODERATE)))
        assertEquals(CrowdLevel.MODERATE, vm.crowd().level)
        assertFalse(vm.crowd().stale)

        advanceTimeBy(30 * 60_000L)
        assertTrue(vm.state.value.crowdNow.isAfter(fresh))
        assertNull(vm.crowd().level)
        assertTrue(vm.crowd().stale)
        assertContentKept(vm)
    }

    @Test
    fun `failed refresh after expiry keeps content out of date and not found shows the error`() = runTest {
        val vm = timedVm()
        val expired = destination.copy(crowd = estimated(base.plusSeconds(90)))
        repo.flow.value = DataResult.Success(expired)
        advanceTimeBy(91_000)

        // Served-offline copy (the repository's shape for 5xx and RateLimited): same data, stale freshness.
        val stale = com.rova.core.model.Freshness(asOf = base.minusSeconds(600), validUntil = base.minusSeconds(1))
        repo.flow.value = DataResult.Success(expired, stale)
        assertTrue(vm.state.value.detail is UiState.Content)
        assertNull(vm.crowd().level)
        assertEquals(R.string.crowd_stale, crowdStatusText(vm.crowd(), CrowdClassification.ESTIMATED))
        assertContentKept(vm)

        repo.flow.value = DataResult.Failure(RovaError.NotFound)
        assertEquals(UiState.Error(RovaError.NotFound), vm.state.value.detail)
    }

    @Test
    fun `offline after expiry keeps the cached destination out of date`() = runTest {
        val vm = timedVm()
        repo.flow.value = DataResult.Success(destination.copy(crowd = estimated(base.plusSeconds(90))))
        advanceTimeBy(91_000)

        repo.flow.value = DataResult.Failure(RovaError.Offline)

        assertTrue(vm.state.value.detail is UiState.Offline)
        val d = vm.crowd()
        assertNull(d.level)
        assertTrue(d.stale)
        assertEquals(R.string.crowd_stale, crowdStatusText(d, CrowdClassification.ESTIMATED))
        assertContentKept(vm)
    }

    @Test
    fun `missing or invalid freshness metadata is never shown as current`() = runTest {
        val vm = timedVm()
        val noValidity = estimated(validUntil = null)
        repo.flow.value = DataResult.Success(destination.copy(crowd = noValidity))

        val d = vm.crowd()
        assertNull(d.level)
        assertFalse(d.stale)
        assertNull(crowdStatusText(d, CrowdClassification.ESTIMATED))
        assertNull(nextCrowdExpiry(listOf(noValidity), base))
        val unavailable = CrowdCondition.unavailable("d1", "no_recent_data").copy(validUntil = base.minusSeconds(60))
        assertFalse(crowdDisplay(unavailable, base).stale)
        assertNull(crowdStatusText(crowdDisplay(unavailable, base), unavailable.classification))
        assertContentKept(vm)
    }

    @Test
    fun `onStart after the device slept past valid_until re-evaluates without a request`() = runTest {
        val vm = timedVm()
        val validUntil = base.plusSeconds(90)
        repo.flow.value = DataResult.Success(destination.copy(crowd = estimated(validUntil)))
        assertEquals(CrowdLevel.LOW, vm.crowd().level)

        skew = 120_000 // the clock moved, but no timer ran (deep sleep)
        vm.onStart()

        assertTrue(vm.state.value.crowdNow.isAfter(validUntil))
        assertNull(vm.crowd().level)
        assertContentKept(vm)
    }

    @Test
    fun `nextCrowdExpiry is the earliest usable valid_until after now`() {
        val first = base.plusSeconds(60)
        val conditions = listOf(
            estimated(first.plusSeconds(2)),
            estimated(first),
            estimated(first.plusSeconds(1)),
            CrowdCondition.unavailable("d9", "no_recent_data").copy(validUntil = base.plusSeconds(10)),
            null,
        )
        assertEquals(first, nextCrowdExpiry(conditions, base))
        assertNull(nextCrowdExpiry(conditions, first.plusSeconds(3)))
    }

    @Test
    fun `only geo uris are opened`() {
        assertEquals("geo:15.0,74.0?q=15.0,74.0", safeGeoUri("geo:15.0,74.0?q=15.0,74.0"))
        assertNull(safeGeoUri("https://evil.example"))
        assertNull(safeGeoUri(null))
    }

    private class FakeDestinations : DestinationRepository {
        val flow = MutableStateFlow<DataResult<Destination>?>(null)
        var observeCalls = 0
        var refreshCalls = 0
        override fun observeDestination(id: String): Flow<DataResult<Destination>> =
            kotlinx.coroutines.flow.flow { observeCalls++; flow.collect { if (it != null) emit(it) } }
        override suspend fun refresh(id: String): DataResult<Destination> {
            refreshCalls++
            return DataResult.Failure(RovaError.Offline)
        }
        override suspend fun nearby(center: Coordinates, radiusMeters: Int?, categories: Set<String>, cursor: String?): DataResult<Page<DestinationSummary>> =
            DataResult.Failure(RovaError.Offline)
    }

    private class FakeWishlist : WishlistRepository {
        var next: CompletableDeferred<DataResult<Unit>> = CompletableDeferred(DataResult.Success(Unit))
        var calls = 0
        val ops = mutableListOf<String>()
        override fun observeWishlist(): Flow<List<WishlistItem>> = emptyFlow()
        override fun observeIsWishlisted(destinationId: String): Flow<Boolean> = MutableStateFlow(false)
        override suspend fun add(destinationId: String): DataResult<Unit> { calls++; ops += "add"; return next.await() }
        override suspend fun remove(destinationId: String): DataResult<Unit> { calls++; ops += "remove"; return next.await() }
        override suspend fun sync(): DataResult<Unit> = DataResult.Success(Unit)
    }

    private class FakeSession : SessionRepository {
        override val state = MutableStateFlow<SessionState>(SessionState.SignedIn("u1", "Tirth", null))
        override suspend fun restore() = Unit
        override suspend fun signInWithGoogle(idToken: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.NotFound)
        override suspend fun signInWithDemoAccount(accountKey: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.NotFound)
        override suspend fun logout(): DataResult<Unit> = DataResult.Success(Unit)
        override suspend fun onAccountDeleted() = Unit
    }
}

@Suppress("unused")
private val keepStateFlowImport: Class<*> = StateFlow::class.java
