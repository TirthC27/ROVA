package com.rova.feature.plus

import android.app.Activity
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.PlansRepository
import com.rova.core.data.repository.PurchaseRepository
import com.rova.core.entitlements.BillingChannel
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.entitlements.PlusGate
import com.rova.core.entitlements.PurchaseLaunchResult
import com.rova.core.entitlements.StorePurchase
import com.rova.core.entitlements.StorePurchaseEvent
import com.rova.core.entitlements.StoreQueryResult
import com.rova.core.model.EntitlementSource
import com.rova.core.model.Entitlements
import com.rova.core.model.Money
import com.rova.core.model.Plan
import com.rova.core.model.PlanCatalog
import com.rova.core.model.PlanKind
import com.rova.core.model.PlanMarket
import com.rova.core.model.PlusFeature
import com.rova.core.model.PurchaseKind
import com.rova.core.model.PurchaseVerification
import com.rova.core.model.PurchaseVerificationResult
import com.rova.core.model.StoreProductRef
import com.rova.core.model.StoreProvider
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flowOf
import java.time.Instant

internal const val MONTHLY_DEMO = "demo.plus_monthly_in"
internal const val TRIP_DEMO = "demo.trip_pass_in_day"
internal val PLUS_UNTIL: Instant = Instant.parse("2027-01-17T00:00:00Z")

internal fun monthlyPlan(purchasable: Boolean = true) = Plan(
    id = "plus_monthly_in", kind = PlanKind.MONTHLY, market = "IN", title = "ROVA Plus monthly",
    price = Money(49_900, "INR"), pricePerDay = null, minDays = null, maxDays = null, storeProductId = "plus_monthly",
    features = emptySet(), billingPeriod = "P1M", purchasable = purchasable,
    storeProducts = listOf(StoreProductRef("plus_monthly", "monthly", StoreProvider.GOOGLE_PLAY), StoreProductRef(MONTHLY_DEMO, null, StoreProvider.DEMO)),
)

internal fun tripPlan() = Plan(
    id = "trip_pass_in", kind = PlanKind.TRIP_PASS, market = "IN", title = "Trip Pass",
    price = Money(10_000, "INR"), pricePerDay = Money(10_000, "INR"), minDays = 3, maxDays = null, storeProductId = "trip_pass_day",
    features = emptySet(), purchasable = true,
    storeProducts = listOf(StoreProductRef(TRIP_DEMO, null, StoreProvider.DEMO)),
)

internal fun plusEntitlements(until: Instant? = PLUS_UNTIL, simulated: Boolean = true) = Entitlements(
    features = setOf(PlusFeature.HIDDEN_GEMS, PlusFeature.TERRAIN_3D, PlusFeature.CROWD_PREDICTIONS),
    source = EntitlementSource.SUBSCRIPTION,
    expiresAt = until,
    offlineValidUntil = null,
    fetchedAt = Instant.EPOCH,
    simulated = simulated,
)

internal fun verification(result: PurchaseVerificationResult, entitlements: Entitlements = plusEntitlements()) =
    PurchaseVerification(result, "purchased", entitlements)

internal class FakePlans(var result: DataResult<PlanCatalog> = DataResult.Success(PlanCatalog(PlanMarket.IN, listOf(monthlyPlan(), tripPlan()), "acct-1"))) :
    PlansRepository {
    override suspend fun plans(): DataResult<List<Plan>> = DataResult.Failure(RovaError.NotFound)
    override suspend fun catalog(market: PlanMarket?): DataResult<PlanCatalog> = result
}

internal data class VerifyCall(val kind: PurchaseKind, val productId: String, val token: String, val key: String, val provider: StoreProvider)

internal class FakePurchases(
    val results: MutableList<DataResult<PurchaseVerification>> = mutableListOf(DataResult.Success(verification(PurchaseVerificationResult.GRANTED))),
) : PurchaseRepository {
    val calls = mutableListOf<VerifyCall>()
    override suspend fun verify(
        kind: PurchaseKind,
        productId: String,
        purchaseToken: String,
        idempotencyKey: String,
        provider: StoreProvider,
    ): DataResult<PurchaseVerification> {
        calls += VerifyCall(kind, productId, purchaseToken, idempotencyKey, provider)
        return if (results.size > 1) results.removeAt(0) else results.first()
    }
}

internal class FakeBilling(
    override val kind: BillingChannelKind = BillingChannelKind.SIMULATED,
    var owned: StoreQueryResult = StoreQueryResult.Purchases(emptyList()),
) : BillingChannel {
    val events = MutableSharedFlow<StorePurchaseEvent>()
    override val purchaseEvents: Flow<StorePurchaseEvent> = events
    override suspend fun queryProducts(productIds: List<String>): StoreQueryResult = StoreQueryResult.Products(emptyList())
    override suspend fun launchPurchase(activity: Activity, productId: String, offerToken: String?, quantity: Int): PurchaseLaunchResult =
        error("Tests launch through StoreLauncher")
    override suspend fun ownedPurchases(): StoreQueryResult = owned

    suspend fun purchased(productId: String, token: String, quantity: Int = 1) =
        events.emit(StorePurchaseEvent.Purchased(StorePurchase(productId, token, null, quantity, 0L, false)))
}

internal class FakeGate(var refreshResult: DataResult<Entitlements> = DataResult.Success(plusEntitlements())) : PlusGate {
    override val entitlements: StateFlow<Entitlements?> = MutableStateFlow(null)
    var refreshes = 0
    override fun access(feature: PlusFeature): Flow<FeatureAccess> = flowOf(FeatureAccess.Locked)
    override suspend fun refresh(): DataResult<Entitlements> {
        refreshes++
        return refreshResult
    }
}

internal class FakeSession(signedIn: Boolean = true) : SessionRepository {
    override val state: StateFlow<SessionState> =
        MutableStateFlow(if (signedIn) SessionState.SignedIn("u1", "Asha", "asha@x.org") else SessionState.SignedOut)
    override suspend fun restore() = Unit
    override suspend fun signInWithGoogle(idToken: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.Offline)
    override suspend fun signInWithDemoAccount(accountKey: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.Offline)
    override suspend fun logout(): DataResult<Unit> = DataResult.Success(Unit)
    override suspend fun onAccountDeleted() = Unit
}

internal class RecordingLauncher(private val result: PurchaseLaunchResult = PurchaseLaunchResult.Launched) : StoreLauncher {
    val launches = mutableListOf<Pair<String, Int>>()
    override suspend fun launch(billing: BillingChannel, productId: String, offerToken: String?, quantity: Int): PurchaseLaunchResult {
        launches += productId to quantity
        return result
    }
}
