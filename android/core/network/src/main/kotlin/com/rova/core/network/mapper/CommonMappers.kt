package com.rova.core.network.mapper

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.model.AreaSelection
import com.rova.core.model.Attribution
import com.rova.core.model.ConfidenceLevel
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdBasis
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdLevel
import com.rova.core.model.CrowdSource
import com.rova.core.model.GeoBounds
import com.rova.core.model.Money
import com.rova.core.model.Photo
import com.rova.core.model.PlaceRef
import com.rova.core.model.TypicalNow
import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.Timestamps
import com.rova.core.network.dto.BBoxDto
import com.rova.core.network.dto.ConfidenceDto
import com.rova.core.network.dto.CrowdBasisDto
import com.rova.core.network.dto.CrowdConditionDto
import com.rova.core.network.dto.CrowdLevelDto
import com.rova.core.network.dto.CrowdSourceDto
import com.rova.core.network.dto.CrowdStatusDto
import com.rova.core.network.dto.DiscoveryAttributionDto
import com.rova.core.network.dto.GeoPointDto
import com.rova.core.network.dto.MoneyDto
import com.rova.core.network.dto.PhotoDto
import com.rova.core.network.dto.PlaceRefDto
import com.rova.core.network.dto.TypicalNowDto
import java.math.BigDecimal
import java.math.RoundingMode

/** Out-of-range coordinates map to null instead of crashing. */
fun GeoPointDto.toDomainOrNull(): Coordinates? = runCatching { Coordinates(lat, lon) }.getOrNull()

/** For required locations: an out-of-range value is a contract violation. */
fun GeoPointDto.toDomain(field: String): Coordinates =
    toDomainOrNull() ?: throw ContractMappingException("Coordinates out of range in '$field'")

fun Coordinates.toDto(): GeoPointDto = GeoPointDto(lat = latitude, lon = longitude)

/** Contract BBox (min/max lon/lat) to [GeoBounds] (south/west/north/east). */
fun BBoxDto.toDomain(): GeoBounds = GeoBounds(south = minLat, west = minLon, north = maxLat, east = maxLon)

/** Invalid currency codes map to null; the UI then shows no price rather than a wrong one. */
fun MoneyDto.toDomainOrNull(): Money? = runCatching { Money(amountMinor, currency) }.getOrNull()

fun DiscoveryAttributionDto.toDomain(): Attribution = Attribution(
    sourceName = sourceName,
    licenseName = licenseName,
    licenseUrl = licenseUrl,
    text = text,
    sourceUrl = sourceUrl,
    attributionUrl = attributionUrl,
    licenseNotice = licenseNotice,
    databaseUrl = databaseUrl,
)

/** Contract 0.6.0 top-level `attributions` (list credit line), in server order. */
fun List<DiscoveryAttributionDto>.toAttributions(): List<Attribution> = map { it.toDomain() }

fun PhotoDto.toDomain(): Photo = Photo(
    url = url,
    width = width,
    height = height,
    attribution = attribution.text,
    license = attribution.licenseName,
    altText = null,
    id = id,
    thumbnailUrl = thumbnailUrl,
    author = author,
    credit = attribution.toDomain(),
)

fun PlaceRefDto.toDomain(): PlaceRef = PlaceRef(
    id = id,
    name = name,
    adminName = adminName,
    countryCode = countryCode,
    kind = kind,
)

fun CrowdLevelDto?.toDomain(): CrowdLevel = when (this) {
    CrowdLevelDto.LOW -> CrowdLevel.LOW
    CrowdLevelDto.MODERATE -> CrowdLevel.MODERATE
    CrowdLevelDto.HIGH -> CrowdLevel.HIGH
    CrowdLevelDto.UNKNOWN, null -> CrowdLevel.UNKNOWN
}

fun ConfidenceDto?.toDomain(): ConfidenceLevel? = when (this) {
    ConfidenceDto.LOW -> ConfidenceLevel.LOW
    ConfidenceDto.MEDIUM -> ConfidenceLevel.MEDIUM
    ConfidenceDto.HIGH -> ConfidenceLevel.HIGH
    ConfidenceDto.UNKNOWN, null -> null
}

private fun CrowdBasisDto?.toDomain(): CrowdBasis? = when (this) {
    CrowdBasisDto.AUTHORIZED_SOURCE -> CrowdBasis.AUTHORIZED_SOURCE
    CrowdBasisDto.ROVA_CONTRIBUTOR_SAMPLE -> CrowdBasis.ROVA_CONTRIBUTOR_SAMPLE
    CrowdBasisDto.HISTORICAL_MODEL -> CrowdBasis.HISTORICAL_MODEL
    CrowdBasisDto.SIMULATED -> CrowdBasis.SIMULATED
    CrowdBasisDto.PROVIDER_LIVE -> CrowdBasis.PROVIDER_LIVE
    CrowdBasisDto.UNKNOWN, null -> null
}

private fun CrowdSourceDto?.toDomain(): CrowdSource? = when (this) {
    CrowdSourceDto.ROVA -> CrowdSource.ROVA
    CrowdSourceDto.BESTTIME -> CrowdSource.BESTTIME
    CrowdSourceDto.UNKNOWN, null -> null
}

