package com.rova.core.network.mapper

import com.rova.core.model.CommunityFootprint
import com.rova.core.model.Footprint
import com.rova.core.model.FootprintDraft
import com.rova.core.model.FootprintStatus
import com.rova.core.model.InsightCategory
import com.rova.core.model.InsightQuota
import com.rova.core.model.InsightSource
import com.rova.core.model.LocalAwarenessFeed
import com.rova.core.model.LocalAwarenessInsight
import com.rova.core.model.Page
import com.rova.core.model.PointsLedgerEntry
import com.rova.core.model.PointsReason
import com.rova.core.model.PointsWallet
import com.rova.core.network.call.Timestamps
import com.rova.core.network.call.toPage
import com.rova.core.network.dto.CommunityFootprintDto
import com.rova.core.network.dto.CommunityFootprintPageDto
import com.rova.core.network.dto.FootprintCreateRequestDto
import com.rova.core.network.dto.FootprintDto
import com.rova.core.network.dto.FootprintPageDto
import com.rova.core.network.dto.InsightCategoryDto
import com.rova.core.network.dto.InsightQuotaDto
import com.rova.core.network.dto.InsightSourceDto
import com.rova.core.network.dto.LocalAwarenessFeedDto
import com.rova.core.network.dto.LocalAwarenessItemDto
import com.rova.core.network.dto.PointsLedgerEntryDto
import com.rova.core.network.dto.PointsWalletDto

// Local Awareness

fun InsightCategoryDto.toDomain(): InsightCategory = InsightCategory(id = id, label = label)

fun InsightSourceDto.toDomain(): InsightSource = InsightSource(name = name, url = url)

fun InsightQuotaDto.toDomain(): InsightQuota = InsightQuota(
    limit = limit.coerceAtLeast(0),
    remaining = remaining.coerceIn(0, limit.coerceAtLeast(0)),
    resetsAt = Timestamps.parseOrNull(resetsAt),
)

/** `is_critical_safety` absent (proposal CC-03 not yet confirmed) means not flagged. */
fun LocalAwarenessItemDto.toDomain(): LocalAwarenessInsight = LocalAwarenessInsight(
    id = id,
    regionId = regionId,
    regionName = regionName,
    category = category.toDomain(),
    title = title,
    summary = summary,
    body = body,
    photo = photo?.toDomain(),
    source = source?.toDomain(),
    publishedAt = Timestamps.parseOrNull(publishedAt),
    asOf = Timestamps.parseOrNull(asOf),
    isCriticalSafety = isCriticalSafety == true,
)

/**
 * Proposal CC-03 fields are optional until Kiro Cloud confirms them:
 * - no `quota`: no quota is shown;
 * - no `can_refresh`: manual refresh is not offered (the server decides, never the client);
 * - no `sources_available`: sources are considered available only when items exist.
 */
fun LocalAwarenessFeedDto.toDomain(): LocalAwarenessFeed = LocalAwarenessFeed(
    regionId = regionId,
    regionName = regionName,
    categories = categories.map { it.toDomain() },
    items = items.map { it.toDomain() },
    quota = quota?.toDomain(),
    canRefresh = canRefresh == true,
    nextCursor = nextCursor?.takeIf { it.isNotBlank() },
    sourcesAvailable = sourcesAvailable ?: items.isNotEmpty(),
)

// Footprints

fun String?.toFootprintStatus(): FootprintStatus = when (this) {
    "approved" -> FootprintStatus.APPROVED
    "rejected" -> FootprintStatus.REJECTED
    // Unknown states are shown as pending: never as approved, never as earning points.
    else -> FootprintStatus.PENDING
}

fun FootprintDto.toDomain(): Footprint = Footprint(
    id = id,
    destinationId = destinationId,
    destinationName = destinationName,
    note = note,
    photo = photo?.toDomain(),
    createdAt = Timestamps.parse(createdAt, "created_at"),
    status = status.toFootprintStatus(),
    pointsAwarded = pointsAwarded.coerceAtLeast(0),
    rejectionReason = rejectionReason,
)

fun FootprintPageDto.toDomain(): Page<Footprint> = toPage { it.toDomain() }

fun CommunityFootprintDto.toDomain(): CommunityFootprint = CommunityFootprint(
    id = id,
    destinationId = destinationId,
    destinationName = destinationName,
    regionName = regionName,
    authorDisplayName = authorDisplayName,
    note = note,
    photo = photo?.toDomain(),
    createdAt = Timestamps.parse(createdAt, "created_at"),
)

fun CommunityFootprintPageDto.toDomain(): Page<CommunityFootprint> = toPage { it.toDomain() }

/**
 * [FootprintDraft.photoUri] is not sent: photo upload is not defined in the contract yet
 * (CONTRACT_COORDINATION.md CC-11). Location is never attached.
 */
fun FootprintDraft.toRequest(): FootprintCreateRequestDto = FootprintCreateRequestDto(
    destinationId = destinationId,
    note = note?.trim()?.takeIf { it.isNotEmpty() },
)

// Points (proposal CC-02)

fun String?.toPointsReason(): PointsReason = when (this) {
    "footprint_approved" -> PointsReason.FOOTPRINT_APPROVED
    "referral_verified" -> PointsReason.REFERRAL_VERIFIED
    "reversal" -> PointsReason.REVERSAL
    else -> PointsReason.ADJUSTMENT
}

fun PointsLedgerEntryDto.toDomain(): PointsLedgerEntry = PointsLedgerEntry(
    id = id,
    reason = reason.toPointsReason(),
    points = points,
    createdAt = Timestamps.parse(createdAt, "created_at"),
    description = description,
)

fun PointsWalletDto.toDomain(): PointsWallet = PointsWallet(
    balance = balance,
    footprintPoints = footprintPoints,
    referralPoints = referralPoints,
    history = history.map { it.toDomain() },
)
