package com.rova.core.network.mapper

import com.rova.core.model.Area
import com.rova.core.model.BoundaryType
import com.rova.core.model.Destination
import com.rova.core.model.DestinationNavigation
import com.rova.core.model.DestinationSummary
import com.rova.core.model.ExploreFeed
import com.rova.core.model.ExploreSection
import com.rova.core.model.ExploreSectionKey
import com.rova.core.model.HiddenGem
import com.rova.core.model.HiddenGemsAccess
import com.rova.core.model.OpeningHours
import com.rova.core.model.Page
import com.rova.core.model.RankingBasis
import com.rova.core.model.SearchResult
import com.rova.core.model.SearchResultKind
import com.rova.core.model.SearchType
import com.rova.core.model.SectionAvailability
import com.rova.core.model.SectionAvailabilityStatus
import com.rova.core.model.WeeklyHours
import com.rova.core.network.call.Timestamps
import com.rova.core.network.dto.AvailabilityStatusDto
import com.rova.core.network.dto.BoundaryTypeDto
import com.rova.core.network.dto.DiscoveryAttributionDto
import com.rova.core.network.dto.DestinationDetailDto
import com.rova.core.network.dto.DestinationSummaryDto
import com.rova.core.network.dto.ExploreResponseDto
import com.rova.core.network.dto.ExploreSectionDto
import com.rova.core.network.dto.ExploreSectionKeyDto
import com.rova.core.network.dto.HiddenGemsAccessDto
import com.rova.core.network.dto.NavigationDto
import com.rova.core.network.dto.OpeningHoursDto
import com.rova.core.network.dto.OpeningHoursStatusDto
import com.rova.core.network.dto.RankingBasisDto
import com.rova.core.network.dto.SearchResultDto
import com.rova.core.network.dto.SearchResultTypeDto
import com.rova.core.network.dto.SearchTypeDto
import com.rova.core.network.dto.SectionAvailabilityStatusDto

/** An unknown boundary type claims no shape. */
fun BoundaryTypeDto.toDomain(): BoundaryType = when (this) {
    BoundaryTypeDto.MAPPED -> BoundaryType.MAPPED
    BoundaryTypeDto.ASSOCIATED -> BoundaryType.ASSOCIATED
    BoundaryTypeDto.NONE, BoundaryTypeDto.UNKNOWN -> BoundaryType.NONE
}

/** Adds a destination page's or search response's 0.6.0 `attributions` to its mapped [Page]. */
fun <T> Page<T>.withAttributions(attributions: List<DiscoveryAttributionDto>): Page<T> =
    copy(attributions = attributions.toAttributions())

fun DestinationSummaryDto.toDomain(): DestinationSummary = DestinationSummary(
    id = id,
    name = name,
    regionName = place?.name,
    location = location.toDomainOrNull(),
    coverPhoto = primaryPhoto?.toDomain(),
    crowd = crowd.toDomain(),
    distanceMeters = distanceM,
    travelMinutes = null,
    category = category,
    categoryLabel = categoryLabel,
    place = place?.toDomain(),
    countryCode = countryCode,
    isHiddenGem = isHiddenGem,
    boundaryType = boundaryType.toDomain(),
)

fun OpeningHoursDto.toDomain(): OpeningHours = OpeningHours(
    verified = status == OpeningHoursStatusDto.VERIFIED,
    timezone = timezone,
    weekly = if (status == OpeningHoursStatusDto.VERIFIED) {
        weekly.filter { it.day in 0..6 }.map { WeeklyHours(dayOfWeek = it.day, open = it.open, close = it.close) }
    } else {
        emptyList()
    },
    openNow = if (status == OpeningHoursStatusDto.VERIFIED) openNow else null,
    verifiedAt = Timestamps.parseOrNull(verifiedAt),
    sourceName = sourceName,
)

fun NavigationDto.toDomain(): DestinationNavigation? = destination.toDomainOrNull()?.let { point ->
    DestinationNavigation(destination = point, geoUri = geoUri, offlineRoutingAvailable = false)
}

fun DestinationDetailDto.toDomain(): Destination {
    val primary = primaryPhoto?.toDomain()
    val gallery = photos.map { it.toDomain() }
    return Destination(
        id = id,
        name = name,
        regionName = place?.name,
        description = description,
        location = location.toDomainOrNull(),
        photos = if (primary != null && gallery.none { it.id == primary.id }) listOf(primary) + gallery else gallery,
        crowd = crowd.toDomain(),
        bestTimeText = null,
        isWishlisted = inWishlist == true,
        related = related.map { it.toDomain() },
        updatedAt = Timestamps.parseOrNull(updatedAt),
        category = category,
        categoryLabel = categoryLabel,
        place = place?.toDomain(),
        countryCode = countryCode,
        distanceMeters = distanceM,
        primaryPhoto = primary,
        isHiddenGem = isHiddenGem,
        descriptionAttribution = descriptionAttribution?.toDomain(),
        openingHours = openingHours.toDomain(),
        provenance = provenance.toDomain(),
        navigation = navigation.toDomain(),
        boundaryType = boundaryType.toDomain(),
        attributions = attributions.toAttributions(),
    )
}

