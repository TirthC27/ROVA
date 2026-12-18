package com.rova.core.network.mapper

import com.rova.core.model.AudienceRange
import com.rova.core.model.CreatorApplication
import com.rova.core.model.CreatorApplicationDraft
import com.rova.core.model.CreatorApplicationStatus
import com.rova.core.model.CreatorDashboard
import com.rova.core.model.CreatorOverview
import com.rova.core.model.CreatorProfile
import com.rova.core.model.CreatorProgramme
import com.rova.core.model.CreatorRewards
import com.rova.core.model.CreatorStatus
import com.rova.core.model.EntitlementGrant
import com.rova.core.model.EntitlementSource
import com.rova.core.model.EntitlementStatus
import com.rova.core.model.Entitlements
import com.rova.core.model.OfflineProofKey
import com.rova.core.model.Page
import com.rova.core.model.Plan
import com.rova.core.model.PlanCatalog
import com.rova.core.model.PlanKind
import com.rova.core.model.PlanMarket
import com.rova.core.model.PlusFeature
import com.rova.core.model.PurchaseKind
import com.rova.core.model.PurchaseVerification
import com.rova.core.model.PurchaseVerificationResult
import com.rova.core.model.Referral
import com.rova.core.model.ReferralAttribution
import com.rova.core.model.ReferralStats
import com.rova.core.model.ReferralStatus
import com.rova.core.model.StoreProductRef
import com.rova.core.model.StoreProvider
import com.rova.core.model.SubscriptionTier
import com.rova.core.model.TripEligibility
import com.rova.core.model.TripEligibilityStatus
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.Timestamps
import com.rova.core.network.dto.ApplicationCreateDto
import com.rova.core.network.dto.ApplicationDto
import com.rova.core.network.dto.ApplicationStatusDto
import com.rova.core.network.dto.AudienceRangeDto
import com.rova.core.network.dto.CreatorApplicationStatusDto
import com.rova.core.network.dto.CreatorMeDto
import com.rova.core.network.dto.CreatorProfileDto
import com.rova.core.network.dto.CreatorStatusDto
import com.rova.core.network.dto.EligibilityDto
import com.rova.core.network.dto.EligibilityStatusDto
import com.rova.core.network.dto.EntitlementOutDto
import com.rova.core.network.dto.EntitlementSourceDto
import com.rova.core.network.dto.EntitlementStatusDto
import com.rova.core.network.dto.EntitlementsResponseDto
import com.rova.core.network.dto.JwksDto
import com.rova.core.network.dto.MarketDto
import com.rova.core.network.dto.PlanKindDto
import com.rova.core.network.dto.PaymentProviderDto
import com.rova.core.network.dto.PlanOutDto
import com.rova.core.network.dto.PlansResponseDto
import com.rova.core.network.dto.ProgrammeDto
import com.rova.core.network.dto.PurchaseResultDto
import com.rova.core.network.dto.ReferralAppliedDto
import com.rova.core.network.dto.ReferralApplyDto
import com.rova.core.network.dto.ReferralItemDto
import com.rova.core.network.dto.ReferralStatsDto
import com.rova.core.network.dto.ReferralStatusDto
import com.rova.core.network.dto.RewardsDto
import com.rova.core.network.dto.TierDto
import com.rova.core.network.dto.VerifyPurchaseRequestDto
import com.rova.core.network.dto.VerifyPurchaseResponseDto

// ---- plans ----

fun PlanMarket.toDto(): MarketDto = when (this) {
    PlanMarket.IN -> MarketDto.IN
    PlanMarket.INTL -> MarketDto.INTL
}

/** The contract Trip Pass unit. */
const val TRIP_PASS_UNIT_DAY = "day"

/** Live billing provider. A demo backend (0.3.0) also offers `demo` products. */
const val PROVIDER_GOOGLE_PLAY = "google_play"

fun PaymentProviderDto.toDomainOrNull(): StoreProvider? = when (this) {
    PaymentProviderDto.GOOGLE_PLAY -> StoreProvider.GOOGLE_PLAY
    PaymentProviderDto.DEMO -> StoreProvider.DEMO
    PaymentProviderDto.UNKNOWN -> null
}

