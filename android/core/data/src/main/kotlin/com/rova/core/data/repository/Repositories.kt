package com.rova.core.data.repository

import com.rova.core.common.result.DataResult
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.AppNotification
import com.rova.core.model.CommunityFootprint
import com.rova.core.model.Coordinates
import com.rova.core.model.CreatorApplication
import com.rova.core.model.CreatorApplicationDraft
import com.rova.core.model.CreatorDashboard
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdHeatCell
import com.rova.core.model.CrowdLevel
import com.rova.core.model.CrowdPrediction
import com.rova.core.model.Destination
import com.rova.core.model.EntityId
import com.rova.core.model.ExploreFeed
import com.rova.core.model.Footprint
import com.rova.core.model.FootprintDraft
import com.rova.core.model.GeoBounds
import com.rova.core.model.HiddenGem
import com.rova.core.model.LocalAwarenessFeed
import com.rova.core.model.LocalAwarenessInsight
import com.rova.core.model.MapRegion
import com.rova.core.model.MapRegionManifest
import com.rova.core.model.NotificationPreferences
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.Page
import com.rova.core.model.Plan
import com.rova.core.model.PointsWallet
import com.rova.core.model.QuietNearbyResult
import com.rova.core.model.Referral
import com.rova.core.model.SearchResult
import com.rova.core.model.SupportRequest
import com.rova.core.model.TerrainManifest
import com.rova.core.model.UserPreferences
import com.rova.core.model.UserProfile
import com.rova.core.model.WishlistItem
import kotlinx.coroutines.flow.Flow
import java.time.Instant

/*
 * Published repository interfaces (Task 2). Feature lanes build UI/state/tests against these
 * immediately; Lane C provides the network/database-backed implementations in this module.
 * Endpoint mapping is documented in docs/android/API_CONSUMPTION.md.
 *
 * Conventions:
 *  - Functions return DataResult and never throw for expected failures.
 *  - Flows emit cached data first (when the feature supports caching), then refreshed data.
 *  - Nothing here fabricates content when the server has none: empty means empty.
 */

/** GET /explore */
interface ExploreRepository {
    suspend fun explore(area: AreaSelection): DataResult<ExploreFeed>
}

/** GET /search */
interface SearchRepository {
    suspend fun search(query: String, near: Coordinates?, cursor: String? = null): DataResult<Page<SearchResult>>
}

/** GET /destinations/{id} */
interface DestinationRepository {
    fun observeDestination(id: EntityId): Flow<DataResult<Destination>>
    suspend fun refresh(id: EntityId): DataResult<Destination>
}

/** /crowds/conditions, /crowds/predictions (Plus), /quiet-nearby, /crowd-alerts */
interface CrowdRepository {
    suspend fun conditions(destinationIds: List<EntityId>): DataResult<Map<EntityId, CrowdCondition>>
    suspend fun heatmap(bounds: GeoBounds): DataResult<List<CrowdHeatCell>>
    suspend fun quietNearby(area: AreaSelection, referenceDestinationId: EntityId? = null): DataResult<QuietNearbyResult>
    suspend fun predictions(destinationId: EntityId, from: Instant, to: Instant): DataResult<List<CrowdPrediction>>
    fun observeAlertSubscriptions(): Flow<DataResult<List<CrowdAlertSubscription>>>
    suspend fun subscribeAlert(destinationId: EntityId, threshold: CrowdLevel): DataResult<CrowdAlertSubscription>
    suspend fun unsubscribeAlert(subscriptionId: EntityId): DataResult<Unit>
}

/** GET /local-awareness */
interface LocalAwarenessRepository {
    suspend fun feed(
        area: AreaSelection,
        categoryIds: Set<String> = emptySet(),
        cursor: String? = null,
        manualRefresh: Boolean = false,
    ): DataResult<LocalAwarenessFeed>

    suspend fun insight(id: EntityId): DataResult<LocalAwarenessInsight>
}

/**
 * /footprints/community, /footprints. The points wallet path is not in the baseline list and
 * is a proposal pending Kiro Cloud (docs/android/CONTRACT_COORDINATION.md).
 */