/** Dropped when the level is unknown or a time is missing: then there is nothing safe to show. */
private fun TypicalNowDto.toDomainOrNull(): TypicalNow? {
    return TypicalNow(
        level = level.toDomain().takeIf { it != CrowdLevel.UNKNOWN } ?: return null,
        relativeBusyness = relativeBusyness,
        hourStart = Timestamps.parseOrNull(hourStart) ?: return null,
        validUntil = Timestamps.parseOrNull(validUntil) ?: return null,
        retrievedAt = Timestamps.parseOrNull(retrievedAt) ?: return null,
    )
}

/** Reason recorded when the server sent a crowd status this app version does not know. */
const val CROWD_REASON_UNKNOWN_STATUS = "unknown_status"

/** Reason recorded when the response had no crowd object at all. */
const val CROWD_REASON_NOT_PROVIDED = "not_provided"

/**
 * Contract crowd condition to the domain. Missing data always becomes
 * [CrowdClassification.UNAVAILABLE] / [CrowdLevel.UNKNOWN], never low:
 * - a null crowd object (lookup not requested) -> unavailable (`not_provided`),
 * - status `unavailable`, or a status this app does not know -> unavailable,
 * - a known status without a level -> level UNKNOWN (so `isUsable` is false).
 * `estimated_visitors` is kept only for `observed` data. `occupancyPercent` is always null:
 * the contract has no percentage or capacity.
 */
fun CrowdConditionDto?.toDomain(): CrowdCondition {
    if (this == null) return CrowdCondition.unavailable(destinationId = null, reason = CROWD_REASON_NOT_PROVIDED)
    val classification = when (status) {
        CrowdStatusDto.OBSERVED -> CrowdClassification.OBSERVED
        CrowdStatusDto.ESTIMATED -> CrowdClassification.ESTIMATED
        CrowdStatusDto.PREDICTED -> CrowdClassification.PREDICTED
        CrowdStatusDto.UNAVAILABLE, CrowdStatusDto.UNKNOWN -> CrowdClassification.UNAVAILABLE
    }
    if (classification == CrowdClassification.UNAVAILABLE) {
        return CrowdCondition.unavailable(
            destinationId = destinationId,
            reason = if (status == CrowdStatusDto.UNKNOWN) CROWD_REASON_UNKNOWN_STATUS else reason,
        ).copy(
            asOf = Timestamps.parseOrNull(asOf),
            validUntil = Timestamps.parseOrNull(validUntil),
            source = source.toDomain(),
            retrievedAt = Timestamps.parseOrNull(retrievedAt),
            typical = typical?.takeIf { status == CrowdStatusDto.UNAVAILABLE }?.toDomainOrNull(),
        )
    }
    return CrowdCondition(
        classification = classification,
        level = level.toDomain(),
        confidence = confidence.toDomain(),
        occupancyPercent = null,
        asOf = Timestamps.parseOrNull(asOf),
        validUntil = Timestamps.parseOrNull(validUntil),
        destinationId = destinationId,
        basis = basis.toDomain(),
        estimatedVisitors = estimatedVisitors?.takeIf { classification == CrowdClassification.OBSERVED && it >= 0 },
        unavailableReason = reason,
        source = source.toDomain(),
        relativeBusyness = relativeBusyness,
        retrievedAt = Timestamps.parseOrNull(retrievedAt),
    )
}

/**
 * Location query parameters (`lat`/`lon`/`place_id`). Device coordinates are rounded to 3 decimal
 * places (about 110 m) before they leave the device; that is enough for discovery queries.
 * Verification payloads (footprints, Local Awareness posts, crowd observations) are not rounded.
 */
data class AreaQuery(val lat: Double?, val lon: Double?, val placeId: String?) {
    override fun toString(): String = "AreaQuery(<redacted>, placeId=$placeId)"

    companion object {
        const val DISCOVERY_DECIMALS = 3

        /**
         * For endpoints that accept `place_id` (explore, local-awareness, community footprints).
         * Null for [AreaSelection.None]: the caller must ask the user and never assume a location.
         */
        fun withPlace(selection: AreaSelection): AreaQuery? = when (selection) {
            AreaSelection.None -> null
            is AreaSelection.DeviceLocation -> fromCoordinates(selection.coordinates)
            is AreaSelection.Manual -> AreaQuery(lat = null, lon = null, placeId = selection.area.id)
        }

        /** For endpoints that accept only `lat`/`lon` (hidden gems, quiet-nearby, destinations). */
        fun pointOnly(selection: AreaSelection): AreaQuery? = when (selection) {
            AreaSelection.None -> null
            is AreaSelection.DeviceLocation -> fromCoordinates(selection.coordinates)
            is AreaSelection.Manual -> selection.area.center?.let(::fromCoordinates)
        }

        fun fromCoordinates(coordinates: Coordinates): AreaQuery = AreaQuery(
            lat = round(coordinates.latitude, DISCOVERY_DECIMALS),
            lon = round(coordinates.longitude, DISCOVERY_DECIMALS),
            placeId = null,
        )

        fun round(value: Double, decimals: Int): Double =
            BigDecimal.valueOf(value).setScale(decimals, RoundingMode.HALF_UP).toDouble()

        /** The failure for a query without any location: no request is sent. */
        val locationRequired: DataResult.Failure = DataResult.Failure(
            RovaError.Validation(
                message = "A location or area is required.",
                code = ApiErrorCodes.LOCATION_REQUIRED,
            ),
        )
    }
}

/** Contract `bbox` query value: `min_lon,min_lat,max_lon,max_lat`. */
fun GeoBounds.toBboxQuery(): String = listOf(west, south, east, north)
    .joinToString(",") { AreaQuery.round(it, 5).toBigDecimal().stripTrailingZeros().toPlainString() }
