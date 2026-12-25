package com.rova.feature.hiddengems

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.HiddenGemsRepository
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.model.WishlistItem
import kotlinx.coroutines.flow.map
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.entitlements.PlusGate
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.Attribution
import com.rova.core.model.Coordinates
import com.rova.core.model.DestinationSummary
import com.rova.core.model.EntityId
import com.rova.core.model.Entitlements
import com.rova.core.model.HiddenGem
import com.rova.core.model.Page
import com.rova.core.model.PlusFeature
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant

private fun gem(id: String) = HiddenGem(
    id = id,
    destination = DestinationSummary(id, "Gem $id", null, null, null, null, 12_400.0, null, isHiddenGem = true),
    summary = null,
    whyHidden = null,
)

private class Gate(initial: FeatureAccess) : PlusGate {
    val accessFlow = MutableStateFlow(initial)
    var refreshes = 0
    override val entitlements: StateFlow<Entitlements?> = MutableStateFlow(null)
    override fun access(feature: PlusFeature): Flow<FeatureAccess> = accessFlow
    override suspend fun refresh(): DataResult<Entitlements> {
        refreshes++
        return DataResult.Success(Entitlements.none(Instant.EPOCH))
    }
}

private class Gems(val pages: MutableList<DataResult<Page<HiddenGem>>>) : HiddenGemsRepository {
    val cursors = mutableListOf<String?>()
    override suspend fun hiddenGems(area: AreaSelection, cursor: String?): DataResult<Page<HiddenGem>> {
        cursors += cursor
        return if (pages.size > 1) pages.removeAt(0) else pages.first()
    }
    override suspend fun hiddenGem(id: EntityId): DataResult<HiddenGem> = DataResult.Failure(RovaError.NotFound)
}

private class Wishes(saved: List<String> = emptyList(), private val fail: Boolean = false) : WishlistRepository {
    val items = MutableStateFlow(saved.map { WishlistItem(gem(it).destination, Instant.EPOCH, pendingSync = false) })
    val calls = mutableListOf<String>()
    override fun observeWishlist(): Flow<List<WishlistItem>> = items
    override fun observeIsWishlisted(destinationId: EntityId): Flow<Boolean> = items.map { l -> l.any { it.destination.id == destinationId } }
    override suspend fun add(destinationId: EntityId): DataResult<Unit> {
        calls += "add:$destinationId"
        if (fail) return DataResult.Failure(RovaError.Offline)
        items.value = items.value + WishlistItem(gem(destinationId).destination, Instant.EPOCH, pendingSync = true)
        return DataResult.Success(Unit)
    }
    override suspend fun remove(destinationId: EntityId): DataResult<Unit> {
        calls += "remove:$destinationId"
        if (fail) return DataResult.Failure(RovaError.Offline)
        items.value = items.value.filterNot { it.destination.id == destinationId }
        return DataResult.Success(Unit)
    }
    override suspend fun sync(): DataResult<Unit> = DataResult.Success(Unit)
}

private val goa = AreaSelection.DeviceLocation(Coordinates(15.0, 74.0), 10f)

class HiddenGemsViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun grantedLoadsGemsFromServer() {
        val repo = Gems(mutableListOf(DataResult.Success(Page(listOf(gem("a"), gem("b")), "c2"))))
        val vm = HiddenGemsViewModel(Gate(FeatureAccess.Granted), repo, Wishes()) { goa }
        val s = vm.state.value
        assertEquals(listOf("a", "b"), (s.gems as UiState.Content).data.map { it.id })
        assertEquals("c2", s.nextCursor)
        assertFalse(s.locked)
        assertNull("device location shows the 'near you' row", s.manualAreaName)
    }

    @Test
    fun lockedPromptsUpgradeOnceAndNeverCallsServer() {
        val repo = Gems(mutableListOf(DataResult.Success(Page(listOf(gem("a")), null))))
        val vm = HiddenGemsViewModel(Gate(FeatureAccess.Locked), repo, Wishes()) { goa }
        assertTrue(vm.state.value.locked)
        assertTrue(vm.state.value.promptUpgrade)
        assertTrue(repo.cursors.isEmpty())
        vm.onUpgradePromptShown()
        assertFalse(vm.state.value.promptUpgrade)
        vm.load()
        assertTrue("locked screens never fetch gems", repo.cursors.isEmpty())
    }

    @Test
    fun server403PlusRequiredLocksAndRefreshesEntitlements() {
        val gate = Gate(FeatureAccess.Granted)
        val repo = Gems(mutableListOf(DataResult.Failure(RovaError.Forbidden("plus_required", "Plus required"))))
        val vm = HiddenGemsViewModel(gate, repo, Wishes()) { goa }
        assertTrue(vm.state.value.locked)
        assertTrue(vm.state.value.promptUpgrade)
        assertEquals(UiState.Empty, vm.state.value.gems)
        assertEquals(1, gate.refreshes)
    }

    @Test
    fun lockingAfterGrantClearsCachedGems() {
        val gate = Gate(FeatureAccess.Granted)
        val vm = HiddenGemsViewModel(gate, Gems(mutableListOf(DataResult.Success(Page(listOf(gem("a")), null)))), Wishes()) { goa }
        assertTrue(vm.state.value.gems is UiState.Content)
        gate.accessFlow.value = FeatureAccess.Locked
        assertEquals(UiState.Empty, vm.state.value.gems)
        assertTrue(vm.state.value.locked)
    }

    @Test
    fun loadMoreAppendsNextPage() {
        val repo = Gems(
            mutableListOf(
                DataResult.Success(Page(listOf(gem("a")), "c2")),
                DataResult.Success(Page(listOf(gem("b"), gem("a")), null)),
            ),
        )
        val vm = HiddenGemsViewModel(Gate(FeatureAccess.Granted), repo, Wishes()) { goa }
        vm.loadMore()
        assertEquals(listOf(null, "c2"), repo.cursors)
        assertEquals(listOf("a", "b"), (vm.state.value.gems as UiState.Content).data.map { it.id })
        assertNull(vm.state.value.nextCursor)
    }

    @Test
    fun pageAttributionsFeedTheVenueCreditAndAreClearedWhenLocked() {
        val osm = Attribution("OpenStreetMap", "ODbL 1.0", null, "© OpenStreetMap contributors", null)
        val wiki = Attribution("Wikidata", "CC0 1.0", null, "Wikidata", null)
        val repo = Gems(
            mutableListOf(
                DataResult.Success(Page(listOf(gem("a")), "c2", attributions = listOf(osm))),
                DataResult.Success(Page(listOf(gem("b")), null, attributions = listOf(osm, wiki))),
            ),
        )
        val gate = Gate(FeatureAccess.Granted)
        val vm = HiddenGemsViewModel(gate, repo, Wishes()) { goa }
        assertEquals(listOf(osm), vm.state.value.attributions)
        vm.loadMore()
        assertEquals(listOf(osm, wiki), vm.state.value.attributions) // merged, OpenStreetMap once
        gate.accessFlow.value = FeatureAccess.Locked
        assertEquals(emptyList<Attribution>(), vm.state.value.attributions)
    }

    @Test
    fun noAreaAsksForOne() {
        val repo = Gems(mutableListOf(DataResult.Success(Page(emptyList(), null))))
        val vm = HiddenGemsViewModel(Gate(FeatureAccess.Granted), repo, Wishes()) { null }
        assertTrue(vm.state.value.areaRequired)
        assertTrue(repo.cursors.isEmpty())
    }

    @Test
    fun manualAreaNameAndEmptyState() {
        val manual = AreaSelection.Manual(Area("p1", "Canacona", "Goa", null, null))
        val vm = HiddenGemsViewModel(Gate(FeatureAccess.Granted), Gems(mutableListOf(DataResult.Success(Page(emptyList(), null)))), Wishes()) { manual }
        assertEquals(UiState.Empty, vm.state.value.gems)
    }

    @Test
    fun signedOutAndOfflineExpiredAreHonest() {
        assertEquals(UiState.SessionExpired, HiddenGemsViewModel(Gate(FeatureAccess.SignInRequired), Gems(mutableListOf()), Wishes()) { goa }.state.value.gems)
        assertTrue(HiddenGemsViewModel(Gate(FeatureAccess.OfflineExpired), Gems(mutableListOf()), Wishes()) { goa }.state.value.gems is UiState.Offline)
    }

    private fun stack(wishes: Wishes, vararg ids: String) =
        HiddenGemsViewModel(Gate(FeatureAccess.Granted), Gems(mutableListOf(DataResult.Success(Page(ids.map { gem(it) }, null)))), wishes) { goa }

    @Test
    fun skipAdvancesWithoutTouchingTheWishlist() {
        val wishes = Wishes()
        val vm = stack(wishes, "a", "b")
        assertEquals("a", vm.state.value.front?.id)
        assertEquals("b", vm.state.value.next?.id)
        vm.skip()
        assertEquals("b", vm.state.value.front?.id)
        assertTrue(wishes.calls.isEmpty())
    }

    @Test
    fun saveAddsFrontGemToWishlistAndAdvances() {
        val wishes = Wishes()
        val vm = stack(wishes, "a", "b")
        vm.save()
        assertEquals(listOf("add:a"), wishes.calls)
        assertTrue("a" in vm.state.value.savedIds)
        assertEquals("b", vm.state.value.front?.id)
        assertEquals(GemsMessage.SAVED, vm.state.value.message)
    }

    @Test
    fun unsaveRemovesASavedGemAndIgnoresAnUnsavedOne() {
        val wishes = Wishes(saved = listOf("a"))
        val vm = stack(wishes, "a", "b")
        assertTrue("a" in vm.state.value.savedIds)
        vm.unsave()
        assertEquals(listOf("remove:a"), wishes.calls)
        assertFalse("a" in vm.state.value.savedIds)
        vm.unsave()
        assertEquals("an unsaved gem is not sent to the server", listOf("remove:a"), wishes.calls)
        assertEquals(GemsMessage.NOT_SAVED, vm.state.value.message)
        assertTrue(vm.state.value.atEnd)
        vm.restart()
        assertEquals("a", vm.state.value.front?.id)
    }

    @Test
    fun failedSaveRollsBackTheSavedState() {
        val vm = stack(Wishes(fail = true), "a")
        vm.save()
        assertFalse("a" in vm.state.value.savedIds)
        assertEquals(GemsMessage.SAVE_FAILED, vm.state.value.message)
    }

    @Test
    fun toggleKeepsTheFrontCard() {
        val wishes = Wishes()
        val vm = stack(wishes, "a", "b")
        vm.toggleFrontSaved()
        vm.toggleFrontSaved()
        assertEquals(listOf("add:a", "remove:a"), wishes.calls)
        assertEquals("a", vm.state.value.front?.id)
    }

    @Test
    fun formatsDistanceInKm() {
        assertEquals(String.format(java.util.Locale.getDefault(), "%.1f", 12.4), distanceKm(12_400.0))
    }
}