fun StoreProvider.toDto(): PaymentProviderDto = when (this) {
    StoreProvider.GOOGLE_PLAY -> PaymentProviderDto.GOOGLE_PLAY
    StoreProvider.DEMO -> PaymentProviderDto.DEMO
}

/**
 * Plans of an unknown kind or market are dropped. A plan the server marks not purchasable keeps
 * no store product, so the UI cannot start a purchase for it.
 */
fun PlanOutDto.toDomainOrNull(): Plan? {
    val mappedKind = when (kind) {
        PlanKindDto.SUBSCRIPTION -> PlanKind.MONTHLY
        PlanKindDto.TRIP_PASS -> PlanKind.TRIP_PASS
        PlanKindDto.UNKNOWN -> return null
    }
    if (market == MarketDto.UNKNOWN) return null
    val money = price.toDomainOrNull()
    val products = providerProducts.mapNotNull { product ->
        product.provider.toDomainOrNull()?.let { StoreProductRef(productId = product.productId, basePlanId = product.basePlanId, provider = it) }
    }
    val primary = products.firstOrNull()
    return Plan(
        id = code,
        kind = mappedKind,
        market = market.wire,
        title = name,
        price = money,
        pricePerDay = money?.takeIf { unit == TRIP_PASS_UNIT_DAY },
        minDays = minUnits?.takeIf { unit == TRIP_PASS_UNIT_DAY },
        maxDays = maxUnits?.takeIf { unit == TRIP_PASS_UNIT_DAY },
        storeProductId = primary?.productId?.takeIf { purchasable },
        features = emptySet(),
        billingPeriod = billingPeriod,
        purchasable = purchasable,
        unavailableReason = unavailableReason,
        basePlanId = primary?.basePlanId,
        storeProducts = products,
    )
}

fun PlansResponseDto.toDomainOrNull(): PlanCatalog? {
    val mappedMarket = when (market) {
        MarketDto.IN -> PlanMarket.IN
        MarketDto.INTL -> PlanMarket.INTL
        MarketDto.UNKNOWN -> return null
    }
    return PlanCatalog(market = mappedMarket, plans = plans.mapNotNull { it.toDomainOrNull() }, billingAccountId = billingAccountId)
}

// ---- entitlements ----

fun EntitlementSourceDto.toDomain(): EntitlementSource = when (this) {
    EntitlementSourceDto.SUBSCRIPTION -> EntitlementSource.SUBSCRIPTION
    EntitlementSourceDto.TRIP_PASS -> EntitlementSource.TRIP_PASS
    EntitlementSourceDto.CREATOR_GRANT -> EntitlementSource.CREATOR_COMPLIMENTARY
    EntitlementSourceDto.ADMIN_GRANT -> EntitlementSource.ADMIN_GRANT
    EntitlementSourceDto.UNKNOWN -> EntitlementSource.NONE
}

private fun EntitlementStatusDto.toDomain(): EntitlementStatus = when (this) {
    EntitlementStatusDto.ACTIVE -> EntitlementStatus.ACTIVE
    EntitlementStatusDto.GRACE -> EntitlementStatus.GRACE
    EntitlementStatusDto.ON_HOLD -> EntitlementStatus.ON_HOLD
    EntitlementStatusDto.PAUSED -> EntitlementStatus.PAUSED
    EntitlementStatusDto.EXPIRED -> EntitlementStatus.EXPIRED
    EntitlementStatusDto.REVOKED -> EntitlementStatus.REVOKED
    EntitlementStatusDto.REFUNDED -> EntitlementStatus.REFUNDED
    EntitlementStatusDto.UNKNOWN -> EntitlementStatus.UNKNOWN
}

fun EntitlementOutDto.toDomain(): EntitlementGrant = EntitlementGrant(
    id = id,
    source = source.toDomain(),
    status = status.toDomain(),
    startsAt = Timestamps.parse(startsAt, "EntitlementOut.starts_at"),
    endsAt = Timestamps.parseOrNull(endsAt),
    autoRenewing = autoRenewing,
    planCode = planCode,
)

