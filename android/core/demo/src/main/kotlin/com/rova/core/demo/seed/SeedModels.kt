package com.rova.core.demo.seed

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

/*
 * Versioned seed files in assets/demo/seed/ (snake_case JSON). Times are relative to the
 * seeding moment ("days_ago" + local IST "time") so the dataset stays coherent whenever it is
 * seeded; seeding twice with the same clock produces identical databases.
 */

@Serializable
data class SeedManifest(
    val seedVersion: Int,
    val datasetLabel: String,
    val files: List<String>,
    val notes: String? = null,
)

@Serializable
data class PlacesFile(val seedVersion: Int, val places: List<SeedPlace>)

@Serializable
data class SeedPlace(
    val id: String,
    val name: String,
    val adminName: String?,
    val countryCode: String,
    val kind: String,
    val lat: Double,
    val lon: Double,
    val wikidataQid: String?,
)

@Serializable
data class DestinationsFile(val seedVersion: Int, val destinations: List<SeedDestination>)

@Serializable
data class SeedDestination(
    val id: String,
    val name: String,
    val category: String,
    val lat: Double,
    val lon: Double,
    val placeId: String?,
    val isHiddenGem: Boolean = false,
    val description: String,
    val popularity: Double,
    val crowdProfile: String,
    val crowdCoverage: String = "full",
    val geofenceRadiusM: Int,
    val source: SeedSource,
    val photos: List<SeedPhoto> = emptyList(),
)

/** `wikidata` (coordinates from P625 of [qid]) or `osm` (coordinates from [osmRef]). */
@Serializable
data class SeedSource(
    val kind: String,
    val qid: String? = null,
    val osmRef: String? = null,
    val note: String? = null,
)

/** A Wikimedia Commons file that is the item's P18 image, with its licence metadata. */
@Serializable
data class SeedPhoto(
    val id: String,
    val file: String,
    val url: String,
    val thumbnailUrl: String?,
    val width: Int,
    val height: Int,
    val author: String,
    val licenseName: String,
    val licenseUrl: String?,
    val sourcePageUrl: String,
)

@Serializable
data class AccountsFile(val seedVersion: Int, val policyVersion: String, val accounts: List<SeedAccount>)

@Serializable
data class SeedAccount(
    val accountKey: String,
    val userId: String,
    val displayName: String,
    val description: String,
    val email: String,
    val market: String,
    val isPlus: Boolean,
    val isCreator: Boolean,
    val createdDaysAgo: Int,
    val preferences: SeedPreferences,
    val consents: Map<String, Boolean>,
    val notificationPrefs: SeedNotificationPrefs,
    val wishlist: List<SeedWishlistItem> = emptyList(),
    val footprints: List<SeedFootprint> = emptyList(),
    val crowdAlerts: List<SeedAlert> = emptyList(),
    val notifications: List<SeedNotification> = emptyList(),
    val purchases: List<SeedPurchase> = emptyList(),
    val creatorApplications: List<SeedApplication> = emptyList(),
    val creator: SeedCreator? = null,
)

@Serializable
data class SeedPreferences(val travelTheme: String?, val appearance: String, val locale: String?, val distanceUnit: String)

@Serializable
data class SeedNotificationPrefs(
    val pushEnabled: Boolean,
    val crowdAlerts: Boolean,
    val communityActivity: Boolean,
    val creatorUpdates: Boolean,
    val subscriptionUpdates: Boolean,
    val quietHoursStart: String?,
    val quietHoursEnd: String?,
    val timezone: String?,
)

@Serializable
data class SeedWishlistItem(val destinationId: String, val daysAgo: Int, val removedDaysAgo: Int? = null)

@Serializable
data class SeedFootprint(
    val id: String,
    val destinationId: String,
    val daysAgo: Int,
    val time: String,
    val verified: Boolean,
    val visibility: String,
    /** visible | pending_review | rejected */
    val moderation: String,
    val tags: List<String>,
    val review: String?,
    val sameExperience: Int = 0,
    val helpful: Int = 0,
)

@Serializable
data class SeedAlert(val id: String, val destinationId: String, val triggerLevel: String, val daysAgo: Int, val lastNotifiedDaysAgo: Int? = null)

@Serializable
data class SeedNotification(
    val id: String,
    val type: String,
    val title: String,
    val body: String,
    val deepLink: String?,
    val data: JsonObject = JsonObject(emptyMap()),
    val daysAgo: Int,
    val time: String,
    val read: Boolean,
)

@Serializable
data class SeedPurchase(
    val id: String,
    val entitlementId: String,
    val token: String,
    val orderId: String,
    val productId: String,
    val planCode: String,
    val kind: String,
    val quantity: Int = 1,
    val daysAgo: Int,
    val time: String,
    val autoRenewing: Boolean?,
)

@Serializable
data class SeedApplication(
    val id: String,
    val status: String,
    val fullName: String,
    val contactEmail: String,
    val instagramHandle: String?,
    val xHandle: String?,
    val audienceRange: String,
    val submittedDaysAgo: Int,
    val reviewedDaysAgo: Int? = null,
)

@Serializable
data class SeedCreator(
    val id: String,
    val applicationId: String,
    val referralCode: String,
    val approvedDaysAgo: Int,
    val entitlementId: String,
)

@Serializable
data class CommunityFile(
    val seedVersion: Int,
    val contributors: List<SeedContributor>,
    val localAwareness: List<SeedTip>,
    val communityFootprints: List<SeedCommunityFootprint>,
    val saves: List<SeedSaves>,
)

@Serializable
data class SeedContributor(val userId: String, val displayName: String, val createdDaysAgo: Int)

@Serializable
data class SeedTip(
    val id: String,
    val author: String,
    val category: String,
    val title: String,
    val body: String,
    val locationLabel: String,
    val lat: Double,
    val lon: Double,
    val placeId: String? = null,
    val destinationId: String? = null,
    val daysAgo: Int,
    val time: String,
    val up: Int,
    val down: Int,
)

@Serializable
data class SeedCommunityFootprint(
    val id: String,
    val user: String,
    val destinationId: String,
    val daysAgo: Int,
    val time: String,
    val tags: List<String>,
    val review: String?,
    val sameExperience: Int = 0,
    val helpful: Int = 0,
)

@Serializable
data class SeedSaves(val user: String, val destinationIds: List<String>, val daysAgo: Int)

@Serializable
data class CreatorFile(val seedVersion: Int, val programme: SeedProgramme, val referrals: SeedReferralSpec)

@Serializable
data class SeedProgramme(val capacity: Int, val termsVersion: String?, val termsUrl: String?, val tripThreshold: Int)

/**
 * Generated referral history for the demo creator: anonymous synthetic referred users with
 * real rows (attributions, purchases, entitlements, ledger) so every number on the dashboard is
 * computed exactly like the backend computes it.
 */
@Serializable
data class SeedReferralSpec(
    val creatorAccount: String,
    val convertedActive: Int,
    val convertedLapsed: Int,
    val reversed: Int,
    val joinedPending: Int,
    val firstDaysAgo: Int,
    val planCode: String,
)

@Serializable
data class PlansFile(val seedVersion: Int, val plans: List<SeedPlan>)

@Serializable
data class SeedPlan(
    val code: String,
    val name: String,
    val kind: String,
    val market: String,
    val currency: String,
    val priceMinor: Long,
    val billingPeriod: String?,
    val unit: String?,
    val minUnits: Int?,
    val maxUnits: Int?,
    val sortOrder: Int,
    val productId: String,
    val basePlanId: String?,
)
