package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import com.rova.core.network.call.FreshnessCarrier
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
@SerialName("DestinationSummary")
data class DestinationSummaryDto(
    @SerialName("id") val id: String,
    @SerialName("name") val name: String,
    @SerialName("category") val category: String,
    @SerialName("category_label") val categoryLabel: String,
    @SerialName("location") val location: GeoPointDto,
    @SerialName("place") val place: PlaceRefDto?,
    @SerialName("country_code") val countryCode: String,
    @SerialName("distance_m") val distanceM: Double?,
    /** Null when no genuine licensed photo is available. */
    @SerialName("primary_photo") val primaryPhoto: PhotoDto?,
    @SerialName("is_hidden_gem") val isHiddenGem: Boolean,
    /** Null only when crowd lookup was not requested. */
    @SerialName("crowd") val crowd: CrowdConditionDto?,
)

@Serializable
@SerialName("DestinationPage")
data class DestinationPageDto(
    @SerialName("items") override val items: List<DestinationSummaryDto>,
    @SerialName("next_cursor") override val nextCursor: String?,
    @SerialName("freshness") override val freshness: FreshnessDto,
) : CursorPageDto<DestinationSummaryDto>, FreshnessCarrier

@Serializable
@SerialName("WeeklyHours")
data class WeeklyHoursDto(
    /** 0 = Monday. */
    @SerialName("day") val day: Int,
    @SerialName("open") val open: String,
    @SerialName("close") val close: String,
)

@Serializable
@SerialName("OpeningHours")
data class OpeningHoursDto(
    @SerialName("status") val status: OpeningHoursStatusDto,
    @SerialName("timezone") val timezone: String?,
    @SerialName("weekly") val weekly: List<WeeklyHoursDto>,
    @SerialName("open_now") val openNow: Boolean?,
    @SerialName("verified_at") val verifiedAt: String?,
    @SerialName("source_name") val sourceName: String?,
)

/** Hand-off to an installed navigation app. ROVA has no offline turn-by-turn routing. */
@Serializable
@SerialName("Navigation")
data class NavigationDto(
    @SerialName("destination") val destination: GeoPointDto,
    @SerialName("geo_uri") val geoUri: String,
    @SerialName("offline_routing_available") val offlineRoutingAvailable: Boolean = false,
) {
    override fun toString(): String = "NavigationDto(<redacted>)"
}

@Serializable
@SerialName("DestinationDetail")
data class DestinationDetailDto(
    @SerialName("id") val id: String,
    @SerialName("name") val name: String,
    @SerialName("category") val category: String,
    @SerialName("category_label") val categoryLabel: String,
    @SerialName("location") val location: GeoPointDto,
    @SerialName("place") val place: PlaceRefDto?,
    @SerialName("country_code") val countryCode: String,
    @SerialName("distance_m") val distanceM: Double?,
    @SerialName("primary_photo") val primaryPhoto: PhotoDto?,
    @SerialName("is_hidden_gem") val isHiddenGem: Boolean,
    @SerialName("crowd") val crowd: CrowdConditionDto?,
    @SerialName("description") val description: String?,
    @SerialName("description_attribution") val descriptionAttribution: DiscoveryAttributionDto?,
    @SerialName("photos") val photos: List<PhotoDto>,
    @SerialName("opening_hours") val openingHours: OpeningHoursDto,
    @SerialName("provenance") val provenance: DiscoveryAttributionDto,
    @SerialName("related") val related: List<DestinationSummaryDto>,
    @SerialName("navigation") val navigation: NavigationDto,
    /** Null for anonymous requests. */
    @SerialName("in_wishlist") val inWishlist: Boolean?,
    @SerialName("updated_at") val updatedAt: String,
)

@Serializable
@SerialName("ExploreSection")
data class ExploreSectionDto(
    @SerialName("key") val key: ExploreSectionKeyDto,
    @SerialName("title") val title: String,
    @SerialName("ranking_basis") val rankingBasis: RankingBasisDto,
    @SerialName("availability") val availability: AvailabilityStatusDto,
    @SerialName("items") val items: List<DestinationSummaryDto>,
)

@Serializable
@SerialName("ExploreResponse")
data class ExploreResponseDto(
    @SerialName("origin") val origin: GeoPointDto?,
    @SerialName("place") val place: PlaceRefDto?,
    @SerialName("sections") val sections: List<ExploreSectionDto>,
    @SerialName("hidden_gems") val hiddenGems: HiddenGemsAccessDto,
    @SerialName("freshness") override val freshness: FreshnessDto,
) : FreshnessCarrier

@Serializable
@SerialName("SearchResult")
data class SearchResultDto(
    @SerialName("type") val type: SearchResultTypeDto,
    @SerialName("place") val place: PlaceRefDto? = null,
    @SerialName("destination") val destination: DestinationSummaryDto? = null,
    @SerialName("location") val location: GeoPointDto,
    @SerialName("score") val score: Double,
)

@Serializable
@SerialName("SearchResponse")
data class SearchResponseDto(
    @SerialName("query") val query: String,
    @SerialName("items") override val items: List<SearchResultDto>,
    @SerialName("next_cursor") override val nextCursor: String?,
) : CursorPageDto<SearchResultDto>
