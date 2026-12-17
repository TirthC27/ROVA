package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import com.rova.core.network.call.FreshnessDto
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// /explore, /search, /destinations/{id}, /hidden-gems (proposal CC-01)

@Serializable
@SerialName("DestinationSummary")
data class DestinationSummaryDto(
    @SerialName("id") val id: String,
    @SerialName("name") val name: String,
    @SerialName("region_name") val regionName: String? = null,
    @SerialName("location") val location: GeoPointDto? = null,
    @SerialName("cover_photo") val coverPhoto: PhotoDto? = null,
    @SerialName("crowd") val crowd: CrowdConditionDto? = null,
    @SerialName("distance_m") val distanceM: Double? = null,
    @SerialName("travel_minutes") val travelMinutes: Int? = null,
)

@Serializable
@SerialName("Destination")
data class DestinationDto(
    @SerialName("id") val id: String,
    @SerialName("name") val name: String,
    @SerialName("region_name") val regionName: String? = null,
    @SerialName("description") val description: String? = null,
    @SerialName("location") val location: GeoPointDto? = null,
    @SerialName("photos") val photos: List<PhotoDto> = emptyList(),
    @SerialName("crowd") val crowd: CrowdConditionDto? = null,
    @SerialName("best_time_text") val bestTimeText: String? = null,
    @SerialName("is_wishlisted") val isWishlisted: Boolean,
    @SerialName("related") val related: List<DestinationSummaryDto> = emptyList(),
    @SerialName("updated_at") val updatedAt: String? = null,
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto

@Serializable
@SerialName("CommunityFootprintSummary")
data class CommunityFootprintSummaryDto(
    @SerialName("recent") val recent: List<CommunityFootprintDto> = emptyList(),
    @SerialName("total_count") val totalCount: Int? = null,
)

@Serializable
@SerialName("ExploreFeed")
data class ExploreFeedDto(
    @SerialName("area") val area: AreaDto? = null,
    @SerialName("featured") val featured: DestinationSummaryDto? = null,
    @SerialName("nearby_favourites") val nearbyFavourites: List<DestinationSummaryDto> = emptyList(),
    @SerialName("discovery") val discovery: List<DestinationSummaryDto> = emptyList(),
    @SerialName("local_awareness_preview") val localAwarenessPreview: List<LocalAwarenessItemDto> = emptyList(),
    @SerialName("community_footprints_preview") val communityFootprintsPreview: CommunityFootprintSummaryDto? = null,
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto

@Serializable
@SerialName("SearchResult")
data class SearchResultDto(
    @SerialName("kind") val kind: String,
    @SerialName("id") val id: String,
    @SerialName("title") val title: String,
    @SerialName("subtitle") val subtitle: String? = null,
    @SerialName("location") val location: GeoPointDto? = null,
    @SerialName("area") val area: AreaDto? = null,
)

@Serializable
@SerialName("SearchResultPage")
data class SearchResultPageDto(
    @SerialName("items") override val items: List<SearchResultDto> = emptyList(),
    @SerialName("next_cursor") override val nextCursor: String? = null,
) : CursorPageDto<SearchResultDto>

@Serializable
@SerialName("HiddenGem")
data class HiddenGemDto(
    @SerialName("id") val id: String,
    @SerialName("destination") val destination: DestinationSummaryDto,
    @SerialName("summary") val summary: String? = null,
    @SerialName("why_hidden") val whyHidden: String? = null,
)

@Serializable
@SerialName("HiddenGemPage")
data class HiddenGemPageDto(
    @SerialName("items") override val items: List<HiddenGemDto> = emptyList(),
    @SerialName("next_cursor") override val nextCursor: String? = null,
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : CursorPageDto<HiddenGemDto>, FreshnessDto

// /wishlist

@Serializable
@SerialName("WishlistItem")
data class WishlistItemDto(
    @SerialName("destination") val destination: DestinationSummaryDto,
    @SerialName("added_at") val addedAt: String,
)

@Serializable
@SerialName("WishlistPage")
data class WishlistPageDto(
    @SerialName("items") override val items: List<WishlistItemDto> = emptyList(),
    @SerialName("next_cursor") override val nextCursor: String? = null,
) : CursorPageDto<WishlistItemDto>

@Serializable
@SerialName("WishlistAddRequest")
data class WishlistAddRequestDto(
    @SerialName("destination_id") val destinationId: String,
)
