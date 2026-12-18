package com.rova.core.entitlements.di
import com.rova.core.common.dispatchers.ApplicationScope
import com.rova.core.database.cache.CacheStore
import com.rova.core.entitlements.AppForegroundSignal
import com.rova.core.entitlements.DefaultPlusGate
import com.rova.core.entitlements.EntitlementsCache
import com.rova.core.entitlements.EntitlementsSessionCleanup
import com.rova.core.entitlements.PlusGate
import com.rova.core.entitlements.ProcessLifecycleForegroundSignal
import com.rova.core.network.service.BillingService
import com.rova.core.session.SessionCleanup
import com.rova.core.session.SessionRepository
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import kotlinx.coroutines.CoroutineScope
import javax.inject.Singleton
/**
 * Binds [PlusGate] (ADR-A254) and contributes the entitlement-proof [SessionCleanup]. Identical
 * in DEMO and LIVE: in DEMO the demo backend answers `/entitlements` and `/entitlements/keys`.
 */
@Module
@InstallIn(SingletonComponent::class)
internal object EntitlementsModule {
    @Provides
    @Singleton
    fun provideEntitlementsCache(cacheStore: CacheStore): EntitlementsCache = EntitlementsCache(cacheStore)
    @Provides
    @Singleton
    fun providePlusGate(
        session: SessionRepository,
        billing: BillingService,
        cache: EntitlementsCache,
        @ApplicationScope scope: CoroutineScope,
    ): PlusGate = DefaultPlusGate(
        session = session,
        billing = billing,
        cache = cache,
        foreground = ProcessLifecycleForegroundSignal(),
        scope = scope,
    )
    @Provides
    @IntoSet
    fun provideEntitlementsCleanup(cache: EntitlementsCache): SessionCleanup = EntitlementsSessionCleanup(cache)
}