/**
 * Server-authoritative entitlements. Features come only from the server's `features` flags and
 * only when the tier is `plus`; an unknown tier is treated as free. [Entitlements.source] is the
 * source of the first active (or grace) grant.
 */
fun EntitlementsResponseDto.toDomain(): Entitlements {
    val isPlus = tier == TierDto.PLUS
    val featureSet = if (!isPlus) {
        emptySet()
    } else {
        buildSet {
            if (features.hiddenGems) add(PlusFeature.HIDDEN_GEMS)
            if (features.terrain3d) add(PlusFeature.TERRAIN_3D)
            if (features.crowdPredictions) add(PlusFeature.CROWD_PREDICTIONS)
        }
    }
    val grants = entitlements.map { it.toDomain() }
    val activeSource = grants.firstOrNull { it.status == EntitlementStatus.ACTIVE || it.status == EntitlementStatus.GRACE }?.source
    return Entitlements(
        features = featureSet,
        source = if (isPlus) activeSource ?: EntitlementSource.NONE else EntitlementSource.NONE,
        expiresAt = Timestamps.parseOrNull(plusUntil),
        offlineValidUntil = Timestamps.parseOrNull(offlineValidUntil),
        fetchedAt = Timestamps.parse(asOf, "EntitlementsResponse.as_of"),
        tier = if (isPlus) SubscriptionTier.PLUS else SubscriptionTier.FREE,
        offlineProof = offlineProof?.takeIf { it.isNotBlank() },
        grants = grants,
        simulated = simulated,
    )
}

/** Only Ed25519 signing keys are usable for offline proofs; other keys are ignored. */
fun JwksDto.toDomain(): List<OfflineProofKey> = keys
    .filter { it.kty == "OKP" && it.crv == "Ed25519" && it.alg == "EdDSA" && it.use == "sig" }
    .map { OfflineProofKey(keyId = it.kid, publicKeyBase64Url = it.x) }

fun PurchaseKind.toDto(): PlanKindDto = when (this) {
    PurchaseKind.SUBSCRIPTION -> PlanKindDto.SUBSCRIPTION
    PurchaseKind.TRIP_PASS -> PlanKindDto.TRIP_PASS
}

fun verifyPurchaseRequest(
    kind: PurchaseKind,
    productId: String,
    purchaseToken: String,
    provider: StoreProvider = StoreProvider.GOOGLE_PLAY,
): VerifyPurchaseRequestDto =
    VerifyPurchaseRequestDto(
        provider = provider.toDto(),
        kind = kind.toDto(),
        productId = productId,
        purchaseToken = purchaseToken,
    )

fun VerifyPurchaseResponseDto.toDomain(): PurchaseVerification = PurchaseVerification(
    result = when (result) {
        PurchaseResultDto.GRANTED -> PurchaseVerificationResult.GRANTED
        PurchaseResultDto.PENDING -> PurchaseVerificationResult.PENDING
        PurchaseResultDto.NOT_ENTITLED -> PurchaseVerificationResult.NOT_ENTITLED
        PurchaseResultDto.ALREADY_PROCESSED -> PurchaseVerificationResult.ALREADY_PROCESSED
        PurchaseResultDto.UNKNOWN -> PurchaseVerificationResult.UNKNOWN
    },
    purchaseState = purchaseState,
    entitlements = entitlements.toDomain(),
)

// ---- creators ----

fun AudienceRangeDto.toDomainOrNull(): AudienceRange? = when (this) {
    AudienceRangeDto.UNDER_1K -> AudienceRange.UNDER_1K
    AudienceRangeDto.FROM_1K_TO_10K -> AudienceRange.FROM_1K_TO_10K
    AudienceRangeDto.FROM_10K_TO_50K -> AudienceRange.FROM_10K_TO_50K
    AudienceRangeDto.FROM_50K_TO_100K -> AudienceRange.FROM_50K_TO_100K
    AudienceRangeDto.FROM_100K_TO_500K -> AudienceRange.FROM_100K_TO_500K
    AudienceRangeDto.OVER_500K -> AudienceRange.OVER_500K
    AudienceRangeDto.UNKNOWN -> null
}