private fun AvailabilityStatusDto.toDomain(): SectionAvailability = SectionAvailability(
    status = when (status) {
        SectionAvailabilityStatusDto.AVAILABLE -> SectionAvailabilityStatus.AVAILABLE
        SectionAvailabilityStatusDto.PARTIAL -> SectionAvailabilityStatus.PARTIAL
        SectionAvailabilityStatusDto.UNAVAILABLE, SectionAvailabilityStatusDto.UNKNOWN -> SectionAvailabilityStatus.UNAVAILABLE
    },
    reason = reason,
)

fun ExploreSectionDto.toDomain(): ExploreSection = ExploreSection(
    key = when (key) {
        ExploreSectionKeyDto.NEARBY_FAVOURITES -> ExploreSectionKey.NEARBY_FAVOURITES
        ExploreSectionKeyDto.DISCOVER -> ExploreSectionKey.DISCOVER
        ExploreSectionKeyDto.UNKNOWN -> ExploreSectionKey.UNKNOWN
    },
    title = title,
    rankingBasis = when (rankingBasis) {
        RankingBasisDto.COMMUNITY_FAVOURITES -> RankingBasis.COMMUNITY_FAVOURITES
        RankingBasisDto.DISTANCE -> RankingBasis.DISTANCE
        RankingBasisDto.THEME_THEN_DISTANCE -> RankingBasis.THEME_THEN_DISTANCE
        RankingBasisDto.UNKNOWN -> RankingBasis.UNKNOWN
    },
    availability = availability.toDomain(),
    items = items.map { it.toDomain() },
)

/**
 * `/explore` to [ExploreFeed]. Local Awareness and community footprint previews are not part of
 * the response and stay empty; [area] is the selection the caller made (not echoed by the server).
 * Sections with a key this app does not know are kept in [ExploreFeed.sections] only.
 */
fun ExploreResponseDto.toDomain(area: Area? = null): ExploreFeed {
    val mapped = sections.map { it.toDomain() }
    return ExploreFeed(
        area = area,
        featured = null,
        nearbyFavourites = mapped.filter { it.key == ExploreSectionKey.NEARBY_FAVOURITES }.flatMap { it.items },
        discovery = mapped.filter { it.key == ExploreSectionKey.DISCOVER }.flatMap { it.items },
        localAwarenessPreview = emptyList(),
        communityFootprintsPreview = null,
        origin = origin?.toDomainOrNull(),
        place = place?.toDomain(),
        sections = mapped,
        hiddenGemsAccess = if (hiddenGems == HiddenGemsAccessDto.AVAILABLE) HiddenGemsAccess.AVAILABLE else HiddenGemsAccess.PLUS_REQUIRED,
        attributions = attributions.toAttributions(),
    )
}

fun SearchType.toDto(): SearchTypeDto = when (this) {
    SearchType.ALL -> SearchTypeDto.ALL
    SearchType.PLACE -> SearchTypeDto.PLACE
    SearchType.DESTINATION -> SearchTypeDto.DESTINATION
}

/** Results of an unknown type, or without the object their type names, are dropped (null). */
fun SearchResultDto.toDomainOrNull(): SearchResult? = when (type) {
    SearchResultTypeDto.PLACE -> place?.let { placeDto ->
        val placeRef = placeDto.toDomain()
        val center = location.toDomainOrNull()
        SearchResult(
            kind = SearchResultKind.AREA,
            id = placeRef.id,
            title = placeRef.name,
            subtitle = placeRef.adminName,
            location = center,
            area = Area(id = placeRef.id, name = placeRef.name, parentName = placeRef.adminName, center = center, bounds = null),
            place = placeRef,
            destination = null,
            score = score,
        )
    }
    SearchResultTypeDto.DESTINATION -> destination?.let { destinationDto ->
        val summary = destinationDto.toDomain()
        SearchResult(
            kind = SearchResultKind.DESTINATION,
            id = summary.id,
            title = summary.name,
            subtitle = summary.regionName ?: summary.categoryLabel,
            location = location.toDomainOrNull() ?: summary.location,
            area = null,
            place = summary.place,
            destination = summary,
            score = score,
        )
    }
    SearchResultTypeDto.UNKNOWN -> null
}

/** Hidden Gems are destination summaries in 0.2.0. */
fun DestinationSummaryDto.toHiddenGem(): HiddenGem = HiddenGem(id = id, destination = toDomain(), summary = null, whyHidden = null)

/** A destination detail as a Hidden Gem, or null when the server does not mark it as one. */
fun DestinationDetailDto.toHiddenGemOrNull(): HiddenGem? {
    if (!isHiddenGem) return null
    val detail = toDomain()
    val summary = DestinationSummary(
        id = detail.id,
        name = detail.name,
        regionName = detail.regionName,
        location = detail.location,
        coverPhoto = detail.primaryPhoto,
        crowd = detail.crowd,
        distanceMeters = detail.distanceMeters,
        travelMinutes = null,
        category = detail.category,
        categoryLabel = detail.categoryLabel,
        place = detail.place,
        countryCode = detail.countryCode,
        isHiddenGem = true,
        boundaryType = detail.boundaryType,
    )
    return HiddenGem(id = detail.id, destination = summary, summary = detail.description, whyHidden = null)
}
