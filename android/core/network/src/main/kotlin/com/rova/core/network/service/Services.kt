package com.rova.core.network.service

import okhttp3.MultipartBody
import okhttp3.RequestBody
import retrofit2.http.Multipart
import retrofit2.http.Part

import com.rova.core.network.dto.AlertCreateDto
import com.rova.core.network.dto.AlertSubscriptionDto
import com.rova.core.network.dto.ApplicationCreateDto
import com.rova.core.network.dto.ApplicationDto
import com.rova.core.network.dto.BoundaryDetailDto
import com.rova.core.network.dto.CommunityFootprintPageDto
import com.rova.core.network.dto.CommunityPresenceDto
import com.rova.core.network.dto.CommunitySortDto
import com.rova.core.network.dto.CommunitySummaryDto
import com.rova.core.network.dto.ConditionsResponseDto
import com.rova.core.network.dto.ConsentPurposeDto
import com.rova.core.network.dto.ConsentUpdateDto
import com.rova.core.network.dto.ContactInfoDto
import com.rova.core.network.dto.CreatorMeDto
import com.rova.core.network.dto.DataExportDto
import com.rova.core.network.dto.DeleteAccountRequestDto
import com.rova.core.network.dto.DeleteAccountResultDto
import com.rova.core.network.dto.DemoSignInRequestDto
import com.rova.core.network.dto.DestinationBoundaryDto
import com.rova.core.network.dto.DestinationDetailDto
import com.rova.core.network.dto.DestinationPageDto
import com.rova.core.network.dto.EntitlementsResponseDto
import com.rova.core.network.dto.EnvironmentInfoDto
import com.rova.core.network.dto.ExploreResponseDto
import com.rova.core.network.dto.FlagRequestDto
import com.rova.core.network.dto.FootprintCreateDto
import com.rova.core.network.dto.FootprintDto
import com.rova.core.network.dto.FootprintFlagRequestDto
import com.rova.core.network.dto.FootprintPageDto
import com.rova.core.network.dto.FootprintUpdateDto
import com.rova.core.network.dto.GeofenceCellResponseDto
import com.rova.core.network.dto.GoogleSignInRequestDto
import com.rova.core.network.dto.HeatmapResponseDto
import com.rova.core.network.dto.JwksDto
import com.rova.core.network.dto.LocalAwarenessCreateDto
import com.rova.core.network.dto.LocalAwarenessFeedDto
import com.rova.core.network.dto.LocalAwarenessItemDto
import com.rova.core.network.dto.LocalAwarenessVotesDto
import com.rova.core.network.dto.MapRegionDetailDto
import com.rova.core.network.dto.MarketDto
import com.rova.core.network.dto.MeDto
import com.rova.core.network.dto.MeUpdateDto
import com.rova.core.network.dto.MediaOutDto
import com.rova.core.network.dto.NotificationPageDto
import com.rova.core.network.dto.NotificationPrefsDto
import com.rova.core.network.dto.NotificationPrefsUpdateDto
import com.rova.core.network.dto.PackageManifestDto
import com.rova.core.network.dto.PlansResponseDto
import com.rova.core.network.dto.PredictionResponseDto
import com.rova.core.network.dto.PreferencesDto
import com.rova.core.network.dto.PreferencesUpdateDto
import com.rova.core.network.dto.PresenceEventInDto
import com.rova.core.network.dto.PresenceEventResultDto
import com.rova.core.network.dto.PushTokenInDto
import com.rova.core.network.dto.QuietNearbyResponseDto
import com.rova.core.network.dto.ReactionCountsDto
import com.rova.core.network.dto.ReactionKindDto
import com.rova.core.network.dto.ReferralAppliedDto
import com.rova.core.network.dto.ReferralApplyDto
import com.rova.core.network.dto.ReferralStatsDto
import com.rova.core.network.dto.RefreshRequestDto
import com.rova.core.network.dto.RegionPageDto
import com.rova.core.network.dto.RewardsDto
import com.rova.core.network.dto.SearchResponseDto
import com.rova.core.network.dto.SearchTypeDto
import com.rova.core.network.dto.SignInResponseDto
import com.rova.core.network.dto.SupportCreateDto
import com.rova.core.network.dto.SupportCreatedDto
import com.rova.core.network.dto.TerrainManifestResponseDto
import com.rova.core.network.dto.TokenPairDto
import com.rova.core.network.dto.TypicalWeekResponseDto
import com.rova.core.network.dto.VerifyPurchaseRequestDto
import com.rova.core.network.dto.VerifyPurchaseResponseDto
import com.rova.core.network.dto.VoteRequestDto
import com.rova.core.network.dto.WishlistEntryDto
import com.rova.core.network.dto.WishlistPageDto
import com.rova.core.network.http.Idempotent
import com.rova.core.network.http.RovaHeaders
import okhttp3.ResponseBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.HTTP
import retrofit2.http.Header
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path
import retrofit2.http.Query
import retrofit2.http.Tag
import retrofit2.http.Streaming

