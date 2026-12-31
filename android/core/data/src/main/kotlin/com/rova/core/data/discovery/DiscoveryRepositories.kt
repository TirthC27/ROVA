package com.rova.core.data.discovery

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.cache.CacheKeys
import com.rova.core.data.cache.CachedReads
import com.rova.core.data.cache.Sourced
import com.rova.core.data.cache.isServableFromCache
import com.rova.core.data.cache.mapSafely
import com.rova.core.data.cache.withoutDeviceDistance
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.data.repository.ExploreRepository
import com.rova.core.data.repository.HiddenGemsRepository
import com.rova.core.data.repository.RefreshPolicy
import com.rova.core.data.repository.SearchRepository
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.Coordinates
import com.rova.core.model.Destination
import com.rova.core.model.DestinationSummary
import com.rova.core.model.EntityId
import com.rova.core.model.ExploreFeed
import com.rova.core.model.Freshness
import com.rova.core.model.HiddenGem
import com.rova.core.model.Page
import com.rova.core.model.Photo
import com.rova.core.model.SearchResult
import com.rova.core.model.SearchType
import com.rova.core.network.call.PageLimits
import com.rova.core.network.call.toPage
import com.rova.core.network.dto.DestinationDetailDto
import com.rova.core.network.dto.DestinationPageDto
import com.rova.core.network.dto.ExploreResponseDto
import com.rova.core.network.dto.SearchResponseDto
import com.rova.core.network.mapper.AreaQuery
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.mapper.toDomainOrNull
import com.rova.core.network.mapper.toDto
import com.rova.core.network.mapper.toHiddenGem
import com.rova.core.network.mapper.toHiddenGemOrNull
import com.rova.core.network.mapper.withAttributions
import com.rova.core.network.service.ExploreService
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.emitAll
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flow
import java.time.Instant
import javax.inject.Inject
import javax.inject.Singleton

/** `GET /explore`, cached per area (`explore/place/<id>` or `explore/device`). */
@Singleton
internal class NetworkExploreRepository @Inject constructor(
    private val service: ExploreService,
    private val cache: CachedReads,
    private val snapshots: DestinationSnapshots,
    private val memo: DeviceAreaMemo,
) : ExploreRepository {
    override suspend fun explore(area: AreaSelection): DataResult<ExploreFeed> = exploreSourced(area).result

    /**
     * Manual area: [CachedReads.stream] over `explore/place/<id>`, valid until the earlier of the
     * envelope (`stale_after`) and the earliest usable embedded crowd `valid_until`. Device location:
     * the [DeviceAreaMemo] entry while it is valid ([RefreshPolicy.IfStale] only), otherwise one
     * network read. No area: the location-required failure, without a request.
     */
    override fun observeExplore(area: AreaSelection, refresh: RefreshPolicy): Flow<Sourced<ExploreFeed>> {
        val key = (area as? AreaSelection.Manual)?.let { manual ->
            CacheKeys.areaScope(manual)?.let { CacheKeys.of(CacheKeys.EXPLORE, *it.toTypedArray()) }
        }
        if (area is AreaSelection.Manual && key != null) {
            return cache.stream(
                key = key,
                serializer = ExploreResponseDto.serializer(),
                refresh = refresh,
                contentValidUntil = ::earliestUsableCrowdValidUntil,
                call = { service.getExplore(lat = null, lon = null, placeId = area.area.id) },
                transform = { dto -> mapExplore(dto, area.area) },
            )
        }
        return flow {
            if (area is AreaSelection.DeviceLocation && refresh == RefreshPolicy.IfStale) {
                val query = AreaQuery.withPlace(area)
                val entry = query?.let { memo.get(it, cache.now()) }
                if (entry != null) {
                    val freshness = Freshness(asOf = entry.freshness.asOf ?: entry.storedAt, validUntil = entry.freshness.validUntil)
                    emit(Sourced(DataResult.Success(entry.feed, freshness), fromCache = true, revalidateAt = entry.effectiveValidUntil))
                    return@flow
                }
            }
            emit(exploreSourced(area))
        }
    }

    /** One network read (with the served-offline fallback); a device-area success is memoized. */
    private suspend fun exploreSourced(area: AreaSelection): Sourced<ExploreFeed> {
        val query = AreaQuery.withPlace(area) ?: return Sourced(AreaQuery.locationRequired, fromCache = false, revalidateAt = null)
        val device = area is AreaSelection.DeviceLocation
        val selected = (area as? AreaSelection.Manual)?.area
        val generation = memo.generation()
        val sourced = cache.readSourced(
            key = CacheKeys.areaScope(area)?.let { CacheKeys.of(CacheKeys.EXPLORE, *it.toTypedArray()) },
            serializer = ExploreResponseDto.serializer(),
            sanitizeForCache = { dto -> if (device) dto.withoutDevicePosition() else dto },
            contentValidUntil = ::earliestUsableCrowdValidUntil,
            call = { service.getExplore(lat = query.lat, lon = query.lon, placeId = query.placeId) },
            transform = { dto -> mapExplore(dto, selected) },
        )
        val result = sourced.result
        val validUntil = sourced.revalidateAt
        if (device && sourced.refreshError == null && result is DataResult.Success && validUntil != null) {
            memo.put(query, DeviceAreaMemo.Entry(result.data, result.freshness, validUntil, cache.now()), generation)
        }
        return sourced
    }

    private fun mapExplore(dto: ExploreResponseDto, selected: Area?): ExploreFeed {
        snapshots.record(dto.sections.flatMap { it.items })
        return dto.toDomain(selected)
    }

    /** `origin` is the (rounded) device position and distances are relative to it: neither is cached. */
    private fun ExploreResponseDto.withoutDevicePosition(): ExploreResponseDto = copy(
        origin = null,
        sections = sections.map { section -> section.copy(items = section.items.map { it.withoutDeviceDistance() }) },
    )
}

