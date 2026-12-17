package com.rova.core.database

import com.rova.core.database.cache.CacheKey
import com.rova.core.database.cache.RoomCacheStore
import com.rova.core.database.model.NotificationEntity
import com.rova.core.database.model.PendingMutationEntity
import com.rova.core.database.model.PendingOp
import com.rova.core.database.model.WishlistItemEntity
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class CacheDatabaseCleanerTest {
    private lateinit var database: RovaCacheDatabase
    private val clock = TestClock()

    @Before
    fun setUp() {
        database = inMemoryCacheDatabase()
    }

    @After
    fun tearDown() = database.close()

    @Test
    fun clearAllEmptiesEveryTable() = runTest {
        RoomCacheStore(database.cachedDocumentDao()) { clock.now }
            .put(CacheKey("destination", "d1"), "{}", asOf = null, validUntil = null)
        database.wishlistDao().markAdded(
            WishlistItemEntity("d1", "Cola Beach", null, null, null, null, null, clock.now, PendingOp.NONE, clock.now),
            clock.now,
        )
        database.pendingMutationDao().enqueue(
            PendingMutationEntity(type = "t", targetKey = "t/1", payloadJson = "{}", idempotencyKey = "k", createdAt = clock.now, nextAttemptAt = clock.now),
        )
        database.notificationDao().mergeFromServer(
            listOf(NotificationEntity("n1", "SYSTEM", "Title", null, clock.now, null, null)),
        )

        RoomCacheDatabaseCleaner(database).clearAll()

        assertEquals(0, database.cachedDocumentDao().count())
        assertNull(database.wishlistDao().get("d1"))
        assertTrue(database.pendingMutationDao().peekDue(clock.now, 10).isEmpty())
        assertTrue(database.notificationDao().observeAll().first().isEmpty())
    }
}
