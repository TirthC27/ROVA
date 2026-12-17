package com.rova.core.data.community

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.Fixtures
import com.rova.core.data.testing.error
import com.rova.core.data.testing.json
import com.rova.core.data.testing.noContent
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.CommunityFootprintSort
import com.rova.core.model.Coordinates
import com.rova.core.model.FootprintDraft
import com.rova.core.model.LocalAwarenessCategoryCode
import com.rova.core.model.LocalAwarenessTipDraft
import com.rova.core.model.ReactionKind
import com.rova.core.model.VoteValue
import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.service.CreatorService
import com.rova.core.network.service.FootprintsService
import com.rova.core.network.service.LocalAwarenessService
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.time.Instant

@RunWith(RobolectricTestRunner::class)
class CommunityRepositoriesTest {
    private lateinit var server: MockWebServer
    private lateinit var harness: DataTestHarness

    private val southGoa = AreaSelection.Manual(Area("place-south-goa", "South Goa", "Goa", center = null, bounds = null))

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

    private fun TestScope.newHarness() = DataTestHarness(server, backgroundScope).also { harness = it }

    private fun DataTestHarness.localAwareness(indexes: CommunityIndexes = CommunityIndexes()) =
        NetworkLocalAwarenessRepository(service<LocalAwarenessService>(), cache, indexes)

    private fun DataTestHarness.footprints(indexes: CommunityIndexes = CommunityIndexes()) =
        NetworkFootprintRepository(service<FootprintsService>(), service<CreatorService>(), cache, indexes)

    // ---- Local Awareness ----

    @Test
    fun feedSendsAreaAndSortedCategoriesPaginatesAndServesCachedFirstPage() = runTest {
        val h = newHarness()
        val repository = h.localAwareness()
        server.enqueue(json(200, Fixtures.tipFeed(Fixtures.tip("t1"), next = "c2")))
        server.enqueue(json(200, Fixtures.tipFeed(Fixtures.tip("t2"))))

        val categories = setOf(LocalAwarenessCategoryCode.TRANSPORT, LocalAwarenessCategoryCode.FOOD)
        val first = repository.feed(southGoa, categories) as DataResult.Success
        val url = h.takeRequest().url
        assertEquals("place-south-goa", url.queryParameter("place_id"))
        assertEquals(listOf("food", "transport"), url.queryParameterValues("category"))
        assertEquals("c2", first.data.nextCursor)
        assertEquals("community_reports", first.data.coverage)

        repository.feed(southGoa, categories, cursor = "c2")
        assertEquals("c2", h.takeRequest().url.queryParameter("cursor"))

        h.offline = true
        assertEquals(listOf("t1"), (repository.feed(southGoa, categories) as DataResult.Success).data.items.map { it.id })
        assertEquals(DataResult.Failure(RovaError.Offline), repository.feed(southGoa, emptySet()))
        assertTrue(repository.feed(AreaSelection.None) is DataResult.Failure)
    }

    @Test
    fun tipComesFromLoadedPagesThenCachedPagesOtherwiseNotFound() = runTest {
        val h = newHarness()
        server.enqueue(json(200, Fixtures.tipFeed(Fixtures.tip("t1"), Fixtures.tip("expired", validUntil = "2026-12-01T00:00:00Z"))))
        h.localAwareness().feed(southGoa)

        // A new repository instance (cold start): the in-memory index is empty, the cached page is not.
        val coldStart = h.localAwareness()
        assertEquals("Last bus at 7 pm", (coldStart.tip("t1") as DataResult.Success).data.title)
        assertEquals(DataResult.Failure(RovaError.NotFound), coldStart.tip("expired"))
        assertEquals(DataResult.Failure(RovaError.NotFound), coldStart.tip("never-loaded"))
    }

    @Test
    fun postSendsTheCallersIdempotencyKeyAndVotesUpdateTheIndex() = runTest {
        val h = newHarness()
        val indexes = CommunityIndexes()
        val repository = h.localAwareness(indexes)
        val draft = LocalAwarenessTipDraft(
            category = LocalAwarenessCategoryCode.TRANSPORT,
            title = "Last bus at 7 pm",
            body = "The last bus leaves at 7 pm.",
            locationLabel = "Canacona bus stand",
            subjectLocation = Coordinates(15.011_234, 74.045_678),
            currentLocation = Coordinates(15.012_345, 74.046_789),
            currentAccuracyMeters = 25.0,
        )
        server.enqueue(json(201, Fixtures.tip("t9")))
        assertEquals("t9", (repository.post(draft, idempotencyKey = "queued-key-0001") as DataResult.Success).data.id)
        val request = h.takeRequest()
        assertEquals("queued-key-0001", request.headers["Idempotency-Key"])
        // Verification payloads are sent unrounded.
        assertTrue(request.body!!.utf8().contains("15.012345"))

        server.enqueue(json(200, """{"up":4,"down":0,"my_vote":1}"""))
        assertEquals(VoteValue.UP, (repository.vote("t9", VoteValue.UP) as DataResult.Success).data.myVote)
        assertEquals("{\"value\":1}", h.takeRequest().body!!.utf8())
        assertEquals(4, (repository.tip("t9") as DataResult.Success).data.votes.up)

        assertTrue((repository.post(draft.copy(category = LocalAwarenessCategoryCode.UNKNOWN)) as DataResult.Failure).error is RovaError.Validation)
        assertTrue((repository.post(draft, idempotencyKey = "short") as DataResult.Failure).error is RovaError.Validation)

        server.enqueue(error(403, ApiErrorCodes.CONSENT_REQUIRED))
        assertEquals(ApiErrorCodes.CONSENT_REQUIRED, ((repository.post(draft) as DataResult.Failure).error as RovaError.Forbidden).code)
        assertTrue(h.takeRequest().headers["Idempotency-Key"]!!.length >= 8)
    }

