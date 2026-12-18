package com.rova.core.database.dao

import app.cash.turbine.test
import com.rova.core.database.RovaCacheDatabase
import com.rova.core.database.TestClock
import com.rova.core.database.inMemoryCacheDatabase
import com.rova.core.database.model.PendingMutationEntity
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
class PendingMutationDaoTest {
    private lateinit var database: RovaCacheDatabase
    private lateinit var dao: PendingMutationDao
    private val clock = TestClock()

    @Before
    fun setUp() {
        database = inMemoryCacheDatabase()
        dao = database.pendingMutationDao()
    }

    @After
    fun tearDown() = database.close()

    private fun mutation(key: String, dueInSeconds: Long = 0) = PendingMutationEntity(
        type = "wishlist.add",
        targetKey = "wishlist/$key",
        payloadJson = """{"destination_id":"$key"}""",
        idempotencyKey = "idem-$key",
        createdAt = clock.now,
        nextAttemptAt = clock.now.plusSeconds(dueInSeconds),
    )

    @Test
    fun enqueueAssignsIdsAndStoresFields() = runTest {
        val id = dao.enqueue(mutation("a"))
        assertTrue(id > 0)
        val row = checkNotNull(dao.get(id))
        assertEquals("wishlist.add", row.type)
        assertEquals("""{"destination_id":"a"}""", row.payloadJson)
        assertEquals("idem-a", row.idempotencyKey)
        assertEquals(clock.now, row.createdAt)
        assertEquals(0, row.attempts)
        assertNull(row.lastError)
    }

    @Test
    fun duplicateIdempotencyKeyIsIgnored() = runTest {
        val first = dao.enqueue(mutation("a"))
        val second = dao.enqueue(mutation("a").copy(targetKey = "wishlist/other", payloadJson = "{}"))
        assertEquals(-1L, second)
        assertEquals("""{"destination_id":"a"}""", checkNotNull(dao.getByIdempotencyKey("idem-a")).payloadJson)
        assertEquals(first, checkNotNull(dao.getByIdempotencyKey("idem-a")).id)
    }

    @Test
    fun oneMutationPerTarget() = runTest {
        dao.enqueue(mutation("a"))
        val second = dao.enqueue(mutation("a").copy(idempotencyKey = "idem-a2"))
        assertEquals(-1L, second)
        assertEquals("idem-a", checkNotNull(dao.getByTarget("wishlist/a")).idempotencyKey)
    }

    @Test
    fun deleteByIdempotencyKeyIsCompareAndSet() = runTest {
        dao.enqueue(mutation("a"))
        assertEquals(0, dao.deleteByIdempotencyKey("idem-other"))
        assertEquals(1, dao.deleteByIdempotencyKey("idem-a"))
        assertNull(dao.getByTarget("wishlist/a"))
    }

    @Test
    fun peekDueForTargetsFiltersByPrefix() = runTest {
        val a = dao.enqueue(mutation("a"))
        dao.enqueue(mutation("n1").copy(targetKey = "notification/n1"))
        assertEquals(listOf(a), dao.peekDueForTargets("wishlist/", clock.now, limit = 10).map { it.id })
        assertEquals(2, dao.count())
    }

    @Test
    fun peekDueReturnsOnlyDueItemsInOrderWithLimit() = runTest {
        val a = dao.enqueue(mutation("a"))
        val b = dao.enqueue(mutation("b"))
        dao.enqueue(mutation("later", dueInSeconds = 60))
        val c = dao.enqueue(mutation("c"))

        assertEquals(listOf(a, b, c), dao.peekDue(clock.now, limit = 10).map { it.id })
        assertEquals(listOf(a, b), dao.peekDue(clock.now, limit = 2).map { it.id })
        assertEquals(4, dao.peekDue(clock.now.plusSeconds(60), limit = 10).size)
    }

    @Test
    fun markAttemptedIncrementsAndReschedules() = runTest {
        val id = dao.enqueue(mutation("a"))
        val retryAt = clock.now.plusSeconds(30)

        assertEquals(1, dao.markAttempted(id, error = "HTTP_503", nextAttemptAt = retryAt))

        val row = checkNotNull(dao.get(id))
        assertEquals(1, row.attempts)
        assertEquals("HTTP_503", row.lastError)
        assertEquals(retryAt, row.nextAttemptAt)
        assertTrue(dao.peekDue(clock.now, limit = 10).isEmpty())
        assertEquals(listOf(id), dao.peekDue(retryAt, limit = 10).map { it.id })
        assertEquals(retryAt, dao.nextAttemptAt())
    }

    @Test
    fun deleteRemovesItemAndCountUpdates() = runTest {
        dao.observeCount().test {
            assertEquals(0, awaitItem())
            val id = dao.enqueue(mutation("a"))
            assertEquals(1, awaitItem())
            assertEquals(1, dao.delete(id))
            assertEquals(0, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
        assertNull(dao.nextAttemptAt())
    }

    @Test
    fun deleteAllClearsQueue() = runTest {
        dao.enqueue(mutation("a"))
        dao.enqueue(mutation("b"))
        dao.deleteAll()
        assertTrue(dao.peekDue(clock.now.plusSeconds(3600), limit = 10).isEmpty())
    }
}
