package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import com.rova.core.network.call.FreshnessCarrier
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
@SerialName("DestinationSummary")
data class DestinationSummaryDto(
    @SerialName("id") val id: String,
    @SerialName("name") val name: String,
    @SerialName("category") val category: String,
    @SerialName("category_label") val categoryLabel: String,
    /** Finer type from the source, e.g. temple, church (0.5.0). */
    @SerialName("subcategory") val subcategory: String? = null,
    /** Whether a boundary exists; polygons come only from `GET /destinations/{id}/boundary` (0.5.0). */
    @SerialName("boundary_type") val boundaryType: BoundaryTypeDto = BoundaryTypeDto.NONE,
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
    /** Distinct data sources of the items (OpenStreetMap listed once); empty when there are no items (0.6.0). */
    @SerialName("attributions") val attributions: List<DiscoveryAttributionDto> = emptyList(),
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
    @SerialName("subcategory") val subcategory: String? = null,
    @SerialName("boundary_type") val boundaryType: BoundaryTypeDto = BoundaryTypeDto.NONE,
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
    /** Venue catalogue fields (OSM-derived venues and linked destinations), 0.5.0. */
    @SerialName("venue") val venue: VenueInfoDto? = null,
    /** Distinct data sources of this destination and its related items (0.6.0). */
    @SerialName("attributions") val attributions: List<DiscoveryAttributionDto> = emptyList(),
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
    @SerialName("attributions") val attributions: List<DiscoveryAttributionDto> = emptyList(),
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
    @SerialName("attributions") val attributions: List<DiscoveryAttributionDto> = emptyList(),
) : CursorPageDto<SearchResultDto>

/** Normalised venue catalogue fields (0.5.0). Values come from the source as mapped; missing values are null. */
@Serializable
@SerialName("VenueInfo")
data class VenueInfoDto(
    @SerialName("subcategory") val subcategory: String?,
    @SerialName("alt_names") val altNames: List<String>,
    /** Language code to name. */
    @SerialName("localized_names") val localizedNames: Map<String, String>,
    @SerialName("admin_region") val adminRegion: String?,
    @SerialName("locality") val locality: String?,
    @SerialName("website") val website: String?,
    /** OSM `opening_hours` as mapped, unverified. Verified hours are `DestinationDetail.opening_hours`. */
    @SerialName("opening_hours_raw") val openingHoursRaw: String?,
    @SerialName("osm") val osm: List<OsmObjectRefDto>,
    @SerialName("boundary") val boundary: BoundaryInfoDto,
    @SerialName("source_updated_at") val sourceUpdatedAt: String?,
    @SerialName("last_synced_at") val lastSyncedAt: String?,
)

@Serializable
@SerialName("OsmObjectRef")
data class OsmObjectRefDto(
    @SerialName("osm_type") val osmType: OsmTypeDto,
    @SerialName("osm_id") val osmId: Long,
    @SerialName("role") val role: OsmRoleDto,
    @SerialName("url") val url: String,
)

/** Boundary classification and provenance (0.5.0). A boundary is mapped data, not a verified perimeter or geofence. */
@Serializable
@SerialName("BoundaryInfo")
data class BoundaryInfoDto(
    @SerialName("type") val type: BoundaryTypeDto,
    /** Null when [type] is `none`. */
    @SerialName("confidence") val confidence: ConfidenceDto?,
    /** OSM object the geometry comes from, e.g. `way/123`. */
    @SerialName("source_ref") val sourceRef: String?,
    @SerialName("source_url") val sourceUrl: String?,
    @SerialName("area_m2") val areaM2: Double?,
    /** Validation notes, e.g. repaired, multi_component, oversized. */
    @SerialName("flags") val flags: List<String>,
    @SerialName("updated_at") val updatedAt: String?,
)

/** `GET /destinations/{id}/boundary` (0.5.0). [geometry] is GeoJSON (WGS84), null when the type is `none`. */
@Serializable
@SerialName("DestinationBoundary")
data class DestinationBoundaryDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("boundary") val boundary: BoundaryInfoDto,
    @SerialName("geometry") val geometry: JsonObject?,
    @SerialName("detail") val detail: BoundaryDetailDto,
    @SerialName("tolerance_m") val toleranceM: Double?,
    @SerialName("vertex_count") val vertexCount: Int?,
    @SerialName("attribution") val attribution: DiscoveryAttributionDto,
)