    @Test
    fun deletingATipDropsItFromIndexAndCachedFeeds() = runTest {
        val h = newHarness()
        val repository = h.localAwareness()
        server.enqueue(json(200, Fixtures.tipFeed(Fixtures.tip("t1"))))
        repository.feed(southGoa)
        server.enqueue(noContent())

        assertEquals(DataResult.Success(Unit), repository.delete("t1"))
        assertEquals(DataResult.Failure(RovaError.NotFound), repository.tip("t1"))
        h.offline = true
        assertEquals(DataResult.Failure(RovaError.Offline), repository.feed(southGoa))
    }

    // ---- footprints ----

    @Test
    fun communityFeedNeedsAreaOrDestinationAndCachesFirstPagePerScope() = runTest {
        val h = newHarness()
        val repository = h.footprints()
        assertTrue(repository.community(AreaSelection.None) is DataResult.Failure)
        assertEquals(0, server.requestCount)

        server.enqueue(json(200, Fixtures.communityPage("f1", "f2", next = "c2")))
        val page = repository.community(AreaSelection.None, sort = CommunityFootprintSort.DISCOVERIES, destinationId = "d1") as DataResult.Success
        val url = h.takeRequest().url
        assertEquals("d1", url.queryParameter("destination_id"))
        assertEquals("discoveries", url.queryParameter("sort"))
        assertEquals("c2", page.data.nextCursor)

        h.offline = true
        assertEquals(2, (repository.community(AreaSelection.None, sort = CommunityFootprintSort.DISCOVERIES, destinationId = "d1") as DataResult.Success).data.items.size)
        assertEquals(DataResult.Failure(RovaError.Offline), repository.community(AreaSelection.None, sort = CommunityFootprintSort.RECENT, destinationId = "d1"))
        // CC-22: the single footprint comes from cached pages on a cold start.
        assertEquals("f2", (h.footprints().communityFootprint("f2") as DataResult.Success).data.id)
        assertEquals(DataResult.Failure(RovaError.NotFound), h.footprints().communityFootprint("f3"))
    }

    @Test
    fun createUsesIdempotencyKeyAndDropsMyCachedPages() = runTest {
        val h = newHarness()
        val repository = h.footprints()
        server.enqueue(json(200, """{"items":[${Fixtures.footprint("f1")}],"next_cursor":null}"""))
        assertEquals(1, (repository.mine() as DataResult.Success).data.items.size)
        h.takeRequest()

        val draft = FootprintDraft(
            destinationId = "d1",
            currentLocation = Coordinates(15.045_123, 74.023_456),
            accuracyMeters = 18.0,
            observedAt = Instant.parse("2026-12-17T09:59:00Z"),
            shareWithCommunity = true,
        )
        server.enqueue(json(201, Fixtures.footprint("f2")))
        assertEquals("f2", (repository.create(draft, idempotencyKey = "footprint-key-1") as DataResult.Success).data.id)
        assertEquals("footprint-key-1", h.takeRequest().headers["Idempotency-Key"])

        h.offline = true
        assertEquals(DataResult.Failure(RovaError.Offline), repository.mine())

        h.offline = false
        server.enqueue(error(422, "location_not_verified"))
        assertEquals("location_not_verified", ((repository.create(draft) as DataResult.Failure).error as RovaError.Validation).code)
    }

    @Test
    fun reactionsUpdateTheIndexAndWalletComesFromRewards() = runTest {
        val h = newHarness()
        val repository = h.footprints()
        server.enqueue(json(200, Fixtures.communityPage("f1")))
        repository.community(southGoa)
        h.takeRequest()

        server.enqueue(json(200, """{"same_experience_count":3,"helpful_count":1,"my_reactions":["same_experience"]}"""))
        repository.react("f1", ReactionKind.SAME_EXPERIENCE)
        assertEquals("/api/v1/footprints/f1/reactions/same_experience", h.takeRequest().url.encodedPath)
        val updated = (repository.communityFootprint("f1") as DataResult.Success).data
        assertEquals(3, updated.sameExperienceCount)
        assertEquals(setOf(ReactionKind.SAME_EXPERIENCE), updated.myReactions)

        server.enqueue(json(200, Fixtures.rewards(balance = 7, next = "c2")))
        val wallet = (repository.wallet() as DataResult.Success).data
        assertEquals("/api/v1/creators/rewards", h.takeRequest().url.encodedPath)
        assertEquals(7, wallet.balance)
        assertNull(wallet.footprintPoints)
        assertEquals("c2", wallet.nextCursor)
    }
}
