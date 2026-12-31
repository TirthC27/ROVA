package com.rova.core.data.repository

import com.rova.core.common.result.DataResult
import com.rova.core.data.cache.Sourced
import com.rova.core.model.AccountDeletion
import com.rova.core.model.AccountPreferences
import com.rova.core.model.AppNotification
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.CommunityBand
import com.rova.core.model.CommunityExperienceSummary
import com.rova.core.model.CommunityFootprint
import com.rova.core.model.CommunityFootprintSort
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.Coordinates
import com.rova.core.model.CreatorApplication
import com.rova.core.model.CreatorApplicationDraft
import com.rova.core.model.CreatorDashboard
import com.rova.core.model.CreatorOverview
import com.rova.core.model.CreatorRewards
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdFetch
import com.rova.core.model.CrowdForecast
import com.rova.core.model.CrowdHeatCell
import com.rova.core.model.CrowdLevel
import com.rova.core.model.DataExport
import com.rova.core.model.Destination
import com.rova.core.model.DestinationSummary
import com.rova.core.model.EntityId
import com.rova.core.model.ExploreFeed
import com.rova.core.model.Footprint
import com.rova.core.model.FootprintDraft
import com.rova.core.model.FootprintUpdate
import com.rova.core.model.GeoBounds
import com.rova.core.model.HiddenGem
import com.rova.core.model.LocalAwarenessCategoryCode
import com.rova.core.model.LocalAwarenessTip
import com.rova.core.model.LocalAwarenessTipDraft
import com.rova.core.model.LocalAwarenessTipFeed
import com.rova.core.model.MapRegion
import com.rova.core.model.MapRegionManifest
import com.rova.core.model.NotificationPreferences
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.Page
import com.rova.core.model.Photo
import com.rova.core.model.Plan
import com.rova.core.model.PlanCatalog
import com.rova.core.model.PlanMarket
import com.rova.core.model.PointsWallet
import com.rova.core.model.PredictionDay
import com.rova.core.model.PurchaseKind
import com.rova.core.model.PurchaseVerification
import com.rova.core.model.QuietNearbyResult
import com.rova.core.model.ReactionCounts
import com.rova.core.model.ReactionKind
import com.rova.core.model.ReferralAttribution
import com.rova.core.model.ReferralStats
import com.rova.core.model.SearchResult
import com.rova.core.model.SearchType
import com.rova.core.model.SupportContact
import com.rova.core.model.SupportRequest
import com.rova.core.model.SupportTicket
import com.rova.core.model.TerrainAvailability
import com.rova.core.model.TipFlagReason
import com.rova.core.model.TipVotes
import com.rova.core.model.UserPreferences
import com.rova.core.model.UserProfile
import com.rova.core.model.VoteValue
import com.rova.core.model.WishlistItem
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

/*
 * Published repository interfaces (Task 2, updated to canonical contract 0.2.0 by Lane C-contract).
 * Feature lanes build UI/state/tests against these; Lane C-data provides the network/database-backed
 * implementations. Endpoint mapping: docs/android/API_CONSUMPTION.md (Endpoint catalogue).
 * Interface changes: docs/android/CONTRACT_COORDINATION.md (Android interface changes).
 *
 * Conventions:
 *  - Functions return DataResult and never throw for expected failures.
 *  - Flows emit cached data first (when the feature supports caching), then refreshed data.
 *  - Nothing here fabricates content when the server has none: empty means empty.
 *  - AreaSelection.None never sends a request: the result is RovaError.Validation(code =
 *    "location_required") so the UI asks for a location instead of assuming one.
 *  - Mutations the contract marks idempotent take an `idempotencyKey`; pass the same key when a
 *    queued mutation is retried.
 */

/** When a cache-first read contacts the server. */
enum class RefreshPolicy {
    /** Show the saved copy and revalidate only once its server-given validity has passed. */
    IfStale,

    /** Pull to refresh, reconnect, retry: one network read, no saved-copy emission first. */
    Always,
}

/** GET /explore */
interface ExploreRepository {
    suspend fun explore(area: AreaSelection): DataResult<ExploreFeed>

    /**
     * Cache-first explore feed: the saved copy (or device-area memo entry) first when one exists,
     * then a network result only once its validity has passed ([RefreshPolicy.IfStale]); exactly one
     * network result with [RefreshPolicy.Always]. One or two emissions, then completes.
     */
    fun observeExplore(area: AreaSelection, refresh: RefreshPolicy = RefreshPolicy.IfStale): Flow<Sourced<ExploreFeed>> =
        flow { emit(Sourced(explore(area), fromCache = false, revalidateAt = null)) }
}

