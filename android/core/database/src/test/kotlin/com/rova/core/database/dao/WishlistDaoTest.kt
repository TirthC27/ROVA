package com.rova.core.database.dao

import app.cash.turbine.test
import com.rova.core.database.RovaCacheDatabase
import com.rova.core.database.TestClock
import com.rova.core.database.inMemoryCacheDatabase
import com.rova.core.database.model.PendingOp
import com.rova.core.database.model.WishlistItemEntity
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.time.Instant

@RunWith(RobolectricTestRunner::class)
class WishlistDaoTest {
    private lateinit var database: RovaCacheDatabase
    private lateinit var dao: WishlistDao
    private val clock = TestClock()

    @Before
    fun setUp() {
        database = inMemoryCacheDatabase()
        dao = database.wishlistDao()
    }

    @After
    fun tearDown() = database.close()

    private fun snapshot(id: String, name: String = "Cola Beach") = WishlistItemEntity(
        destinationId = id,
        name = name,
        regionName = "South Goa",
        coverPhotoUrl = "https://img.example/$id.jpg",
        coverPhotoAttribution = "Photo: A. Photographer",
        coverPhotoLicense = "CC BY 4.0",
        coverPhotoAltText = "Beach at sunset",
        addedAt = Instant.EPOCH,
        pendingOp = PendingOp.NONE,
        updatedAt = Instant.EPOCH,
    )

    @Test
    fun markAddedCreatesPendingAddWithSnapshot() = runTest {
        dao.markAdded(snapshot("d1"), clock.now)

        val row = checkNotNull(dao.get("d1"))
        assertEquals(PendingOp.ADD, row.pendingOp)
        assertEquals(clock.now, row.addedAt)
        assertEquals(clock.now, row.updatedAt)
        assertEquals("Cola Beach", row.name)
        assertEquals("South Goa", row.regionName)
        assertEquals("https://img.example/d1.jpg", row.coverPhotoUrl)
        assertEquals("Photo: A. Photographer", row.coverPhotoAttribution)
        assertEquals(listOf("d1"), dao.pending().map { it.destinationId })
    }

    @Test
    fun markAddedOnSyncedItemOnlyRefreshesSnapshot() = runTest {
        val addedAt = clock.now
        dao.replaceSynced(listOf(snapshot("d1").copy(addedAt = addedAt)))
        clock.advanceSeconds(60)

        dao.markAdded(snapshot("d1", name = "Cola Beach (renamed)"), clock.now)

        val row = checkNotNull(dao.get("d1"))
        assertEquals(PendingOp.NONE, row.pendingOp)
        assertEquals(addedAt, row.addedAt)
        assertEquals("Cola Beach (renamed)", row.name)
        assertTrue(dao.pending().isEmpty())
    }

