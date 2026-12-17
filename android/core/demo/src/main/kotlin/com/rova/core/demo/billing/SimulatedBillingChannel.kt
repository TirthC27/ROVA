package com.rova.core.demo.billing

import android.app.Activity
import android.app.AlertDialog
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.demo.R
import com.rova.core.demo.backend.DemoContext
import com.rova.core.demo.data.PlanRow
import com.rova.core.demo.data.StorePurchaseRow
import com.rova.core.entitlements.BillingChannel
import com.rova.core.entitlements.PurchaseLaunchResult
import com.rova.core.entitlements.StoreProduct
import com.rova.core.entitlements.StorePurchase
import com.rova.core.entitlements.StorePurchaseEvent
import com.rova.core.entitlements.StoreQueryResult
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.text.NumberFormat
import java.util.Currency
import java.util.Locale
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

/**
 * DEMO billing channel (kind SIMULATED, ADR-A406). Products are the server catalogue's
 * simulated store products. A purchase shows a dialog titled "Simulated purchase. No payment is
 * taken."; Confirm records the purchase in the simulated store (the stand-in for Google Play)
 * and emits [StorePurchaseEvent.Purchased] with a `demo-purchase-…` token. Entitlements are
 * granted only by `POST /api/v1/billing/verify` on the demo backend, never by this channel.
 */
@Singleton
class SimulatedBillingChannel @Inject constructor(
    private val ctx: DemoContext,
) : BillingChannel {
    override val kind: BillingChannelKind = BillingChannelKind.SIMULATED

    private val events = MutableSharedFlow<StorePurchaseEvent>(extraBufferCapacity = 16)
    override val purchaseEvents: Flow<StorePurchaseEvent> = events.asSharedFlow()
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    private suspend fun plans(): List<PlanRow> = withContext(Dispatchers.IO) {
        ctx.ensureSeeded()
        ctx.dao.allPlans()
    }

    override suspend fun queryProducts(productIds: List<String>): StoreQueryResult {
        val byProduct = plans().associateBy { it.productId }
        return StoreQueryResult.Products(productIds.mapNotNull { id -> byProduct[id]?.let { product(it) } })
    }

    override suspend fun launchPurchase(activity: Activity, productId: String, offerToken: String?, quantity: Int): PurchaseLaunchResult {
        val plan = plans().firstOrNull { it.productId == productId }
            ?: return PurchaseLaunchResult.Failure("Unknown simulated product $productId")
        if (quantity < 1) return PurchaseLaunchResult.Failure("Quantity must be at least 1")
        val q = if (plan.kind == "subscription") 1 else quantity
        val priceLine = if (plan.kind == "subscription") {
            activity.getString(R.string.demo_purchase_price_subscription, formatPrice(plan.priceMinor, plan.currency))
        } else {
            activity.getString(R.string.demo_purchase_price_trip_pass, formatPrice(plan.priceMinor, plan.currency), q, formatPrice(plan.priceMinor * q, plan.currency))
        }
        withContext(Dispatchers.Main) {
            AlertDialog.Builder(activity)
                .setTitle(R.string.demo_purchase_title)
                .setMessage(activity.getString(R.string.demo_purchase_message, plan.name, priceLine))
                .setPositiveButton(R.string.demo_purchase_confirm) { _, _ -> scope.launch { confirm(plan, q) } }
                .setNegativeButton(R.string.demo_purchase_cancel) { _, _ -> events.tryEmit(StorePurchaseEvent.Cancelled) }
                .setOnCancelListener { events.tryEmit(StorePurchaseEvent.Cancelled) }
                .show()
        }
        return PurchaseLaunchResult.Launched
    }

    /** Records the purchase in the simulated store and reports it like Play Billing would. */
    suspend fun confirm(plan: PlanRow, quantity: Int): StorePurchase {
        val purchase = withContext(Dispatchers.IO) { record(plan.productId, quantity) }
        events.emit(StorePurchaseEvent.Purchased(purchase))
        return purchase
    }

    /** Test and tooling entry point: the same store write that Confirm performs. */
    fun record(productId: String, quantity: Int): StorePurchase {
        ctx.ensureSeeded()
        val now = ctx.now()
        val row = StorePurchaseRow(
            purchaseToken = "demo-purchase-${UUID.randomUUID()}",
            productId = productId,
            quantity = quantity,
            orderId = "DEMO.${now}",
            purchaseTimeMillis = now,
            consumed = false,
            acknowledged = false,
        )
        synchronized(ctx.lock) { ctx.dao.upsertStorePurchase(row) }
        return row.toStorePurchase()
    }

    override suspend fun ownedPurchases(): StoreQueryResult = withContext(Dispatchers.IO) {
        ctx.ensureSeeded()
        val subscriptions = ctx.dao.allPlans().filter { it.kind == "subscription" }.map { it.productId }.toSet()
        StoreQueryResult.Purchases(
            ctx.dao.allStorePurchases()
                .filter { !it.purchaseToken.startsWith(SEED_TOKEN_PREFIX) && (it.productId in subscriptions || !it.consumed) }
                .map { it.toStorePurchase() },
        )
    }

    private fun product(plan: PlanRow) = StoreProduct(
        productId = plan.productId,
        title = "${plan.name} (simulated)",
        formattedPrice = formatPrice(plan.priceMinor, plan.currency),
        priceAmountMicros = plan.priceMinor * 10_000L,
        currencyCode = plan.currency,
        offerTokens = if (plan.kind == "subscription") listOf("demo-offer:${plan.productId}:${plan.basePlanId}") else emptyList(),
        isSubscription = plan.kind == "subscription",
    )

    private fun StorePurchaseRow.toStorePurchase() = StorePurchase(productId, purchaseToken, orderId, quantity, purchaseTimeMillis, acknowledged)

    companion object {
        const val SEED_TOKEN_PREFIX = "demo-purchase-seed-"

        /** Store-style price, e.g. "₹499.00" or "$5.00" (amounts are integer minor units). */
        fun formatPrice(minor: Long, currency: String): String {
            val locale = if (currency == "INR") Locale.Builder().setLanguage("en").setRegion("IN").build() else Locale.US
            val f = NumberFormat.getCurrencyInstance(locale)
            val c = Currency.getInstance(currency)
            f.currency = c
            f.minimumFractionDigits = c.defaultFractionDigits
            f.maximumFractionDigits = c.defaultFractionDigits
            val divisor = Math.pow(10.0, c.defaultFractionDigits.toDouble())
            return f.format(minor / divisor)
        }
    }
}
