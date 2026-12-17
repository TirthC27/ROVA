package com.rova.core.database.cache

import app.cash.turbine.test
import com.rova.core.database.RovaCacheDatabase
import com.rova.core.database.TestClock
import com.rova.core.database.inMemoryCacheDatabase
import com.rova.core.model.Freshness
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
import java.time.Duration

@RunWith(RobolectricTestRunner::class)
class RoomCacheStoreTest {
    private lateinit var database: RovaCacheDatabase
    private val clock = TestClock()
    private lateinit var store: RoomCacheStore

    private val policy = FreshnessPolicy(fallbackMaxAge = Duration.ofMinutes(10), maxRetention = Duration.ofDays(1))
    private val explore = CacheKey.of("explore", "area", "area-1")
    private val destination = CacheKey("destination", "dest-1")

    @Before
    fun setUp() {
        database = inMemoryCacheDatabase()
        store = RoomCacheStore(database.cachedDocumentDao()) { clock.now }
    }

    @After
    fun tearDown() = database.close()

    @Test
    fun entriesListsOneNamespaceNewestFirstWithoutExpiredDocuments() = runTest {
        store.put(CacheKey.of("local-awareness", "place", "p1", "all"), "old", asOf = null, validUntil = null)
        clock.advanceSeconds(10)
        store.put(CacheKey.of("local-awareness", "device", "all"), "new", asOf = null, validUntil = null)
        store.put(destination, "other namespace", asOf = null, validUntil = null)

        val entries = store.entries("local-awareness", policy)
        assertEquals(listOf("new", "old"), entries.map { it.payloadJson })
        assertEquals(CacheKey.of("local-awareness", "device", "all"), entries.first().key)

        clock.advanceSeconds(Duration.ofDays(2).seconds)
        assertTrue(store.entries("local-awareness", policy).isEmpty())
    }

    @Test
    fun putThenGetReturnsPayloadAndServerFreshness() = runTest {
        val asOf = clock.now.minusSeconds(60)
        val validUntil = clock.now.plusSeconds(300)
        store.put(explore, """{"featured":null}""", asOf = asOf, validUntil = validUntil)

        val entry = checkNotNull(store.get(explore, policy))
        assertEquals("""{"featured":null}""", entry.payloadJson)
        assertEquals(explore, entry.key)
        assertEquals(clock.now, entry.fetchedAt)
        assertEquals(Freshness(asOf, validUntil), entry.freshness)
        assertFalse(entry.isStale)
    }

    @Test
    fun missingKeyReturnsNull() = runTest {
        assertNull(store.get(destination, policy))
    }

    @Test
    fun serverValidUntilDecidesStaleness() = runTest {
        store.put(explore, "{}", asOf = clock.now, validUntil = clock.now.plusSeconds(30))
        clock.advanceSeconds(29)
        assertFalse(checkNotNull(store.get(explore, policy)).isStale)
        clock.advanceSeconds(2)
        // Stale entries are still returned so the UI can show them with their timestamp.
        assertTrue(checkNotNull(store.get(explore, policy)).isStale)
    }

    @Test
    fun serverValidUntilOverridesFallbackMaxAge() = runTest {
        store.put(explore, "{}", asOf = clock.now, validUntil = clock.now.plus(Duration.ofHours(2)))
        clock.advanceSeconds(Duration.ofHours(1).seconds)
        assertFalse(checkNotNull(store.get(explore, policy)).isStale)
    }

    @Test
    fun withoutValidUntilFallbackMaxAgeApplies() = runTest {
        store.put(destination, "{}", asOf = null, validUntil = null)
        clock.advanceSeconds(Duration.ofMinutes(10).seconds)
        assertFalse(checkNotNull(store.get(destination, policy)).isStale)
        clock.advanceSeconds(1)
        val entry = checkNotNull(store.get(destination, policy))
        assertTrue(entry.isStale)
        assertEquals(Freshness.Unknown, entry.freshness)
    }

    @Test
    fun entriesPastRetentionAreTreatedAsAbsentAndDeleted() = runTest {
        store.put(destination, "{}", asOf = null, validUntil = null)
        clock.advanceSeconds(Duration.ofDays(1).seconds + 1)
        assertNull(store.get(destination, policy))
        assertEquals(0, database.cachedDocumentDao().count())
    }

    @Test
    fun putReplacesExistingDocument() = runTest {
        store.put(destination, """{"v":1}""", asOf = null, validUntil = null)
        clock.advanceSeconds(5)
        store.put(destination, """{"v":2}""", asOf = null, validUntil = null)
        val entry = checkNotNull(store.get(destination, policy))
        assertEquals("""{"v":2}""", entry.payloadJson)
        assertEquals(clock.now, entry.fetchedAt)
        assertEquals(1, database.cachedDocumentDao().count())
    }

    @Test
    fun invalidateRemovesSingleKey() = runTest {
        store.put(explore, "{}", asOf = null, validUntil = null)
        store.put(destination, "{}", asOf = null, validUntil = null)
        store.invalidate(explore)
        assertNull(store.get(explore, policy))
        checkNotNull(store.get(destination, policy))
    }

    @Test
    fun invalidatePrefixRemovesOnlyThatNamespace() = runTest {
        val otherDestination = CacheKey("destination", "dest-2")
        val destinationsList = CacheKey("destinations", "all")
        store.put(destination, "{}", asOf = null, validUntil = null)
        store.put(otherDestination, "{}", asOf = null, validUntil = null)
        store.put(destinationsList, "{}", asOf = null, validUntil = null)
        store.put(explore, "{}", asOf = null, validUntil = null)

        store.invalidatePrefix("destination")

        assertNull(store.get(destination, policy))
        assertNull(store.get(otherDestination, policy))
        // Exact namespace match: "destinations" is a different prefix.
        checkNotNull(store.get(destinationsList, policy))
        checkNotNull(store.get(explore, policy))
    }

    @Test
    fun pruneDeletesOnlyDocumentsOlderThanRetention() = runTest {
        store.put(destination, "{}", asOf = null, validUntil = null)
        clock.advanceSeconds(Duration.ofHours(2).seconds)
        store.put(explore, "{}", asOf = null, validUntil = null)

        assertEquals(1, store.prune(Duration.ofHours(1)))
        assertNull(store.get(destination, policy))
        checkNotNull(store.get(explore, policy))
    }

    @Test
    fun clearRemovesEverything() = runTest {
        store.put(destination, "{}", asOf = null, validUntil = null)
        store.put(explore, "{}", asOf = null, validUntil = null)
        store.clear()
        assertEquals(0, database.cachedDocumentDao().count())
    }

    @Test
    fun observeEmitsOnPutAndInvalidate() = runTest {
        store.observe(destination, policy).test {
            assertNull(awaitItem())

            store.put(destination, """{"v":1}""", asOf = null, validUntil = null)
            assertEquals("""{"v":1}""", checkNotNull(awaitItem()).payloadJson)

            store.put(destination, """{"v":2}""", asOf = null, validUntil = null)
            assertEquals("""{"v":2}""", checkNotNull(awaitItem()).payloadJson)

            store.invalidate(destination)
            assertNull(awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun observeComputesStalenessPerEmission() = runTest {
        store.put(destination, "{}", asOf = null, validUntil = clock.now.plusSeconds(10))
        clock.advanceSeconds(11)
        store.observe(destination, policy).test {
            assertTrue(checkNotNull(awaitItem()).isStale)
            cancelAndIgnoreRemainingEvents()
        }
    }
}
