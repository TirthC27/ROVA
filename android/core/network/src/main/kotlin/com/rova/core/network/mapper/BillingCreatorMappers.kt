package com.rova.core.network.mapper

import com.rova.core.model.CreatorApplication
import com.rova.core.model.CreatorApplicationDraft
import com.rova.core.model.CreatorApplicationStatus
import com.rova.core.model.CreatorDashboard
import com.rova.core.model.EntitlementSource
import com.rova.core.model.Entitlements
import com.rova.core.model.Page
import com.rova.core.model.Plan
import com.rova.core.model.PlanKind
import com.rova.core.model.Referral
import com.rova.core.network.call.Timestamps
import com.rova.core.network.call.toPage
import com.rova.core.network.dto.CreatorApplicationDto
import com.rova.core.network.dto.CreatorApplicationRequestDto
import com.rova.core.network.dto.CreatorMeDto
import com.rova.core.network.dto.EntitlementsDto
import com.rova.core.network.dto.PlanCatalogDto
import com.rova.core.network.dto.PlanDto
import com.rova.core.network.dto.ReferralDto
import com.rova.core.network.dto.ReferralPageDto
import java.time.Instant

// Plans and entitlements

/** Plans of an unknown kind map to null and are not offered. Prices are never invented. */
fun PlanDto.toDomainOrNull(): Plan? {
    val kind = when (kind) {
        "monthly" -> PlanKind.MONTHLY
        "trip_pass" -> PlanKind.TRIP_PASS
        else -> return null
    }
    return Plan(
        id = id,
        kind = kind,
        market = market,
        title = title,
        price = price?.toDomain(),
        pricePerDay = pricePerDay?.toDomain(),
        minDays = minDays,
        maxDays = maxDays,
        storeProductId = storeProductId?.takeIf { it.isNotBlank() },
        features = features.mapNotNull { it.toPlusFeatureOrNull() }.toSet(),
    )
}

fun PlanCatalogDto.toDomain(): List<Plan> = plans.mapNotNull { it.toDomainOrNull() }

fun String?.toEntitlementSource(): EntitlementSource = when (this) {
    "subscription" -> EntitlementSource.SUBSCRIPTION
    "trip_pass" -> EntitlementSource.TRIP_PASS
    "creator_complimentary" -> EntitlementSource.CREATOR_COMPLIMENTARY
    else -> EntitlementSource.NONE
}

/**
 * Server-authoritative entitlements. Unknown feature values are dropped (never granted).
 * `fetchedAt` is the server's `as_of`, or [now] when the server did not send one.
 */
fun EntitlementsDto.toDomain(now: Instant = Instant.now()): Entitlements = Entitlements(
    features = features.mapNotNull { it.toPlusFeatureOrNull() }.toSet(),
    source = source.toEntitlementSource(),
    expiresAt = Timestamps.parseOrNull(expiresAt),
    offlineValidUntil = Timestamps.parseOrNull(offlineValidUntil),
    fetchedAt = Timestamps.parseOrNull(asOf) ?: now,
)

// Creators

/** Unknown application states are treated as pending: they never grant creator benefits. */
fun String?.toCreatorApplicationStatus(): CreatorApplicationStatus = when (this) {
    "none" -> CreatorApplicationStatus.NONE
    "pending" -> CreatorApplicationStatus.PENDING
    "approved" -> CreatorApplicationStatus.APPROVED
    "rejected" -> CreatorApplicationStatus.REJECTED
    else -> CreatorApplicationStatus.PENDING
}

fun CreatorApplicationDto.toDomain(): CreatorApplication = CreatorApplication(
    id = id,
    status = status.toCreatorApplicationStatus(),
    submittedAt = Timestamps.parseOrNull(submittedAt),
    decidedAt = Timestamps.parseOrNull(decidedAt),
    rejectionReason = rejectionReason,
)

/** `CreatorRepository.myApplication()`: null when the user never applied. */
fun CreatorMeDto.toApplicationOrNull(): CreatorApplication? = application?.toDomain()

/** Dashboard figures exactly as reported. Eligibility is for owner review only. */
fun CreatorMeDto.toDashboard(): CreatorDashboard = CreatorDashboard(
    status = status.toCreatorApplicationStatus(),
    referralCode = referralCode,
    referralLink = referralLink,
    verifiedReferrals = verifiedReferrals,
    pendingReferrals = pendingReferrals,
    reversedReferrals = reversedReferrals,
    activePayingSubscribers = activePayingSubscribers,
    tripEligibilityThreshold = tripEligibilityThreshold,
    tripEligibleForReview = tripEligibleForReview,
    points = points,
    complimentaryPlusUntil = Timestamps.parseOrNull(complimentaryPlusUntil),
)

/** Status is kept as the server's string (the domain type is a String). */
fun ReferralDto.toDomain(): Referral = Referral(
    id = id,
    status = status,
    createdAt = Timestamps.parse(createdAt, "created_at"),
    verifiedAt = Timestamps.parseOrNull(verifiedAt),
    reversedAt = Timestamps.parseOrNull(reversedAt),
    reversalReason = reversalReason,
)

fun ReferralPageDto.toDomain(): Page<Referral> = toPage { it.toDomain() }

fun CreatorApplicationDraft.toRequest(): CreatorApplicationRequestDto = CreatorApplicationRequestDto(
    instagramHandle = instagramHandle?.trim()?.removePrefix("@")?.takeIf { it.isNotEmpty() },
    instagramFollowers = instagramFollowers?.takeIf { it >= 0 },
    xHandle = xHandle?.trim()?.removePrefix("@")?.takeIf { it.isNotEmpty() },
    xFollowers = xFollowers?.takeIf { it >= 0 },
    audienceDescription = audienceDescription?.trim()?.takeIf { it.isNotEmpty() },
    contentLinks = contentLinks.map { it.trim() }.filter { it.isNotEmpty() },
)