interface FootprintRepository {
    suspend fun community(area: AreaSelection, cursor: String? = null): DataResult<Page<CommunityFootprint>>
    suspend fun communityFootprint(id: EntityId): DataResult<CommunityFootprint>
    suspend fun mine(cursor: String? = null): DataResult<Page<Footprint>>
    suspend fun create(draft: FootprintDraft): DataResult<Footprint>
    suspend fun wallet(): DataResult<PointsWallet>
}

/** /maps/regions, /maps/regions/{id}/manifest, /maps/terrain/manifest */
interface MapRegionRepository {
    suspend fun regions(query: String?, cursor: String? = null): DataResult<Page<MapRegion>>
    suspend fun region(id: EntityId): DataResult<MapRegion>
    suspend fun manifest(regionId: EntityId): DataResult<MapRegionManifest>
    suspend fun terrainManifest(): DataResult<TerrainManifest>
}

/** /wishlist (offline-tolerant: pending mutations queue when the contract allows) */
interface WishlistRepository {
    fun observeWishlist(): Flow<List<WishlistItem>>
    fun observeIsWishlisted(destinationId: EntityId): Flow<Boolean>
    suspend fun add(destinationId: EntityId): DataResult<Unit>
    suspend fun remove(destinationId: EntityId): DataResult<Unit>
    suspend fun sync(): DataResult<Unit>
}

/** /notifications, /notifications/preferences, /devices/push-token */
interface NotificationRepository {
    suspend fun inbox(cursor: String? = null): DataResult<Page<AppNotification>>
    fun observeUnreadCount(): Flow<Int>
    suspend fun markRead(id: EntityId): DataResult<Unit>
    suspend fun preferences(): DataResult<NotificationPreferences>
    suspend fun updatePreferences(preferences: NotificationPreferences): DataResult<NotificationPreferences>
    suspend fun registerPushToken(token: String, provider: String): DataResult<Unit>
}

/** /me, /me/preferences, /me/delete */
interface ProfileRepository {
    fun observeProfile(): Flow<UserProfile?>
    suspend fun refreshProfile(): DataResult<UserProfile>
    suspend fun updateDisplayName(name: String): DataResult<UserProfile>
    suspend fun updatePhoto(localUri: String?): DataResult<UserProfile>
    suspend fun syncPreferences(preferences: UserPreferences): DataResult<UserPreferences>
    suspend fun deleteAccount(): DataResult<Unit>
}

/**
 * Local-first user preferences (DataStore). Theme/appearance apply instantly and offline;
 * ProfileRepository syncs them to /me/preferences when signed in.
 */
interface UserPreferencesRepository {
    val preferences: Flow<UserPreferences>
    val onboarding: Flow<OnboardingProgress>
    val areaSelection: Flow<AreaSelection>
    suspend fun setVisualTheme(theme: com.rova.core.model.VisualTheme)
    suspend fun setAppearance(appearance: com.rova.core.model.Appearance)
    suspend fun setCrowdContributionConsent(granted: Boolean)
    suspend fun setManualArea(area: Area?)
    suspend fun markIntroCompleted()
    suspend fun markNameConfirmed()
    suspend fun markThemeChosen()
    suspend fun markPermissionsExplained()
    suspend fun resetIntro()
    suspend fun clearAll()
}

/** POST /support */
interface SupportRepository {
    suspend fun submit(request: SupportRequest): DataResult<Unit>
}

/** GET /plans (server catalog) */
interface PlansRepository {
    suspend fun plans(): DataResult<List<Plan>>
}

/**
 * Hidden Gems (Plus). The baseline endpoint list has no dedicated hidden-gems path; the
 * endpoint is a proposal pending Kiro Cloud (docs/android/CONTRACT_COORDINATION.md).
 * Server enforces entitlement; 403 maps to RovaError.Forbidden.
 */
interface HiddenGemsRepository {
    suspend fun hiddenGems(area: AreaSelection, cursor: String? = null): DataResult<Page<HiddenGem>>
    suspend fun hiddenGem(id: EntityId): DataResult<HiddenGem>
}

/** /creators/applications, /creators/me, /creators/referrals, /creators/rewards */
interface CreatorRepository {
    suspend fun myApplication(): DataResult<CreatorApplication?>
    suspend fun apply(draft: CreatorApplicationDraft): DataResult<CreatorApplication>
    suspend fun dashboard(): DataResult<CreatorDashboard>
    suspend fun referrals(cursor: String? = null): DataResult<Page<Referral>>
}
