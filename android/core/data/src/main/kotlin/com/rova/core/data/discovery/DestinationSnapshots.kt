package com.rova.core.data.discovery

import com.rova.core.data.cache.CacheKeys
import com.rova.core.data.cache.CachedReads
import com.rova.core.model.EntityId
import com.rova.core.network.dto.DestinationDetailDto
import com.rova.core.network.dto.DestinationSummaryDto
import javax.inject.Inject
import javax.inject.Singleton

/**
 * In-memory index of destination summaries the app has loaded (explore, search, lists, details),
 * so a wishlist save made offline can store a display snapshot. Bounded LRU; cleared on logout.
 * Device-relative distances are dropped (ADR-A271).
 */
@Singleton
internal class DestinationSnapshots @Inject constructor(private val cache: CachedReads) {
    private val entries = object : LinkedHashMap<EntityId, DestinationSummaryDto>(64, 0.75f, true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<EntityId, DestinationSummaryDto>?): Boolean = size > MAX_ENTRIES
    }

    fun record(items: Iterable<DestinationSummaryDto>) = synchronized(entries) {
        items.forEach { entries[it.id] = it.copy(distanceM = null) }
    }

    fun record(detail: DestinationDetailDto) = record(listOf(detail.toSummaryDto()))

    /** The cached destination detail first, then any loaded summary; null when nothing is known. */
    suspend fun find(id: EntityId): DestinationSummaryDto? {
        val detail = CacheKeys.destination(id)?.let { cache.getDto(it, DestinationDetailDto.serializer()) }
        if (detail != null) return detail.toSummaryDto()
        return synchronized(entries) { entries[id] }
    }

    fun clear() = synchronized(entries) { entries.clear() }

    private companion object {
        const val MAX_ENTRIES = 500
    }
}

internal fun DestinationDetailDto.toSummaryDto(): DestinationSummaryDto = DestinationSummaryDto(
    id = id,
    name = name,
    category = category,
    categoryLabel = categoryLabel,
    subcategory = subcategory,
    boundaryType = boundaryType,
    location = location,
    place = place,
    countryCode = countryCode,
    distanceM = null,
    primaryPhoto = primaryPhoto,
    isHiddenGem = isHiddenGem,
    crowd = crowd,
)