/**
 * The earliest `valid_until` over the usable, level-bearing crowd conditions embedded in an explore
 * response; `unavailable` markers and conditions without a `valid_until` are ignored (AUDIT_REPORT
 * L.5). An `observed` condition can expire before the 300 s explore envelope; for estimated ones
 * (`as_of` + 60 minutes by default) the envelope sets the limit.
 */
internal fun earliestUsableCrowdValidUntil(dto: ExploreResponseDto): Instant? =
    dto.sections.asSequence()
        .flatMap { it.items.asSequence() }
        .mapNotNull { item -> item.crowd?.toDomain()?.takeIf { it.isUsable }?.validUntil }
        .minOrNull()

/** `GET /search`. First pages are cached under a hash of type, query and whether `near` was sent. */
@Singleton
internal class NetworkSearchRepository @Inject constructor(
    private val service: ExploreService,
    private val cache: CachedReads,
    private val snapshots: DestinationSnapshots,
) : SearchRepository {
    override suspend fun search(query: String, near: Coordinates?, cursor: String?, type: SearchType): DataResult<Page<SearchResult>> {
        val q = query.trim()
        val point = near?.let(AreaQuery::fromCoordinates)
        val key = if (cursor == null) {
            CacheKeys.of(CacheKeys.SEARCH, CacheKeys.hash("${type.name}|${near != null}|${q.lowercase()}"))
        } else {
            null
        }
        return cache.read(
            key = key,
            serializer = SearchResponseDto.serializer(),
            sanitizeForCache = { dto ->
                if (near == null) dto else dto.copy(items = dto.items.map { it.copy(destination = it.destination?.withoutDeviceDistance()) })
            },
            call = { service.search(q = q, lat = point?.lat, lon = point?.lon, type = type.toDto(), cursor = cursor) },
            transform = { dto ->
                snapshots.record(dto.items.mapNotNull { it.destination })
                dto.toPage { it.toDomainOrNull() }.withAttributions(dto.attributions)
            },
        )
    }
}

/**
 * `GET /destinations/{id}` cached as `destination/<id>`; `GET /destinations` (location-keyed)
 * is never cached.
 */