/*
 * Retrofit services for every app-facing operation of contracts/openapi.yaml 0.7.0 (every
 * `/api/v1` path except the internal, billing-webhook and ingest paths). Paths are absolute and
 * identical to the contract; the Retrofit base URL is the host root (ApiBaseUrl).
 * Function names are the contract operationIds. ContractConformanceTest checks methods, paths,
 * parameters and DTOs against the pinned YAML, and that no app-facing operation is missing.
 *
 * Every method returns Response<T>; call it through safeApiCall / safeApiCallNoContent.
 * Optional query parameters are nullable: null omits the parameter and the server default applies.
 */

/** `/auth/google`, `/auth/refresh`. Bound to the auth client: no bearer token, no authenticator. */
interface AuthService {
    @POST("/api/v1/auth/google")
    suspend fun signInWithGoogle(@Body body: GoogleSignInRequestDto): Response<SignInResponseDto>

    @POST("/api/v1/auth/refresh")
    suspend fun refreshSession(@Body body: RefreshRequestDto): Response<TokenPairDto>

    /** Demo backend only (0.3.0). A live backend refuses it; only the demo flavour calls it. */
    @POST("/api/v1/auth/demo")
    suspend fun signInDemo(@Body body: DemoSignInRequestDto): Response<SignInResponseDto>
}

/** GET /environment (public, 0.3.0): demo/live mode, simulated-data flag and demo accounts. */
interface EnvironmentService {
    @GET("/api/v1/environment")
    suspend fun getEnvironment(): Response<EnvironmentInfoDto>
}

/** Photo uploads for footprints and Local Awareness tips (0.3.0). */
interface MediaService {
    @Multipart
    @POST("/api/v1/media")
    suspend fun uploadPhoto(
        @Part file: MultipartBody.Part,
        @Part("purpose") purpose: RequestBody,
    ): Response<MediaOutDto>

    @GET("/api/v1/media/{media_id}")
    suspend fun getPhoto(@Path("media_id") mediaId: String): Response<ResponseBody>
}

/** `/auth/logout` needs the bearer token, so it lives on the API client. */
interface SessionService {
    @POST("/api/v1/auth/logout")
    suspend fun logout(): Response<Unit>
}

interface ProfileService {
    @GET("/api/v1/me/location-authorization")
    suspend fun getLocationAuthorization(): Response<com.rova.core.network.dto.LocationAuthorizationDto>

    @PUT("/api/v1/me/location-authorization")
    suspend fun setLocationAuthorization(
        @Body body: com.rova.core.network.dto.LocationAuthorizationUpdateDto,
        /** Set, with [bound], to send for one account only; otherwise the client adds the current token. */
        @Header("Authorization") authorization: String? = null,
        @Tag bound: com.rova.core.network.auth.AccountBound? = null,
    ): Response<com.rova.core.network.dto.LocationAuthorizationDto>

    @GET("/api/v1/me")
    suspend fun getMe(): Response<MeDto>

    @PATCH("/api/v1/me")
    suspend fun updateMe(@Body body: MeUpdateDto): Response<MeDto>

    @GET("/api/v1/me/preferences")
    suspend fun getPreferences(): Response<PreferencesDto>

    @PATCH("/api/v1/me/preferences")
    suspend fun updatePreferences(@Body body: PreferencesUpdateDto): Response<PreferencesDto>

