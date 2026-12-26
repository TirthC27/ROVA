package com.rova.core.location.geometry

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.doubleOrNull
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

/** A WGS84 vertex or position. Never logged. */
class GeoPoint(val lat: Double, val lon: Double) {
    override fun toString(): String = "GeoPoint(<redacted>)"
}

private const val EARTH_RADIUS_M = 6_371_008.8
private const val METERS_PER_DEGREE = EARTH_RADIUS_M * PI / 180.0

/** Great-circle distance in meters. */
fun distanceMeters(a: GeoPoint, b: GeoPoint): Double {
    val dLat = Math.toRadians(b.lat - a.lat)
    val dLon = Math.toRadians(b.lon - a.lon)
    val h = sin(dLat / 2).let { it * it } +
        cos(Math.toRadians(a.lat)) * cos(Math.toRadians(b.lat)) * sin(dLon / 2).let { it * it }
    return 2 * EARTH_RADIUS_M * asin(min(1.0, sqrt(h)))
}

/**
 * A venue boundary: a polygon or multipolygon with holes. Each polygon is a list of closed rings,
 * the first being the outline. Ray casting runs on raw degrees; distances and areas use a local
 * equirectangular projection, which is accurate for venue-sized shapes (up to a few kilometers).
 */
class VenueShape private constructor(private val polygons: List<List<List<GeoPoint>>>) {

    /** True when [p] is inside any part and not inside one of that part's holes. */
    fun contains(p: GeoPoint): Boolean = polygons.any { rings ->
        inRing(p, rings.first()) && rings.drop(1).none { inRing(p, it) }
    }

    /** Distance from [p] to the nearest edge of any ring (outline or hole). */
    fun distanceToEdgeMeters(p: GeoPoint): Double {
        val kx = METERS_PER_DEGREE * cos(Math.toRadians(p.lat))
        var best = Double.MAX_VALUE
        for (rings in polygons) {
            for (ring in rings) {
                for (i in 0 until ring.size - 1) {
                    val ax = (ring[i].lon - p.lon) * kx
                    val ay = (ring[i].lat - p.lat) * METERS_PER_DEGREE
                    val dx = (ring[i + 1].lon - p.lon) * kx - ax
                    val dy = (ring[i + 1].lat - p.lat) * METERS_PER_DEGREE - ay
                    val length = dx * dx + dy * dy
                    val t = if (length == 0.0) 0.0 else (-(ax * dx + ay * dy) / length).coerceIn(0.0, 1.0)
                    best = min(best, hypot(ax + t * dx, ay + t * dy))
                }
            }
        }
        return best
    }

    /** Area in square meters, holes subtracted. */
    val areaSquareMeters: Double by lazy {
        polygons.sumOf { rings -> ringArea(rings.first()) - rings.drop(1).sumOf { ringArea(it) } }
    }

    private fun ringArea(ring: List<GeoPoint>): Double {
        val origin = ring.first()
        val kx = METERS_PER_DEGREE * cos(Math.toRadians(origin.lat))
        var sum = 0.0
        for (i in 0 until ring.size - 1) {
            val x1 = (ring[i].lon - origin.lon) * kx
            val y1 = (ring[i].lat - origin.lat) * METERS_PER_DEGREE
            val x2 = (ring[i + 1].lon - origin.lon) * kx
            val y2 = (ring[i + 1].lat - origin.lat) * METERS_PER_DEGREE
            sum += x1 * y2 - x2 * y1
        }
        return abs(sum) / 2
    }

    private fun inRing(p: GeoPoint, ring: List<GeoPoint>): Boolean {
        var inside = false
        for (i in 0 until ring.size - 1) {
            val a = ring[i]
            val b = ring[i + 1]
            if ((a.lat > p.lat) != (b.lat > p.lat) &&
                p.lon < (b.lon - a.lon) * (p.lat - a.lat) / (b.lat - a.lat) + a.lon
            ) {
                inside = !inside
            }
        }
        return inside
    }

    companion object {
        /** Parses a GeoJSON `Polygon` or `MultiPolygon` geometry. Null when invalid in any way. */
        fun parse(geometry: JsonObject): VenueShape? = runCatching {
            val coordinates = geometry.getValue("coordinates") as JsonArray
            val polygons = when ((geometry.getValue("type") as JsonPrimitive).content) {
                "Polygon" -> listOf(polygon(coordinates))
                "MultiPolygon" -> coordinates.map { polygon(it as JsonArray) }
                else -> return null
            }
            require(polygons.isNotEmpty())
            VenueShape(polygons)
        }.getOrNull()

        private fun polygon(rings: JsonArray): List<List<GeoPoint>> {
            require(rings.isNotEmpty())
            return rings.map { ring ->
                val points = (ring as JsonArray).map(::point)
                require(points.size >= 4)
                require(points.first().lat == points.last().lat && points.first().lon == points.last().lon)
                points
            }
        }

        private fun point(element: JsonElement): GeoPoint {
            val pair = element as JsonArray
            val lon = requireNotNull((pair[0] as JsonPrimitive).doubleOrNull)
            val lat = requireNotNull((pair[1] as JsonPrimitive).doubleOrNull)
            require(lat in -90.0..90.0 && lon in -180.0..180.0)
            return GeoPoint(lat, lon)
        }
    }
}

/** An eligible venue boundary considered by [selectVenue]. */
class VenueCandidate(val id: String, val shape: VenueShape)

sealed interface VenueSelection {
    /** Reliably inside exactly one most-specific venue. */
    data class Inside(val venueId: String) : VenueSelection

    /** No polygon contains the position. */
    data object Outside : VenueSelection

    /** Near an edge, or overlapping venues that cannot be told apart. Never counted. */
    data object Uncertain : VenueSelection
}

/**
 * Among polygons containing the fix, takes the smallest. It is skipped when the accuracy circle
 * could cross its edge, or when another containing polygon is less than [OVERLAP_AREA_RATIO]
 * times its size.
 */
fun selectVenue(venues: Collection<VenueCandidate>, position: GeoPoint, accuracyMeters: Double): VenueSelection {
    val containing = venues.filter { it.shape.contains(position) }.sortedBy { it.shape.areaSquareMeters }
    val smallest = containing.firstOrNull() ?: return VenueSelection.Outside
    val edge = smallest.shape.distanceToEdgeMeters(position)
    if (edge <= 0.0 || edge < accuracyMeters) return VenueSelection.Uncertain
    val next = containing.getOrNull(1)
    if (next != null && next.shape.areaSquareMeters < OVERLAP_AREA_RATIO * smallest.shape.areaSquareMeters) {
        return VenueSelection.Uncertain
    }
    return VenueSelection.Inside(smallest.id)
}

private const val OVERLAP_AREA_RATIO = 1.5
