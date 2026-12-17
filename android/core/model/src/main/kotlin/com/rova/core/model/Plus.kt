package com.rova.core.model

import java.time.Instant

/** Paid ROVA Plus capabilities. Everything else in the approved scope is free. */
enum class PlusFeature { HIDDEN_GEMS, TERRAIN_3D, CROWD_PREDICTIONS, LOCAL_AWARENESS_UNLIMITED }

enum class PlanKind { MONTHLY, TRIP_PASS }

/**
 * A purchasable plan from the server catalog (/plans). Prices are never hard-coded on the
 * client. For Trip Pass, [pricePerDay] and [minDays] describe the per-day model
 * (INR 100/day, minimum 3 days, no product-defined maximum).
 */
data class Plan(
    val id: EntityId,
    val kind: PlanKind,
    val market: String,
    val title: String,
    val price: Money?,
    val pricePerDay: Money?,
    val minDays: Int?,
    val maxDays: Int?,
    /** Store product ID for the configured billing channel; null means not purchasable. */
    val storeProductId: String?,
    val features: Set<PlusFeature>,
)

enum class EntitlementSource { SUBSCRIPTION, TRIP_PASS, CREATOR_COMPLIMENTARY, NONE }

/** Server-authoritative entitlements (/entitlements). Never derived from local flags. */
data class Entitlements(
    val features: Set<PlusFeature>,
    val source: EntitlementSource,
    val expiresAt: Instant?,
    /** Until when cached entitlements may be honoured offline (server policy, pending agreement). */
    val offlineValidUntil: Instant?,
    val fetchedAt: Instant,
) {
    val isPlus: Boolean get() = features.isNotEmpty()

    companion object {
        fun none(fetchedAt: Instant) = Entitlements(emptySet(), EntitlementSource.NONE, null, null, fetchedAt)
    }
}

enum class CreatorApplicationStatus { NONE, PENDING, APPROVED, REJECTED }

data class CreatorApplicationDraft(
    val instagramHandle: String?,
    val instagramFollowers: Long?,
    val xHandle: String?,
    val xFollowers: Long?,
    val audienceDescription: String?,
    val contentLinks: List<String>,
)

data class CreatorApplication(
    val id: EntityId,
    val status: CreatorApplicationStatus,
    val submittedAt: Instant?,
    val decidedAt: Instant?,
    val rejectionReason: String?,
)

/** Creator dashboard data, exactly as reported by the server. */
data class CreatorDashboard(
    val status: CreatorApplicationStatus,
    val referralCode: String?,
    val referralLink: String?,
    val verifiedReferrals: Int,
    val pendingReferrals: Int,
    val reversedReferrals: Int,
    val activePayingSubscribers: Int,
    val tripEligibilityThreshold: Int,
    /** Eligible for owner review only. ROVA never auto-books a sponsored trip. */
    val tripEligibleForReview: Boolean,
    val points: Int,
    val complimentaryPlusUntil: Instant?,
)

data class Referral(
    val id: EntityId,
    val status: String,
    val createdAt: Instant,
    val verifiedAt: Instant?,
    val reversedAt: Instant?,
    val reversalReason: String?,
)
