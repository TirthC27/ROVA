package com.rova.core.data.plus

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.Fixtures
import com.rova.core.data.testing.error
import com.rova.core.data.testing.json
import com.rova.core.model.CreatorApplicationStatus
import com.rova.core.model.PlanKind
import com.rova.core.model.PlanMarket
import com.rova.core.model.PurchaseKind
import com.rova.core.model.PurchaseVerificationResult
import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.service.BillingService
import com.rova.core.network.service.CreatorService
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

@RunWith(RobolectricTestRunner::class)
class PlusRepositoriesTest {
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

    private fun TestScope.newHarness() = DataTestHarness(server, backgroundScope).also { harness = it }

    @Test
    fun plansCatalogPerMarketIsCachedForDisplay() = runTest {
        val h = newHarness()
        val repository = NetworkPlansRepository(h.service<BillingService>(), h.cache)
        server.enqueue(json(200, Fixtures.plans("IN")))

        val catalog = (repository.catalog(PlanMarket.IN) as DataResult.Success).data
        assertEquals("IN", h.takeRequest().url.queryParameter("market"))
        assertEquals(PlanMarket.IN, catalog.market)
        assertEquals(PlanKind.MONTHLY, catalog.plans.single().kind)
        assertEquals(49900L, catalog.plans.single().price!!.amountMinor)
        assertEquals("rova_plus", catalog.plans.single().storeProductId)

        h.offline = true
        assertEquals(1, (repository.catalog(PlanMarket.IN) as DataResult.Success).data.plans.size)
        assertEquals(DataResult.Failure(RovaError.Offline), repository.plans())
    }

    @Test
    fun purchaseVerificationSendsTheKeyAndNeverUsesACache() = runTest {
        val h = newHarness()
        val repository = NetworkPurchaseRepository(h.service<BillingService>())
        server.enqueue(json(200, Fixtures.VERIFY_GRANTED))

        val result = (repository.verify(PurchaseKind.SUBSCRIPTION, "rova_plus", "purchase-token", "purchase-key-0001") as DataResult.Success).data
        assertEquals(PurchaseVerificationResult.GRANTED, result.result)
        assertTrue(result.entitlements.isPlus)
        val request = h.takeRequest()
        assertEquals("purchase-key-0001", request.headers["Idempotency-Key"])
        assertTrue(request.body!!.utf8().contains("\"provider\":\"google_play\""))

        assertTrue((repository.verify(PurchaseKind.TRIP_PASS, "trip", "token", "") as DataResult.Failure).error is RovaError.Validation)
        assertEquals(1, server.requestCount)

        server.enqueue(error(503, "billing_not_configured"))
        assertEquals(
            DataResult.Failure(RovaError.NotConfigured("billing")),
            repository.verify(PurchaseKind.SUBSCRIPTION, "rova_plus", "purchase-token", "purchase-key-0001"),
        )
        h.offline = true
        assertEquals(DataResult.Failure(RovaError.Offline), repository.verify(PurchaseKind.SUBSCRIPTION, "rova_plus", "t", "purchase-key-0001"))
    }

    @Test
    fun creatorDashboardComposesThreeEndpointsAndNonCreatorsSkipReferrals() = runTest {
        val h = newHarness()
        val repository = NetworkCreatorRepository(h.service<CreatorService>(), h.cache)

        server.enqueue(json(200, Fixtures.creatorMe(creator = false)))
        server.enqueue(json(200, Fixtures.rewards(balance = 3)))
        val notCreator = (repository.dashboard() as DataResult.Success).data
        assertEquals(CreatorApplicationStatus.NONE, notCreator.status)
        assertEquals(3, notCreator.points)
        assertEquals(0, notCreator.verifiedReferrals)
        assertEquals(2, server.requestCount)
        h.takeRequest()
        h.takeRequest()

        server.enqueue(json(200, Fixtures.creatorMe(creator = true)))
        server.enqueue(json(200, Fixtures.rewards(balance = 9)))
        server.enqueue(json(200, Fixtures.REFERRALS))
        val creator = (repository.dashboard() as DataResult.Success).data
        assertEquals("ASHA-GOA", creator.referralCode)
        assertEquals(2, creator.verifiedReferrals)
        assertEquals(3, creator.pendingReferrals)
        assertNull(creator.referralLink)
        assertEquals("/api/v1/creators/me", h.takeRequest().url.encodedPath)
        assertEquals("/api/v1/creators/rewards", h.takeRequest().url.encodedPath)
        assertEquals("/api/v1/creators/referrals", h.takeRequest().url.encodedPath)

        h.offline = true
        assertEquals(9, (repository.dashboard() as DataResult.Success).data.points)
    }

    @Test
    fun applicationTermsNotPublishedAndReferralCodeValidation() = runTest {
        val h = newHarness()
        val repository = NetworkCreatorRepository(h.service<CreatorService>(), h.cache)
        assertTrue((repository.applyReferralCode("no spaces!") as DataResult.Failure).error is RovaError.Validation)
        assertEquals(0, server.requestCount)

        server.enqueue(json(200, """{"status":"joined","attributed_at":"2026-12-17T10:00:00Z"}"""))
        assertTrue(repository.applyReferralCode(" ASHA-GOA ") is DataResult.Success)
        assertEquals("{\"code\":\"ASHA-GOA\"}", h.takeRequest().body!!.utf8())

        server.enqueue(error(503, ApiErrorCodes.CREATOR_TERMS_NOT_PUBLISHED))
        val draft = com.rova.core.model.CreatorApplicationDraft(
            fullName = "Asha K",
            contactEmail = "asha@example.com",
            instagramHandle = "asha.travels",
            xHandle = "asha_travels",
            audienceRange = com.rova.core.model.AudienceRange.FROM_1K_TO_10K,
            acceptedTermsVersion = "2026-12",
        )
        assertEquals(DataResult.Failure(RovaError.NotConfigured("creator_terms")), repository.apply(draft, "creator-key-001"))
        assertEquals("creator-key-001", h.takeRequest().headers["Idempotency-Key"])
    }
}
