package com.rova.core.network.service

import com.rova.core.network.dto.AccountDeletionDto
import com.rova.core.network.dto.CommunityFootprintDto
import com.rova.core.network.dto.CommunityFootprintPageDto
import com.rova.core.network.dto.CreatorApplicationDto
import com.rova.core.network.dto.CreatorApplicationRequestDto
import com.rova.core.network.dto.CreatorMeDto
import com.rova.core.network.dto.CreatorRewardsDto
import com.rova.core.network.dto.CrowdAlertCreateRequestDto
import com.rova.core.network.dto.CrowdAlertSubscriptionDto
import com.rova.core.network.dto.CrowdAlertSubscriptionPageDto
import com.rova.core.network.dto.CrowdConditionsDto
import com.rova.core.network.dto.CrowdObservationBatchDto
import com.rova.core.network.dto.CrowdObservationReceiptDto
import com.rova.core.network.dto.CrowdPredictionsDto
import com.rova.core.network.dto.DestinationDto
import com.rova.core.network.dto.EntitlementsDto
import com.rova.core.network.dto.ExploreFeedDto
import com.rova.core.network.dto.FootprintCreateRequestDto
import com.rova.core.network.dto.FootprintDto
import com.rova.core.network.dto.FootprintPageDto
import com.rova.core.network.dto.GoogleSignInRequestDto
import com.rova.core.network.dto.HiddenGemDto
import com.rova.core.network.dto.HiddenGemPageDto
import com.rova.core.network.dto.LocalAwarenessFeedDto
import com.rova.core.network.dto.LocalAwarenessItemDto
import com.rova.core.network.dto.LogoutRequestDto
import com.rova.core.network.dto.MapRegionDto
import com.rova.core.network.dto.MapRegionManifestDto
import com.rova.core.network.dto.MapRegionPageDto
import com.rova.core.network.dto.NotificationPageDto
import com.rova.core.network.dto.NotificationPreferencesDto
import com.rova.core.network.dto.PlanCatalogDto
import com.rova.core.network.dto.PointsWalletDto
import com.rova.core.network.dto.ProfileUpdateRequestDto
import com.rova.core.network.dto.PurchaseVerificationRequestDto
import com.rova.core.network.dto.PushTokenRegistrationDto
import com.rova.core.network.dto.QuietNearbyResultDto
import com.rova.core.network.dto.RefreshRequestDto
import com.rova.core.network.dto.ReferralPageDto
import com.rova.core.network.dto.SearchResultPageDto
import com.rova.core.network.dto.SessionTokensDto
import com.rova.core.network.dto.SupportRequestDto
import com.rova.core.network.dto.SupportTicketDto
import com.rova.core.network.dto.TerrainManifestDto
import com.rova.core.network.dto.UserPreferencesDto
import com.rova.core.network.dto.UserProfileDto
import com.rova.core.network.dto.WishlistAddRequestDto
import com.rova.core.network.dto.WishlistItemDto
import com.rova.core.network.dto.WishlistPageDto
import com.rova.core.network.http.RovaHeaders
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path
import retrofit2.http.Query

/*
 * Retrofit services, one per contract endpoint group. Paths are relative to `{base}/api/v1/`.
 * Every function returns Response<T>; wrap calls in safeApiCall / safeApiCallNoContent.
 *
 * Mutations take an `Idempotency-Key` argument. Pass the same key when retrying one logical
 * mutation (for example from a pending-mutation queue); pass null and IdempotencyKeyInterceptor
 * generates one that OkHttp's own retries reuse.
 *
 * Location parameters: pass coordinates from AreaQuery (rounded) or an area ID, never both.
 * Only public, authenticated and plus operations plus the consent-gated ingestion endpoint
 * are implemented; server-to-server webhooks and internal-admin endpoints are not.
 */

/**
 * `/auth/...`. Bound to the dedicated auth OkHttp client (no auth interceptor, no authenticator,
 * own dispatcher), so `:core:session` can refresh tokens while API calls wait in the authenticator.
 */
