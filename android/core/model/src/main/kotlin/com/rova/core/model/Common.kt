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
 * Server-provided cache freshness metadata (contract `Freshness`: `generated_at`, `as_of`,
 * `stale_after`, `max_age_seconds`). [Unknown] means the server did not provide freshness metadata.
 *
 * [validUntil] is the contract's `stale_after` (or a crowd condition's `valid_until`): cached data
 * may be shown until then and must be marked stale afterwards.
 */
data class Freshness(
    val asOf: Instant?,
    val validUntil: Instant?,
    /** Contract `generated_at`: when the server built the response. */
    val generatedAt: Instant? = null,
    /** Contract `max_age_seconds`: how long the response may be cached. */
    val maxAgeSeconds: Long? = null,
) {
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

/**
 * Cursor-paginated page. [nextCursor] null means there are no more items.
 * [attributions] are the distinct data sources of the items for the list's credit line (contract 0.6.0
 * `attributions` on destination pages and search); empty for other lists and when the server sent none.
 */
data class Page<T>(val items: List<T>, val nextCursor: String?, val attributions: List<Attribution> = emptyList())

/**
 * Licence and source attribution that must be displayed with the content it belongs to
 * (contract `app__domains__discovery__schemas__Attribution`).
 */
data class Attribution(
    val sourceName: String,
    val licenseName: String,
    val licenseUrl: String?,
    /** Text that must be shown with the content. */
    val text: String,
    val sourceUrl: String?,
    /** Page to link from [text] (OpenStreetMap: openstreetmap.org/copyright). Contract 0.6.0. */
    val attributionUrl: String? = null,
    /** ODbL sources only: the ODbL 4.3 notice, shown where source and licence details are listed. */
    val licenseNotice: String? = null,
    /** ODbL sources only: where ROVA offers its OpenStreetMap-derived database. Null until published. */
    val databaseUrl: String? = null,
)

/** An authorized destination photo. Only real, licensed photos of the labelled place. */
data class Photo(
    val url: String,
    val width: Int?,
    val height: Int?,
    /** Attribution text to display (contract `attribution.text`). Null when the server sent none. */
    val attribution: String?,
    /** Licence name (contract `attribution.license_name`). */
    val license: String?,
    val altText: String?,
    val id: EntityId? = null,
    val thumbnailUrl: String? = null,
    val author: String? = null,
    /** Full attribution, including licence and source links. */
    val credit: Attribution? = null,
)

/** Place reference from the contract (`PlaceRef`): a city, district or area that contains a destination. */
data class PlaceRef(
    val id: EntityId,
    val name: String,
    val adminName: String?,
    val countryCode: String,
    val kind: String,
)

/** The area the user is browsing: their permitted device location or a manually chosen area. */
sealed interface AreaSelection {
    /** Nothing selected yet. The UI must ask; never assume a location. */
    data object None : AreaSelection

    data class DeviceLocation(val coordinates: Coordinates, val accuracyMeters: Float?) : AreaSelection

    /**
     * A manually chosen area. When [Area.id] is a contract place id (a `/search` result of type
     * `place`), endpoints that accept `place_id` use it; otherwise [Area.center] is sent as lat/lon.
     */
    data class Manual(val area: Area) : AreaSelection
}

data class Area(
    val id: EntityId,
    val name: String,
    val parentName: String?,
    val center: Coordinates?,
    val bounds: GeoBounds?,
)
