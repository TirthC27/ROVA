package com.rova.core.demo.billing

import android.app.Activity
import android.app.AlertDialog
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.result.DataResult
import com.rova.core.data.repository.PlansRepository
import com.rova.core.demo.R
import com.rova.core.entitlements.BillingChannel
import com.rova.core.entitlements.PurchaseLaunchResult
import com.rova.core.entitlements.StoreProduct
import com.rova.core.entitlements.StorePurchase
import com.rova.core.entitlements.StorePurchaseEvent
import com.rova.core.entitlements.StoreQueryResult
import com.rova.core.model.Money
import com.rova.core.model.Plan
import com.rova.core.model.PlanCatalog
import com.rova.core.model.PlanKind
import com.rova.core.model.StoreProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.withContext
import java.security.SecureRandom
import java.text.NumberFormat
import java.util.Currency
import java.util.Locale
import javax.inject.Inject
import javax.inject.Singleton

/**
 * DEMO billing channel (kind SIMULATED). Products are the `demo` provider products of the server
 * catalogue (`GET /plans`). A purchase shows a dialog titled "Simulated purchase. No payment is
 * taken." Confirm emits a demo purchase token in the format Kiro Cloud's demo backend verifies
 * (docs/HANDOVER_KIRO_LOCAL.md §3):
 *
 *     demo:<billing_account_id>:<product_id>:<quantity>:<nonce>
 *
 * "Simulate declined payment" uses a nonce starting with `fail`, which the backend answers with
 * `422 purchase_not_found` (the approved "Payment unsuccessful" popup). This channel never grants
 * anything: only `POST /billing/verify` (provider `demo`) and then `GET /entitlements` do.
 */
@Singleton
class SimulatedBillingChannel @Inject constructor(
    private val plans: PlansRepository,
) : BillingChannel {
    override val kind: BillingChannelKind = BillingChannelKind.SIMULATED

    private val events = MutableSharedFlow<StorePurchaseEvent>(extraBufferCapacity = 16)
    override val purchaseEvents: Flow<StorePurchaseEvent> = events.asSharedFlow()
    private val random = SecureRandom()

    private suspend fun catalog(): PlanCatalog? = (plans.catalog() as? DataResult.Success)?.data

    override suspend fun queryProducts(productIds: List<String>): StoreQueryResult {
        val catalog = catalog() ?: return StoreQueryResult.Failure("Plans are unavailable")
        val products = productIds.mapNotNull { id ->
            catalog.plans.firstOrNull { plan -> plan.demoProductId() == id }?.let { product(it, id) }
        }
        return StoreQueryResult.Products(products)
    }

    override suspend fun launchPurchase(activity: Activity, productId: String, offerToken: String?, quantity: Int): PurchaseLaunchResult {
        val catalog = catalog() ?: return PurchaseLaunchResult.Failure("Plans are unavailable")
        val account = catalog.billingAccountId ?: return PurchaseLaunchResult.NotConfigured
        val plan = catalog.plans.firstOrNull { it.demoProductId() == productId }
            ?: return PurchaseLaunchResult.Failure("Unknown simulated product $productId")
        val q = if (plan.kind == PlanKind.TRIP_PASS) quantity else 1
        if (q < 1) return PurchaseLaunchResult.Failure("Quantity must be at least 1")
        val priceLine = priceLine(activity, plan, q)
        withContext(Dispatchers.Main) {
            AlertDialog.Builder(activity)
                .setTitle(R.string.demo_purchase_title)
                .setMessage(activity.getString(R.string.demo_purchase_message, plan.title, priceLine))
                .setPositiveButton(R.string.demo_purchase_confirm) { _, _ -> emit(account, productId, q, approved = true) }
                .setNeutralButton(R.string.demo_purchase_decline) { _, _ -> emit(account, productId, q, approved = false) }
                .setNegativeButton(R.string.demo_purchase_cancel) { _, _ -> events.tryEmit(StorePurchaseEvent.Cancelled) }
                .setOnCancelListener { events.tryEmit(StorePurchaseEvent.Cancelled) }
                .show()
        }
        return PurchaseLaunchResult.Launched
    }

    /** Restores come from server entitlements; the simulated store keeps no purchase history. */
    override suspend fun ownedPurchases(): StoreQueryResult = StoreQueryResult.Purchases(emptyList())

    private fun emit(account: String, productId: String, quantity: Int, approved: Boolean) {
        val token = purchaseToken(account, productId, quantity, nonce(if (approved) "ok" else "fail"))
        events.tryEmit(
            StorePurchaseEvent.Purchased(
                StorePurchase(
                    productId = productId,
                    purchaseToken = token,
                    orderId = null,
                    quantity = quantity,
                    purchaseTimeMillis = System.currentTimeMillis(),
                    isAcknowledged = false,
                ),
            ),
        )
    }

    private fun nonce(prefix: String): String {
        val alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
        return prefix + (1..20).map { alphabet[random.nextInt(alphabet.length)] }.joinToString("")
    }

    private fun product(plan: Plan, productId: String): StoreProduct? {
        val money = (if (plan.kind == PlanKind.TRIP_PASS) plan.pricePerDay else plan.price) ?: plan.price ?: return null
        return StoreProduct(
            productId = productId,
            title = plan.title,
            formattedPrice = formatPrice(money),
            priceAmountMicros = money.amountMinor * 10_000L,
            currencyCode = money.currency,
            offerTokens = emptyList(),
            isSubscription = plan.kind == PlanKind.MONTHLY,
        )
    }

    private fun priceLine(activity: Activity, plan: Plan, quantity: Int): String = when (plan.kind) {
        PlanKind.MONTHLY -> activity.getString(R.string.demo_purchase_price_subscription, plan.price?.let(::formatPrice).orEmpty())
        PlanKind.TRIP_PASS -> {
            val perDay = plan.pricePerDay ?: plan.price
            activity.getString(
                R.string.demo_purchase_price_trip_pass,
                perDay?.let(::formatPrice).orEmpty(),
                quantity,
                perDay?.let { formatPrice(it.copy(amountMinor = it.amountMinor * quantity)) }.orEmpty(),
            )
        }
    }

    companion object {
        /** `demo:<billing_account_id>:<product_id>:<quantity>:<nonce>` (nonce: 6-64 of [A-Za-z0-9_-]). */
        fun purchaseToken(billingAccountId: String, productId: String, quantity: Int, nonce: String): String {
            require(NONCE.matches(nonce)) { "nonce must be 6-64 characters of [A-Za-z0-9_-]" }
            return "demo:$billingAccountId:$productId:$quantity:$nonce"
        }

        private val NONCE = Regex("^[A-Za-z0-9_-]{6,64}$")

        /** Store-style price, e.g. "₹499.00" or "$5.00" (amounts are integer minor units). */
        fun formatPrice(money: Money): String {
            val locale = if (money.currency == "INR") Locale.Builder().setLanguage("en").setRegion("IN").build() else Locale.US
            val currency = Currency.getInstance(money.currency)
            val format = NumberFormat.getCurrencyInstance(locale).apply {
                this.currency = currency
                minimumFractionDigits = currency.defaultFractionDigits
                maximumFractionDigits = currency.defaultFractionDigits
            }
            return format.format(money.amountMinor / Math.pow(10.0, currency.defaultFractionDigits.toDouble()))
        }
    }
}

/** The `demo` provider product of a plan, if the server offers one. */
fun Plan.demoProductId(): String? = storeProducts.firstOrNull { it.provider == StoreProvider.DEMO }?.productId