interface AuthService {
    @POST("auth/google")
    suspend fun signInWithGoogle(
        @Body body: GoogleSignInRequestDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<SessionTokensDto>

    @POST("auth/refresh")
    suspend fun refresh(
        @Body body: RefreshRequestDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<SessionTokensDto>

    /** [authorization] is `RovaHeaders.bearer(accessToken)`; the auth client does not add it. */
    @POST("auth/logout")
    suspend fun logout(
        @Header(RovaHeaders.AUTHORIZATION) authorization: String,
        @Body body: LogoutRequestDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<Unit>
}

/** `/me`, `/me/preferences`, `/me/delete`, `/me/points` (proposal CC-02). */
interface MeService {
    @GET("me")
    suspend fun me(): Response<UserProfileDto>

    @PATCH("me")
    suspend fun updateMe(
        @Body body: ProfileUpdateRequestDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<UserProfileDto>

    @GET("me/preferences")
    suspend fun preferences(): Response<UserPreferencesDto>

    @PUT("me/preferences")
    suspend fun updatePreferences(
        @Body body: UserPreferencesDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<UserPreferencesDto>

    @POST("me/delete")
    suspend fun deleteAccount(
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<AccountDeletionDto>

    @GET("me/points")
    suspend fun pointsWallet(): Response<PointsWalletDto>
}

/** `/explore`, `/search`, `/destinations/{id}`. */
interface DiscoveryService {
    @GET("explore")
    suspend fun explore(
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("area_id") areaId: String? = null,
    ): Response<ExploreFeedDto>

    @GET("search")
    suspend fun search(
        @Query("q") query: String,
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("cursor") cursor: String? = null,
        @Query("limit") limit: Int? = null,
    ): Response<SearchResultPageDto>

    @GET("destinations/{id}")
    suspend fun destination(@Path("id") id: String): Response<DestinationDto>
}

/** `/hidden-gems` (ROVA Plus, proposal CC-01). */
interface HiddenGemsService {
    @GET("hidden-gems")
    suspend fun hiddenGems(
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("area_id") areaId: String? = null,
        @Query("cursor") cursor: String? = null,
        @Query("limit") limit: Int? = null,
    ): Response<HiddenGemPageDto>

    @GET("hidden-gems/{id}")
    suspend fun hiddenGem(@Path("id") id: String): Response<HiddenGemDto>
}

/** `/local-awareness` (quota fields and `refresh`: proposal CC-03). */
interface LocalAwarenessService {
    @GET("local-awareness")
    suspend fun feed(
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("area_id") areaId: String? = null,
        @Query("category_ids") categoryIds: List<String>? = null,
        @Query("refresh") refresh: Boolean? = null,
        @Query("cursor") cursor: String? = null,
        @Query("limit") limit: Int? = null,
    ): Response<LocalAwarenessFeedDto>

    @GET("local-awareness/{id}")
    suspend fun item(@Path("id") id: String): Response<LocalAwarenessItemDto>
}

/** `/footprints/community`, `/footprints`. */
interface FootprintsService {
    @GET("footprints/community")
    suspend fun community(
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("area_id") areaId: String? = null,
        @Query("cursor") cursor: String? = null,
        @Query("limit") limit: Int? = null,
    ): Response<CommunityFootprintPageDto>

    @GET("footprints/community/{id}")
    suspend fun communityFootprint(@Path("id") id: String): Response<CommunityFootprintDto>

    @GET("footprints")
    suspend fun mine(
        @Query("cursor") cursor: String? = null,
        @Query("limit") limit: Int? = null,
    ): Response<FootprintPageDto>

    @POST("footprints")
    suspend fun create(
        @Body body: FootprintCreateRequestDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<FootprintDto>
}

/** `/crowds/conditions`, `/crowds/predictions` (Plus), `/quiet-nearby`, `/crowd-alerts`. */
interface CrowdService {
    @GET("crowds/conditions")
    suspend fun conditions(
        @Query("destination_ids") destinationIds: List<String>? = null,
        @Query("bbox") bbox: String? = null,
    ): Response<CrowdConditionsDto>

    @GET("crowds/predictions")
    suspend fun predictions(
        @Query("destination_id") destinationId: String,
        @Query("from") from: String,
        @Query("to") to: String,
    ): Response<CrowdPredictionsDto>

    @GET("quiet-nearby")
    suspend fun quietNearby(
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("area_id") areaId: String? = null,
        @Query("reference_destination_id") referenceDestinationId: String? = null,
    ): Response<QuietNearbyResultDto>

    @GET("crowd-alerts")
    suspend fun alerts(
        @Query("cursor") cursor: String? = null,
        @Query("limit") limit: Int? = null,
    ): Response<CrowdAlertSubscriptionPageDto>

    @POST("crowd-alerts")
    suspend fun createAlert(
        @Body body: CrowdAlertCreateRequestDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<CrowdAlertSubscriptionDto>

    @DELETE("crowd-alerts/{id}")
    suspend fun deleteAlert(
        @Path("id") id: String,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<Unit>
}

/**
 * `/crowds/observations` (ingestion). Use it only through CrowdContributionClient, which
 * refuses to send anything without recorded consent.
 */
interface CrowdObservationService {
    @POST("crowds/observations")
    suspend fun submit(
        @Body body: CrowdObservationBatchDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<CrowdObservationReceiptDto>
}

/** `/maps/regions`, `/maps/regions/{id}/manifest`, `/maps/terrain/manifest` (Plus). */
interface MapsService {
    @GET("maps/regions")
    suspend fun regions(
        @Query("q") query: String? = null,
        @Query("cursor") cursor: String? = null,
        @Query("limit") limit: Int? = null,
    ): Response<MapRegionPageDto>

    @GET("maps/regions/{id}")
    suspend fun region(@Path("id") id: String): Response<MapRegionDto>

    @GET("maps/regions/{id}/manifest")
    suspend fun regionManifest(@Path("id") id: String): Response<MapRegionManifestDto>

    @GET("maps/terrain/manifest")
    suspend fun terrainManifest(): Response<TerrainManifestDto>
}

/** `/wishlist`. */
interface WishlistService {
    @GET("wishlist")
    suspend fun wishlist(
        @Query("cursor") cursor: String? = null,
        @Query("limit") limit: Int? = null,
    ): Response<WishlistPageDto>

    @POST("wishlist")
    suspend fun add(
        @Body body: WishlistAddRequestDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<WishlistItemDto>

    @DELETE("wishlist/{destination_id}")
    suspend fun remove(
        @Path("destination_id") destinationId: String,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<Unit>
}

/** `/notifications`, `/notifications/preferences`, `/devices/push-token`. */
interface NotificationsService {
    @GET("notifications")
    suspend fun inbox(
        @Query("cursor") cursor: String? = null,
        @Query("limit") limit: Int? = null,
    ): Response<NotificationPageDto>

    /** Proposal CC-07. */
    @POST("notifications/{id}/read")
    suspend fun markRead(
        @Path("id") id: String,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<Unit>

    @GET("notifications/preferences")
    suspend fun preferences(): Response<NotificationPreferencesDto>

    @PUT("notifications/preferences")
    suspend fun updatePreferences(
        @Body body: NotificationPreferencesDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<NotificationPreferencesDto>

    @POST("devices/push-token")
    suspend fun registerPushToken(
        @Body body: PushTokenRegistrationDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<Unit>
}

/** `/support`. */
interface SupportService {
    @POST("support")
    suspend fun submit(
        @Body body: SupportRequestDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<SupportTicketDto>
}

/** `/plans`, `/entitlements`, `/billing/verify`. Webhooks are server-to-server and not here. */
interface BillingService {
    @GET("plans")
    suspend fun plans(@Query("market") market: String? = null): Response<PlanCatalogDto>

    @GET("entitlements")
    suspend fun entitlements(): Response<EntitlementsDto>

    @POST("billing/verify")
    suspend fun verifyPurchase(
        @Body body: PurchaseVerificationRequestDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<EntitlementsDto>
}

/** `/creators/applications`, `/creators/me`, `/creators/referrals`, `/creators/rewards`. */
interface CreatorService {
    @POST("creators/applications")
    suspend fun apply(
        @Body body: CreatorApplicationRequestDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<CreatorApplicationDto>

    @GET("creators/me")
    suspend fun me(): Response<CreatorMeDto>

    @GET("creators/referrals")
    suspend fun referrals(
        @Query("cursor") cursor: String? = null,
        @Query("limit") limit: Int? = null,
    ): Response<ReferralPageDto>

    @GET("creators/rewards")
    suspend fun rewards(): Response<CreatorRewardsDto>
}

/** Every service interface, for DI and the contract conformance test. */
val ROVA_API_SERVICES: List<Class<*>> = listOf(
    AuthService::class.java,
    MeService::class.java,
    DiscoveryService::class.java,
    HiddenGemsService::class.java,
    LocalAwarenessService::class.java,
    FootprintsService::class.java,
    CrowdService::class.java,
    CrowdObservationService::class.java,
    MapsService::class.java,
    WishlistService::class.java,
    NotificationsService::class.java,
    SupportService::class.java,
    BillingService::class.java,
    CreatorService::class.java,
)