    @PUT("/api/v1/me/consents/{purpose}")
    suspend fun setConsent(@Path("purpose") purpose: ConsentPurposeDto, @Body body: ConsentUpdateDto): Response<MeDto>

    @GET("/api/v1/me/export")
    suspend fun exportMyData(): Response<DataExportDto>

    @POST("/api/v1/me/delete")
    suspend fun deleteAccount(@Body body: DeleteAccountRequestDto): Response<DeleteAccountResultDto>
}

interface ExploreService {
    /** Location is never assumed: without lat/lon or place_id the sections come back empty. */
    @GET("/api/v1/explore")
    suspend fun getExplore(
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("place_id") placeId: String? = null,
        @Query("radius_m") radiusM: Int? = null,
        @Query("limit") limit: Int? = null,
    ): Response<ExploreResponseDto>

    /** ROVA Plus (403 plus_required otherwise). */
    @GET("/api/v1/explore/hidden-gems")
    suspend fun getHiddenGems(
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("radius_m") radiusM: Int? = null,
        @Query("limit") limit: Int? = null,
        @Query("cursor") cursor: String? = null,
    ): Response<DestinationPageDto>

    /**
     * Point mode needs [lat]/[lon]; viewport mode needs [bbox] (`min_lon,min_lat,max_lon,max_lat`, at most
     * 4 deg², no antimeridian crossing), which replaces the radius filter. Build [bbox] with `GeoBounds.toBboxQuery()`.
     */
    @GET("/api/v1/destinations")
    suspend fun listDestinations(
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("radius_m") radiusM: Int? = null,
        @Query("category") category: List<String>? = null,
        @Query("bbox") bbox: String? = null,
        @Query("limit") limit: Int? = null,
        @Query("cursor") cursor: String? = null,
    ): Response<DestinationPageDto>

    /**
     * Boundary geometry with classification and provenance (0.5.0). `simplified` (the server default) is for
     * mobile display; [toleranceM] is 0.5..1000 m. A `none` boundary returns `geometry: null`.
     */
    @GET("/api/v1/destinations/{destination_id}/boundary")
    suspend fun getDestinationBoundary(
        @Path("destination_id") destinationId: String,
        @Query("detail") detail: BoundaryDetailDto? = null,
        @Query("tolerance_m") toleranceM: Double? = null,
    ): Response<DestinationBoundaryDto>

    @GET("/api/v1/destinations/{destination_id}")
    suspend fun getDestination(@Path("destination_id") destinationId: String): Response<DestinationDetailDto>

    /** [q] is 2..80 characters. Coordinates only boost nearby results. */
    @GET("/api/v1/search")
    suspend fun search(
        @Query("q") q: String,
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("type") type: SearchTypeDto? = null,
        @Query("limit") limit: Int? = null,
        @Query("cursor") cursor: String? = null,
    ): Response<SearchResponseDto>
}

interface LocalAwarenessService {
    @GET("/api/v1/local-awareness")
    suspend fun getLocalAwareness(
        @Query("place_id") placeId: String? = null,
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("radius_m") radiusM: Int? = null,
        @Query("category") category: List<String>? = null,
        @Query("limit") limit: Int? = null,
        @Query("cursor") cursor: String? = null,
    ): Response<LocalAwarenessFeedDto>

    @Idempotent
    @POST("/api/v1/local-awareness")
    suspend fun createLocalAwarenessReport(
        @Body body: LocalAwarenessCreateDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<LocalAwarenessItemDto>

    @PUT("/api/v1/local-awareness/{report_id}/vote")
    suspend fun voteLocalAwareness(
        @Path("report_id") reportId: String,
        @Body body: VoteRequestDto,
    ): Response<LocalAwarenessVotesDto>

    @DELETE("/api/v1/local-awareness/{report_id}/vote")
    suspend fun unvoteLocalAwareness(@Path("report_id") reportId: String): Response<LocalAwarenessVotesDto>

    @POST("/api/v1/local-awareness/{report_id}/flags")
    suspend fun flagLocalAwareness(@Path("report_id") reportId: String, @Body body: FlagRequestDto): Response<Unit>

    @DELETE("/api/v1/local-awareness/{report_id}")
    suspend fun deleteLocalAwarenessReport(@Path("report_id") reportId: String): Response<Unit>
}

/** Public venue boundaries (contract 0.9.0). Bound to the token-free client: no `Authorization` header. */
interface GeofenceService {
    @GET("/api/v1/geofences")
    suspend fun getGeofenceCell(
        @Query("cell") cell: String,
        @Header("if-none-match") ifNoneMatch: String? = null,
    ): Response<GeofenceCellResponseDto>
}

interface CrowdService {
    /** Minimized venue presence event: no coordinates. */
    @POST("/api/v1/crowds/presence")
    suspend fun submitPresenceEvent(@Body body: PresenceEventInDto): Response<PresenceEventResultDto>