/** GET /search */
interface SearchRepository {
    suspend fun search(
        query: String,
        near: Coordinates?,
        cursor: String? = null,
        type: SearchType = SearchType.ALL,
    ): DataResult<Page<SearchResult>>
}

/** GET /destinations/{id}, GET /destinations (map pins and lists, nearest first) */
interface DestinationRepository {
    fun observeDestination(id: EntityId): Flow<DataResult<Destination>>
    suspend fun refresh(id: EntityId): DataResult<Destination>

    /**
     * The primary photo of a destination the app already has (cached detail or a loaded summary),
     * without a request; null when none is known. The caller applies the credit check.
     */
    suspend fun cachedPhoto(id: EntityId): Photo? = null

    /** GET /destinations. [categories] are server category codes. */
    suspend fun nearby(
        center: Coordinates,
        radiusMeters: Int? = null,
        categories: Set<String> = emptySet(),
        cursor: String? = null,
    ): DataResult<Page<DestinationSummary>>
}

/**
 * /crowds/conditions, /crowds/heatmap, /crowds/predictions (Plus), /quiet-nearby, /crowd-alerts.
 * Levels are relative to each place's own history. Destinations without evidence are
 * CrowdCondition.Unavailable, never low.
 */
interface CrowdRepository {
    /** Up to 100 ids. Every requested id is present in the result; missing ones are Unavailable. */
    suspend fun conditions(destinationIds: List<EntityId>): DataResult<Map<EntityId, CrowdCondition>>

    /** GET /crowds/conditions?bbox= */
    suspend fun conditionsIn(bounds: GeoBounds): DataResult<Map<EntityId, CrowdCondition>>
    suspend fun heatmap(bounds: GeoBounds): DataResult<List<CrowdHeatCell>>

    /** GET /quiet-nearby. Uses [referenceDestinationId] when given, otherwise the area's coordinates. */
    suspend fun quietNearby(area: AreaSelection, referenceDestinationId: EntityId?, fetch: CrowdFetch): DataResult<QuietNearbyResult>

    /**
     * `fetch=demand` for the one destination the user opened: the server may spend provider credits.
     * Every other read is cache-only.
     */
    suspend fun requestCondition(destinationId: EntityId): DataResult<CrowdCondition>

    /** Null when there is nothing to show (disabled, below threshold or unknown). */
    suspend fun communityPresence(destinationId: EntityId): DataResult<CommunityBand?>

    /** GET /crowds/predictions (Plus). 403 plus_required maps to RovaError.Forbidden. */
    suspend fun forecast(destinationId: EntityId, day: PredictionDay = PredictionDay.TODAY): DataResult<CrowdForecast>
    fun observeAlertSubscriptions(): Flow<DataResult<List<CrowdAlertSubscription>>>

    /** POST /crowd-alerts. [threshold] must be LOW or HIGH; other levels fail without a request. */
    suspend fun subscribeAlert(destinationId: EntityId, threshold: CrowdLevel): DataResult<CrowdAlertSubscription>
    suspend fun unsubscribeAlert(subscriptionId: EntityId): DataResult<Unit>
}

/** /local-awareness: community tips with votes and flags (ADR-B011). */
interface LocalAwarenessRepository {
    /** GET /local-awareness, newest first. An empty [categories] set means all categories. */
    suspend fun feed(
        area: AreaSelection,
        categories: Set<LocalAwarenessCategoryCode> = emptySet(),
        cursor: String? = null,
    ): DataResult<LocalAwarenessTipFeed>

    /**
     * Contract 0.2.0 has no single-tip read (CC-21). Implementations return the tip from the last
     * loaded feed pages, or RovaError.NotFound (for example a cold-start deep link).
     */
    suspend fun tip(id: EntityId): DataResult<LocalAwarenessTip>

    /** POST /local-awareness (needs `community_sharing` consent; 10 per day). */
    suspend fun post(draft: LocalAwarenessTipDraft, idempotencyKey: String? = null): DataResult<LocalAwarenessTip>

    /** PUT /local-awareness/{id}/vote */
    suspend fun vote(tipId: EntityId, value: VoteValue): DataResult<TipVotes>

    /** DELETE /local-awareness/{id}/vote */
    suspend fun removeVote(tipId: EntityId): DataResult<TipVotes>

    /** POST /local-awareness/{id}/flags */
    suspend fun flag(tipId: EntityId, reason: TipFlagReason): DataResult<Unit>

    /** DELETE /local-awareness/{id} (own tips only) */
    suspend fun delete(tipId: EntityId): DataResult<Unit>
}

