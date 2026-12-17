@file:OptIn(ExperimentalSerializationApi::class)

package com.rova.core.demo.backend.wire

import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNamingStrategy
import kotlinx.serialization.json.JsonObject

/*
 * Response wire models of contracts/openapi.yaml 0.2.0, serialised in snake_case with every
 * nullable field written explicitly (contract: absent data is null, never omitted or 0).
 * Timestamps are UTC ISO 8601 strings. The conformance test validates every response against
 * the contract schemas. DEMO MODE ONLY.
 */

val DemoJson: Json = Json {
    encodeDefaults = true
    explicitNulls = true
    ignoreUnknownKeys = true
    namingStrategy = JsonNamingStrategy.SnakeCase
}

@Serializable data class FieldError(val field: String, val code: String, val message: String)

@Serializable data class ErrorResponse(val code: String, val message: String, val requestId: String, val fieldErrors: List<FieldError>?)

@Serializable data class Freshness(val generatedAt: String, val asOf: String?, val staleAfter: String?, val maxAgeSeconds: Int)

@Serializable data class GeoPoint(val lat: Double, val lon: Double)

@Serializable data class Availability(val status: String, val reason: String? = null)

// --- discovery ---------------------------------------------------------------------------------

@Serializable
data class Attribution(val sourceName: String, val licenseName: String, val licenseUrl: String?, val text: String, val sourceUrl: String?)

@Serializable
data class Photo(
    val id: String,
    val url: String,
    val thumbnailUrl: String?,
    val width: Int?,
    val height: Int?,
    val author: String,
    val attribution: Attribution,
)

@Serializable data class PlaceRef(val id: String, val name: String, val adminName: String?, val countryCode: String, val kind: String)

@Serializable
data class CrowdCondition(
    val destinationId: String,
    val status: String,
    val level: String?,
    val basis: String?,
    val estimatedVisitors: Int?,
    val confidence: String?,
    val reason: String?,
    val asOf: String?,
    val validUntil: String?,
)

@Serializable
data class DestinationSummary(
    val id: String,
    val name: String,
    val category: String,
    val categoryLabel: String,
    val location: GeoPoint,
    val place: PlaceRef?,
    val countryCode: String,
    val distanceM: Double?,
    val primaryPhoto: Photo?,
    val isHiddenGem: Boolean,
    val crowd: CrowdCondition?,
)

@Serializable data class WeeklyHours(val day: Int, val open: String, val close: String)

@Serializable
data class OpeningHours(
    val status: String,
    val timezone: String?,
    val weekly: List<WeeklyHours>,
    val openNow: Boolean?,
    val verifiedAt: String?,
    val sourceName: String?,
)

@Serializable data class Navigation(val destination: GeoPoint, val geoUri: String, val offlineRoutingAvailable: Boolean = false)

@Serializable
data class DestinationDetail(
    val id: String,
    val name: String,
    val category: String,
    val categoryLabel: String,
    val location: GeoPoint,
    val place: PlaceRef?,
    val countryCode: String,
    val distanceM: Double?,
    val primaryPhoto: Photo?,
    val isHiddenGem: Boolean,
    val crowd: CrowdCondition?,
    val description: String?,
    val descriptionAttribution: Attribution?,
    val photos: List<Photo>,
    val openingHours: OpeningHours,
    val provenance: Attribution,
    val related: List<DestinationSummary>,
    val navigation: Navigation,
    val inWishlist: Boolean?,
    val updatedAt: String,
)

@Serializable data class DestinationPage(val items: List<DestinationSummary>, val nextCursor: String?, val freshness: Freshness)

@Serializable
data class ExploreSection(val key: String, val title: String, val rankingBasis: String, val availability: Availability, val items: List<DestinationSummary>)

@Serializable
data class ExploreResponse(val origin: GeoPoint?, val place: PlaceRef?, val sections: List<ExploreSection>, val hiddenGems: String, val freshness: Freshness)

@Serializable
data class SearchResult(val type: String, val place: PlaceRef?, val destination: DestinationSummary?, val location: GeoPoint, val score: Double)

@Serializable data class SearchResponse(val query: String, val items: List<SearchResult>, val nextCursor: String?)

// --- profile / auth ----------------------------------------------------------------------------

