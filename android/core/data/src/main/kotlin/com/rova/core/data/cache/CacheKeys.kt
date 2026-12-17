package com.rova.core.data.cache

import com.rova.core.database.cache.CacheKey
import com.rova.core.model.AreaSelection
import com.rova.core.model.EntityId
import com.rova.core.network.dto.DestinationSummaryDto
import java.security.MessageDigest

/**
 * Cache namespaces of `cached_documents` (documented in docs/android/LOCAL_DATA_AND_CACHING.md).
 * Keys hold server ids only. Free text (search queries) is hashed. Results for the device
 * location are stored under a fixed `device` key, never under coordinates (ADR-A271).
 */
internal object CacheKeys {
    const val EXPLORE = "explore"
    const val SEARCH = "search"
    const val DESTINATION = "destination"
    const val LOCAL_AWARENESS = "local-awareness"
    const val COMMUNITY_FOOTPRINTS = "footprints-community"
    const val FOOTPRINT_SUMMARY = "footprint-summary"
    const val MY_FOOTPRINTS = "footprints-mine"
    const val REWARDS = "rewards"
    const val MAP_REGIONS = "map-regions"
    const val MAP_REGION = "map-region"
    const val NOTIFICATION_PREFS = "notification-prefs"
    const val PROFILE = "profile"
    const val SUPPORT = "support"
    const val PLANS = "plans"
    const val HIDDEN_GEMS = "hidden-gems"
    const val CREATOR = "creator"
    const val CROWD_ALERTS = "crowd-alerts"

    const val FIRST_PAGE = "first"
    private const val DEVICE = "device"
    private const val PLACE = "place"

    /** A key, or null when [parts] would not make a valid key (the call then skips the cache). */
    fun of(prefix: String, vararg parts: String): CacheKey? = runCatching { CacheKey.of(prefix, *parts) }.getOrNull()

    /** `place/<id>` for a manual area, `device` for the device location; null for no area. */
    fun areaScope(area: AreaSelection): List<String>? = when (area) {
        AreaSelection.None -> null
        is AreaSelection.DeviceLocation -> listOf(DEVICE)
        is AreaSelection.Manual -> listOf(PLACE, area.area.id)
    }

    fun destination(id: EntityId): CacheKey? = of(DESTINATION, id)

    /** Lower-case hex SHA-256 of [text]: free text never appears in a key. */
    fun hash(text: String): String =
        MessageDigest.getInstance("SHA-256").digest(text.toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it) }
}

/**
 * Removes values derived from the device position before a device-location result is cached:
 * distances from several known places would reveal where the user was (ADR-A271).
 */
internal fun DestinationSummaryDto.withoutDeviceDistance(): DestinationSummaryDto = copy(distanceM = null)
