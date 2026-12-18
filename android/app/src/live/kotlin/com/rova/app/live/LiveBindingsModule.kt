package com.rova.app.live

import android.app.Activity
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.entitlements.BillingChannel
import com.rova.core.entitlements.PurchaseLaunchResult
import com.rova.core.entitlements.StorePurchaseEvent
import com.rova.core.entitlements.StoreQueryResult
import com.rova.core.location.DeviceLocation
import com.rova.core.location.LocationProvider
import com.rova.core.session.GoogleIdTokenProvider
import com.rova.feature.auth.CredentialManagerGoogleIdTokenProvider
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emptyFlow
import javax.inject.Inject
import javax.inject.Singleton

/**
 * LIVE-only bindings (ADR-A013). The demo flavour binds the same interfaces in :core:demo.
 */
@Module
@InstallIn(SingletonComponent::class)
abstract class LiveBindingsModule {

    /** LIVE uses the device's foreground location only. */
    @Binds
    abstract fun locationProvider(@DeviceLocation impl: LocationProvider): LocationProvider

    /** Google Play Billing is not configured yet (B-02): every call reports NotConfigured. */
    @Binds
    abstract fun billingChannel(impl: LiveUnconfiguredBillingChannel): BillingChannel

    /** Credential Manager + Google ID (feature/auth). */
    @Binds
    abstract fun googleIdTokenProvider(impl: CredentialManagerGoogleIdTokenProvider): GoogleIdTokenProvider
}

/** Placeholder LIVE channel until Play Billing is configured (B-02). Never grants anything. */
@Singleton
class LiveUnconfiguredBillingChannel @Inject constructor() : BillingChannel {
    override val kind: BillingChannelKind = BillingChannelKind.NONE

    override suspend fun queryProducts(productIds: List<String>): StoreQueryResult = StoreQueryResult.NotConfigured

    override suspend fun launchPurchase(
        activity: Activity,
        productId: String,
        offerToken: String?,
        quantity: Int,
    ): PurchaseLaunchResult = PurchaseLaunchResult.NotConfigured

    override val purchaseEvents: Flow<StorePurchaseEvent> = emptyFlow()

    override suspend fun ownedPurchases(): StoreQueryResult = StoreQueryResult.NotConfigured
}
