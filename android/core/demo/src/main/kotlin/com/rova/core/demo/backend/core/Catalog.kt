package com.rova.core.demo.backend.core

import com.rova.core.demo.data.DemoDao
import com.rova.core.demo.data.DestinationRow
import com.rova.core.demo.data.PhotoRow
import com.rova.core.demo.data.PlaceRow

/** Destination categories, identical to the backend reference data (migration 0002). */
data class Category(val code: String, val label: String, val theme: String?, val similarityGroup: String)

object Categories {
    val all: Map<String, Category> = listOf(
        Category("beach", "Beach", "beach", "coast"),
        Category("island", "Island", "beach", "coast"),
        Category("bay", "Bay / Cove", "beach", "coast"),
        Category("mountain_peak", "Mountain peak", "mountain", "mountain"),
        Category("mountain_pass", "Mountain pass", "mountain", "mountain"),
        Category("valley", "Valley", "mountain", "mountain"),
        Category("hill_station", "Hill station", "mountain", "mountain"),
        Category("viewpoint", "Viewpoint", null, "scenic"),
        Category("waterfall", "Waterfall", "mountain", "water"),
        Category("lake", "Lake", null, "water"),
        Category("river", "River", null, "water"),
        Category("forest", "Forest", "mountain", "nature"),
        Category("nature_reserve", "Nature reserve", null, "nature"),
        Category("park", "Park / Garden", null, "nature"),
        Category("cave", "Cave", null, "nature"),
        Category("fort", "Fort", null, "heritage"),
        Category("heritage_site", "Heritage site", null, "heritage"),
        Category("monument", "Monument", null, "heritage"),
        Category("religious_site", "Religious site", null, "heritage"),
        Category("museum", "Museum", null, "culture"),
        Category("market", "Market", null, "culture"),
        Category("village", "Village", null, "culture"),
    ).associateBy { it.code }

    fun of(code: String): Category = all.getValue(code)
}

/** Local Awareness categories (ROVA_UI/local awareness/02_Filter; backend migration 0002). */
object LocalAwarenessCategories {
    val ordered: List<Pair<String, String>> = listOf("transport" to "Transport", "expenses" to "Expenses", "food" to "Food")
    val codes: Set<String> = ordered.map { it.first }.toSet()
    fun label(code: String): String = ordered.first { it.first == code }.second
}

/** Immutable seeded catalogue held in memory (30 destinations); reloaded after a reseed. */
class Catalog(dao: DemoDao) {
    val destinations: List<DestinationRow> = dao.allDestinations()
    val byId: Map<String, DestinationRow> = destinations.associateBy { it.id }
    val photos: Map<String, List<PhotoRow>> = dao.allPhotos().groupBy { it.destinationId }
    val places: Map<String, PlaceRow> = dao.allPlaces().associateBy { it.id }

    /** Destinations within [radiusM] of a point, nearest first (ties by id), like `discovery.nearby`. */
    fun nearby(lat: Double, lon: Double, radiusM: Int): List<Pair<DestinationRow, Double>> =
        destinations.map { it to distanceM(lat, lon, it.lat, it.lon) }
            .filter { it.second <= radiusM }
            .sortedWith(compareBy<Pair<DestinationRow, Double>> { it.second }.thenBy { it.first.id })
}
