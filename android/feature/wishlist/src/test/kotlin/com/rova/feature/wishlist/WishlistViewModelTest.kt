package com.rova.feature.wishlist

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.model.DestinationSummary
import com.rova.core.model.EntityId
import com.rova.core.model.WishlistItem
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant

private fun item(id: String, name: String, region: String? = "South Goa", pending: Boolean = false) = WishlistItem(
    DestinationSummary(id, name, region, null, null, null, null, null),
    Instant.EPOCH,
    pendingSync = pending,
)

/** Room stand-in: remove/add change the observed list like the offline-first repository does. */
private class FakeWishlist(
    initial: List<WishlistItem>,
    var syncResult: DataResult<Unit> = DataResult.Success(Unit),
    var removeResult: DataResult<Unit> = DataResult.Success(Unit),
) : WishlistRepository {
    val rows = MutableStateFlow(initial)
    private val removed = mutableMapOf<EntityId, WishlistItem>()
    val calls = mutableListOf<String>()
    override fun observeWishlist(): Flow<List<WishlistItem>> = rows
    override fun observeIsWishlisted(destinationId: EntityId): Flow<Boolean> = rows.map { list -> list.any { it.destination.id == destinationId } }
    override suspend fun add(destinationId: EntityId): DataResult<Unit> {
        calls += "add:$destinationId"
        removed.remove(destinationId)?.let { rows.value = rows.value + it.copy(pendingSync = true) }
        return DataResult.Success(Unit)
    }
    override suspend fun remove(destinationId: EntityId): DataResult<Unit> {
        calls += "remove:$destinationId"
        if (removeResult is DataResult.Success || (removeResult as DataResult.Failure).error == RovaError.Offline) {
            rows.value.firstOrNull { it.destination.id == destinationId }?.let { removed[destinationId] = it }
            rows.value = rows.value.filterNot { it.destination.id == destinationId }
        }
        return removeResult
    }
    override suspend fun sync(): DataResult<Unit> {
        calls += "sync"
        return syncResult
    }
}

class WishlistViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private val cola = item("cola", "Cola Beach")
    private val agonda = item("agonda", "Agonda Beach", region = "Canacona")
    private val cabo = item("cabo", "Cabo de Rama", region = "Canacona", pending = true)

    @Test fun showsTheRoomCopyAndSyncsOnOpen() {
        val repo = FakeWishlist(listOf(cola, agonda, cabo))
        val vm = WishlistViewModel(repo, SavedStateHandle())
        assertEquals(3, vm.state.value.items?.size)
        assertEquals(WishlistSyncStatus.IDLE, vm.state.value.sync)
        assertEquals(listOf("sync"), repo.calls)
        assertTrue(vm.state.value.visible.single { it.destination.id == "cabo" }.pendingSync)
    }

    @Test fun searchFiltersByNameAndPlace() {
        val vm = WishlistViewModel(FakeWishlist(listOf(cola, agonda, cabo)), SavedStateHandle())
        vm.onQueryChange("canacona")
        assertEquals(listOf("agonda", "cabo"), vm.state.value.visible.map { it.destination.id })
        vm.onQueryChange("cola")
        assertEquals(listOf("cola"), vm.state.value.visible.map { it.destination.id })
        vm.onQueryChange("nothing")
        assertTrue(vm.state.value.visible.isEmpty())
    }

    @Test fun offlineSyncKeepsTheSavedCopy() {
        val vm = WishlistViewModel(FakeWishlist(listOf(cola), syncResult = DataResult.Failure(RovaError.Offline)), SavedStateHandle())
        assertEquals(WishlistSyncStatus.OFFLINE, vm.state.value.sync)
        assertEquals(1, vm.state.value.items?.size)
    }

    @Test fun emptyListIsNotLoading() {
        val vm = WishlistViewModel(FakeWishlist(emptyList()), SavedStateHandle())
        assertFalse(vm.state.value.loading)
        assertTrue(vm.state.value.items!!.isEmpty())
    }

    @Test fun removeOffersUndoAndUndoReAdds() {
        val repo = FakeWishlist(listOf(cola, agonda))
        val vm = WishlistViewModel(repo, SavedStateHandle())
        vm.remove(cola)
        assertEquals(cola, vm.state.value.lastRemoved)
        assertEquals(listOf("agonda"), vm.state.value.items?.map { it.destination.id })
        vm.undoRemove()
        assertNull(vm.state.value.lastRemoved)
        assertEquals(listOf("sync", "remove:cola", "add:cola"), repo.calls)
        assertTrue(vm.state.value.items!!.any { it.destination.id == "cola" && it.pendingSync })
    }

    @Test fun offlineRemovalIsQueuedNotAnError() {
        val repo = FakeWishlist(listOf(cola), removeResult = DataResult.Failure(RovaError.Offline))
        val vm = WishlistViewModel(repo, SavedStateHandle())
        vm.remove(cola)
        assertFalse(vm.state.value.actionFailed)
        assertEquals(cola, vm.state.value.lastRemoved)
    }

    @Test fun rejectedRemovalReportsFailure() {
        val repo = FakeWishlist(listOf(cola), removeResult = DataResult.Failure(RovaError.SessionExpired))
        val vm = WishlistViewModel(repo, SavedStateHandle())
        vm.remove(cola)
        assertTrue(vm.state.value.actionFailed)
        assertNull(vm.state.value.lastRemoved)
        vm.onActionFailureShown()
        assertFalse(vm.state.value.actionFailed)
    }

    @Test fun queryIsRestoredFromSavedState() {
        val vm = WishlistViewModel(FakeWishlist(listOf(cola, agonda)), SavedStateHandle(mapOf(WishlistViewModel.KEY_QUERY to "agonda")))
        assertEquals(listOf("agonda"), vm.state.value.visible.map { it.destination.id })
    }
}
