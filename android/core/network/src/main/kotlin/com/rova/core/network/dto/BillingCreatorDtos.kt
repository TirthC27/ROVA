package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// ---- plans, entitlements, billing ----

@Serializable
@SerialName("ProviderProduct")
data class ProviderProductDto(
    /** `google_play` in LIVE, `demo` on a demo backend (0.3.0). */
    @SerialName("provider") val provider: PaymentProviderDto,
    @SerialName("product_id") val productId: String,
    @SerialName("base_plan_id") val basePlanId: String?,
)

@Serializable
@SerialName("PlanOut")
data class PlanOutDto(
    @SerialName("code") val code: String,
    @SerialName("name") val name: String,
    @SerialName("kind") val kind: PlanKindDto,
    @SerialName("market") val market: MarketDto,
    /** Server catalogue price; Google Play's localised price is authoritative at checkout. */
    @SerialName("price") val price: MoneyDto,
    /** ISO 8601 duration, e.g. `P1M`. */
    @SerialName("billing_period") val billingPeriod: String?,
    /** `day` for Trip Pass, otherwise null. */
    @SerialName("unit") val unit: String?,
    @SerialName("min_units") val minUnits: Int?,
    /** Null = no product-defined maximum. */
    @SerialName("max_units") val maxUnits: Int?,
    @SerialName("purchasable") val purchasable: Boolean,
    @SerialName("unavailable_reason") val unavailableReason: String?,
    @SerialName("provider_products") val providerProducts: List<ProviderProductDto>,
)

@Serializable
@SerialName("PlansResponse")
data class PlansResponseDto(
    @SerialName("market") val market: MarketDto,
    @SerialName("plans") val plans: List<PlanOutDto>,
    /** Pass to `BillingFlowParams.setObfuscatedAccountId`. Null when not signed in. */
    @SerialName("billing_account_id") val billingAccountId: String?,
)

@Serializable
@SerialName("Features")
data class FeaturesDto(
    @SerialName("hidden_gems") val hiddenGems: Boolean,
    @SerialName("terrain_3d") val terrain3d: Boolean,
    @SerialName("crowd_predictions") val crowdPredictions: Boolean,
)

@Serializable
@SerialName("EntitlementOut")
data class EntitlementOutDto(
    @SerialName("id") val id: String,
    @SerialName("source") val source: EntitlementSourceDto,
    @SerialName("status") val status: EntitlementStatusDto,
    @SerialName("starts_at") val startsAt: String,
    @SerialName("ends_at") val endsAt: String?,
    @SerialName("auto_renewing") val autoRenewing: Boolean?,
    @SerialName("plan_code") val planCode: String?,
)

@Serializable
@SerialName("EntitlementsResponse")
data class EntitlementsResponseDto(
    @SerialName("tier") val tier: TierDto,
    @SerialName("plus_until") val plusUntil: String?,
    @SerialName("features") val features: FeaturesDto,
    @SerialName("entitlements") val entitlements: List<EntitlementOutDto>,
    /** EdDSA-signed JWT for offline Plus checks. Never logged. */
    @SerialName("offline_proof") val offlineProof: String?,
    @SerialName("offline_valid_until") val offlineValidUntil: String?,
    @SerialName("as_of") val asOf: String,
    /** True when granted by a simulated (demo) payment (0.3.0). */
    @SerialName("simulated") val simulated: Boolean,
) {
    override fun toString(): String = "EntitlementsResponseDto(tier=$tier, features=$features, offlineProof=<redacted>)"
}

/** Public Ed25519 key (`kty=OKP`, `crv=Ed25519`, `alg=EdDSA`, `use=sig`). */
@Serializable
@SerialName("Jwk")
data class JwkDto(
    @SerialName("kty") val kty: String,
    @SerialName("crv") val crv: String,
    @SerialName("x") val x: String,
    @SerialName("kid") val kid: String,
    @SerialName("alg") val alg: String,
    @SerialName("use") val use: String,
)

@Serializable
@SerialName("Jwks")
data class JwksDto(
    @SerialName("keys") val keys: List<JwkDto>,
)

/** `POST /billing/verify`. Never logged: the purchase token is a credential. */
@Serializable
@SerialName("VerifyPurchaseRequest")
data class VerifyPurchaseRequestDto(
    /** `google_play` in LIVE; `demo` only from the demo flavour (a live backend rejects it). */
    @SerialName("provider") val provider: PaymentProviderDto,
    @SerialName("kind") val kind: PlanKindDto,
    @SerialName("product_id") val productId: String,
    @SerialName("purchase_token") val purchaseToken: String,
) {
    override fun toString(): String = "VerifyPurchaseRequestDto(kind=$kind, productId=$productId, <redacted>)"

    companion object {
        const val PROVIDER_GOOGLE_PLAY: String = "google_play"
    }
}

@Serializable
@SerialName("VerifyPurchaseResponse")
data class VerifyPurchaseResponseDto(
    @SerialName("result") val result: PurchaseResultDto,
    @SerialName("purchase_state") val purchaseState: String,
    @SerialName("entitlements") val entitlements: EntitlementsResponseDto,
)

// ---- creators ----

