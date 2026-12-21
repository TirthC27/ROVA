package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import com.rova.core.network.call.FreshnessCarrier
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Local Awareness: community tips (ADR-B011), not an official or live feed. */

@Serializable
@SerialName("LocalAwarenessCategory")
data class LocalAwarenessCategoryItemDto(
    @SerialName("code") val code: LocalAwarenessCategoryDto,
    @SerialName("label") val label: String,
)

@Serializable
@SerialName("LocalAwarenessAuthor")
data class LocalAwarenessAuthorDto(
    @SerialName("display_name") val displayName: String?,
)

@Serializable
@SerialName("LocalAwarenessVotes")
data class LocalAwarenessVotesDto(
    @SerialName("up") val up: Int,
    @SerialName("down") val down: Int,
    /** `1`, `-1` or null. */
    @SerialName("my_vote") val myVote: Int?,
)

@Serializable
@SerialName("LocalAwarenessItem")
data class LocalAwarenessItemDto(
    @SerialName("id") val id: String,
    @SerialName("category") val category: LocalAwarenessCategoryDto,
    @SerialName("category_label") val categoryLabel: String,
    @SerialName("title") val title: String,
    @SerialName("body") val body: String,
    @SerialName("location_label") val locationLabel: String,
    /** Subject location, coarsened to about 110 m. */
    @SerialName("location") val location: GeoPointDto,
    @SerialName("place") val place: PlaceRefDto?,
    @SerialName("destination_id") val destinationId: String?,
    @SerialName("sticker_id") val stickerId: String? = null,
    @SerialName("photo_url") val photoUrl: String?,
    @SerialName("author") val author: LocalAwarenessAuthorDto,
    @SerialName("location_verified") val locationVerified: Boolean,
    @SerialName("votes") val votes: LocalAwarenessVotesDto,
    @SerialName("created_at") val createdAt: String,
    @SerialName("valid_until") val validUntil: String,
    @SerialName("is_mine") val isMine: Boolean,
)

@Serializable
@SerialName("LocalAwarenessFeed")
data class LocalAwarenessFeedDto(
    @SerialName("categories") val categories: List<LocalAwarenessCategoryItemDto>,
    @SerialName("items") override val items: List<LocalAwarenessItemDto>,
    @SerialName("next_cursor") override val nextCursor: String?,
    /** Always `community_reports`. */
    @SerialName("coverage") val coverage: String = COVERAGE_COMMUNITY_REPORTS,
    @SerialName("freshness") override val freshness: FreshnessDto,
) : CursorPageDto<LocalAwarenessItemDto>, FreshnessCarrier {
    companion object {
        const val COVERAGE_COMMUNITY_REPORTS: String = "community_reports"
    }
}

/**
 * `POST /local-awareness`. `current_*` is the author's device fix, used only to verify presence
 * (within 5 km of the subject) and never stored by the server. Never logged.
 */
@Serializable
@SerialName("LocalAwarenessCreate")
data class LocalAwarenessCreateDto(
    @SerialName("category") val category: LocalAwarenessCategoryDto,
    @SerialName("title") val title: String,
    @SerialName("body") val body: String,
    @SerialName("location_label") val locationLabel: String,
    @SerialName("lat") val lat: Double,
    @SerialName("lon") val lon: Double,
    @SerialName("current_lat") val currentLat: Double,
    @SerialName("current_lon") val currentLon: Double,
    @SerialName("current_accuracy_m") val currentAccuracyM: Double,
    @SerialName("place_id") val placeId: String? = null,
    @SerialName("destination_id") val destinationId: String? = null,
    /** Id from `POST /media` (0.3.0). */
    @SerialName("sticker_id") val stickerId: StickerDto? = null,
    @SerialName("photo_upload_id") val photoUploadId: String? = null,
) {
    override fun toString(): String = "LocalAwarenessCreateDto(category=$category, <redacted>)"
}

@Serializable
@SerialName("VoteRequest")
data class VoteRequestDto(
    /** `1` (up) or `-1` (down). */
    @SerialName("value") val value: Int,
)

@Serializable
@SerialName("FlagRequest")
data class FlagRequestDto(
    @SerialName("reason") val reason: FlagReasonDto,
)
