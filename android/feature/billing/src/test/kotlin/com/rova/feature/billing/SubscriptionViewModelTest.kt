package com.rova.feature.billing

import android.app.Activity
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.PlansRepository
import com.rova.core.entitlements.BillingChannel
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.entitlements.PlusGate
import com.rova.core.entitlements.PurchaseLaunchResult
import com.rova.core.entitlements.StorePurchaseEvent
import com.rova.core.entitlements.StoreQueryResult
import com.rova.core.model.EntitlementGrant
import com.rova.core.model.EntitlementSource
import com.rova.core.model.EntitlementStatus
import com.rova.core.model.Entitlements
import com.rova.core.model.Money
import com.rova.core.model.Plan
import com.rova.core.model.PlanCatalog
import com.rova.core.model.PlanKind
import com.rova.core.model.PlanMarket
import com.rova.core.model.PlusFeature
import com.rova.core.model.StoreProductRef
import com.rova.core.model.StoreProvider
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.flowOf
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant
import java.util.Locale

private val UNTIL = Instant.parse("2027-01-17T00:00:00Z")

private val monthly = Plan(
    id = "plus_monthly_in", kind = PlanKind.MONTHLY, market = "IN", title = "Monthly", price = Money(49_900, "INR"),
    pricePerDay = null, minDays = null, maxDays = null, storeProductId = "plus_monthly", features = emptySet(),
    storeProducts = listOf(StoreProductRef("plus_monthly", "monthly", StoreProvider.GOOGLE_PLAY), StoreProductRef("demo.plus_monthly_in", null, StoreProvider.DEMO)),
)

private fun entitlements(source: EntitlementSource, autoRenewing: Boolean?, planCode: String?, simulated: Boolean = false) = Entitlements(
    features = setOf(PlusFeature.HIDDEN_GEMS, PlusFeature.TERRAIN_3D, PlusFeature.CROWD_PREDICTIONS),
    source = source,
    expiresAt = UNTIL,
    offlineValidUntil = null,
    fetchedAt = Instant.EPOCH,
    grants = listOf(EntitlementGrant("g1", source, EntitlementStatus.ACTIVE, Instant.EPOCH, UNTIL, autoRenewing, planCode)),
    simulated = simulated,
)

private class Gate(var result: DataResult<Entitlements>, cached: Entitlements? = null) : PlusGate {
    override val entitlements: StateFlow<Entitlements?> = MutableStateFlow(cached)
    override fun access(feature: PlusFeature): Flow<FeatureAccess> = flowOf(FeatureAccess.Checking)
    override suspend fun refresh(): DataResult<Entitlements> = result
}

private class Plans : PlansRepository {
    override suspend fun plans(): DataResult<List<Plan>> = DataResult.Success(listOf(monthly))
    override suspend fun catalog(market: PlanMarket?): DataResult<PlanCatalog> = DataResult.Success(PlanCatalog(PlanMarket.IN, listOf(monthly), "acct"))
}

private class Billing(override val kind: BillingChannelKind) : BillingChannel {
    override suspend fun queryProducts(productIds: List<String>): StoreQueryResult = StoreQueryResult.NotConfigured
    override suspend fun launchPurchase(activity: Activity, productId: String, offerToken: String?, quantity: Int) = PurchaseLaunchResult.NotConfigured
    override val purchaseEvents: Flow<StorePurchaseEvent> = emptyFlow()
    override suspend fun ownedPurchases(): StoreQueryResult = StoreQueryResult.NotConfigured
}

class SubscriptionViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private fun content(vm: SubscriptionViewModel) = (vm.state.value as UiState.Content).data

    @Test
    fun simulatedMonthlyShowsServerPlanAndNextBillingWithoutPlayLinks() {
        val vm = SubscriptionViewModel(Gate(DataResult.Success(entitlements(EntitlementSource.SUBSCRIPTION, true, "plus_monthly_in", simulated = true))), Plans(), Billing(BillingChannelKind.SIMULATED))
        val s = content(vm)
        assertTrue(s.isPlus)
        assertEquals(EntitlementStatus.ACTIVE, s.status)
        assertEquals(PlanKind.MONTHLY, s.planKind)
        assertEquals(Money(49_900, "INR"), s.price)
        assertEquals(UNTIL, s.plusUntil)
        assertTrue(s.showsNextBilling)
        assertTrue(s.simulated)
        assertNull("Play management only for Play purchases", s.playProductId)
    }

    @Test
    fun playMonthlyOffersPlayManagement() {
        val vm = SubscriptionViewModel(Gate(DataResult.Success(entitlements(EntitlementSource.SUBSCRIPTION, true, "plus_monthly_in"))), Plans(), Billing(BillingChannelKind.PLAY))
        assertEquals("plus_monthly", content(vm).playProductId)
    }

    @Test
    fun tripPassDoesNotRenew() {
        val vm = SubscriptionViewModel(Gate(DataResult.Success(entitlements(EntitlementSource.TRIP_PASS, false, "trip_pass_in"))), Plans(), Billing(BillingChannelKind.SIMULATED))
        val s = content(vm)
        assertEquals(EntitlementSource.TRIP_PASS, s.source)
        assertFalse(s.showsNextBilling)
        assertEquals(UNTIL, s.plusUntil)
    }

    @Test
    fun freeAccountIsNotPlus() {
        val vm = SubscriptionViewModel(Gate(DataResult.Success(Entitlements.none(Instant.EPOCH))), Plans(), Billing(BillingChannelKind.NONE))
        assertFalse(content(vm).isPlus)
    }

    @Test
    fun offlineUsesCachedEntitlementsAndErrorsOtherwise() {
        val cached = entitlements(EntitlementSource.SUBSCRIPTION, true, "plus_monthly_in")
        val offline = SubscriptionViewModel(Gate(DataResult.Failure(RovaError.Offline), cached), Plans(), Billing(BillingChannelKind.SIMULATED))
        assertTrue((offline.state.value as UiState.Offline).cached!!.isPlus)
        val expired = SubscriptionViewModel(Gate(DataResult.Failure(RovaError.SessionExpired)), Plans(), Billing(BillingChannelKind.SIMULATED))
        assertEquals(UiState.SessionExpired, expired.state.value)
    }

    @Test
    fun moneyFormatting() {
        assertTrue(formatMoney(Money(49_900, "INR")).contains("499"))
        assertEquals(String.format(Locale.US, "%s", "$5"), formatMoney(Money(500, "USD")))
    }
}