    @GET("/api/v1/crowds/presence")
    suspend fun getCommunityPresence(@Query("destination_id") destinationId: String): Response<CommunityPresenceDto>

    /** Up to 100 [destinationIds], or a [bbox] `min_lon,min_lat,max_lon,max_lat`. */
    @GET("/api/v1/crowds/conditions")
    suspend fun getCrowdConditions(
        @Query("destination_id") destinationIds: List<String>? = null,
        @Query("bbox") bbox: String? = null,
        /** `cache` (server default) or `demand`. */
        @Query("fetch") fetch: String? = null,
    ): Response<ConditionsResponseDto>

    @GET("/api/v1/crowds/typical-week")
    suspend fun getTypicalWeek(
        @Query("destination_id") destinationId: String,
        @Query("fetch") fetch: String? = null,
    ): Response<TypicalWeekResponseDto>

    @GET("/api/v1/crowds/heatmap")
    suspend fun getCrowdHeatmap(@Query("bbox") bbox: String): Response<HeatmapResponseDto>

    /** ROVA Plus. [day] is `today` (default) or `tomorrow`. */
    @GET("/api/v1/crowds/predictions")
    suspend fun getCrowdPredictions(
        @Query("destination_id") destinationId: String,
        @Query("day") day: String? = null,
    ): Response<PredictionResponseDto>

    @GET("/api/v1/quiet-nearby")
    suspend fun getQuietNearby(
        @Query("destination_id") destinationId: String? = null,
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("radius_m") radiusM: Int? = null,
        @Query("limit") limit: Int? = null,
        /** `cache` (server default) or `demand`. */
        @Query("fetch") fetch: String? = null,
    ): Response<QuietNearbyResponseDto>

    @GET("/api/v1/crowd-alerts")
    suspend fun listCrowdAlerts(): Response<List<AlertSubscriptionDto>>

    /** Requires the `crowd_alerts` consent. Creating an existing subscription updates it. */
    @POST("/api/v1/crowd-alerts")
    suspend fun createCrowdAlert(@Body body: AlertCreateDto): Response<AlertSubscriptionDto>

    @DELETE("/api/v1/crowd-alerts/{alert_id}")
    suspend fun deleteCrowdAlert(@Path("alert_id") alertId: String): Response<Unit>
}

interface MapsService {
    /** Neither parameter assumes the user's location. */
    @GET("/api/v1/maps/regions")
    suspend fun listMapRegions(
        @Query("q") q: String? = null,
        @Query("bbox") bbox: String? = null,
        @Query("limit") limit: Int? = null,
        @Query("cursor") cursor: String? = null,
    ): Response<RegionPageDto>

    @GET("/api/v1/maps/regions/{region_id}")
    suspend fun getMapRegion(@Path("region_id") regionId: String): Response<MapRegionDetailDto>

    @GET("/api/v1/maps/regions/{region_id}/manifest")
    suspend fun getMapRegionManifest(@Path("region_id") regionId: String): Response<PackageManifestDto>

    /** ROVA Plus: raster-dem PMTiles package manifest. */
    @GET("/api/v1/maps/terrain/manifest")
    suspend fun getTerrainManifest(@Query("region_id") regionId: String): Response<TerrainManifestResponseDto>

