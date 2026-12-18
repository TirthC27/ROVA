package com.rova.core.model

import java.time.Instant

/**
 * Paid ROVA Plus capabilities. Everything else in the approved scope is free.
 * [LOCAL_AWARENESS_UNLIMITED] has no counterpart in contract 0.2.0 (CC-03) and is never granted.
 */
enum class PlusFeature { HIDDEN_GEMS, TERRAIN_3D, CROWD_PREDICTIONS, LOCAL_AWARENESS_UNLIMITED }

/** [MONTHLY] is the contract plan kind `subscription` (billing period in [Plan.billingPeriod]). */
enum class PlanKind { MONTHLY, TRIP_PASS }

/** Contract plan markets: India pricing or international pricing. */
enum class PlanMarket { IN, INTL }

/** A store product for a plan (contract `ProviderProduct`, Google Play only). */
/** Payment provider of a store product (contract `provider`). [DEMO] exists only on a demo backend. */
enum class StoreProvider { GOOGLE_PLAY, DEMO }

data class StoreProductRef(
    val productId: String,
    val basePlanId: String?,
    val provider: StoreProvider = StoreProvider.GOOGLE_PLAY,
)

/**
 * A purchasable plan from the server catalog (/plans). Prices are never hard-coded on the
 * client. For Trip Pass, [pricePerDay] and [minDays] describe the per-day model
 * (INR 100/day, minimum 3 days, no product-defined maximum).
 */
data class Plan(
    /** Contract plan `code`. */
    val id: EntityId,
    val kind: PlanKind,
    val market: String,
    val title: String,
    val price: Money?,
    val pricePerDay: Money?,
    val minDays: Int?,
    /** Null = no product-defined maximum. */
    val maxDays: Int?,
    /** Store product ID for the configured billing channel; null means not purchasable. */
    val storeProductId: String?,
    /** Contract 0.2.0 does not list features per plan; empty from the network. */
    val features: Set<PlusFeature>,
    /** ISO 8601 duration such as `P1M`; null for Trip Pass. */
    val billingPeriod: String? = null,
    val purchasable: Boolean = false,
    /** e.g. `billing_not_configured`. */
    val unavailableReason: String? = null,
    val basePlanId: String? = null,
    val storeProducts: List<StoreProductRef> = emptyList(),
)

/** `GET /plans` response. [billingAccountId] goes to `BillingFlowParams.setObfuscatedAccountId`. */
data class PlanCatalog(val market: PlanMarket, val plans: List<Plan>, val billingAccountId: String?)

enum class EntitlementSource { SUBSCRIPTION, TRIP_PASS, CREATOR_COMPLIMENTARY, NONE, ADMIN_GRANT }

enum class EntitlementStatus { ACTIVE, GRACE, ON_HOLD, PAUSED, EXPIRED, REVOKED, REFUNDED, UNKNOWN }

/** One entitlement record (contract `EntitlementOut`). */
data class EntitlementGrant(
    val id: EntityId,
    val source: EntitlementSource,
    val status: EntitlementStatus,
    val startsAt: Instant,
    val endsAt: Instant?,
    val autoRenewing: Boolean?,
    val planCode: String?,
)

enum class SubscriptionTier { FREE, PLUS }

/** Server-authoritative entitlements (/entitlements). Never derived from local flags. */
data class Entitlements(
    val features: Set<PlusFeature>,
    val source: EntitlementSource,
    /** Contract `plus_until`: end of current Plus access; null if free or open-ended. */
    val expiresAt: Instant?,
    /** Contract `offline_valid_until`: until when [offlineProof] may be honoured offline. */
    val offlineValidUntil: Instant?,
    /** Contract `as_of`. */
    val fetchedAt: Instant,
    val tier: SubscriptionTier = if (features.isEmpty()) SubscriptionTier.FREE else SubscriptionTier.PLUS,
    /**
     * EdDSA (Ed25519) JWT for offline Plus checks (OFFLINE_ENTITLEMENTS.md); verify it with
     * [OfflineProofKey]s from `GET /entitlements/keys`. Null when free or not configured.
     */
    val offlineProof: String? = null,
    val grants: List<EntitlementGrant> = emptyList(),
    /** True when granted by a simulated (demo) payment; the UI labels it. */
    val simulated: Boolean = false,
) {
    val isPlus: Boolean get() = tier == SubscriptionTier.PLUS && features.isNotEmpty()

    override fun toString(): String =
        "Entitlements(tier=$tier, features=$features, source=$source, expiresAt=$expiresAt, " +
            "offlineValidUntil=$offlineValidUntil, offlineProof=${if (offlineProof == null) "null" else "<redacted>"})"

    companion object {
        fun none(fetchedAt: Instant) = Entitlements(emptySet(), EntitlementSource.NONE, null, null, fetchedAt)
    }
}

/** Public Ed25519 key for verifying offline proofs (contract `Jwk`: OKP, Ed25519, EdDSA, sig). */
data class OfflineProofKey(val keyId: String, val publicKeyBase64Url: String)

/** Purchase kinds for `POST /billing/verify`. */
enum class PurchaseKind { SUBSCRIPTION, TRIP_PASS }

/** Contract `VerifyPurchaseResponse.result`. */
enum class PurchaseVerificationResult { GRANTED, PENDING, NOT_ENTITLED, ALREADY_PROCESSED, UNKNOWN }