/**
 * /footprints, /footprints/community, reactions. The points wallet comes from
 * GET /creators/rewards.
 */
interface FootprintRepository {
    /** GET /footprints/community */
    suspend fun community(
        area: AreaSelection,
        cursor: String? = null,
        sort: CommunityFootprintSort = CommunityFootprintSort.RECENT,
        destinationId: EntityId? = null,
    ): DataResult<Page<CommunityFootprint>>

    /**
     * Contract 0.2.0 has no single-footprint read (CC-22). Implementations return the item from
     * the last loaded community pages, or RovaError.NotFound.
     */
    suspend fun communityFootprint(id: EntityId): DataResult<CommunityFootprint>

    /** GET /footprints/community/summary */
    suspend fun communitySummary(destinationId: EntityId): DataResult<CommunityExperienceSummary>

    /** GET /footprints */
    suspend fun mine(cursor: String? = null): DataResult<Page<Footprint>>

    /** POST /footprints */
    suspend fun create(draft: FootprintDraft, idempotencyKey: String? = null): DataResult<Footprint>

    /** PATCH /footprints/{id} */
    suspend fun update(id: EntityId, update: FootprintUpdate): DataResult<Footprint>

    /** DELETE /footprints/{id}. Any point it earned is reversed. */
    suspend fun delete(id: EntityId): DataResult<Unit>

    /** PUT /footprints/{id}/reactions/{kind} */
    suspend fun react(id: EntityId, kind: ReactionKind): DataResult<ReactionCounts>

    /** DELETE /footprints/{id}/reactions/{kind} */
    suspend fun removeReaction(id: EntityId, kind: ReactionKind): DataResult<ReactionCounts>

    /** GET /creators/rewards (points balance and ledger) */
    suspend fun wallet(cursor: String? = null): DataResult<PointsWallet>
}

/** /maps/regions, /maps/regions/{id}, /maps/regions/{id}/manifest, /maps/terrain/manifest */
interface MapRegionRepository {
    suspend fun regions(query: String?, cursor: String? = null, bounds: GeoBounds? = null): DataResult<Page<MapRegion>>

    /** GET /maps/regions/{id}, including the simplified boundary for the selection preview. */
    suspend fun region(id: EntityId): DataResult<MapRegion>
    suspend fun manifest(regionId: EntityId): DataResult<MapRegionManifest>

    /** GET /maps/terrain/manifest?region_id= (Plus). */
    suspend fun terrainManifest(regionId: EntityId): DataResult<TerrainAvailability>
}

/**
 * /wishlist (offline-tolerant). PUT/DELETE /wishlist/{destination_id} are idempotent; sync uses
 * GET /wishlist?since=<sync_token> and applies tombstones (saved = false).
 */
interface WishlistRepository {
    fun observeWishlist(): Flow<List<WishlistItem>>
    fun observeIsWishlisted(destinationId: EntityId): Flow<Boolean>
    suspend fun add(destinationId: EntityId): DataResult<Unit>
    suspend fun remove(destinationId: EntityId): DataResult<Unit>
    suspend fun sync(): DataResult<Unit>
}

/** /notifications, /notifications/preferences, /devices/push-token */
interface NotificationRepository {
    suspend fun inbox(cursor: String? = null, unreadOnly: Boolean = false): DataResult<Page<AppNotification>>

    /** Contract `NotificationPage.unread_count` from the latest inbox response. */
    fun observeUnreadCount(): Flow<Int>
    suspend fun markRead(id: EntityId): DataResult<Unit>

    /** POST /notifications/read-all */
    suspend fun markAllRead(): DataResult<Unit>
    suspend fun preferences(): DataResult<NotificationPreferences>

    /** PATCH /notifications/preferences with every field (full desired state). */
    suspend fun updatePreferences(preferences: NotificationPreferences): DataResult<NotificationPreferences>

    /** PUT /devices/push-token. [provider] must be "fcm": the contract registers Android FCM tokens only. */
    suspend fun registerPushToken(token: String, provider: String): DataResult<Unit>

    /** DELETE /devices/push-token */
    suspend fun unregisterPushToken(token: String): DataResult<Unit>
}

/** /me, /me/preferences, /me/consents/{purpose}, /me/export, /me/delete */
interface ProfileRepository {
    fun observeProfile(): Flow<UserProfile?>
    suspend fun refreshProfile(): DataResult<UserProfile>
    suspend fun updateDisplayName(name: String): DataResult<UserProfile>