    /**
     * Signed, Range-capable file download (local storage backend). Manifest asset URLs may point
     * here or to object storage; Lane D's downloader usually requests `asset.url` directly with
     * the `@BaseOkHttpClient` client. [range] is e.g. `bytes=1048576-`.
     */
    @Streaming
    @GET("/api/v1/maps/files/{token}")
    suspend fun downloadMapFile(
        @Path("token") token: String,
        @Header(RovaHeaders.RANGE) range: String? = null,
    ): Response<ResponseBody>
}

interface WishlistService {
    /** With [since] (a previous `sync_token`), only changes are returned, including tombstones. */
    @GET("/api/v1/wishlist")
    suspend fun getWishlist(
        @Query("since") since: String? = null,
        @Query("limit") limit: Int? = null,
        @Query("cursor") cursor: String? = null,
    ): Response<WishlistPageDto>

    /** Idempotent save. */
    @PUT("/api/v1/wishlist/{destination_id}")
    suspend fun saveToWishlist(@Path("destination_id") destinationId: String): Response<WishlistEntryDto>

    /** Idempotent removal; leaves a sync tombstone. */
    @DELETE("/api/v1/wishlist/{destination_id}")
    suspend fun removeFromWishlist(@Path("destination_id") destinationId: String): Response<Unit>
}

interface FootprintsService {
    @Idempotent
    @POST("/api/v1/footprints")
    suspend fun createFootprint(
        @Body body: FootprintCreateDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<FootprintDto>

    @GET("/api/v1/footprints")
    suspend fun listMyFootprints(
        @Query("limit") limit: Int? = null,
        @Query("cursor") cursor: String? = null,
    ): Response<FootprintPageDto>

    @PATCH("/api/v1/footprints/{footprint_id}")
    suspend fun updateFootprint(
        @Path("footprint_id") footprintId: String,
        @Body body: FootprintUpdateDto,
    ): Response<FootprintDto>

    @DELETE("/api/v1/footprints/{footprint_id}")
    suspend fun deleteFootprint(@Path("footprint_id") footprintId: String): Response<Unit>

    @GET("/api/v1/footprints/community")
    suspend fun getCommunityFootprints(
        @Query("lat") lat: Double? = null,
        @Query("lon") lon: Double? = null,
        @Query("place_id") placeId: String? = null,
        @Query("destination_id") destinationId: String? = null,
        @Query("radius_m") radiusM: Int? = null,
        @Query("sort") sort: CommunitySortDto? = null,
        @Query("limit") limit: Int? = null,
        @Query("cursor") cursor: String? = null,
    ): Response<CommunityFootprintPageDto>

    @GET("/api/v1/footprints/community/summary")
    suspend fun getCommunityFootprintSummary(@Query("destination_id") destinationId: String): Response<CommunitySummaryDto>

    @POST("/api/v1/footprints/{footprint_id}/flags")
    suspend fun flagFootprint(
        @Path("footprint_id") footprintId: String,
        @Body body: FootprintFlagRequestDto,
    ): Response<Unit>

    @PUT("/api/v1/footprints/{footprint_id}/reactions/{kind}")
    suspend fun addFootprintReaction(
        @Path("footprint_id") footprintId: String,
        @Path("kind") kind: ReactionKindDto,
    ): Response<ReactionCountsDto>

    @DELETE("/api/v1/footprints/{footprint_id}/reactions/{kind}")
    suspend fun removeFootprintReaction(
        @Path("footprint_id") footprintId: String,
        @Path("kind") kind: ReactionKindDto,
    ): Response<ReactionCountsDto>
}

interface NotificationsService {
    @GET("/api/v1/notifications")
    suspend fun listNotifications(
        @Query("unread_only") unreadOnly: Boolean? = null,
        @Query("limit") limit: Int? = null,
        @Query("cursor") cursor: String? = null,
    ): Response<NotificationPageDto>

    @POST("/api/v1/notifications/{notification_id}/read")
    suspend fun markNotificationRead(@Path("notification_id") notificationId: String): Response<Unit>

    @POST("/api/v1/notifications/read-all")
    suspend fun markAllNotificationsRead(): Response<Unit>

    @GET("/api/v1/notifications/preferences")
    suspend fun getNotificationPreferences(): Response<NotificationPrefsDto>