data class PurchaseVerification(
    val result: PurchaseVerificationResult,
    /** Google Play purchase state as reported by the server. */
    val purchaseState: String,
    val entitlements: Entitlements,
)

enum class CreatorApplicationStatus { NONE, PENDING, APPROVED, REJECTED, WITHDRAWN }

/** Contract `audience_range`: total follower range across the profiles given. */
enum class AudienceRange { UNDER_1K, FROM_1K_TO_10K, FROM_10K_TO_50K, FROM_50K_TO_100K, FROM_100K_TO_500K, OVER_500K }

/** Draft for `POST /creators/applications` (contract `ApplicationCreate`). */
data class CreatorApplicationDraft(
    val fullName: String,
    val contactEmail: String,
    /** @username or profile link. */
    val instagramHandle: String?,
    val xHandle: String?,
    val audienceRange: AudienceRange,
    /** Programme terms version the user accepted (from [CreatorProgramme.termsVersion]). */
    val acceptedTermsVersion: String,
) {
    override fun toString(): String = "CreatorApplicationDraft(audienceRange=$audienceRange, <redacted>)"
}

/** Contract `Application`. */
data class CreatorApplication(
    val id: EntityId,
    val status: CreatorApplicationStatus,
    val submittedAt: Instant?,
    /** Contract `reviewed_at`. */
    val decidedAt: Instant?,
    /** Not provided by contract 0.2.0; always null. */
    val rejectionReason: String?,
    val fullName: String? = null,
    val instagramHandle: String? = null,
    val xHandle: String? = null,
    val audienceRange: AudienceRange? = null,
)

enum class CreatorStatus { ACTIVE, SUSPENDED, REVOKED }

/** Contract `CreatorProfile`: present once approved. */
data class CreatorProfile(
    val id: EntityId,
    val referralCode: String,
    val status: CreatorStatus,
    val approvedAt: Instant,
    /** Approved creators receive complimentary Plus. */
    val plusIncluded: Boolean,
)

/** Contract `Programme`. Applications are refused while [termsVersion] is null (B-17). */
data class CreatorProgramme(
    val capacity: Int,
    val activeCreators: Int,
    val isFull: Boolean,
    val termsVersion: String?,
    val termsUrl: String?,
    /** Active paying subscribers needed for the sponsored trip review (2,500). */
    val tripThreshold: Int,
)

/** Contract `CreatorMe`. */
data class CreatorOverview(
    val applicationStatus: CreatorApplicationStatus,
    val application: CreatorApplication?,
    val creator: CreatorProfile?,
    val programme: CreatorProgramme,
)

enum class TripEligibilityStatus { PENDING_REVIEW, APPROVED, REJECTED, UNKNOWN }

/** Sponsored-trip eligibility, recorded for owner review only. Nothing is booked automatically. */
data class TripEligibility(
    val status: TripEligibilityStatus,
    val qualifiedAt: Instant,
    val activePayingSubscribersAtQualification: Int,
)

/**
 * Creator dashboard data, exactly as reported by the server (composed from `GET /creators/me`,
 * `GET /creators/referrals` and `GET /creators/rewards`).
 */
data class CreatorDashboard(
    val status: CreatorApplicationStatus,
    val referralCode: String?,
    /** Not provided by contract 0.2.0 (needs A-LINK-01); always null. */
    val referralLink: String?,
    /** Contract `ReferralStats.subscribed`: verified paid conversions, not reversed. */
    val verifiedReferrals: Int,
    /** Contract `joined` minus `subscribed`: referred users without a verified paid conversion. */
    val pendingReferrals: Int,
    /** Not reported as a total by contract 0.2.0; counted from the loaded referral page only when known. */
    val reversedReferrals: Int?,
    val activePayingSubscribers: Int,
    val tripEligibilityThreshold: Int,
    /** Eligible for owner review only. ROVA never auto-books a sponsored trip. */
    val tripEligibleForReview: Boolean,
    val points: Int,
    /** Not provided by the creator endpoints; see Entitlements.grants (creator_grant). */
    val complimentaryPlusUntil: Instant?,
    val overview: CreatorOverview? = null,
    val remainingToThreshold: Int? = null,
    val tripEligibility: TripEligibility? = null,
)

enum class ReferralStatus { JOINED, CONVERTED, REVERSED, REJECTED, UNKNOWN }

/** Anonymous referral activity (contract `ReferralItem`): referred users are never identified. */
data class Referral(
    val status: ReferralStatus,
    val attributedAt: Instant,
    val convertedAt: Instant?,
)

/** Contract `ReferralStats`. */
data class ReferralStats(
    val referralCode: String,
    val joined: Int,
    val subscribed: Int,
    val activePayingSubscribers: Int,
    val items: Page<Referral>,
)

/** Result of applying a creator's referral code (contract `ReferralApplied`). */
data class ReferralAttribution(val attributedAt: Instant)

/** Contract `Rewards` (points plus creator trip progress). */
data class CreatorRewards(
    val wallet: PointsWallet,
    val isCreator: Boolean,
    val activePayingSubscribers: Int?,
    val tripThreshold: Int,
    val remainingToThreshold: Int?,
    val eligibility: TripEligibility?,
)
