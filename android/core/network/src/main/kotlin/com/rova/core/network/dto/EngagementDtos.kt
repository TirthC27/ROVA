package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import com.rova.core.network.call.FreshnessCarrier
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// ---- wishlist ----

/** `saved = false` is a tombstone, only returned in `since` sync responses; its destination is null. */
@Serializable
@SerialName("WishlistEntry")
data class WishlistEntryDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("saved") val saved: Boolean,
    @SerialName("updated_at") val updatedAt: String,
    @SerialName("destination") val destination: DestinationSummaryDto?,
)

@Serializable
@SerialName("WishlistPage")
data class WishlistPageDto(
    @SerialName("items") override val items: List<WishlistEntryDto>,
    @SerialName("next_cursor") override val nextCursor: String?,
    /** Pass as `since` on the next sync. */
    @SerialName("sync_token") val syncToken: String,
) : CursorPageDto<WishlistEntryDto>

// ---- footprints ----

@Serializable
@SerialName("Footprint")
data class FootprintDto(
    @SerialName("id") val id: String,
    @SerialName("destination") val destination: DestinationSummaryDto,
    @SerialName("visited_at") val visitedAt: String,
    @SerialName("location_verified") val locationVerified: Boolean,
    @SerialName("visibility") val visibility: FootprintVisibilityDto,
    @SerialName("experience_tags") val experienceTags: List<ExperienceTagDto>,
    @SerialName("review") val review: String?,
    @SerialName("sticker_id") val stickerId: String? = null,
    @SerialName("photo_url") val photoUrl: String?,
    /** 0 or 1. */
    @SerialName("points_awarded") val pointsAwarded: Int,
    @SerialName("same_experience_count") val sameExperienceCount: Int,
    @SerialName("helpful_count") val helpfulCount: Int,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
@SerialName("FootprintPage")
data class FootprintPageDto(
    @SerialName("items") override val items: List<FootprintDto>,
    @SerialName("next_cursor") override val nextCursor: String?,
) : CursorPageDto<FootprintDto>

/**
 * `POST /footprints`. The device fix verifies presence inside the destination geofence and is
 * never stored by the server. Never logged.
 */
@Serializable
@SerialName("FootprintCreate")
data class FootprintCreateDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("current_lat") val currentLat: Double,
    @SerialName("current_lon") val currentLon: Double,
    /** (0, 200] metres. */
    @SerialName("accuracy_m") val accuracyM: Double,
    @SerialName("observed_at") val observedAt: String,
    /** At most 6. */
    @SerialName("experience_tags") val experienceTags: List<ExperienceTagDto> = emptyList(),
    @SerialName("review") val review: String? = null,
    @SerialName("share_with_community") val shareWithCommunity: Boolean = false,
    /** Id from `POST /media` (0.3.0). */
    @SerialName("sticker_id") val stickerId: StickerDto? = null,
    @SerialName("photo_upload_id") val photoUploadId: String? = null,
) {
    override fun toString(): String = "FootprintCreateDto(destinationId=$destinationId, <redacted>)"
}

/** `PATCH /footprints/{id}`. An explicit null `review` removes the review. */
@Serializable
@SerialName("FootprintUpdate")
data class FootprintUpdateDto(
    @SerialName("experience_tags") val experienceTags: PatchField<List<ExperienceTagDto>> = PatchField.Absent,
    @SerialName("review") val review: PatchField<String> = PatchField.Absent,
    @SerialName("share_with_community") val shareWithCommunity: PatchField<Boolean> = PatchField.Absent,
    /** Id from `POST /media` (0.3.0); an explicit null removes the photo. */
    @SerialName("photo_upload_id") val photoUploadId: PatchField<String> = PatchField.Absent,
)

/** Anonymous: no author identity, and only the visit date is exposed. */
@Serializable
@SerialName("CommunityFootprint")
data class CommunityFootprintDto(
    @SerialName("id") val id: String,
    @SerialName("destination") val destination: DestinationSummaryDto,
    @SerialName("experience_tags") val experienceTags: List<ExperienceTagDto>,
    @SerialName("review") val review: String?,
    @SerialName("sticker_id") val stickerId: String? = null,
    @SerialName("photo_url") val photoUrl: String?,
    @SerialName("verified") val verified: Boolean,
    /** ISO 8601 date. */
    @SerialName("visited_on") val visitedOn: String,
    @SerialName("same_experience_count") val sameExperienceCount: Int,
    @SerialName("helpful_count") val helpfulCount: Int,
    @SerialName("my_reactions") val myReactions: List<ReactionKindDto>,
)

@Serializable
@SerialName("CommunityFootprintPage")
data class CommunityFootprintPageDto(
    @SerialName("items") override val items: List<CommunityFootprintDto>,
    @SerialName("next_cursor") override val nextCursor: String?,
    @SerialName("freshness") override val freshness: FreshnessDto,
) : CursorPageDto<CommunityFootprintDto>, FreshnessCarrier

@Serializable
@SerialName("TagCount")
data class TagCountDto(
    @SerialName("tag") val tag: ExperienceTagDto,
    @SerialName("count") val count: Int,
)

/** Small cohorts are suppressed: `footprint_count` is null and `suppressed` is true. */
@Serializable
@SerialName("CommunitySummary")
data class CommunitySummaryDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("footprint_count") val footprintCount: Int?,
    @SerialName("tags") val tags: List<TagCountDto>,
    @SerialName("suppressed") val suppressed: Boolean,
)

@Serializable
@SerialName("ReactionCounts")
data class ReactionCountsDto(
    @SerialName("same_experience_count") val sameExperienceCount: Int,
    @SerialName("helpful_count") val helpfulCount: Int,
    @SerialName("my_reactions") val myReactions: List<ReactionKindDto>,
)
