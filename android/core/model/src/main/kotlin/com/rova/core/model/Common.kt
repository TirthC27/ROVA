package com.rova.core.model

import java.time.Duration
import java.time.Instant

/** WGS84 coordinates. Never log these values (see docs/android/SECURITY_PRIVACY.md). */
data class Coordinates(val latitude: Double, val longitude: Double) {
    init {
        require(latitude in -90.0..90.0) { "latitude out of range" }
        require(longitude in -180.0..180.0) { "longitude out of range" }
    }

    override fun toString(): String = "Coordinates(<redacted>)"
}

data class GeoBounds(val south: Double, val west: Double, val north: Double, val east: Double)

/** Opaque server-issued UUID identifiers are kept as strings on the client. */
typealias EntityId = String

/**
 * Server-provided cache freshness metadata (contract convention: as-of time + validity).
 * [Unknown] means the server did not provide freshness metadata.
 */
data class Freshness(val asOf: Instant?, val validUntil: Instant?) {
    fun isStaleAt(now: Instant): Boolean = validUntil != null && now.isAfter(validUntil)

    val isStale: Boolean get() = isStaleAt(Instant.now())

    fun age(now: Instant = Instant.now()): Duration? = asOf?.let { Duration.between(it, now) }

    companion object {
        val Unknown = Freshness(asOf = null, validUntil = null)
    }
}

/** Monetary amount in integer minor units plus ISO 4217 currency code. */
data class Money(val amountMinor: Long, val currency: String) {
    init {
        require(currency.length == 3) { "ISO 4217 currency code expected" }
    }
}

/** Cursor-paginated page. [nextCursor] null means there are no more items. */
data class Page<T>(val items: List<T>, val nextCursor: String?)

/** An authorized destination photo. Only real, licensed photos of the labelled place. */
data class Photo(
    val url: String,
    val width: Int?,
    val height: Int?,
    val attribution: String?,
    val license: String?,
    val altText: String?,
)

/** The area the user is browsing: their permitted device location or a manually chosen area. */
sealed interface AreaSelection {
    /** Nothing selected yet. The UI must ask; never assume a location. */
    data object None : AreaSelection

    data class DeviceLocation(val coordinates: Coordinates, val accuracyMeters: Float?) : AreaSelection

    data class Manual(val area: Area) : AreaSelection
}

data class Area(
    val id: EntityId,
    val name: String,
    val parentName: String?,
    val center: Coordinates?,
    val bounds: GeoBounds?,
)
