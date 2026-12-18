package com.rova.core.database.dao

import app.cash.turbine.test
import com.rova.core.database.RovaCacheDatabase
import com.rova.core.database.TestClock
import com.rova.core.database.inMemoryCacheDatabase
import com.rova.core.database.model.NotificationEntity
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

@RunWith(RobolectricTestRunner::class)
class NotificationDaoTest {
    private lateinit var database: RovaCacheDatabase
    private lateinit var dao: NotificationDao
    private val clock = TestClock()

    @Before
    fun setUp() {
        database = inMemoryCacheDatabase()
        dao = database.notificationDao()
    }

    @After
    fun tearDown() = database.close()

    private fun notification(id: String, createdSecondsAgo: Long = 0, read: Boolean = false) = NotificationEntity(
        id = id,
        type = "CROWD_ALERT",
        title = "Cola Beach is getting busy",
        body = "Crowd level is now high.",
        createdAt = clock.now.minusSeconds(createdSecondsAgo),
        readAt = if (read) clock.now else null,
        deepLink = "rova://destination/$id",
    )

    @Test
    fun mergeStoresItemsNewestFirstWithUnreadCount() = runTest {
        dao.mergeFromServer(listOf(notification("old", 100), notification("new", 10), notification("read", 50, read = true)))

        dao.observeAll().test {
            assertEquals(listOf("new", "read", "old"), awaitItem().map { it.id })
            cancelAndIgnoreRemainingEvents()
        }
        dao.observeUnreadCount().test {
            assertEquals(2, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
        val stored = checkNotNull(dao.get("new"))
        assertEquals("CROWD_ALERT", stored.type)
        assertEquals("rova://destination/new", stored.deepLink)
        assertFalse(stored.localReadPending)
    }

    @Test
    fun markReadLocallySetsPendingFlagAndUpdatesCount() = runTest {
        dao.mergeFromServer(listOf(notification("n1"), notification("n2")))
        dao.observeUnreadCount().test {
            assertEquals(2, awaitItem())
            assertTrue(dao.markReadLocally("n1", clock.now))
            assertEquals(1, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
        val row = checkNotNull(dao.get("n1"))
        assertEquals(clock.now, row.readAt)
        assertTrue(row.localReadPending)
        assertEquals(listOf("n1"), dao.pendingReads().map { it.id })
    }

    @Test
    fun markReadLocallyIgnoresAlreadyReadOrMissing() = runTest {
        dao.mergeFromServer(listOf(notification("n1", read = true)))
        assertFalse(dao.markReadLocally("n1", clock.now.plusSeconds(5)))
        assertFalse(dao.markReadLocally("missing", clock.now))
        assertTrue(dao.pendingReads().isEmpty())
    }

    @Test
    fun staleServerCopyDoesNotUndoPendingLocalRead() = runTest {
        dao.mergeFromServer(listOf(notification("n1")))
        dao.markReadLocally("n1", clock.now)

        dao.mergeFromServer(listOf(notification("n1").copy(title = "Updated title")))

        val row = checkNotNull(dao.get("n1"))
        assertEquals("Updated title", row.title)
        assertEquals(clock.now, row.readAt)
        assertTrue(row.localReadPending)
    }

    @Test
    fun serverReadClearsPendingFlag() = runTest {
        dao.mergeFromServer(listOf(notification("n1")))
        dao.markReadLocally("n1", clock.now)
        val serverReadAt = clock.now.plusSeconds(3)

        dao.mergeFromServer(listOf(notification("n1").copy(readAt = serverReadAt)))

        val row = checkNotNull(dao.get("n1"))
        assertEquals(serverReadAt, row.readAt)
        assertFalse(row.localReadPending)
    }

    @Test
    fun markReadSyncedClearsPendingFlag() = runTest {
        dao.mergeFromServer(listOf(notification("n1")))
        dao.markReadLocally("n1", clock.now)
        assertEquals(1, dao.markReadSynced("n1"))
        assertFalse(checkNotNull(dao.get("n1")).localReadPending)
        assertTrue(dao.pendingReads().isEmpty())
    }

    @Test
    fun deleteCreatedBeforeKeepsPendingReads() = runTest {
        dao.mergeFromServer(listOf(notification("old", 1000), notification("oldPending", 1000), notification("new", 1)))
        dao.markReadLocally("oldPending", clock.now)

        assertEquals(1, dao.deleteCreatedBefore(clock.now.minusSeconds(100)))

        assertNull(dao.get("old"))
        checkNotNull(dao.get("oldPending"))
        checkNotNull(dao.get("new"))
    }

    @Test
    fun markAllReadSyncedReadsEveryRowAndClearsPendingFlags() = runTest {
        dao.mergeFromServer(listOf(notification("a"), notification("b", read = true), notification("c")))
        dao.markReadLocally("a", clock.now)
        assertEquals(1, dao.pendingReadCount())

        dao.markAllReadSynced(clock.now.plusSeconds(5))

        assertEquals(0, dao.pendingReadCount())
        assertTrue(dao.latestUnread(10).isEmpty())
        assertEquals(clock.now, checkNotNull(dao.get("b")).readAt)
        assertEquals(clock.now.plusSeconds(5), checkNotNull(dao.get("c")).readAt)
        assertEquals(listOf("a", "b", "c"), dao.latest(10).map { it.id }.sorted())
    }

    @Test
    fun syncStateStoresAndObservesValues() = runTest {
        val state = database.syncStateDao()
        state.observe("wishlist.sync_token").test {
            assertNull(awaitItem())
            state.put("wishlist.sync_token", "2026-12-17T10:00:00Z", clock.now)
            assertEquals("2026-12-17T10:00:00Z", awaitItem())
            state.deleteAll()
            assertNull(awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun deleteAllEmptiesInbox() = runTest {
        dao.mergeFromServer(listOf(notification("n1"), notification("n2")))
        dao.deleteAll()
        dao.observeAll().test {
            assertTrue(awaitItem().isEmpty())
            cancelAndIgnoreRemainingEvents()
        }
    }
}