    @PATCH("/api/v1/notifications/preferences")
    suspend fun updateNotificationPreferences(@Body body: NotificationPrefsUpdateDto): Response<NotificationPrefsDto>

    /** Binds the FCM token to the current session. */
    @PUT("/api/v1/devices/push-token")
    suspend fun registerPushToken(@Body body: PushTokenInDto): Response<Unit>

    @HTTP(method = "DELETE", path = "/api/v1/devices/push-token", hasBody = true)
    suspend fun unregisterPushToken(@Body body: PushTokenInDto): Response<Unit>
}

interface SupportService {
    @GET("/api/v1/support/contact")
    suspend fun getSupportContact(): Response<ContactInfoDto>

    @Idempotent
    @POST("/api/v1/support")
    suspend fun createSupportRequest(
        @Body body: SupportCreateDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<SupportCreatedDto>
}

interface BillingService {
    /** [market] comes from the Play Billing country; null lets the server decide. */
    @GET("/api/v1/plans")
    suspend fun listPlans(@Query("market") market: MarketDto? = null): Response<PlansResponseDto>

    @GET("/api/v1/entitlements")
    suspend fun getEntitlements(): Response<EntitlementsResponseDto>

    /** Public JWKS for verifying offline entitlement proofs. */
    @GET("/api/v1/entitlements/keys")
    suspend fun getEntitlementKeys(): Response<JwksDto>

    /** Server-side Play verification. Reuse the Idempotency-Key when retrying the same purchase. */
    @Idempotent
    @POST("/api/v1/billing/verify")
    suspend fun verifyPurchase(
        @Body body: VerifyPurchaseRequestDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<VerifyPurchaseResponseDto>
}

interface CreatorService {
    @GET("/api/v1/creators/rewards/catalogue")
    suspend fun getRewardCatalogue(): Response<com.rova.core.network.dto.RewardCatalogueDto>

    @POST("/api/v1/creators/rewards/orders")
    @Idempotent
    suspend fun redeemReward(
        @Header(RovaHeaders.IDEMPOTENCY_KEY) key: String,
        @Body order: com.rova.core.network.dto.RewardOrderDto,
    ): Response<com.rova.core.network.dto.RewardCatalogueDto>

    @GET("/api/v1/creators/me")
    suspend fun getCreatorMe(): Response<CreatorMeDto>

    @Idempotent
    @POST("/api/v1/creators/applications")
    suspend fun submitCreatorApplication(
        @Body body: ApplicationCreateDto,
        @Header(RovaHeaders.IDEMPOTENCY_KEY) idempotencyKey: String? = null,
    ): Response<ApplicationDto>

    @GET("/api/v1/creators/applications")
    suspend fun listMyCreatorApplications(): Response<List<ApplicationDto>>

    @POST("/api/v1/creators/applications/{application_id}/withdraw")
    suspend fun withdrawCreatorApplication(@Path("application_id") applicationId: String): Response<ApplicationDto>

    @POST("/api/v1/creators/referrals")
    suspend fun applyReferralCode(@Body body: ReferralApplyDto): Response<ReferralAppliedDto>

    @GET("/api/v1/creators/referrals")
    suspend fun getMyReferrals(
        @Query("limit") limit: Int? = null,
        @Query("cursor") cursor: String? = null,
    ): Response<ReferralStatsDto>

    @GET("/api/v1/creators/rewards")
    suspend fun getRewards(
        @Query("limit") limit: Int? = null,
        @Query("cursor") cursor: String? = null,
    ): Response<RewardsDto>
}

/** Every service interface, for conformance tests and diagnostics. */
object RovaApiServices {
    val ALL: List<Class<*>> = listOf(
        AuthService::class.java,
        SessionService::class.java,
        ProfileService::class.java,
        ExploreService::class.java,
        LocalAwarenessService::class.java,
        CrowdService::class.java,
        GeofenceService::class.java,
        MapsService::class.java,
        WishlistService::class.java,
        FootprintsService::class.java,
        NotificationsService::class.java,
        SupportService::class.java,
        BillingService::class.java,
        CreatorService::class.java,
        EnvironmentService::class.java,
        MediaService::class.java,
    )
}
