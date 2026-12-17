package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import com.rova.core.network.call.FreshnessDto
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// /plans, /entitlements, /billing/verify

@Serializable
@SerialName("Plan")
data class PlanDto(
    @SerialName("id") val id: String,
    @SerialName("kind") val kind: String,
    @SerialName("market") val market: String,
    @SerialName("title") val title: String,
    @SerialName("price") val price: MoneyDto? = null,
    @SerialName("price_per_day") val pricePerDay: MoneyDto? = null,
    @SerialName("min_days") val minDays: Int? = null,
    @SerialName("max_days") val maxDays: Int? = null,
    @SerialName("store_product_id") val storeProductId: String? = null,
    @SerialName("features") val features: List<String> = emptyList(),
)

@Serializable
@SerialName("PlanCatalog")
data class PlanCatalogDto(
    @SerialName("plans") val plans: List<PlanDto> = emptyList(),
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto

@Serializable
@SerialName("Entitlements")
data class EntitlementsDto(
    @SerialName("features") val features: List<String> = emptyList(),
    @SerialName("source") val source: String = "none",
    @SerialName("expires_at") val expiresAt: String? = null,
    /** Proposal CC-05. */
    @SerialName("offline_valid_until") val offlineValidUntil: String? = null,
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto

@Serializable
@SerialName("PurchaseVerificationRequest")
data class PurchaseVerificationRequestDto(
    @SerialName("provider") val provider: String,
    @SerialName("plan_id") val planId: String,
    @SerialName("store_product_id") val storeProductId: String,
    @SerialName("purchase_token") val purchaseToken: String,
    @SerialName("trip_pass_days") val tripPassDays: Int? = null,
) {
    override fun toString(): String = "PurchaseVerificationRequestDto(planId=$planId, <token redacted>)"
}

// /creators/applications, /creators/me, /creators/referrals, /creators/rewards

@Serializable
@SerialName("CreatorApplicationRequest")
data class CreatorApplicationRequestDto(
    @SerialName("instagram_handle") val instagramHandle: String? = null,
    @SerialName("instagram_followers") val instagramFollowers: Long? = null,
    @SerialName("x_handle") val xHandle: String? = null,
    @SerialName("x_followers") val xFollowers: Long? = null,
    @SerialName("audience_description") val audienceDescription: String? = null,
    @SerialName("content_links") val contentLinks: List<String> = emptyList(),
)

@Serializable
@SerialName("CreatorApplication")
data class CreatorApplicationDto(
    @SerialName("id") val id: String,
    @SerialName("status") val status: String,
    @SerialName("submitted_at") val submittedAt: String? = null,
    @SerialName("decided_at") val decidedAt: String? = null,
    @SerialName("rejection_reason") val rejectionReason: String? = null,
)

@Serializable
@SerialName("CreatorMe")
data class CreatorMeDto(
    @SerialName("status") val status: String,
    @SerialName("application") val application: CreatorApplicationDto? = null,
    @SerialName("referral_code") val referralCode: String? = null,
    @SerialName("referral_link") val referralLink: String? = null,
    @SerialName("verified_referrals") val verifiedReferrals: Int,
    @SerialName("pending_referrals") val pendingReferrals: Int,
    @SerialName("reversed_referrals") val reversedReferrals: Int,
    @SerialName("active_paying_subscribers") val activePayingSubscribers: Int,
    @SerialName("trip_eligibility_threshold") val tripEligibilityThreshold: Int,
    @SerialName("trip_eligible_for_review") val tripEligibleForReview: Boolean,
    @SerialName("points") val points: Int,
    @SerialName("complimentary_plus_until") val complimentaryPlusUntil: String? = null,
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto

@Serializable
@SerialName("Referral")
data class ReferralDto(
    @SerialName("id") val id: String,
    @SerialName("status") val status: String,
    @SerialName("created_at") val createdAt: String,
    @SerialName("verified_at") val verifiedAt: String? = null,
    @SerialName("reversed_at") val reversedAt: String? = null,
    @SerialName("reversal_reason") val reversalReason: String? = null,
)

@Serializable
@SerialName("ReferralPage")
data class ReferralPageDto(
    @SerialName("items") override val items: List<ReferralDto> = emptyList(),
    @SerialName("next_cursor") override val nextCursor: String? = null,
) : CursorPageDto<ReferralDto>

@Serializable
@SerialName("TripEligibility")
data class TripEligibilityDto(
    @SerialName("threshold") val threshold: Int,
    @SerialName("active_paying_subscribers") val activePayingSubscribers: Int,
    @SerialName("eligible_for_review") val eligibleForReview: Boolean,
    @SerialName("review_status") val reviewStatus: String,
)

@Serializable
@SerialName("CreatorReward")
data class CreatorRewardDto(
    @SerialName("id") val id: String,
    @SerialName("kind") val kind: String,
    @SerialName("status") val status: String,
    @SerialName("created_at") val createdAt: String,
    @SerialName("decided_at") val decidedAt: String? = null,
    @SerialName("note") val note: String? = null,
)

/** No domain type exists yet for rewards; feature lanes read this DTO through the creator repository. */
@Serializable
@SerialName("CreatorRewards")
data class CreatorRewardsDto(
    @SerialName("points") val points: Int,
    @SerialName("trip_eligibility") val tripEligibility: TripEligibilityDto,
    @SerialName("rewards") val rewards: List<CreatorRewardDto> = emptyList(),
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto
