package com.rova.core.network.mapper

import com.rova.core.model.CommunityExperienceSummary
import com.rova.core.model.CommunityFootprint
import com.rova.core.model.CommunityFootprintSort
import com.rova.core.model.ExperienceTag
import com.rova.core.model.Footprint
import com.rova.core.model.FootprintDraft
import com.rova.core.model.FootprintUpdate
import com.rova.core.model.FootprintVisibility
import com.rova.core.model.PointsLedgerEntry
import com.rova.core.model.PointsReason
import com.rova.core.model.PointsWallet
import com.rova.core.model.ReactionCounts
import com.rova.core.model.ReactionKind
import com.rova.core.model.TagCount
import com.rova.core.model.WishlistChange
import com.rova.core.model.WishlistItem
import com.rova.core.model.WishlistSyncPage
import com.rova.core.network.call.Timestamps
import com.rova.core.network.dto.CommunityFootprintDto
import com.rova.core.network.dto.CommunitySortDto
import com.rova.core.network.dto.CommunitySummaryDto
import com.rova.core.network.dto.ExperienceTagDto
import com.rova.core.network.dto.FootprintCreateDto
import com.rova.core.network.dto.FootprintDto
import com.rova.core.network.dto.FootprintUpdateDto
import com.rova.core.network.dto.FootprintVisibilityDto
import com.rova.core.network.dto.LedgerEntryDto
import com.rova.core.network.dto.LedgerReasonDto
import com.rova.core.network.dto.PatchField
import com.rova.core.network.dto.ReactionCountsDto
import com.rova.core.network.dto.ReactionKindDto
import com.rova.core.network.dto.RewardsDto
import com.rova.core.network.dto.WishlistEntryDto
import com.rova.core.network.dto.WishlistPageDto

// ---- wishlist ----

fun WishlistEntryDto.toDomain(): WishlistChange = WishlistChange(
    destinationId = destinationId,
    saved = saved,
    updatedAt = Timestamps.parse(updatedAt, "WishlistEntry.updated_at"),
    destination = destination?.toDomain(),
)

fun WishlistPageDto.toDomain(): WishlistSyncPage = WishlistSyncPage(
    changes = items.map { it.toDomain() },
    nextCursor = nextCursor?.takeIf { it.isNotBlank() },
    syncToken = Timestamps.parse(syncToken, "WishlistPage.sync_token"),
)

/** A saved entry as a list item; null for tombstones (nothing to show). */
fun WishlistChange.toWishlistItemOrNull(pendingSync: Boolean = false): WishlistItem? {
    val summary = destination ?: return null
    return if (saved) WishlistItem(destination = summary, addedAt = updatedAt, pendingSync = pendingSync) else null
}

// ---- footprints ----

fun ExperienceTagDto.toDomainOrNull(): ExperienceTag? = when (this) {
    ExperienceTagDto.PEACEFUL -> ExperienceTag.PEACEFUL
    ExperienceTagDto.HIDDEN_GEM -> ExperienceTag.HIDDEN_GEM
    ExperienceTagDto.WORTH_VISITING -> ExperienceTag.WORTH_VISITING
    ExperienceTagDto.OVERCROWDED -> ExperienceTag.OVERCROWDED
    ExperienceTagDto.DIFFICULT_TO_REACH -> ExperienceTag.DIFFICULT_TO_REACH
    ExperienceTagDto.BEAUTIFUL_VIEWS -> ExperienceTag.BEAUTIFUL_VIEWS
    ExperienceTagDto.UNKNOWN -> null
}

fun ExperienceTag.toDto(): ExperienceTagDto = when (this) {
    ExperienceTag.PEACEFUL -> ExperienceTagDto.PEACEFUL
    ExperienceTag.HIDDEN_GEM -> ExperienceTagDto.HIDDEN_GEM
    ExperienceTag.WORTH_VISITING -> ExperienceTagDto.WORTH_VISITING
    ExperienceTag.OVERCROWDED -> ExperienceTagDto.OVERCROWDED
    ExperienceTag.DIFFICULT_TO_REACH -> ExperienceTagDto.DIFFICULT_TO_REACH
    ExperienceTag.BEAUTIFUL_VIEWS -> ExperienceTagDto.BEAUTIFUL_VIEWS
}

fun ReactionKindDto.toDomainOrNull(): ReactionKind? = when (this) {
    ReactionKindDto.SAME_EXPERIENCE -> ReactionKind.SAME_EXPERIENCE
    ReactionKindDto.HELPFUL -> ReactionKind.HELPFUL
    ReactionKindDto.UNKNOWN -> null
}

fun ReactionKind.toDto(): ReactionKindDto = when (this) {
    ReactionKind.SAME_EXPERIENCE -> ReactionKindDto.SAME_EXPERIENCE
    ReactionKind.HELPFUL -> ReactionKindDto.HELPFUL
}

fun CommunityFootprintSort.toDto(): CommunitySortDto = when (this) {
    CommunityFootprintSort.NEARBY -> CommunitySortDto.NEARBY
    CommunityFootprintSort.RECENT -> CommunitySortDto.RECENT
    CommunityFootprintSort.DISCOVERIES -> CommunitySortDto.DISCOVERIES
}

fun FootprintDto.toDomain(): Footprint = Footprint(
    id = id,
    destination = destination.toDomain(),
    visitedAt = Timestamps.parse(visitedAt, "Footprint.visited_at"),
    locationVerified = locationVerified,
    // An unknown visibility is treated as private: never claim something is shared.
    visibility = if (visibility == FootprintVisibilityDto.COMMUNITY) FootprintVisibility.COMMUNITY else FootprintVisibility.PRIVATE,
    experienceTags = experienceTags.mapNotNull { it.toDomainOrNull() }.toSet(),
    review = review,
    photoUrl = photoUrl,
    stickerId = stickerId,
    pointsAwarded = pointsAwarded,
    sameExperienceCount = sameExperienceCount,
    helpfulCount = helpfulCount,
    createdAt = Timestamps.parse(createdAt, "Footprint.created_at"),
)

fun CommunityFootprintDto.toDomain(): CommunityFootprint = CommunityFootprint(
    id = id,
    destination = destination.toDomain(),
    experienceTags = experienceTags.mapNotNull { it.toDomainOrNull() }.toSet(),
    review = review,
    photoUrl = photoUrl,
    stickerId = stickerId,
    verified = verified,
    visitedOn = Timestamps.parseDate(visitedOn, "CommunityFootprint.visited_on"),
    sameExperienceCount = sameExperienceCount,
    helpfulCount = helpfulCount,
    myReactions = myReactions.mapNotNull { it.toDomainOrNull() }.toSet(),
)

/** Suppressed summaries never expose a count. Tags of unknown kinds are dropped. */
fun CommunitySummaryDto.toDomain(): CommunityExperienceSummary = CommunityExperienceSummary(
    destinationId = destinationId,
    footprintCount = if (suppressed) null else footprintCount,
    tags = tags.mapNotNull { tag -> tag.tag.toDomainOrNull()?.let { TagCount(it, tag.count) } },
    suppressed = suppressed,
)

fun ReactionCountsDto.toDomain(): ReactionCounts = ReactionCounts(
    sameExperienceCount = sameExperienceCount,
    helpfulCount = helpfulCount,
    myReactions = myReactions.mapNotNull { it.toDomainOrNull() }.toSet(),
)

/** At most 6 tags (contract `maxItems`). The device fix is sent unrounded: it verifies presence. */
fun FootprintDraft.toDto(): FootprintCreateDto = FootprintCreateDto(
    destinationId = destinationId,
    currentLat = currentLocation.latitude,
    currentLon = currentLocation.longitude,
    accuracyM = accuracyMeters,
    observedAt = Timestamps.format(observedAt),
    experienceTags = experienceTags.sortedBy { it.ordinal }.take(MAX_EXPERIENCE_TAGS).map { it.toDto() },
    review = review,
    shareWithCommunity = shareWithCommunity,
    stickerId = stickerId?.let { id -> com.rova.core.network.dto.StickerDto.entries.first { it.wire == id } },
    photoUploadId = photoUploadId,
)

const val MAX_EXPERIENCE_TAGS = 6

fun FootprintUpdate.toDto(): FootprintUpdateDto = FootprintUpdateDto(
    experienceTags = experienceTags
        ?.let { tags -> PatchField.of(tags.sortedBy { it.ordinal }.take(MAX_EXPERIENCE_TAGS).map { it.toDto() }) }
        ?: PatchField.Absent,
    review = when {
        clearReview -> PatchField.of<String>(null)
        review != null -> PatchField.of(review)
        else -> PatchField.Absent
    },
    shareWithCommunity = PatchField.ifNotNull(shareWithCommunity),
)

// ---- points (GET /creators/rewards) ----

fun LedgerReasonDto.toDomain(): PointsReason = when (this) {
    LedgerReasonDto.QUALIFYING_FOOTPRINT -> PointsReason.QUALIFYING_FOOTPRINT
    LedgerReasonDto.VERIFIED_REFERRAL -> PointsReason.VERIFIED_REFERRAL
    LedgerReasonDto.REVERSAL -> PointsReason.REVERSAL
    LedgerReasonDto.ADJUSTMENT -> PointsReason.ADJUSTMENT
    LedgerReasonDto.UNKNOWN -> PointsReason.UNKNOWN
}

fun LedgerEntryDto.toDomain(): PointsLedgerEntry = PointsLedgerEntry(
    id = id.toString(),
    reason = reason.toDomain(),
    points = delta,
    createdAt = Timestamps.parse(createdAt, "LedgerEntry.created_at"),
    description = null,
    sourceType = sourceType,
)

/** The balance is the server's; per-reason totals are not reported, so they stay null. */
fun RewardsDto.toWallet(): PointsWallet = PointsWallet(
    balance = pointsBalance,
    footprintPoints = null,
    referralPoints = null,
    history = recentEntries.map { it.toDomain() },
    nextCursor = nextCursor?.takeIf { it.isNotBlank() },
    note = note,
)