@Serializable
data class Preferences(val travelTheme: String?, val appearance: String, val locale: String?, val distanceUnit: String, val updatedAt: String)

@Serializable data class Consent(val purpose: String, val granted: Boolean, val policyVersion: String?, val updatedAt: String?)

@Serializable
data class Me(
    val id: String,
    val displayName: String?,
    val email: String?,
    val setupRequired: Boolean,
    val onboardingCompletedAt: String?,
    val createdAt: String,
    val roles: List<String>,
    val isCreator: Boolean,
    val preferences: Preferences,
    val consents: List<Consent>,
)

@Serializable
data class SignInResponse(
    val tokenType: String = "Bearer",
    val accessToken: String,
    val accessExpiresAt: String,
    val refreshToken: String,
    val refreshExpiresAt: String,
    val isNewUser: Boolean,
    val user: Me,
)

@Serializable
data class TokenPair(
    val tokenType: String = "Bearer",
    val accessToken: String,
    val accessExpiresAt: String,
    val refreshToken: String,
    val refreshExpiresAt: String,
)

@Serializable data class DataExport(val generatedAt: String, val data: JsonObject)

@Serializable data class DeleteAccountResult(val deleted: Boolean = true, val subscriptionNotice: String?)

// --- Local Awareness ---------------------------------------------------------------------------

@Serializable data class LocalAwarenessCategory(val code: String, val label: String)

@Serializable data class LocalAwarenessAuthor(val displayName: String?)

@Serializable data class LocalAwarenessVotes(val up: Int, val down: Int, val myVote: Int?)

@Serializable
data class LocalAwarenessItem(
    val id: String,
    val category: String,
    val categoryLabel: String,
    val title: String,
    val body: String,
    val locationLabel: String,
    val location: GeoPoint,
    val place: PlaceRef?,
    val destinationId: String?,
    val photoUrl: String?,
    val author: LocalAwarenessAuthor,
    val locationVerified: Boolean,
    val votes: LocalAwarenessVotes,
    val createdAt: String,
    val validUntil: String,
    val isMine: Boolean,
)

@Serializable
data class LocalAwarenessFeed(
    val categories: List<LocalAwarenessCategory>,
    val items: List<LocalAwarenessItem>,
    val nextCursor: String?,
    val coverage: String = "community_reports",
    val freshness: Freshness,
)

// --- crowds ------------------------------------------------------------------------------------

@Serializable data class ObservationResult(val accepted: Int, val discarded: Int)

@Serializable data class ConditionsResponse(val items: List<CrowdCondition>, val freshness: Freshness)

@Serializable data class HeatCell(val destinationId: String, val location: GeoPoint, val level: String, val status: String, val confidence: String)

@Serializable data class HeatmapResponse(val cells: List<HeatCell>, val freshness: Freshness)

@Serializable data class PredictionWindow(val windowStart: String, val windowEnd: String, val level: String, val confidence: String)

@Serializable data class BestTime(val start: String, val end: String, val level: String)

@Serializable
data class PredictionResponse(
    val destinationId: String,
    val status: String,
    val reason: String?,
    val method: String?,
    val holdoutAccuracy: Double?,
    val windows: List<PredictionWindow>,
    val bestTime: BestTime?,
    val trainedAt: String?,
    val disclaimer: String,
)

@Serializable data class QuietReason(val code: String, val text: String)

@Serializable
data class QuietAlternative(
    val destinationId: String,
    val name: String,
    val category: String,
    val location: GeoPoint,
    val distanceM: Double,
    val distanceFromOriginM: Double?,
    val crowd: CrowdCondition,
    val verification: String,
    val reasons: List<QuietReason>,
    val score: Double,
    val primaryPhotoUrl: String?,
)

@Serializable
data class QuietNearbyResponse(
    val origin: GeoPoint,
    val originDestinationId: String?,
    val originCrowd: CrowdCondition?,
    val alternatives: List<QuietAlternative>,
    val availability: String,
    val freshness: Freshness,
)

@Serializable
data class AlertSubscription(
    val id: String,
    val destinationId: String,
    val destinationName: String,
    val triggerLevel: String,
    val createdAt: String,
    val lastNotifiedAt: String?,
)

// --- maps --------------------------------------------------------------------------------------