    /** PATCH /me {onboarding_completed: true} */
    suspend fun completeOnboarding(): DataResult<UserProfile>

    /**
     * Contract 0.2.0 has no profile photo upload (B-18). Implementations return
     * RovaError.NotConfigured("profile_photo_upload") without a request.
     */
    suspend fun updatePhoto(localUri: String?): DataResult<UserProfile>

    /** GET /me/preferences */
    suspend fun accountPreferences(): DataResult<AccountPreferences>

    /**
     * PATCH /me/preferences with travel_theme and appearance. [UserPreferences.crowdContributionConsent]
     * is NOT sent here: consents change only through [setConsent].
     */
    suspend fun syncPreferences(preferences: UserPreferences): DataResult<UserPreferences>

    /** PUT /me/consents/{purpose}. [policyVersion] is the version of the text the user was shown (B-13). */
    suspend fun setConsent(purpose: ConsentPurpose, granted: Boolean, policyVersion: String): DataResult<UserProfile>

    /** GET /me/export */
    suspend fun exportData(): DataResult<DataExport>

    /** POST /me/delete {"confirm": "DELETE"} */
    suspend fun deleteAccount(): DataResult<AccountDeletion>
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

/** POST /support, GET /support/contact */
interface SupportRepository {
    suspend fun submit(request: SupportRequest, idempotencyKey: String? = null): DataResult<SupportTicket>

    /** Owner-configured addresses; null addresses mean not configured (B-06). */
    suspend fun contact(): DataResult<SupportContact>
}

/** GET /plans (server catalog) */
interface PlansRepository {
    suspend fun plans(): DataResult<List<Plan>>

    /** [market] comes from the Play Billing country (IN or INTL); null lets the server decide. */
    suspend fun catalog(market: PlanMarket? = null): DataResult<PlanCatalog>
}

/**
 * POST /billing/verify. Verification is server-authoritative; only the returned entitlements unlock
 * Plus. Reuse [idempotencyKey] when retrying the same purchase token.
 */
interface PurchaseRepository {
    suspend fun verify(
        kind: PurchaseKind,
        productId: String,
        purchaseToken: String,
        idempotencyKey: String,
        provider: com.rova.core.model.StoreProvider = com.rova.core.model.StoreProvider.GOOGLE_PLAY,
    ): DataResult<PurchaseVerification>
}

/**
 * Hidden Gems (Plus): GET /explore/hidden-gems (lat/lon only, so a manual area needs a centre).
 * Server enforces entitlement; 403 plus_required maps to RovaError.Forbidden.
 */
interface HiddenGemsRepository {
    suspend fun hiddenGems(area: AreaSelection, cursor: String? = null): DataResult<Page<HiddenGem>>

    /** GET /destinations/{id}; NotFound when the destination is not a Hidden Gem. */
    suspend fun hiddenGem(id: EntityId): DataResult<HiddenGem>
}

/** /creators/me, /creators/applications, /creators/referrals, /creators/rewards */
interface CreatorRepository {
    /** The latest application from GET /creators/me, or null when the user never applied. */
    suspend fun myApplication(): DataResult<CreatorApplication?>

    /** POST /creators/applications (503 creator_terms_not_published until B-17). */
    suspend fun apply(draft: CreatorApplicationDraft, idempotencyKey: String? = null): DataResult<CreatorApplication>

    /** GET /creators/applications */
    suspend fun applications(): DataResult<List<CreatorApplication>>

    /** POST /creators/applications/{id}/withdraw */
    suspend fun withdraw(applicationId: EntityId): DataResult<CreatorApplication>

    /** GET /creators/me */
    suspend fun overview(): DataResult<CreatorOverview>
    suspend fun dashboard(): DataResult<CreatorDashboard>

    /** GET /creators/referrals (creators only; 403 not_a_creator otherwise). */
    suspend fun referrals(cursor: String? = null): DataResult<ReferralStats>

    /** GET /creators/rewards */
    suspend fun rewards(cursor: String? = null): DataResult<CreatorRewards>

    /** POST /creators/referrals: apply a creator's code once, before any paid purchase. */
    suspend fun applyReferralCode(code: String): DataResult<ReferralAttribution>
}

/**
 * `GET /environment` (contract 0.3.0): backend mode, simulated-data flag and demo test accounts.
 * The shell shows a persistent "DEMO · simulated data" label while `simulatedData` is true.
 */
interface EnvironmentRepository {
    val environment: kotlinx.coroutines.flow.StateFlow<com.rova.core.model.AppEnvironment?>
    suspend fun refresh(): DataResult<com.rova.core.model.AppEnvironment>
}
