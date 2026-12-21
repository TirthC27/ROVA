package com.rova.core.model

import java.time.Instant
import java.time.LocalDate

/** Contract experience tags for footprints. */
enum class ExperienceTag { PEACEFUL, HIDDEN_GEM, WORTH_VISITING, OVERCROWDED, DIFFICULT_TO_REACH, BEAUTIFUL_VIEWS }

enum class FootprintVisibility { PRIVATE, COMMUNITY }

/** Contract reaction kinds (`PUT/DELETE /footprints/{id}/reactions/{kind}`). */
enum class ReactionKind { SAME_EXPERIENCE, HELPFUL }

/**
 * A footprint the signed-in user left (contract `Footprint`). Footprints are verified by the
 * device location at creation; there is no review status. Points (0 or 1) are credited by the server.
 */
data class Footprint(
    val id: EntityId,
    val destination: DestinationSummary,
    val visitedAt: Instant,
    val locationVerified: Boolean,
    val visibility: FootprintVisibility,
    val experienceTags: Set<ExperienceTag>,
    val review: String?,
    /** Always null until photo uploads exist (B-18). */
    val photoUrl: String?,
    val pointsAwarded: Int,
    val sameExperienceCount: Int,
    val helpfulCount: Int,
    val createdAt: Instant,
    val stickerId: String? = null,
)

/**
 * Public community footprint (contract `CommunityFootprint`). Anonymous: no author identity, and
 * only the visit date is exposed.
 */
data class CommunityFootprint(
    val id: EntityId,
    val destination: DestinationSummary,
    val experienceTags: Set<ExperienceTag>,
    val review: String?,
    val photoUrl: String?,
    val verified: Boolean,
    val visitedOn: LocalDate,
    val sameExperienceCount: Int,
    val helpfulCount: Int,
    val myReactions: Set<ReactionKind>,
    val stickerId: String? = null,
)

/** A client-composed preview of community footprints for the Explore screen. */
data class CommunityFootprintSummary(
    val recent: List<CommunityFootprint>,
    /** Null: the contract reports no total count for an area. */
    val totalCount: Int?,
)

/** Contract `GET /footprints/community?sort=`. */
enum class CommunityFootprintSort { NEARBY, RECENT, DISCOVERIES }

/** Contract `TagCount`. */
data class TagCount(val tag: ExperienceTag, val count: Int)

/**
 * Aggregated experience tags for one destination (contract `CommunitySummary`). When [suppressed]
 * is true there are fewer footprints than the minimum cohort and [footprintCount] is null.
 */
data class CommunityExperienceSummary(
    val destinationId: EntityId,
    val footprintCount: Int?,
    val tags: List<TagCount>,
    val suppressed: Boolean,
)

/** Contract `ReactionCounts`. */
data class ReactionCounts(val sameExperienceCount: Int, val helpfulCount: Int, val myReactions: Set<ReactionKind>)

/**
 * Draft for `POST /footprints`. The device fix verifies presence and is never stored by the
 * server. Location is never attached implicitly: the caller passes a fix it obtained with permission.
 */
data class FootprintDraft(
    val destinationId: EntityId,
    val currentLocation: Coordinates,
    /** Horizontal accuracy in metres; the server accepts (0, 200]. */
    val accuracyMeters: Double,
    val observedAt: Instant,
    val experienceTags: Set<ExperienceTag> = emptySet(),
    val review: String? = null,
    /** Requires the `community_sharing` consent and a verified location. */
    val shareWithCommunity: Boolean = false,
    val stickerId: String? = null,
    val photoUploadId: String? = null,
) {
    override fun toString(): String = "FootprintDraft(destinationId=$destinationId, location=<redacted>)"
}

/** `PATCH /footprints/{id}`. Null fields are left unchanged; [clearReview] removes the review. */
data class FootprintUpdate(
    val experienceTags: Set<ExperienceTag>? = null,
    val review: String? = null,
    val clearReview: Boolean = false,
    val shareWithCommunity: Boolean? = null,
)

/** ROVA Points balance and history as reported by the server (`GET /creators/rewards`). */
data class PointsWallet(
    val balance: Int,
    /** Not reported by contract 0.2.0 (no per-reason totals); null. */
    val footprintPoints: Int?,
    /** Not reported by contract 0.2.0 (no per-reason totals); null. */
    val referralPoints: Int?,
    val history: List<PointsLedgerEntry>,
    val nextCursor: String? = null,
    /** Server note, e.g. "Rewards are reviewed manually...". */
    val note: String? = null,
)

/** Contract `LedgerEntry.reason`. */
enum class PointsReason { QUALIFYING_FOOTPRINT, VERIFIED_REFERRAL, REVERSAL, ADJUSTMENT, UNKNOWN }

data class PointsLedgerEntry(
    val id: EntityId,
    val reason: PointsReason,
    /** Signed delta; reversals are negative. */
    val points: Int,
    val createdAt: Instant,
    /** Not provided by the contract; null. */
    val description: String?,
    /** Contract `source_type`, e.g. `footprint` or `referral`. */
    val sourceType: String? = null,
)