fun AudienceRange.toDto(): AudienceRangeDto = when (this) {
    AudienceRange.UNDER_1K -> AudienceRangeDto.UNDER_1K
    AudienceRange.FROM_1K_TO_10K -> AudienceRangeDto.FROM_1K_TO_10K
    AudienceRange.FROM_10K_TO_50K -> AudienceRangeDto.FROM_10K_TO_50K
    AudienceRange.FROM_50K_TO_100K -> AudienceRangeDto.FROM_50K_TO_100K
    AudienceRange.FROM_100K_TO_500K -> AudienceRangeDto.FROM_100K_TO_500K
    AudienceRange.OVER_500K -> AudienceRangeDto.OVER_500K
}

/** An unknown application status is shown as pending (awaiting a decision), never approved. */
fun ApplicationStatusDto.toDomain(): CreatorApplicationStatus = when (this) {
    ApplicationStatusDto.PENDING, ApplicationStatusDto.UNKNOWN -> CreatorApplicationStatus.PENDING
    ApplicationStatusDto.APPROVED -> CreatorApplicationStatus.APPROVED
    ApplicationStatusDto.REJECTED -> CreatorApplicationStatus.REJECTED
    ApplicationStatusDto.WITHDRAWN -> CreatorApplicationStatus.WITHDRAWN
}

fun CreatorApplicationStatusDto.toDomain(): CreatorApplicationStatus = when (this) {
    CreatorApplicationStatusDto.NONE -> CreatorApplicationStatus.NONE
    CreatorApplicationStatusDto.PENDING, CreatorApplicationStatusDto.UNKNOWN -> CreatorApplicationStatus.PENDING
    CreatorApplicationStatusDto.APPROVED -> CreatorApplicationStatus.APPROVED
    CreatorApplicationStatusDto.REJECTED -> CreatorApplicationStatus.REJECTED
    CreatorApplicationStatusDto.WITHDRAWN -> CreatorApplicationStatus.WITHDRAWN
}

fun ApplicationDto.toDomain(): CreatorApplication = CreatorApplication(
    id = id,
    status = status.toDomain(),
    submittedAt = Timestamps.parseOrNull(submittedAt),
    decidedAt = Timestamps.parseOrNull(reviewedAt),
    rejectionReason = null,
    fullName = fullName,
    instagramHandle = instagramHandle,
    xHandle = xHandle,
    audienceRange = audienceRange.toDomainOrNull(),
)

fun CreatorApplicationDraft.toDto(): ApplicationCreateDto = ApplicationCreateDto(
    fullName = fullName,
    contactEmail = contactEmail,
    instagramHandle = instagramHandle?.takeIf { it.isNotBlank() },
    xHandle = xHandle?.takeIf { it.isNotBlank() },
    audienceRange = audienceRange.toDto(),
    acceptedTermsVersion = acceptedTermsVersion,
)

/** An unknown creator status is treated as suspended: no active-creator features. */
fun CreatorProfileDto.toDomain(): CreatorProfile = CreatorProfile(
    id = id,
    referralCode = referralCode,
    status = when (status) {
        CreatorStatusDto.ACTIVE -> CreatorStatus.ACTIVE
        CreatorStatusDto.REVOKED -> CreatorStatus.REVOKED
        CreatorStatusDto.SUSPENDED, CreatorStatusDto.UNKNOWN -> CreatorStatus.SUSPENDED
    },
    approvedAt = Timestamps.parse(approvedAt, "CreatorProfile.approved_at"),
    plusIncluded = plusIncluded,
)

fun ProgrammeDto.toDomain(): CreatorProgramme = CreatorProgramme(
    capacity = capacity,
    activeCreators = activeCreators,
    isFull = isFull,
    termsVersion = termsVersion,
    termsUrl = termsUrl,
    tripThreshold = tripThreshold,
)

fun CreatorMeDto.toDomain(): CreatorOverview = CreatorOverview(
    applicationStatus = applicationStatus.toDomain(),
    application = application?.toDomain(),
    creator = creator?.toDomain(),
    programme = programme.toDomain(),
)