@Singleton
internal class NetworkDestinationRepository @Inject constructor(
    private val service: ExploreService,
    private val cache: CachedReads,
    private val snapshots: DestinationSnapshots,
) : DestinationRepository {

    /**
     * The cached copy first (if any), then the refreshed one. When the refresh fails offline the
     * cached copy is emitted again as served-offline (stale). Later refreshes are emitted as well.
     */
    override fun observeDestination(id: EntityId): Flow<DataResult<Destination>> = flow {
        val key = CacheKeys.destination(id)
        if (key == null) {
            emit(refresh(id))
            return@flow
        }
        val cached = cache.observe(key, DestinationDetailDto.serializer()) { it.toDomain() }.first()
        if (cached != null) emit(cached)
        when (val network = refresh(id)) {
            is DataResult.Success -> emit(network)
            is DataResult.Failure -> when {
                cached == null -> emit(network)
                network.error.isServableFromCache() ->
                    cache.servedOffline(key, DestinationDetailDto.serializer()) { it.toDomain() }?.let { emit(it) }
                network.error is RovaError.NotFound || network.error is RovaError.Forbidden -> emit(network)
                else -> Unit // keep showing the cached copy
            }
        }
        emitAll(cache.observe(key, DestinationDetailDto.serializer()) { it.toDomain() }.drop(1).filterNotNull())
    }

    override suspend fun refresh(id: EntityId): DataResult<Destination> = cache.read(
        key = CacheKeys.destination(id),
        serializer = DestinationDetailDto.serializer(),
        call = { service.getDestination(id) },
        transform = { dto ->
            snapshots.record(dto)
            dto.toDomain()
        },
    )

    /** The cached `destination/<id>` copy's photo, then a loaded summary's; never a request. */
    override suspend fun cachedPhoto(id: EntityId): Photo? =
        snapshots.find(id)?.primaryPhoto?.let { photo -> runCatching { photo.toDomain() }.getOrNull() }

    override suspend fun nearby(
        center: Coordinates,
        radiusMeters: Int?,
        categories: Set<String>,
        cursor: String?,
    ): DataResult<Page<DestinationSummary>> {
        val point = AreaQuery.fromCoordinates(center)
        return cache.read(
            key = null,
            serializer = DestinationPageDto.serializer(),
            call = {
                service.listDestinations(
                    lat = point.lat,
                    lon = point.lon,
                    radiusM = radiusMeters,
                    category = categories.sorted().takeIf { it.isNotEmpty() },
                    limit = PageLimits.DISCOVERY_MAX,
                    cursor = cursor,
                )
            },
            transform = { dto ->
                snapshots.record(dto.items)
                dto.toPage { it.toDomain() }.withAttributions(dto.attributions)
            },
        )
    }
}

/**
 * Hidden Gems (Plus). First pages are cached per area; a 403 (`plus_required`) deletes the copy so
 * gems are never shown from cache after access ends. [hiddenGem] shares the destination cache.
 */
@Singleton
internal class NetworkHiddenGemsRepository @Inject constructor(
    private val service: ExploreService,
    private val cache: CachedReads,
    private val snapshots: DestinationSnapshots,
) : HiddenGemsRepository {
    override suspend fun hiddenGems(area: AreaSelection, cursor: String?): DataResult<Page<HiddenGem>> {
        val query = AreaQuery.pointOnly(area) ?: return AreaQuery.locationRequired
        val device = area is AreaSelection.DeviceLocation
        val key = if (cursor == null) CacheKeys.areaScope(area)?.let { CacheKeys.of(CacheKeys.HIDDEN_GEMS, *it.toTypedArray()) } else null
        val result = cache.read(
            key = key,
            serializer = DestinationPageDto.serializer(),
            sanitizeForCache = { dto -> if (device) dto.copy(items = dto.items.map { it.withoutDeviceDistance() }) else dto },
            call = { service.getHiddenGems(lat = query.lat, lon = query.lon, limit = PageLimits.DISCOVERY_MAX, cursor = cursor) },
            transform = { dto ->
                snapshots.record(dto.items)
                dto.toPage { it.toHiddenGem() }.withAttributions(dto.attributions)
            },
        )
        if (result is DataResult.Failure && result.error is RovaError.Forbidden) cache.invalidatePrefix(CacheKeys.HIDDEN_GEMS)
        return result
    }

    override suspend fun hiddenGem(id: EntityId): DataResult<HiddenGem> {
        val detail = cache.read(
            key = CacheKeys.destination(id),
            serializer = DestinationDetailDto.serializer(),
            call = { service.getDestination(id) },
            transform = { dto ->
                snapshots.record(dto)
                dto
            },
        )
        return when (detail) {
            is DataResult.Failure -> detail
            is DataResult.Success -> when (val gem = detail.mapSafely { it.toHiddenGemOrNull() }) {
                is DataResult.Failure -> gem
                is DataResult.Success -> gem.data?.let { DataResult.Success(it, gem.freshness) } ?: DataResult.Failure(RovaError.NotFound)
            }
        }
    }
}
