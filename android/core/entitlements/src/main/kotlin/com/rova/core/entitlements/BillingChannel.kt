package com.rova.core.entitlements

import android.app.Activity
import com.rova.core.common.config.BillingChannelKind
import kotlinx.coroutines.flow.Flow

/**
 * Store purchase channel. Environment-specific binding (ADR-A013):
 * - LIVE: Google Play Billing (feature/billing), bound in `app/src/live`.
 * - DEMO: clearly labelled simulated purchases (:core:demo). No money is ever taken.
 *
 * Every purchase is verified server-side through `POST /api/v1/billing/verify` and only the
 * server's entitlement response unlocks Plus (PlusGate). A channel never grants entitlements.
 * Lane I owns the full design (Task 29) and may extend these types.
 */
interface BillingChannel {
    val kind: BillingChannelKind

    /** Store-localized product details for server-catalog product IDs. */
    suspend fun queryProducts(productIds: List<String>): StoreQueryResult

    /** Launches the store purchase UI. [quantity] > 1 only for multi-quantity products (Trip Pass days). */
    suspend fun launchPurchase(activity: Activity, productId: String, offerToken: String?, quantity: Int): PurchaseLaunchResult

    /** Purchase updates from the store (completed, pending, cancelled, failed). */
    val purchaseEvents: Flow<StorePurchaseEvent>

    /** Purchases the store still reports as owned (restore). */
    suspend fun ownedPurchases(): StoreQueryResult
}

data class StoreProduct(
    val productId: String,
    val title: String,
    /** Store-formatted price, shown verbatim. */
    val formattedPrice: String,
    val priceAmountMicros: Long,
    val currencyCode: String,
    val offerTokens: List<String>,
    val isSubscription: Boolean,
)

data class StorePurchase(
    val productId: String,
    val purchaseToken: String,
    val orderId: String?,
    val quantity: Int,
    val purchaseTimeMillis: Long,
    val isAcknowledged: Boolean,
)

sealed interface StoreQueryResult {
    data class Products(val products: List<StoreProduct>) : StoreQueryResult

    data class Purchases(val purchases: List<StorePurchase>) : StoreQueryResult

    data object NotConfigured : StoreQueryResult

    data class Failure(val message: String?) : StoreQueryResult
}

sealed interface PurchaseLaunchResult {
    data object Launched : PurchaseLaunchResult

    data object NotConfigured : PurchaseLaunchResult

    data class Failure(val message: String?) : PurchaseLaunchResult
}

sealed interface StorePurchaseEvent {
    data class Purchased(val purchase: StorePurchase) : StorePurchaseEvent

    data class Pending(val productId: String) : StorePurchaseEvent

    data object Cancelled : StorePurchaseEvent

    data class Failed(val message: String?) : StorePurchaseEvent
}