/** Referral codes are 6..24 characters of `[A-Za-z0-9-]`; anything else fails without a request. */
private val REFERRAL_CODE = Regex("^[A-Za-z0-9-]{6,24}$")

fun referralApply(code: String): ReferralApplyDto {
    val trimmed = code.trim()
    require(REFERRAL_CODE.matches(trimmed)) { "Invalid referral code format" }
    return ReferralApplyDto(code = trimmed)
}

fun ReferralAppliedDto.toDomain(): ReferralAttribution =
    ReferralAttribution(attributedAt = Timestamps.parse(attributedAt, "ReferralApplied.attributed_at"))

fun ReferralItemDto.toDomain(): Referral = Referral(
    status = when (status) {
        ReferralStatusDto.JOINED -> ReferralStatus.JOINED
        ReferralStatusDto.CONVERTED -> ReferralStatus.CONVERTED
        ReferralStatusDto.REVERSED -> ReferralStatus.REVERSED
        ReferralStatusDto.REJECTED -> ReferralStatus.REJECTED
        ReferralStatusDto.UNKNOWN -> ReferralStatus.UNKNOWN
    },
    attributedAt = Timestamps.parse(attributedAt, "ReferralItem.attributed_at"),
    convertedAt = Timestamps.parseOrNull(convertedAt),
)

fun ReferralStatsDto.toDomain(): ReferralStats = ReferralStats(
    referralCode = referralCode,
    joined = joined,
    subscribed = subscribed,
    activePayingSubscribers = activePayingSubscribers,
    items = Page(items = items.map { it.toDomain() }, nextCursor = nextCursor?.takeIf { it.isNotBlank() }),
)

private fun EligibilityDto.toDomain(): TripEligibility = TripEligibility(
    status = when (status) {
        EligibilityStatusDto.PENDING_REVIEW -> TripEligibilityStatus.PENDING_REVIEW
        EligibilityStatusDto.APPROVED -> TripEligibilityStatus.APPROVED
        EligibilityStatusDto.REJECTED -> TripEligibilityStatus.REJECTED
        EligibilityStatusDto.UNKNOWN -> TripEligibilityStatus.UNKNOWN
    },
    qualifiedAt = Timestamps.parse(qualifiedAt, "Eligibility.qualified_at"),
    activePayingSubscribersAtQualification = activePayingSubscribersAtQualification,
)

fun RewardsDto.toDomain(): CreatorRewards = CreatorRewards(
    wallet = toWallet(),
    isCreator = isCreator,
    activePayingSubscribers = activePayingSubscribers,
    tripThreshold = tripThreshold,
    remainingToThreshold = remainingToThreshold,
    eligibility = eligibility?.toDomain(),
)

/**
 * Composes the creator dashboard from `GET /creators/me`, `GET /creators/referrals` (null when the
 * user is not a creator) and `GET /creators/rewards`. Every number comes from the server.
 */
fun creatorDashboard(overview: CreatorOverview, referrals: ReferralStats?, rewards: CreatorRewards): CreatorDashboard {
    val subscribed = referrals?.subscribed ?: 0
    val joined = referrals?.joined ?: 0
    if (joined < 0 || subscribed < 0) throw ContractMappingException("Negative referral counts")
    return CreatorDashboard(
        status = overview.applicationStatus,
        referralCode = overview.creator?.referralCode ?: referrals?.referralCode,
        referralLink = null,
        verifiedReferrals = subscribed,
        pendingReferrals = (joined - subscribed).coerceAtLeast(0),
        reversedReferrals = referrals?.items?.takeIf { it.nextCursor == null }?.items?.count { it.status == ReferralStatus.REVERSED },
        activePayingSubscribers = referrals?.activePayingSubscribers ?: rewards.activePayingSubscribers ?: 0,
        tripEligibilityThreshold = rewards.tripThreshold,
        tripEligibleForReview = rewards.eligibility != null,
        points = rewards.wallet.balance,
        complimentaryPlusUntil = null,
        overview = overview,
        remainingToThreshold = rewards.remainingToThreshold,
        tripEligibility = rewards.eligibility,
    )
}