@Serializable data class BBox(val minLon: Double, val minLat: Double, val maxLon: Double, val maxLat: Double)

@Serializable
data class PackageSummary(
    val id: String,
    val kind: String,
    val version: Int,
    val sizeBytes: Long,
    val entitlement: String,
    val dataAsOf: String?,
    val publishedAt: String?,
)

@Serializable
data class MapRegion(
    val id: String,
    val slug: String,
    val name: String,
    val kind: String,
    val countryCode: String,
    val bounds: BBox,
    val boundaryQuality: String,
    val packages: List<PackageSummary>,
)

@Serializable
data class MapRegionDetail(
    val id: String,
    val slug: String,
    val name: String,
    val kind: String,
    val countryCode: String,
    val bounds: BBox,
    val boundaryQuality: String,
    val packages: List<PackageSummary>,
    val boundary: JsonObject?,
    val boundaryAttribution: String?,
)

@Serializable data class RegionPage(val items: List<MapRegion>, val nextCursor: String?)

@Serializable data class MapAttribution(val text: String, val licenseName: String, val licenseUrl: String?)

@Serializable
data class ManifestAsset(
    val role: String,
    val url: String,
    val urlExpiresAt: String,
    val sizeBytes: Long,
    val sha256: String,
    val contentType: String,
    val details: JsonObject,
)

@Serializable
data class OfflinePolicy(
    val worksOffline: Boolean = true,
    val requiresNetwork: Boolean = false,
    val entitlementCheck: String,
    val offlineRouting: Boolean = false,
)

@Serializable
data class PackageManifest(
    val manifestVersion: Int = 1,
    val region: MapRegion,
    val packageId: String,
    val kind: String,
    val version: Int,
    val format: String = "pmtiles",
    val formatVersion: Int,
    val tileType: String,
    val tileEncoding: String?,
    val minZoom: Int,
    val maxZoom: Int,
    val minClientSchema: Int,
    val totalSizeBytes: Long,
    val dataAsOf: String?,
    val entitlement: String,
    val attribution: MapAttribution,
    val assets: List<ManifestAsset>,
    val offlinePolicy: OfflinePolicy,
    val generatedAt: String,
)

@Serializable data class TerrainManifestResponse(val availability: String, val reason: String?, val manifest: PackageManifest?)

// --- wishlist / footprints ---------------------------------------------------------------------

@Serializable data class WishlistEntry(val destinationId: String, val saved: Boolean, val updatedAt: String, val destination: DestinationSummary?)

@Serializable data class WishlistPage(val items: List<WishlistEntry>, val nextCursor: String?, val syncToken: String)

@Serializable
data class Footprint(
    val id: String,
    val destination: DestinationSummary,
    val visitedAt: String,
    val locationVerified: Boolean,
    val visibility: String,
    val experienceTags: List<String>,
    val review: String?,
    val photoUrl: String?,
    val pointsAwarded: Int,
    val sameExperienceCount: Int,
    val helpfulCount: Int,
    val createdAt: String,
)

@Serializable data class FootprintPage(val items: List<Footprint>, val nextCursor: String?)

@Serializable
data class CommunityFootprint(
    val id: String,
    val destination: DestinationSummary,
    val experienceTags: List<String>,
    val review: String?,
    val photoUrl: String?,
    val verified: Boolean,
    val visitedOn: String,
    val sameExperienceCount: Int,
    val helpfulCount: Int,
    val myReactions: List<String>,
)

@Serializable data class CommunityFootprintPage(val items: List<CommunityFootprint>, val nextCursor: String?, val freshness: Freshness)

@Serializable data class TagCount(val tag: String, val count: Int)

@Serializable data class CommunitySummary(val destinationId: String, val footprintCount: Int?, val tags: List<TagCount>, val suppressed: Boolean)

@Serializable data class ReactionCounts(val sameExperienceCount: Int, val helpfulCount: Int, val myReactions: List<String>)

// --- notifications / support -------------------------------------------------------------------

@Serializable
data class NotificationOut(
    val id: String,
    val type: String,
    val title: String,
    val body: String,
    val deepLink: String?,
    val data: JsonObject,
    val createdAt: String,
    val readAt: String?,
)

@Serializable data class NotificationPage(val items: List<NotificationOut>, val nextCursor: String?, val unreadCount: Int)

