package com.rova.core.data.wishlist

import app.cash.turbine.test
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.discovery.DestinationSnapshots
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.Fixtures
import com.rova.core.data.testing.error
import com.rova.core.data.testing.json
import com.rova.core.data.testing.noContent
import com.rova.core.database.dao.WishlistMutations
import com.rova.core.database.model.PendingOp
import com.rova.core.network.dto.DestinationDetailDto
import com.rova.core.network.RovaJson
import com.rova.core.network.service.WishlistService
import com.rova.core.data.cache.CacheKeys
import com.rova.core.model.CrowdClassification
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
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
class WishlistRepositoryTest {
    private lateinit var server: MockWebServer
    private lateinit var harness: DataTestHarness

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        if (::harness.isInitialized) harness.close()
        server.close()
    }

    private fun TestScope.newRepository(): OfflineFirstWishlistRepository {
        val h = DataTestHarness(server, backgroundScope).also { harness = it }
        return OfflineFirstWishlistRepository(
            service = h.service<WishlistService>(),
            wishlistDao = h.database.wishlistDao(),
            mutationDao = h.database.pendingMutationDao(),
            syncState = h.database.syncStateDao(),
            account = h.account,
            snapshots = DestinationSnapshots(h.cache),
            triggers = h.triggers,
            keys = h.keys,
            clock = h.dataClock,
        )
    }

    private suspend fun cacheDestination(id: String, name: String) {
        CacheKeys.destination(id)?.let {
            harness.cache.put(it, DestinationDetailDto.serializer(), RovaJson.instance.decodeFromString(DestinationDetailDto.serializer(), Fixtures.destinationDetail(id, name)))
        }
    }

    @Test
    fun offlineAddShowsAtOnceAndReplaysWithTheSameIdempotencyKey() = runTest {
        val repository = newRepository()
        cacheDestination("d1", "Cola Beach")
        harness.offline = true

        assertEquals(DataResult.Success(Unit), repository.add("d1"))
        assertEquals(1, harness.scheduler.requests.get())
        repository.observeIsWishlisted("d1").test {
            assertTrue(awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
        repository.observeWishlist().test {
            val item = awaitItem().single()
            assertEquals("Cola Beach", item.destination.name)
            assertTrue(item.pendingSync)
            // Crowd data is live and not stored with the row: unavailable, never low.
            assertEquals(CrowdClassification.UNAVAILABLE, item.destination.crowd?.classification)
            cancelAndIgnoreRemainingEvents()
        }
        val queued = checkNotNull(harness.database.wishlistDao().pendingMutation("d1"))
        assertEquals(WishlistMutations.TYPE_SAVE, queued.type)
        assertEquals("idem-key-1", queued.idempotencyKey)

        // Still offline: the sync fails and keeps the same mutation and key.
        assertEquals(DataResult.Failure(RovaError.Offline), repository.sync())
        val afterFailure = checkNotNull(harness.database.wishlistDao().pendingMutation("d1"))
        assertEquals("idem-key-1", afterFailure.idempotencyKey)
        assertEquals(1, afterFailure.attempts)
        assertEquals("offline", afterFailure.lastError)

        // Connectivity returns: the PUT is replayed (same key), then a full pull runs.
        harness.offline = false
        server.enqueue(json(200, Fixtures.wishlistEntry("d1", name = "Cola Beach")))
        server.enqueue(json(200, Fixtures.wishlistPage(Fixtures.wishlistEntry("d1"), syncToken = "2026-12-17T10:00:05Z")))
        assertEquals(DataResult.Success(Unit), repository.sync())

        val put = harness.takeRequest()
        assertEquals("PUT", put.method)
        assertEquals("/api/v1/wishlist/d1", put.url.encodedPath)
        // Contract 0.2.0 declares no Idempotency-Key on wishlist operations: none is sent.
        assertNull(put.headers["Idempotency-Key"])
        val pull = harness.takeRequest()
        assertEquals("GET", pull.method)
        assertNull(pull.url.queryParameter("since"))

        assertNull(harness.database.wishlistDao().pendingMutation("d1"))
        assertEquals(PendingOp.NONE, checkNotNull(harness.database.wishlistDao().get("d1")).pendingOp)
        assertEquals("2026-12-17T10:00:05Z", harness.database.syncStateDao().get(OfflineFirstWishlistRepository.SYNC_TOKEN))
    }

    @Test
    fun removeThenAddOfflineCoalescesToTheLatestIntentWithANewKey() = runTest {
        val repository = newRepository()
        harness.offline = true
        repository.add("d1")
        repository.remove("d1")
        repository.add("d1")

        val queued = checkNotNull(harness.database.wishlistDao().pendingMutation("d1"))
        assertEquals(WishlistMutations.TYPE_SAVE, queued.type)
        assertEquals("idem-key-3", queued.idempotencyKey)
        assertEquals(1, harness.database.pendingMutationDao().count())
    }

    @Test
    fun offlineRemoveReplaysDeleteAndAppliesDeltaWithTombstones() = runTest {
        val repository = newRepository()
        // First full sync: d1, d2 and d3 are saved on the server.
        server.enqueue(
            json(200, Fixtures.wishlistPage(Fixtures.wishlistEntry("d1"), Fixtures.wishlistEntry("d2"), next = "page-2", syncToken = "t1")),
        )
        server.enqueue(json(200, Fixtures.wishlistPage(Fixtures.wishlistEntry("d3"), syncToken = "t1")))
        assertEquals(DataResult.Success(Unit), repository.sync())
        assertEquals(null, harness.takeRequest().url.queryParameter("cursor"))
        assertEquals("page-2", harness.takeRequest().url.queryParameter("cursor"))
        repository.observeWishlist().test {
            assertEquals(setOf("d1", "d2", "d3"), awaitItem().map { it.destination.id }.toSet())
            cancelAndIgnoreRemainingEvents()
        }

        harness.offline = true
        repository.remove("d1")
        repository.observeIsWishlisted("d1").test {
            assertFalse(awaitItem())
            cancelAndIgnoreRemainingEvents()
        }

        harness.offline = false
        server.enqueue(noContent())
        // Delta: d2 removed elsewhere (tombstone), d4 saved elsewhere, d1 tombstone echo of our removal.
        server.enqueue(
            json(
                200,
                Fixtures.wishlistPage(
                    Fixtures.wishlistEntry("d2", saved = false),
                    Fixtures.wishlistEntry("d4", name = "Agonda Beach"),
                    Fixtures.wishlistEntry("d1", saved = false),
                    syncToken = "t2",
                ),
            ),
        )
        assertEquals(DataResult.Success(Unit), repository.sync())

        val delete = harness.takeRequest()
        assertEquals("DELETE", delete.method)
        assertEquals("/api/v1/wishlist/d1", delete.url.encodedPath)
        assertEquals("t1", harness.takeRequest().url.queryParameter("since"))

        repository.observeWishlist().test {
            assertEquals(listOf("d3", "d4"), awaitItem().map { it.destination.id }.sorted())
            cancelAndIgnoreRemainingEvents()
        }
        assertNull(harness.database.wishlistDao().get("d1"))
        assertEquals("t2", harness.database.syncStateDao().get(OfflineFirstWishlistRepository.SYNC_TOKEN))
    }

    @Test
    fun serverErrorKeepsThePendingSaveUntilItIsReplayed() = runTest {
        val repository = newRepository()
        harness.database.syncStateDao().put(OfflineFirstWishlistRepository.SYNC_TOKEN, "t1", harness.clock.now)
        repository.add("d1")
        // The PUT fails with a 503: the sync stops before the delta and the save stays pending.
        server.enqueue(error(503, "internal_error"))
        assertTrue(repository.sync() is DataResult.Failure)
        assertEquals(PendingOp.ADD, checkNotNull(harness.database.wishlistDao().get("d1")).pendingOp)

        server.enqueue(json(200, Fixtures.wishlistEntry("d1")))
        server.enqueue(json(200, Fixtures.wishlistPage(Fixtures.wishlistEntry("d1", saved = true), syncToken = "t2")))
        assertEquals(DataResult.Success(Unit), repository.sync())
        assertEquals(PendingOp.NONE, checkNotNull(harness.database.wishlistDao().get("d1")).pendingOp)
    }

    @Test
    fun unknownDestinationIsDroppedAndExpiredTokenFallsBackToFullSync() = runTest {
        val repository = newRepository()
        harness.database.syncStateDao().put(OfflineFirstWishlistRepository.SYNC_TOKEN, "too-old", harness.clock.now)
        repository.add("gone")
        server.enqueue(error(404, "not_found"))
        server.enqueue(error(422, "validation_failed"))
        server.enqueue(json(200, Fixtures.wishlistPage(Fixtures.wishlistEntry("d9"), syncToken = "t3")))

        assertEquals(DataResult.Success(Unit), repository.sync())

        assertEquals("/api/v1/wishlist/gone", harness.takeRequest().url.encodedPath)
        assertEquals("too-old", harness.takeRequest().url.queryParameter("since"))
        assertNull(harness.takeRequest().url.queryParameter("since"))
        assertNull(harness.database.wishlistDao().get("gone"))
        assertEquals("t3", harness.database.syncStateDao().get(OfflineFirstWishlistRepository.SYNC_TOKEN))
    }

    @Test
    fun signedOutRecordsNothingAndSendsNothing() = runTest {
        val repository = newRepository()
        harness.tokenSource.token = null

        assertEquals(DataResult.Failure(RovaError.SessionExpired), repository.add("d1"))
        assertEquals(DataResult.Failure(RovaError.SessionExpired), repository.sync())
        assertNull(harness.database.wishlistDao().get("d1"))
        assertEquals(0, server.requestCount)
        assertEquals(0, harness.scheduler.requests.get())
    }
}
