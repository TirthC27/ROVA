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
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant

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

    @Test
    fun `only geo uris are opened`() {
        assertEquals("geo:15.0,74.0?q=15.0,74.0", safeGeoUri("geo:15.0,74.0?q=15.0,74.0"))
        assertNull(safeGeoUri("https://evil.example"))
        assertNull(safeGeoUri(null))
    }

    private class FakeDestinations : DestinationRepository {
        val flow = MutableStateFlow<DataResult<Destination>?>(null)
        override fun observeDestination(id: String): Flow<DataResult<Destination>> =
            kotlinx.coroutines.flow.flow { flow.collect { if (it != null) emit(it) } }
        override suspend fun refresh(id: String): DataResult<Destination> = DataResult.Failure(RovaError.Offline)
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
