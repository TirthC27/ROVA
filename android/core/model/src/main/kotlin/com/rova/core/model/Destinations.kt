package com.rova.core.model

import java.time.Instant

/**
 * Contract `boundary_type` (0.5.0): `MAPPED` is the venue's own OpenStreetMap polygon, `ASSOCIATED` a linked
 * building or site outline, `NONE` point only. A boundary is mapped data, not a verified perimeter or geofence.
 * Unknown server values map to [NONE], so no shape is ever claimed.
 */
enum class BoundaryType { MAPPED, ASSOCIATED, NONE }

data class DestinationSummary(
    val id: EntityId,
    val name: String,
    /** Name of the containing place (contract `place.name`), when known. */
    val regionName: String?,
    val location: Coordinates?,
    val coverPhoto: Photo?,
    /**
     * Current crowd condition. Network mappers never leave this null: missing crowd data becomes
     * [CrowdCondition.Unavailable], never "low".
     */
    val crowd: CrowdCondition?,
    /** Distance from the user's permitted location, only when location is available. */
    val distanceMeters: Double?,
    /** Not provided by contract 0.2.0; always null from the network. */
    val travelMinutes: Int?,
    /** Server category code, e.g. `beach`. */
    val category: String? = null,
    /** Display label for [category], from the server. */
    val categoryLabel: String? = null,
    val place: PlaceRef? = null,
    val countryCode: String? = null,
    val isHiddenGem: Boolean = false,
    val boundaryType: BoundaryType = BoundaryType.NONE,
)

/** Verified opening hours. [OpeningHours.status] `unknown` means nothing is claimed. */
data class OpeningHours(
    val verified: Boolean,
    val timezone: String?,
    val weekly: List<WeeklyHours>,
    /** Null when hours are unknown. */
    val openNow: Boolean?,
    val verifiedAt: Instant?,
    val sourceName: String?,
) {
    companion object {
        val Unknown = OpeningHours(false, null, emptyList(), null, null, null)
    }
}

/** One opening interval. [dayOfWeek] 0 = Monday; times are local `HH:MM`. */
data class WeeklyHours(val dayOfWeek: Int, val open: String, val close: String)

/**
 * Navigation hand-off (contract `Navigation`). The app opens [geoUri] in an installed navigation
 * app. ROVA never offers offline turn-by-turn routing.
 */
data class DestinationNavigation(
    val destination: Coordinates,
    val geoUri: String,
    val offlineRoutingAvailable: Boolean = false,
)

data class Destination(
    val id: EntityId,
    val name: String,
    val regionName: String?,
    val description: String?,
    val location: Coordinates?,
    val photos: List<Photo>,
    val crowd: CrowdCondition?,
    /** Not part of destination details in 0.2.0 (best time is a Plus forecast); always null. */
    val bestTimeText: String?,
    /** False when unknown (anonymous request); WishlistRepository is the local source of truth. */
    val isWishlisted: Boolean,
    val related: List<DestinationSummary>,
    val updatedAt: Instant?,
    val category: String? = null,
    val categoryLabel: String? = null,
    val place: PlaceRef? = null,
    val countryCode: String? = null,
    val distanceMeters: Double? = null,
    val primaryPhoto: Photo? = null,
    val isHiddenGem: Boolean = false,
    val descriptionAttribution: Attribution? = null,
    val openingHours: OpeningHours = OpeningHours.Unknown,
    /** Where the destination record comes from; must be credited. */
    val provenance: Attribution? = null,
    val navigation: DestinationNavigation? = null,
    val boundaryType: BoundaryType = BoundaryType.NONE,
    /** Distinct data sources of this destination and its related items (contract 0.6.0 `attributions`). */
    val attributions: List<Attribution> = emptyList(),
)

/** Contract `ExploreSection.key`. */
enum class ExploreSectionKey { NEARBY_FAVOURITES, DISCOVER, UNKNOWN }

/** Contract `ExploreSection.ranking_basis`. */
enum class RankingBasis { COMMUNITY_FAVOURITES, DISTANCE, THEME_THEN_DISTANCE, UNKNOWN }

enum class SectionAvailabilityStatus { AVAILABLE, UNAVAILABLE, PARTIAL }

/** [reason] is machine readable, e.g. `location_not_provided`. */
data class SectionAvailability(val status: SectionAvailabilityStatus, val reason: String?)

data class ExploreSection(
    val key: ExploreSectionKey,
    val title: String,
    val rankingBasis: RankingBasis,
    val availability: SectionAvailability,
    val items: List<DestinationSummary>,
)

/** Whether `GET /explore/hidden-gems` is available to this caller (contract `ExploreResponse.hidden_gems`). */
enum class HiddenGemsAccess { AVAILABLE, PLUS_REQUIRED }

/**
 * Explore home feed. Each section is optional; absent sections are hidden, never faked.
 *
 * `/explore` returns only the destination sections. [localAwarenessPreview] and
 * [communityFootprintsPreview] are not part of the response: the network mapper leaves them empty and
 * the Explore screen loads them from `/local-awareness` and `/footprints/community`. [featured] has no
 * contract counterpart and is always null.
 */
data class ExploreFeed(
    val area: Area?,
    val featured: DestinationSummary?,
    val nearbyFavourites: List<DestinationSummary>,
    val discovery: List<DestinationSummary>,
    val localAwarenessPreview: List<LocalAwarenessTip>,
    val communityFootprintsPreview: CommunityFootprintSummary?,
    val origin: Coordinates? = null,
    val place: PlaceRef? = null,
    val sections: List<ExploreSection> = emptyList(),
    val hiddenGemsAccess: HiddenGemsAccess = HiddenGemsAccess.PLUS_REQUIRED,
    /** Distinct data sources of the sections' destinations and places (contract 0.6.0 `attributions`). */
    val attributions: List<Attribution> = emptyList(),
)

enum class SearchResultKind { DESTINATION, AREA }

/** Contract `GET /search?type=`. */
enum class SearchType { ALL, PLACE, DESTINATION }

data class SearchResult(
    val kind: SearchResultKind,
    val id: EntityId,
    val title: String,
    val subtitle: String?,
    val location: Coordinates?,
    val area: Area?,
    val place: PlaceRef? = null,
    val destination: DestinationSummary? = null,
    val score: Double? = null,
)

/**
 * A Plus Hidden Gem. Contract 0.2.0 serves Hidden Gems as destination summaries
 * (`GET /explore/hidden-gems`), so [id] equals the destination id and [summary]/[whyHidden] are null.
 */
data class HiddenGem(
    val id: EntityId,
    val destination: DestinationSummary,
    val summary: String?,
    val whyHidden: String?,
)

data class WishlistItem(
    val destination: DestinationSummary,
    /** Contract `WishlistEntry.updated_at` of the save. */
    val addedAt: Instant,
    /** True while a local add/remove is waiting to sync. */
    val pendingSync: Boolean,
)

/**
 * One server wishlist change (contract `WishlistEntry`). [saved] false is a tombstone from a
 * `since` sync; [destination] is null for tombstones.
 */
data class WishlistChange(
    val destinationId: EntityId,
    val saved: Boolean,
    val updatedAt: Instant,
    val destination: DestinationSummary?,
)

/** Contract `WishlistPage`. Pass [syncToken] as `since` on the next sync to get only changes. */
data class WishlistSyncPage(
    val changes: List<WishlistChange>,
    val nextCursor: String?,
    val syncToken: Instant,
)
