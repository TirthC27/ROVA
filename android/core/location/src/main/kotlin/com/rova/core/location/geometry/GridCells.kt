package com.rova.core.location.geometry

import kotlin.math.cos
import kotlin.math.floor

/**
 * The contract's coarse region ids: `g1:{floor((lat+90)*10)}:{floor((lon+180)*10)}` (0.1 degree
 * cells), computed on the device in IEEE double with exactly this formula.
 */
object GridCells {
    private const val LON_CELLS = 3600
    private const val LAT_CELLS = 1800
    private const val METERS_PER_DEGREE = 111_195.0

    fun cellId(position: GeoPoint): String =
        "g1:${floor((position.lat + 90) * 10).toInt()}:${floor((position.lon + 180) * 10).toInt()}"

    /** Cells intersecting a circle around [position], nearest first (the current cell leads), at most [limit]. */
    fun cellsWithin(position: GeoPoint, radiusMeters: Double, limit: Int): List<String> {
        val latSpan = radiusMeters / METERS_PER_DEGREE
        val lonSpan = latSpan / cos(Math.toRadians(position.lat)).coerceAtLeast(0.05)
        val latRange = floor((position.lat - latSpan + 90) * 10).toInt()..floor((position.lat + latSpan + 90) * 10).toInt()
        val lonRange = floor((position.lon - lonSpan + 180) * 10).toInt()..floor((position.lon + lonSpan + 180) * 10).toInt()
        val current = cellId(position)
        val found = mutableListOf<Pair<String, Double>>()
        for (a in latRange) {
            if (a !in 0 until LAT_CELLS) continue
            for (b in lonRange) {
                val south = a / 10.0 - 90
                val west = b / 10.0 - 180
                val nearest = GeoPoint(position.lat.coerceIn(south, south + 0.1), position.lon.coerceIn(west, west + 0.1))
                val distance = distanceMeters(position, nearest)
                if (distance <= radiusMeters) found += "g1:$a:${Math.floorMod(b, LON_CELLS)}" to distance
            }
        }
        return found.sortedWith(compareBy({ it.first != current }, { it.second }, { it.first }))
            .map { it.first }.distinct().take(limit)
    }
}
