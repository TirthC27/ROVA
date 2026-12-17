package com.rova.core.network.mapper

import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.Coordinates
import com.rova.core.model.GeoBounds
import com.rova.core.model.Money
import com.rova.core.model.Photo
import com.rova.core.model.PlusFeature
import com.rova.core.network.dto.AreaDto
import com.rova.core.network.dto.GeoBoundsDto
import com.rova.core.network.dto.GeoPointDto
import com.rova.core.network.dto.MoneyDto
import com.rova.core.network.dto.PhotoDto
import java.math.BigDecimal
import java.math.RoundingMode

/** Out-of-range coordinates map to null instead of crashing. */
fun GeoPointDto.toDomain(): Coordinates? = runCatching { Coordinates(lat, lon) }.getOrNull()

fun GeoBoundsDto.toDomain(): GeoBounds = GeoBounds(south = south, west = west, north = north, east = east)

fun GeoBounds.toDto(): GeoBoundsDto = GeoBoundsDto(south = south, west = west, north = north, east = east)

/** Invalid currency codes map to null; the UI then shows no price rather than a wrong one. */
fun MoneyDto.toDomain(): Money? = runCatching { Money(amountMinor, currency) }.getOrNull()

fun PhotoDto.toDomain(): Photo = Photo(
    url = url,
    width = width,
    height = height,
    attribution = attribution,
    license = license,
    altText = altText,
)

fun AreaDto.toDomain(): Area = Area(
    id = id,
    name = name,
    parentName = parentName,
    center = center?.toDomain(),
    bounds = bounds?.toDomain(),
)

/** Contract `PlusFeature` values. Unknown values map to null and are never treated as granted. */
fun String.toPlusFeatureOrNull(): PlusFeature? = when (this) {
    "hidden_gems" -> PlusFeature.HIDDEN_GEMS
    "terrain_3d" -> PlusFeature.TERRAIN_3D
    "crowd_predictions" -> PlusFeature.CROWD_PREDICTIONS
    "local_awareness_unlimited" -> PlusFeature.LOCAL_AWARENESS_UNLIMITED
    else -> null
}

fun PlusFeature.toContractValue(): String = when (this) {
    PlusFeature.HIDDEN_GEMS -> "hidden_gems"
    PlusFeature.TERRAIN_3D -> "terrain_3d"
    PlusFeature.CROWD_PREDICTIONS -> "crowd_predictions"
    PlusFeature.LOCAL_AWARENESS_UNLIMITED -> "local_awareness_unlimited"
}

/**
 * Location query parameters for `lat`/`lon`/`area_id`. Coordinates are rounded to 3 decimal
 * places (about 110 m) before they leave the device.
 */
data class AreaQuery(val lat: Double?, val lon: Double?, val areaId: String?) {
    override fun toString(): String = "AreaQuery(<redacted>, areaId=$areaId)"

    companion object {
        const val DISCOVERY_DECIMALS = 3
        const val OBSERVATION_DECIMALS = 4

        /** Null for [AreaSelection.None]: the caller must ask the user and never assume a location. */
        fun from(selection: AreaSelection): AreaQuery? = when (selection) {
            AreaSelection.None -> null
            is AreaSelection.DeviceLocation -> AreaQuery(
                lat = round(selection.coordinates.latitude, DISCOVERY_DECIMALS),
                lon = round(selection.coordinates.longitude, DISCOVERY_DECIMALS),
                areaId = null,
            )
            is AreaSelection.Manual -> AreaQuery(lat = null, lon = null, areaId = selection.area.id)
        }

        fun round(value: Double, decimals: Int): Double =
            BigDecimal.valueOf(value).setScale(decimals, RoundingMode.HALF_UP).toDouble()
    }
}

/** `bbox` query value `south,west,north,east`. */
fun GeoBounds.toBboxQuery(): String = listOf(south, west, north, east)
    .joinToString(",") { AreaQuery.round(it, 5).toBigDecimal().stripTrailingZeros().toPlainString() }