@Serializable
data class NotificationPrefs(
    val pushEnabled: Boolean,
    val crowdAlerts: Boolean,
    val communityActivity: Boolean,
    val creatorUpdates: Boolean,
    val subscriptionUpdates: Boolean,
    val quietHoursStart: String?,
    val quietHoursEnd: String?,
    val timezone: String?,
)

@Serializable data class ContactInfo(val supportEmail: String?, val travelAgencyEmail: String?, val helpTopics: List<String>)

@Serializable data class SupportCreated(val id: String, val status: String = "open", val createdAt: String)

// --- subscriptions -----------------------------------------------------------------------------

@Serializable data class Money(val amountMinor: Long, val currency: String)

@Serializable data class ProviderProduct(val provider: String = "google_play", val productId: String, val basePlanId: String?)

@Serializable
data class PlanOut(
    val code: String,
    val name: String,
    val kind: String,
    val market: String,
    val price: Money,
    val billingPeriod: String?,
    val unit: String?,
    val minUnits: Int?,
    val maxUnits: Int?,
    val purchasable: Boolean,
    val unavailableReason: String?,
    val providerProducts: List<ProviderProduct>,
)

@Serializable data class PlansResponse(val market: String, val plans: List<PlanOut>, val billingAccountId: String?)

@Serializable
data class Features(
    val hiddenGems: Boolean,
    @SerialName("terrain_3d") val terrain3d: Boolean,
    val crowdPredictions: Boolean,
)

@Serializable
data class EntitlementOut(
    val id: String,
    val source: String,
    val status: String,
    val startsAt: String,
    val endsAt: String?,
    val autoRenewing: Boolean?,
    val planCode: String?,
)

@Serializable
data class EntitlementsResponse(
    val tier: String,
    val plusUntil: String?,
    val features: Features,
    val entitlements: List<EntitlementOut>,
    val offlineProof: String?,
    val offlineValidUntil: String?,
    val asOf: String,
)

@Serializable data class Jwk(val kty: String = "OKP", val crv: String = "Ed25519", val x: String, val kid: String, val alg: String = "EdDSA", val use: String = "sig")

@Serializable data class Jwks(val keys: List<Jwk>)

@Serializable data class VerifyPurchaseResponse(val result: String, val purchaseState: String, val entitlements: EntitlementsResponse)

// --- creators ----------------------------------------------------------------------------------

@Serializable
data class Application(
    val id: String,
    val status: String,
    val fullName: String,
    val instagramHandle: String?,
    val xHandle: String?,
    val audienceRange: String,
    val submittedAt: String,
    val reviewedAt: String?,
)

@Serializable data class CreatorProfile(val id: String, val referralCode: String, val status: String, val approvedAt: String, val plusIncluded: Boolean)

@Serializable
data class Programme(
    val capacity: Int,
    val activeCreators: Int,
    val isFull: Boolean,
    val termsVersion: String?,
    val termsUrl: String?,
    val tripThreshold: Int,
)

@Serializable data class CreatorMe(val applicationStatus: String, val application: Application?, val creator: CreatorProfile?, val programme: Programme)

@Serializable data class ReferralApplied(val status: String = "joined", val attributedAt: String)

@Serializable data class ReferralItem(val status: String, val attributedAt: String, val convertedAt: String?)

@Serializable
data class ReferralStats(
    val referralCode: String,
    val joined: Int,
    val subscribed: Int,
    val activePayingSubscribers: Int,
    val items: List<ReferralItem>,
    val nextCursor: String?,
)

@Serializable data class LedgerEntry(val id: Long, val delta: Int, val reason: String, val sourceType: String, val createdAt: String)

@Serializable
data class Eligibility(val reward: String, val status: String, val qualifiedAt: String, val activePayingSubscribersAtQualification: Int)

@Serializable
data class Rewards(
    val pointsBalance: Int,
    val recentEntries: List<LedgerEntry>,
    val nextCursor: String?,
    val isCreator: Boolean,
    val activePayingSubscribers: Int?,
    val tripThreshold: Int,
    val remainingToThreshold: Int?,
    val eligibility: Eligibility?,
    val note: String = "Rewards are reviewed manually. Nothing is booked or paid automatically.",
)
