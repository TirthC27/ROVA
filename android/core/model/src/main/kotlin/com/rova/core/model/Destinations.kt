package com.rova.core.model

import java.time.Instant

data class DestinationSummary(
    val id: EntityId,
    val name: String,
    val regionName: String?,
    val location: Coordinates?,
    val coverPhoto: Photo?,
    val crowd: CrowdCondition?,
    /** Distance from the user's permitted location, only when location is available. */
    val distanceMeters: Double?,
    val travelMinutes: Int?,
)

data class Destination(
    val id: EntityId,
    val name: String,
    val regionName: String?,
    val description: String?,
    val location: Coordinates?,
    val photos: List<Photo>,
    val crowd: CrowdCondition?,
    /** Server-provided best time window text, e.g. "7:00 - 9:00 AM", when available. */
    val bestTimeText: String?,
    val isWishlisted: Boolean,
    val related: List<DestinationSummary>,
    val updatedAt: Instant?,
)

/** Explore home feed. Each section is optional; absent sections are hidden, never faked. */
data class ExploreFeed(
    val area: Area?,
    val featured: DestinationSummary?,
    val nearbyFavourites: List<DestinationSummary>,
    val discovery: List<DestinationSummary>,
    val localAwarenessPreview: List<LocalAwarenessInsight>,
    val communityFootprintsPreview: CommunityFootprintSummary?,
)

enum class SearchResultKind { DESTINATION, AREA }

data class SearchResult(
    val kind: SearchResultKind,
    val id: EntityId,
    val title: String,
    val subtitle: String?,
    val location: Coordinates?,
    val area: Area?,
)

data class HiddenGem(
    val id: EntityId,
    val destination: DestinationSummary,
    val summary: String?,
    val whyHidden: String?,
)

data class WishlistItem(
    val destination: DestinationSummary,
    val addedAt: Instant,
    /** True while a local add/remove is waiting to sync. */
    val pendingSync: Boolean,
)
