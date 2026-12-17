package com.rova.core.demo.data

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

/*
 * Tables of the separate demo backend database `rova-demo-backend.db` (ADR-A013, ADR-A402).
 * They mirror the backend's server-side state closely enough to answer the canonical contract.
 * All times are epoch milliseconds (UTC). DEMO MODE ONLY.
 */

@Entity(tableName = "meta")
data class MetaRow(@PrimaryKey val key: String, val value: String)

@Entity(tableName = "users", indices = [Index(value = ["accountKey"], unique = true)])
data class UserRow(
    @PrimaryKey val id: String,
    /** Demo test account id used for sign-in; null for synthetic community users. */
    val accountKey: String?,
    val displayName: String?,
    val email: String?,
    /** Play Billing market: IN or INTL. */
    val market: String,
    val createdAt: Long,
    val onboardingCompletedAt: Long?,
    val synthetic: Boolean,
)

@Entity(tableName = "preferences")
data class PreferencesRow(
    @PrimaryKey val userId: String,
    val travelTheme: String?,
    val appearance: String,
    val locale: String?,
    val distanceUnit: String,
    val updatedAt: Long,
)

@Entity(tableName = "consents", primaryKeys = ["userId", "purpose"])
data class ConsentRow(
    val userId: String,
    val purpose: String,
    val granted: Boolean,
    val policyVersion: String?,
    val updatedAt: Long,
)

@Entity(tableName = "sessions")
data class SessionRow(
    @PrimaryKey val id: String,
    val userId: String,
    val deviceLabel: String?,
    val createdAt: Long,
    val lastUsedAt: Long,
    val revokedAt: Long?,
    val revokeReason: String?,
)

@Entity(tableName = "access_tokens")
data class AccessTokenRow(
    @PrimaryKey val tokenHash: String,
    val sessionId: String,
    val userId: String,
    val expiresAt: Long,
)

@Entity(tableName = "refresh_tokens")
data class RefreshTokenRow(
    @PrimaryKey val tokenHash: String,
    val sessionId: String,
    val expiresAt: Long,
    val usedAt: Long?,
)

@Entity(tableName = "places")
data class PlaceRow(
    @PrimaryKey val id: String,
    val name: String,
    val adminName: String?,
    val countryCode: String,
    val kind: String,
    val lat: Double,
    val lon: Double,
    val wikidataQid: String?,
)

@Entity(tableName = "destinations")
data class DestinationRow(
    @PrimaryKey val id: String,
    val name: String,
    val category: String,
    val lat: Double,
    val lon: Double,
    val placeId: String?,
    val countryCode: String,
    val timezone: String,
    val isHiddenGem: Boolean,
    val description: String?,
    /** Relative popularity 0..1 used only by the deterministic crowd simulation. */
    val popularity: Double,
    /** beach | nightlife | heritage | nature | market (hour-of-day curve). */
    val crowdProfile: String,
    /** full | none (none = simulated contributors never reach the k-anonymity threshold). */
    val crowdCoverage: String,
    val geofenceRadiusM: Int,
    val provenanceSourceName: String,
    val provenanceLicenseName: String,
    val provenanceLicenseUrl: String?,
    val provenanceText: String,
    val provenanceSourceUrl: String?,
    val wikidataQid: String?,
    val osmRef: String?,
    val updatedAt: Long,
)

@Entity(tableName = "photos", indices = [Index("destinationId")])
data class PhotoRow(
    @PrimaryKey val id: String,
    val destinationId: String,
    val position: Int,
    val url: String,
    val thumbnailUrl: String?,
    val width: Int?,
    val height: Int?,
    val author: String,
    val licenseName: String,
    val licenseUrl: String?,
    val attributionText: String,
    val sourcePageUrl: String?,
)

@Entity(tableName = "wishlist", primaryKeys = ["userId", "destinationId"])
data class WishlistRow(
    val userId: String,
    val destinationId: String,
    val createdAt: Long,
    val updatedAt: Long,
    /** Tombstone for `since` sync; null while saved. */
    val deletedAt: Long?,
)

@Entity(tableName = "footprints", indices = [Index("userId"), Index("destinationId")])
data class FootprintRow(
    @PrimaryKey val id: String,
    val userId: String,
    val destinationId: String,
    val visitedAt: Long,
    val locationVerified: Boolean,
    /** private | community */
    val visibility: String,
    /** Comma-separated experience tags in insertion order. */
    val experienceTags: String,
    val review: String?,
    /** visible | pending_review | removed (internal; not exposed by the contract). */
    val moderationStatus: String,
    /** Reactions from synthetic community members (seed); real reactions are rows. */
    val baseSameExperience: Int,
    val baseHelpful: Int,
    val createdAt: Long,
)

@Entity(tableName = "footprint_reactions", primaryKeys = ["footprintId", "userId", "kind"])
data class FootprintReactionRow(val footprintId: String, val userId: String, val kind: String)

@Entity(tableName = "la_reports")
data class LocalAwarenessRow(
    @PrimaryKey val id: String,
    val authorUserId: String,
    val category: String,
    val title: String,
    val body: String,
    val locationLabel: String,
    val lat: Double,
    val lon: Double,
    val placeId: String?,
    val destinationId: String?,
    val locationVerified: Boolean,
    /** published | hidden_pending_review | removed */
    val status: String,
    val createdAt: Long,
    val validUntil: Long,
    val flagCount: Int,
    val baseUp: Int,
    val baseDown: Int,
)

@Entity(tableName = "la_votes", primaryKeys = ["reportId", "userId"])
data class LaVoteRow(val reportId: String, val userId: String, val value: Int)

@Entity(tableName = "la_flags", primaryKeys = ["reportId", "userId"])
data class LaFlagRow(val reportId: String, val userId: String, val reason: String, val createdAt: Long)

@Entity(tableName = "notifications", indices = [Index("userId")])
data class NotificationRow(
    @PrimaryKey val id: String,
    val userId: String,
    val type: String,
    val title: String,
    val body: String,
    val deepLink: String?,
    val dataJson: String,
    val createdAt: Long,
    val readAt: Long?,
)

@Entity(tableName = "notification_prefs")
data class NotificationPrefsRow(
    @PrimaryKey val userId: String,
    val pushEnabled: Boolean,
    val crowdAlerts: Boolean,
    val communityActivity: Boolean,
    val creatorUpdates: Boolean,
    val subscriptionUpdates: Boolean,
    val quietHoursStart: String?,
    val quietHoursEnd: String?,
    val timezone: String?,
)

@Entity(tableName = "push_tokens")
data class PushTokenRow(
    @PrimaryKey val token: String,
    val userId: String,
    val sessionId: String,
    val platform: String,
    val lastSeenAt: Long,
    val invalidatedAt: Long?,
)

@Entity(tableName = "crowd_alerts", indices = [Index(value = ["userId", "destinationId"], unique = true)])
data class CrowdAlertRow(
    @PrimaryKey val id: String,
    val userId: String,
    val destinationId: String,
    val triggerLevel: String,
    val createdAt: Long,
    val lastNotifiedAt: Long?,
)

/** Minimised contributions: (destination, 15-minute window, per-day keyed hash). No coordinates. */
@Entity(tableName = "crowd_observations", primaryKeys = ["destinationId", "windowStart", "contributorHash"])
data class CrowdObservationRow(val destinationId: String, val windowStart: Long, val contributorHash: String)

@Entity(tableName = "plans")
data class PlanRow(
    @PrimaryKey val code: String,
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
    /** Simulated store product id (provider google_play in the contract). */
    val productId: String,
    val basePlanId: String?,
)

/** The simulated store's own record of a purchase (stands in for the Google Play Developer API). */
@Entity(tableName = "store_purchases")
data class StorePurchaseRow(
    @PrimaryKey val purchaseToken: String,
    val productId: String,
    val quantity: Int,
    val orderId: String,
    val purchaseTimeMillis: Long,
    val consumed: Boolean,
    val acknowledged: Boolean,
)

@Entity(tableName = "purchases", indices = [Index(value = ["purchaseToken"], unique = true), Index("userId")])
data class PurchaseRow(
    @PrimaryKey val id: String,
    val userId: String?,
    val purchaseToken: String,
    val productId: String,
    val planCode: String,
    val kind: String,
    /** pending | active | canceled | expired | refunded | invalid */
    val state: String,
    val quantity: Int,
    val startedAt: Long?,
    val expiresAt: Long?,
    val autoRenewing: Boolean?,
    val isPaid: Boolean,
    val orderId: String?,
)

@Entity(tableName = "entitlements", indices = [Index("userId")])
data class EntitlementRow(
    @PrimaryKey val id: String,
    val userId: String,
    /** subscription | trip_pass | creator_grant | admin_grant */
    val source: String,
    val purchaseId: String?,
    val creatorId: String?,
    val status: String,
    val isPaid: Boolean,
    val startsAt: Long,
    val endsAt: Long?,
)

@Entity(tableName = "creator_applications", indices = [Index("userId")])
data class CreatorApplicationRow(
    @PrimaryKey val id: String,
    val userId: String,
    val status: String,
    val fullName: String,
    val contactEmail: String,
    val instagramHandle: String?,
    val xHandle: String?,
    val audienceRange: String,
    val termsVersion: String,
    val submittedAt: Long,
    val reviewedAt: Long?,
)

@Entity(tableName = "creators", indices = [Index(value = ["userId"], unique = true), Index(value = ["referralCode"], unique = true)])
data class CreatorRow(
    @PrimaryKey val id: String,
    val userId: String,
    val applicationId: String?,
    val referralCode: String,
    val status: String,
    val approvedAt: Long,
)

@Entity(tableName = "referrals", indices = [Index(value = ["referredUserId"], unique = true), Index("creatorId")])
data class ReferralRow(
    @PrimaryKey val id: String,
    val creatorId: String,
    val referredUserId: String,
    /** joined | converted | reversed | rejected */
    val status: String,
    val attributedAt: Long,
    val convertedAt: Long?,
    val convertingPurchaseId: String?,
    val reversedAt: Long?,
)

/** Append-only points ledger (ADR-B013). Corrections are reversals, never edits. */
@Entity(tableName = "points_ledger", indices = [Index(value = ["idempotencyKey"], unique = true), Index("userId")])
data class LedgerRow(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val userId: String,
    val delta: Int,
    val reason: String,
    val sourceType: String,
    val sourceId: String,
    val idempotencyKey: String,
    val reversesEntryId: Long?,
    val createdAt: Long,
)

@Entity(tableName = "idempotency_keys", primaryKeys = ["scope", "key"])
data class IdempotencyRow(
    val scope: String,
    val key: String,
    val requestHash: String,
    val statusCode: Int,
    val responseBody: String,
    val createdAt: Long,
)

@Entity(tableName = "support_requests")
data class SupportRequestRow(
    @PrimaryKey val id: String,
    val userId: String?,
    val category: String,
    val subject: String,
    val message: String,
    val contactEmail: String?,
    val appVersion: String?,
    val status: String,
    val createdAt: Long,
)
