package com.rova.core.data.di

import com.rova.core.data.account.NetworkProfileRepository
import com.rova.core.data.account.NetworkSupportRepository
import com.rova.core.data.cache.DataClock
import com.rova.core.data.community.NetworkFootprintRepository
import com.rova.core.data.community.NetworkLocalAwarenessRepository
import com.rova.core.data.crowd.NetworkCrowdContributionRepository
import com.rova.core.data.crowd.NetworkCrowdRepository
import com.rova.core.data.discovery.NetworkDestinationRepository
import com.rova.core.data.discovery.NetworkExploreRepository
import com.rova.core.data.discovery.NetworkHiddenGemsRepository
import com.rova.core.data.discovery.NetworkSearchRepository
import com.rova.core.data.maps.ApiOfflineManifestSource
import com.rova.core.data.maps.NetworkMapRegionRepository
import com.rova.core.data.notifications.CachedNotificationRepository
import com.rova.core.data.plus.NetworkCreatorRepository
import com.rova.core.data.plus.NetworkPlansRepository
import com.rova.core.data.plus.NetworkPurchaseRepository
import com.rova.core.data.repository.CreatorRepository
import com.rova.core.data.repository.CrowdContributionRepository
import com.rova.core.data.repository.CrowdRepository
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.data.repository.ExploreRepository
import com.rova.core.data.repository.FootprintRepository
import com.rova.core.data.repository.HiddenGemsRepository
import com.rova.core.data.repository.LocalAwarenessRepository
import com.rova.core.data.repository.MapRegionRepository
import com.rova.core.data.repository.NotificationRepository
import com.rova.core.data.repository.PlansRepository
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.PurchaseRepository
import com.rova.core.data.repository.SearchRepository
import com.rova.core.data.repository.SupportRepository
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.data.sync.IdempotencyKeys
import com.rova.core.data.sync.SyncScheduler
import com.rova.core.data.sync.WorkManagerSyncScheduler
import com.rova.core.data.wishlist.OfflineFirstWishlistRepository
import com.rova.core.maps.manifest.OfflineManifestSource
import dagger.Binds
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

/** Repository implementations (Lane C-impl). The same bindings serve DEMO and LIVE (ADR-A013). */
@Module
@InstallIn(SingletonComponent::class)
internal abstract class RepositoryModule {
    @Binds abstract fun environment(impl: com.rova.core.data.account.NetworkEnvironmentRepository): com.rova.core.data.repository.EnvironmentRepository

    @Binds abstract fun explore(impl: NetworkExploreRepository): ExploreRepository

    @Binds abstract fun search(impl: NetworkSearchRepository): SearchRepository

    @Binds abstract fun destination(impl: NetworkDestinationRepository): DestinationRepository

    @Binds abstract fun crowd(impl: NetworkCrowdRepository): CrowdRepository

    @Binds abstract fun crowdContribution(impl: NetworkCrowdContributionRepository): CrowdContributionRepository

    @Binds abstract fun localAwareness(impl: NetworkLocalAwarenessRepository): LocalAwarenessRepository

    @Binds abstract fun footprint(impl: NetworkFootprintRepository): FootprintRepository

    @Binds abstract fun mapRegion(impl: NetworkMapRegionRepository): MapRegionRepository

    @Binds abstract fun wishlist(impl: OfflineFirstWishlistRepository): WishlistRepository

    @Binds abstract fun notification(impl: CachedNotificationRepository): NotificationRepository

    @Binds abstract fun profile(impl: NetworkProfileRepository): ProfileRepository

    @Binds abstract fun support(impl: NetworkSupportRepository): SupportRepository

    @Binds abstract fun plans(impl: NetworkPlansRepository): PlansRepository

    @Binds abstract fun purchase(impl: NetworkPurchaseRepository): PurchaseRepository

    @Binds abstract fun hiddenGems(impl: NetworkHiddenGemsRepository): HiddenGemsRepository

    @Binds abstract fun creator(impl: NetworkCreatorRepository): CreatorRepository

    /** Fills `:core:maps`' `@BindsOptionalOf OfflineManifestSource` (ADR-A278). */
    @Binds abstract fun offlineManifestSource(impl: ApiOfflineManifestSource): OfflineManifestSource

    @Binds abstract fun syncScheduler(impl: WorkManagerSyncScheduler): SyncScheduler

    @Binds abstract fun venuePresence(impl: com.rova.core.data.presence.VenuePresenceController): com.rova.core.data.presence.VenuePresence

    companion object {
        @Provides
        fun dataClock(): DataClock = DataClock.System

        @Provides
        fun idempotencyKeys(): IdempotencyKeys = IdempotencyKeys.Random
    }
}