@Serializable
@SerialName("Application")
data class ApplicationDto(
    @SerialName("id") val id: String,
    @SerialName("status") val status: ApplicationStatusDto,
    @SerialName("full_name") val fullName: String,
    @SerialName("instagram_handle") val instagramHandle: String?,
    @SerialName("x_handle") val xHandle: String?,
    @SerialName("audience_range") val audienceRange: AudienceRangeDto,
    @SerialName("submitted_at") val submittedAt: String,
    @SerialName("reviewed_at") val reviewedAt: String?,
)

@Serializable
@SerialName("ApplicationCreate")
data class ApplicationCreateDto(
    @SerialName("full_name") val fullName: String,
    @SerialName("contact_email") val contactEmail: String,
    @SerialName("instagram_handle") val instagramHandle: String? = null,
    @SerialName("x_handle") val xHandle: String? = null,
    @SerialName("audience_range") val audienceRange: AudienceRangeDto,
    @SerialName("accepted_terms_version") val acceptedTermsVersion: String,
) {
    override fun toString(): String = "ApplicationCreateDto(audienceRange=$audienceRange, <redacted>)"
}

@Serializable
@SerialName("CreatorProfile")
data class CreatorProfileDto(
    @SerialName("id") val id: String,
    @SerialName("referral_code") val referralCode: String,
    @SerialName("status") val status: CreatorStatusDto,
    @SerialName("approved_at") val approvedAt: String,
    @SerialName("plus_included") val plusIncluded: Boolean,
)

@Serializable
@SerialName("Programme")
data class ProgrammeDto(
    @SerialName("capacity") val capacity: Int,
    @SerialName("active_creators") val activeCreators: Int,
    @SerialName("is_full") val isFull: Boolean,
    /** Null until the owner publishes the programme terms (B-17). */
    @SerialName("terms_version") val termsVersion: String?,
    @SerialName("terms_url") val termsUrl: String?,
    @SerialName("trip_threshold") val tripThreshold: Int,
)

@Serializable
@SerialName("CreatorMe")
data class CreatorMeDto(
    @SerialName("application_status") val applicationStatus: CreatorApplicationStatusDto,
    @SerialName("application") val application: ApplicationDto?,
    @SerialName("creator") val creator: CreatorProfileDto?,
    @SerialName("programme") val programme: ProgrammeDto,
)

@Serializable
@SerialName("ReferralApply")
data class ReferralApplyDto(
    /** 6..24 characters of `[A-Za-z0-9-]`. */
    @SerialName("code") val code: String,
)

@Serializable
@SerialName("ReferralApplied")
data class ReferralAppliedDto(
    /** Always `joined`. */
    @SerialName("status") val status: String,
    @SerialName("attributed_at") val attributedAt: String,
)

/** Anonymous: referred users are never identified to creators. */
@Serializable
@SerialName("ReferralItem")
data class ReferralItemDto(
    @SerialName("status") val status: ReferralStatusDto,
    @SerialName("attributed_at") val attributedAt: String,
    @SerialName("converted_at") val convertedAt: String?,
)

@Serializable
@SerialName("ReferralStats")
data class ReferralStatsDto(
    @SerialName("referral_code") val referralCode: String,
    @SerialName("joined") val joined: Int,
    /** Verified paid conversions, not reversed. */
    @SerialName("subscribed") val subscribed: Int,
    @SerialName("active_paying_subscribers") val activePayingSubscribers: Int,
    @SerialName("items") override val items: List<ReferralItemDto>,
    @SerialName("next_cursor") override val nextCursor: String?,
) : CursorPageDto<ReferralItemDto>

@Serializable
@SerialName("LedgerEntry")
data class LedgerEntryDto(
    @SerialName("id") val id: Long,
    @SerialName("delta") val delta: Int,
    @SerialName("reason") val reason: LedgerReasonDto,
    @SerialName("source_type") val sourceType: String,
    @SerialName("created_at") val createdAt: String,
)

/** Sponsored-trip eligibility, recorded for review only. */
@Serializable
@SerialName("Eligibility")
data class EligibilityDto(
    /** Always `sponsored_international_trip`. */
    @SerialName("reward") val reward: String,
    @SerialName("status") val status: EligibilityStatusDto,
    @SerialName("qualified_at") val qualifiedAt: String,
    @SerialName("active_paying_subscribers_at_qualification") val activePayingSubscribersAtQualification: Int,
)

@Serializable
@SerialName("Rewards")
data class RewardsDto(
    @SerialName("points_balance") val pointsBalance: Int,
    @SerialName("recent_entries") val recentEntries: List<LedgerEntryDto>,
    @SerialName("next_cursor") val nextCursor: String?,
    @SerialName("is_creator") val isCreator: Boolean,
    @SerialName("active_paying_subscribers") val activePayingSubscribers: Int?,
    @SerialName("trip_threshold") val tripThreshold: Int,
    @SerialName("remaining_to_threshold") val remainingToThreshold: Int?,
    @SerialName("eligibility") val eligibility: EligibilityDto?,
    @SerialName("note") val note: String = DEFAULT_NOTE,
) {
    companion object {
        const val DEFAULT_NOTE: String = "Rewards are reviewed manually. Nothing is booked or paid automatically."
    }
}