    @Test
    fun markRemovedHidesItemUntilSynced() = runTest {
        dao.replaceSynced(listOf(snapshot("d1"), snapshot("d2")))
        assertTrue(dao.markRemoved("d1", clock.now))

        assertEquals(PendingOp.REMOVE, checkNotNull(dao.get("d1")).pendingOp)
        dao.observeVisible().test {
            assertEquals(listOf("d2"), awaitItem().map { it.destinationId })
            cancelAndIgnoreRemainingEvents()
        }
        dao.observeIsWishlisted("d1").test {
            assertFalse(awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun markRemovedOnUnknownItemReturnsFalse() = runTest {
        assertFalse(dao.markRemoved("missing", clock.now))
    }

    @Test
    fun addAfterPendingRemoveRevivesAsPendingAdd() = runTest {
        dao.replaceSynced(listOf(snapshot("d1")))
        dao.markRemoved("d1", clock.now)
        clock.advanceSeconds(5)
        dao.markAdded(snapshot("d1"), clock.now)

        val row = checkNotNull(dao.get("d1"))
        assertEquals(PendingOp.ADD, row.pendingOp)
        assertEquals(clock.now, row.addedAt)
    }

    @Test
    fun syncSuccessIsCompareAndSet() = runTest {
        dao.markAdded(snapshot("d1"), clock.now)
        dao.onSyncSucceeded("d1", PendingOp.ADD)
        assertEquals(PendingOp.NONE, checkNotNull(dao.get("d1")).pendingOp)

        // User removes while the REMOVE request is in flight, then re-adds: the ADD stays pending.
        dao.markRemoved("d1", clock.now)
        dao.markAdded(snapshot("d1"), clock.now)
        dao.onSyncSucceeded("d1", PendingOp.REMOVE)
        assertEquals(PendingOp.ADD, checkNotNull(dao.get("d1")).pendingOp)

        dao.markRemoved("d1", clock.now)
        dao.onSyncSucceeded("d1", PendingOp.REMOVE)
        assertNull(dao.get("d1"))
    }

    @Test
    fun replaceSyncedKeepsPendingIntents() = runTest {
        dao.replaceSynced(listOf(snapshot("d1"), snapshot("d2")))
        dao.markRemoved("d1", clock.now)
        dao.markAdded(snapshot("d3"), clock.now)

        // Server list still has d1 (remove not synced), lacks d2 (removed elsewhere) and d3 (not synced).
        dao.replaceSynced(listOf(snapshot("d1"), snapshot("d4")))

        assertEquals(PendingOp.REMOVE, checkNotNull(dao.get("d1")).pendingOp)
        assertNull(dao.get("d2"))
        assertEquals(PendingOp.ADD, checkNotNull(dao.get("d3")).pendingOp)
        assertEquals(PendingOp.NONE, checkNotNull(dao.get("d4")).pendingOp)
    }

    @Test
    fun observeVisibleOrdersNewestFirstAndUpdates() = runTest {
        dao.observeVisible().test {
            assertTrue(awaitItem().isEmpty())

            dao.markAdded(snapshot("d1"), clock.now)
            assertEquals(listOf("d1"), awaitItem().map { it.destinationId })

            clock.advanceSeconds(10)
            dao.markAdded(snapshot("d2"), clock.now)
            assertEquals(listOf("d2", "d1"), awaitItem().map { it.destinationId })
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun observeIsWishlistedAndPendingCount() = runTest {
        dao.observeIsWishlisted("d1").test {
            assertFalse(awaitItem())
            dao.markAdded(snapshot("d1"), clock.now)
            assertTrue(awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
        dao.observePendingCount().test {
            assertEquals(1, awaitItem())
            dao.onSyncSucceeded("d1", PendingOp.ADD)
            assertEquals(0, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun recordAddQueuesOneSaveAndKeepsItsKeyOnRetry() = runTest {
        val first = checkNotNull(dao.recordAdd(snapshot("d1"), clock.now, "k1"))
        assertEquals(WishlistMutations.TYPE_SAVE, first.type)
        assertEquals("wishlist/d1", first.targetKey)
        assertEquals("k1", first.idempotencyKey)

        // Same intent again (double tap, or a retry): the queued key is kept.
        val again = checkNotNull(dao.recordAdd(snapshot("d1"), clock.now, "k2"))
        assertEquals("k1", again.idempotencyKey)
        assertEquals(1, database.pendingMutationDao().count())
    }

    @Test
    fun recordAddOnSyncedItemQueuesNothing() = runTest {
        dao.replaceSynced(listOf(snapshot("d1")))
        assertNull(dao.recordAdd(snapshot("d1"), clock.now, "k1"))
        assertEquals(0, database.pendingMutationDao().count())
    }

    @Test
    fun changedIntentReplacesMutationWithNewKey() = runTest {
        dao.recordAdd(snapshot("d1"), clock.now, "k1")
        val remove = dao.recordRemove("d1", clock.now, "k2")
        assertEquals(WishlistMutations.TYPE_REMOVE, remove.type)
        assertEquals("k2", remove.idempotencyKey)
        assertEquals(1, database.pendingMutationDao().count())
        assertEquals(PendingOp.REMOVE, checkNotNull(dao.get("d1")).pendingOp)
    }

    @Test
    fun recordRemoveWithoutLocalRowStillQueuesDelete() = runTest {
        val remove = dao.recordRemove("unsynced", clock.now, "k1")
        assertEquals(WishlistMutations.TYPE_REMOVE, remove.type)
        assertNull(dao.get("unsynced"))
    }

    @Test
    fun replaySuccessIsCompareAndSetOnTheKey() = runTest {
        dao.recordAdd(snapshot("d1"), clock.now, "k1")
        // The user removes while the PUT (k1) is in flight.
        dao.recordRemove("d1", clock.now, "k2")
        dao.onReplaySucceeded("d1", PendingOp.ADD, "k1")
        assertEquals(PendingOp.REMOVE, checkNotNull(dao.get("d1")).pendingOp)
        assertEquals("k2", checkNotNull(dao.pendingMutation("d1")).idempotencyKey)

        dao.onReplaySucceeded("d1", PendingOp.REMOVE, "k2")
        assertNull(dao.get("d1"))
        assertNull(dao.pendingMutation("d1"))
    }

    @Test
    fun replaySuccessAppliesServerSnapshot() = runTest {
        dao.recordAdd(snapshot("d1", name = ""), clock.now, "k1")
        val serverAt = clock.now.plusSeconds(3)
        dao.onReplaySucceeded("d1", PendingOp.ADD, "k1", snapshot("d1", name = "Cola Beach").copy(addedAt = serverAt, categoryLabel = "Beach"))
        val row = checkNotNull(dao.get("d1"))
        assertEquals(PendingOp.NONE, row.pendingOp)
        assertEquals("Cola Beach", row.name)
        assertEquals("Beach", row.categoryLabel)
        assertEquals(serverAt, row.addedAt)
    }

    @Test
    fun replayRejectedUndoesTheIntent() = runTest {
        dao.recordAdd(snapshot("gone"), clock.now, "k1")
        dao.onReplayRejected("gone", PendingOp.ADD, "k1")
        assertNull(dao.get("gone"))
        assertNull(dao.pendingMutation("gone"))
    }

    @Test
    fun applyDeltaUpsertsSavedAndDeletesTombstonesExceptPending() = runTest {
        dao.replaceSynced(listOf(snapshot("d1"), snapshot("d2"), snapshot("d3")))
        dao.recordRemove("d3", clock.now, "k3")
        dao.recordAdd(snapshot("d4"), clock.now, "k4")

        dao.applyDelta(
            saved = listOf(snapshot("d5", name = "New"), snapshot("d3"), snapshot("d1", name = "Renamed")),
            tombstones = listOf("d2", "d4"),
        )

        assertEquals("Renamed", checkNotNull(dao.get("d1")).name)
        assertNull(dao.get("d2"))
        assertEquals(PendingOp.REMOVE, checkNotNull(dao.get("d3")).pendingOp)
        assertEquals(PendingOp.ADD, checkNotNull(dao.get("d4")).pendingOp)
        assertEquals(PendingOp.NONE, checkNotNull(dao.get("d5")).pendingOp)
    }

    @Test
    fun deleteAllEmptiesTable() = runTest {
        dao.replaceSynced(listOf(snapshot("d1")))
        dao.markAdded(snapshot("d2"), clock.now)
        dao.deleteAll()
        assertNull(dao.get("d1"))
        assertNull(dao.get("d2"))
    }
}
