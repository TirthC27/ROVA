package com.rova.core.maps.ui

import com.rova.core.maps.MapPin
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdHeatCell
import com.rova.core.model.CrowdLevel
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.put
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.pow

/** Marker shape per crowd level, so the level is readable without colour. */
enum class PinShape(val key: String) {
    CIRCLE("low"),
    DIAMOND("moderate"),
    TRIANGLE("high"),
    RING("unknown"),
    ;

    companion object {
        fun forLevel(level: CrowdLevel?): PinShape = when (level) {
            CrowdLevel.LOW -> CIRCLE
            CrowdLevel.MODERATE -> DIAMOND
            CrowdLevel.HIGH -> TRIANGLE
            CrowdLevel.UNKNOWN, null -> RING // missing data is never drawn as "low"
        }
    }
}

/** ARGB colours for map layers, taken from the theme's semantic tokens. */
data class MapLayerColors(
    val crowdLow: Int,
    val crowdModerate: Int,
    val crowdHigh: Int,
    val crowdUnknown: Int,
    val onCrowd: Int,
    val selectedRing: Int,
    val outline: Int,
    val userDot: Int,
    val destinationPins: Boolean = false,
    val endpointColor: Int? = null,
) {
    fun forShape(shape: PinShape): Int = when (shape) {
        PinShape.CIRCLE -> crowdLow
        PinShape.DIAMOND -> crowdModerate
        PinShape.TRIANGLE -> crowdHigh
        PinShape.RING -> crowdUnknown
    }
}

/** Everything RovaMap draws on top of the basemap, as GeoJSON strings ready for MapLibre sources. */
data class MapLayerData(
    val pins: String,
    val heat: String,
    val outline: String,
    /** Null hides the location dot. */
    val userLocation: String?,
    val colors: MapLayerColors,
    val route: List<com.rova.core.model.Coordinates> = emptyList(),
    val routeColor: Int = 0,
)

object MapGeoJson {
    const val EMPTY: String = """{"type":"FeatureCollection","features":[]}"""
    private val json = Json

    fun layerData(
        pins: List<MapPin>,
        heatCells: List<CrowdHeatCell>,
        outline: String?,
        userLocation: Coordinates?,
        accuracyMeters: Float?,
        colors: MapLayerColors,
    ): MapLayerData = MapLayerData(
        pins = pins(pins),
        heat = heat(heatCells),
        outline = outline(outline),
        userLocation = userLocation?.let { userLocation(it, accuracyMeters) },
        colors = colors,
    )

    fun iconName(shape: PinShape, selected: Boolean): String = "rova-pin-${shape.key}${if (selected) "-selected" else ""}"

    fun pins(pins: List<MapPin>): String = collection(
        pins.map { pin ->
            val shape = PinShape.forLevel(pin.crowdLevel)
            feature(
                pin.position,
                buildJsonObject {
                    put("id", pin.id)
                    put("title", pin.title)
                    put("crowd", shape.key)
                    put("icon", iconName(shape, pin.selected))
                    put("selected", pin.selected)
                    put("sort", if (pin.selected) 1 else 0)
                },
            )
        },
    )

    /**
     * Aggregate heat cells only. Cells without usable data (UNKNOWN level or UNAVAILABLE
     * classification) are skipped, so missing data never looks like a quiet place.
     */
    fun heat(cells: List<CrowdHeatCell>): String = collection(
        cells.mapNotNull { cell ->
            val weight = heatWeight(cell) ?: return@mapNotNull null
            feature(
                cell.center,
                buildJsonObject {
                    put("weight", weight)
                    put("level", cell.level.name.lowercase())
                },
            )
        },
    )

    fun heatWeight(cell: CrowdHeatCell): Double? {
        if (cell.classification == CrowdClassification.UNAVAILABLE) return null
        return when (cell.level) {
            CrowdLevel.LOW -> 0.33
            CrowdLevel.MODERATE -> 0.66
            CrowdLevel.HIGH -> 1.0
            CrowdLevel.UNKNOWN -> null
        }
    }

    /** Radius in pixels at zoom 22 for an accuracy circle (MapLibre uses 512 px tiles). */
    fun accuracyRadiusPxAtZ22(latitude: Double, accuracyMeters: Float): Double {
        val metersPerPixelZ22 = 78_271.517 * cos(latitude * PI / 180.0) / 2.0.pow(22)
        return accuracyMeters / metersPerPixelZ22
    }

    fun userLocation(position: Coordinates, accuracyMeters: Float?): String = collection(
        listOf(
            feature(
                position,
                buildJsonObject {
                    put("r22", accuracyMeters?.let { accuracyRadiusPxAtZ22(position.latitude, it) } ?: 0.0)
                },
            ),
        ),
    )

    /** Wraps a Polygon/MultiPolygon geometry, Feature or FeatureCollection; anything else draws nothing. */
    fun outline(geoJson: String?): String {
        if (geoJson.isNullOrBlank()) return EMPTY
        val element = runCatching { json.parseToJsonElement(geoJson).jsonObject }.getOrNull() ?: return EMPTY
        return when ((element["type"] as? JsonPrimitive)?.contentOrNull) {
            "FeatureCollection" -> element.toString()
            "Feature" -> collectionOf(listOf(element))
            "Polygon", "MultiPolygon" -> collectionOf(
                listOf(
                    buildJsonObject {
                        put("type", "Feature")
                        put("properties", JsonObject(emptyMap()))
                        put("geometry", element)
                    },
                ),
            )
            else -> EMPTY
        }
    }

    private fun feature(position: Coordinates, properties: JsonObject): JsonObject = buildJsonObject {
        put("type", "Feature")
        put(
            "geometry",
            buildJsonObject {
                put("type", "Point")
                put(
                    "coordinates",
                    buildJsonArray {
                        add(JsonPrimitive(position.longitude))
                        add(JsonPrimitive(position.latitude))
                    },
                )
            },
        )
        put("properties", properties)
    }

    private fun collection(features: List<JsonObject>): String = collectionOf(features)

    private fun collectionOf(features: List<JsonElement>): String = buildJsonObject {
        put("type", "FeatureCollection")
        put("features", JsonArray(features))
    }.toString()
}
