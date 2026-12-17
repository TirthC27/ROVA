package com.rova.core.network.mapper

import com.rova.core.model.CommunityFootprintSummary
import com.rova.core.model.Destination
import com.rova.core.model.DestinationSummary
import com.rova.core.model.ExploreFeed
import com.rova.core.model.HiddenGem
import com.rova.core.model.Page
import com.rova.core.model.SearchResult
import com.rova.core.model.SearchResultKind
import com.rova.core.model.WishlistItem
import com.rova.core.network.call.Timestamps
import com.rova.core.network.call.toPage
import com.rova.core.network.dto.CommunityFootprintSummaryDto
import com.rova.core.network.dto.DestinationDto
import com.rova.core.network.dto.DestinationSummaryDto
import com.rova.core.network.dto.ExploreFeedDto
import com.rova.core.network.dto.HiddenGemDto
import com.rova.core.network.dto.HiddenGemPageDto
import com.rova.core.network.dto.SearchResultDto
import com.rova.core.network.dto.SearchResultPageDto
import com.rova.core.network.dto.WishlistItemDto
import com.rova.core.network.dto.WishlistPageDto

/** A summary without crowd data gets [com.rova.core.model.CrowdCondition.Unavailable]. */
fun DestinationSummaryDto.toDomain(): DestinationSummary = DestinationSummary(
    id = id,
    name = name,
    regionName = regionName,
    location = location?.toDomain(),
    coverPhoto = coverPhoto?.toDomain(),
    crowd = crowd.toDomain(),
    distanceMeters = distanceM?.takeIf { it >= 0 },
    travelMinutes = travelMinutes?.takeIf { it >= 0 },
)

fun DestinationDto.toDomain(): Destination = Destination(
    id = id,
    name = name,
    regionName = regionName,
    description = description,
    location = location?.toDomain(),
    photos = photos.map { it.toDomain() },
    crowd = crowd.toDomain(),
    bestTimeText = bestTimeText,
    isWishlisted = isWishlisted,
    related = related.map { it.toDomain() },
    updatedAt = Timestamps.parseOrNull(updatedAt),
)

fun CommunityFootprintSummaryDto.toDomain(): CommunityFootprintSummary = CommunityFootprintSummary(
    recent = recent.map { it.toDomain() },
    totalCount = totalCount,
)

/** Absent sections stay empty or null; nothing is filled in. */
fun ExploreFeedDto.toDomain(): ExploreFeed = ExploreFeed(
    area = area?.toDomain(),
    featured = featured?.toDomain(),
    nearbyFavourites = nearbyFavourites.map { it.toDomain() },
    discovery = discovery.map { it.toDomain() },
    localAwarenessPreview = localAwarenessPreview.map { it.toDomain() },
    communityFootprintsPreview = communityFootprintsPreview?.toDomain(),
)

/** Unknown result kinds map to null and are dropped from the page. */
fun SearchResultDto.toDomainOrNull(): SearchResult? {
    val kind = when (kind) {
        "destination" -> SearchResultKind.DESTINATION
        "area" -> SearchResultKind.AREA
        else -> return null
    }
    return SearchResult(
        kind = kind,
        id = id,
        title = title,
        subtitle = subtitle,
        location = location?.toDomain(),
        area = area?.toDomain(),
    )
}

fun SearchResultPageDto.toDomain(): Page<SearchResult> = toPage { it.toDomainOrNull() }

fun HiddenGemDto.toDomain(): HiddenGem = HiddenGem(
    id = id,
    destination = destination.toDomain(),
    summary = summary,
    whyHidden = whyHidden,
)

fun HiddenGemPageDto.toDomain(): Page<HiddenGem> = toPage { it.toDomain() }

/** Server items are synced, so [WishlistItem.pendingSync] is false. */
fun WishlistItemDto.toDomain(): WishlistItem = WishlistItem(
    destination = destination.toDomain(),
    addedAt = Timestamps.parse(addedAt, "added_at"),
    pendingSync = false,
)

fun WishlistPageDto.toDomain(): Page<WishlistItem> = toPage { it.toDomain() }
