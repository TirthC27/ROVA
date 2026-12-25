package com.rova.core.data.discovery

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.cache.CacheKeys
import com.rova.core.data.cache.CachedReads
import com.rova.core.data.cache.isServableFromCache
import com.rova.core.data.cache.mapSafely
import com.rova.core.data.cache.withoutDeviceDistance
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.data.repository.ExploreRepository
import com.rova.core.data.repository.HiddenGemsRepository
import com.rova.core.data.repository.SearchRepository
import com.rova.core.model.AreaSelection
import com.rova.core.model.Coordinates
import com.rova.core.model.Destination
import com.rova.core.model.DestinationSummary
import com.rova.core.model.EntityId
import com.rova.core.model.ExploreFeed
import com.rova.core.model.HiddenGem
import com.rova.core.model.Page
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
import javax.inject.Inject
import javax.inject.Singleton

/** `GET /explore`, cached per area (`explore/place/<id>` or `explore/device`). */
@Singleton
internal class NetworkExploreRepository @Inject constructor(
    private val service: ExploreService,
    private val cache: CachedReads,
    private val snapshots: DestinationSnapshots,
) : ExploreRepository {
    override suspend fun explore(area: AreaSelection): DataResult<ExploreFeed> {
        val query = AreaQuery.withPlace(area) ?: return AreaQuery.locationRequired
        val device = area is AreaSelection.DeviceLocation
        val selected = (area as? AreaSelection.Manual)?.area
        return cache.read(
            key = CacheKeys.areaScope(area)?.let { CacheKeys.of(CacheKeys.EXPLORE, *it.toTypedArray()) },
            serializer = ExploreResponseDto.serializer(),
            sanitizeForCache = { dto -> if (device) dto.withoutDevicePosition() else dto },
            call = { service.getExplore(lat = query.lat, lon = query.lon, placeId = query.placeId) },
            transform = { dto ->
                snapshots.record(dto.sections.flatMap { it.items })
                dto.toDomain(selected)
            },
        )
    }

    /** `origin` is the (rounded) device position and distances are relative to it: neither is cached. */
    private fun ExploreResponseDto.withoutDevicePosition(): ExploreResponseDto = copy(
        origin = null,
        sections = sections.map { section -> section.copy(items = section.items.map { it.withoutDeviceDistance() }) },
    )
}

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
