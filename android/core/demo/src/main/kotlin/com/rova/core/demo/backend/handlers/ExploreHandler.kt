package com.rova.core.demo.backend.handlers

import com.rova.core.demo.backend.DomainHandler
import com.rova.core.demo.backend.Services
import com.rova.core.demo.backend.core.Categories
import com.rova.core.demo.backend.core.distanceM
import com.rova.core.demo.backend.core.freshness
import com.rova.core.demo.backend.core.iso
import com.rova.core.demo.backend.core.round4
import com.rova.core.demo.backend.http.ApiException
import com.rova.core.demo.backend.http.Call
import com.rova.core.demo.backend.http.Cursors
import com.rova.core.demo.backend.http.DemoResponse
import com.rova.core.demo.backend.http.Route
import com.rova.core.demo.backend.http.Validator
import com.rova.core.demo.backend.http.keysetPage
import com.rova.core.demo.backend.http.offsetPage
import com.rova.core.demo.backend.wire.Attribution
import com.rova.core.demo.backend.wire.Availability
import com.rova.core.demo.backend.wire.DestinationDetail
import com.rova.core.demo.backend.wire.DestinationPage
import com.rova.core.demo.backend.wire.ExploreResponse
import com.rova.core.demo.backend.wire.ExploreSection
import com.rova.core.demo.backend.wire.FieldError
import com.rova.core.demo.backend.wire.GeoPoint
import com.rova.core.demo.backend.wire.Navigation
import com.rova.core.demo.backend.wire.OpeningHours
import com.rova.core.demo.backend.wire.SearchResponse
import com.rova.core.demo.backend.wire.SearchResult
import com.rova.core.demo.data.DestinationRow

/** `explore` tag: Explore home, Hidden Gems (Plus), destination list/detail and search. */
class ExploreHandler(private val s: Services) : DomainHandler {
    private val ctx = s.ctx

    override fun routes() = listOf(
        Route("GET", "/api/v1/explore", "getExplore", ::explore),
        Route("GET", "/api/v1/explore/hidden-gems", "getHiddenGems", ::hiddenGems),
        Route("GET", "/api/v1/destinations", "listDestinations", ::listDestinations),
        Route("GET", "/api/v1/destinations/{destination_id}", "getDestination", ::getDestination),
        Route("GET", "/api/v1/search", "search", ::search),
    )

    private fun requirePoint(lat: Double?, lon: Double?): Pair<Double, Double> {
        if (lat == null || lon == null) {
            throw ApiException.unprocessable(
                "location_required",
                "lat and lon are required.",
                listOf(FieldError("lat", "missing", "lat and lon are required together")),
            )
        }
        return lat to lon
    }

    private fun explore(call: Call): DemoResponse {
        val principal = s.auth.optionalPrincipal(call)
        val v = Validator()
        val r = call.request
        val lat = v.queryDouble(r, "lat", -90.0, 90.0)
        val lon = v.queryDouble(r, "lon", -180.0, 180.0)
        val placeId = v.queryUuid(r, "place_id")
        val radius = v.queryInt(r, "radius_m", 25_000, 50, 50_000)
        val limit = v.queryInt(r, "limit", 20, 1, 50)
        v.check()
        val now = ctx.now()
        val place = placeId?.let { ctx.catalog.places[it] ?: throw ApiException.notFound("place") }
        val origin: Pair<Double, Double>? = when {
            place != null -> place.lat to place.lon
            lat != null && lon != null -> lat to lon
            lat != null || lon != null -> requirePoint(lat, lon)
            else -> null
        }
        val plus = principal != null && s.commerce.hasActivePlus(principal.userId)
        val gems = if (plus) "available" else "plus_required"
        if (origin == null) {
            val none = Availability("unavailable", "location_not_provided")
            return DemoResponse.json(
                200,
                ExploreResponse.serializer(),
                ExploreResponse(
                    origin = null,
                    place = null,
                    sections = listOf(
                        ExploreSection("nearby_favourites", "Nearby Favourites", "community_favourites", none, emptyList()),
                        ExploreSection("discover", "Discover", "distance", none, emptyList()),
                    ),
                    hiddenGems = gems,
                    freshness = freshness(now, null, DISCOVERY_MAX_AGE),
                ),
            )
        }
        val rows = ctx.catalog.nearby(origin.first, origin.second, radius).take(200)
        val counts = favouriteCounts(rows.map { it.first.id }.toSet())
        val fav = rows.filter { it.first.id in counts }
            .sortedWith(compareBy<Pair<DestinationRow, Double>> { -counts.getValue(it.first.id) }.thenBy { it.second })
            .take(limit)
        val theme = principal?.let { s.views.ensurePreferences(it.userId).travelTheme }
        val favIds = fav.map { it.first.id }.toSet()
        val discRows = (if (theme != null) rows.sortedWith(compareBy<Pair<DestinationRow, Double>> { Categories.of(it.first.category).theme != theme }.thenBy { it.second }) else rows)
            .filter { it.first.id !in favIds }
            .take(limit)
        val out = ExploreResponse(
            origin = GeoPoint(origin.first, origin.second),
            place = s.views.place(place),
            sections = listOf(
                ExploreSection(
                    "nearby_favourites",
                    "Nearby Favourites",
                    "community_favourites",
                    if (fav.isNotEmpty()) Availability("available") else Availability("unavailable", "insufficient_community_signal"),
                    fav.map { s.views.summary(it.first, it.second) },
                ),
                ExploreSection(
                    "discover",
                    "Discover",
                    if (theme != null) "theme_then_distance" else "distance",
                    if (discRows.isNotEmpty()) Availability("available") else Availability("unavailable", "no_destinations_in_area"),
                    discRows.map { s.views.summary(it.first, it.second) },
                ),
            ),
            hiddenGems = gems,
            freshness = freshness(now, null, DISCOVERY_MAX_AGE),
        )
        return DemoResponse.json(200, ExploreResponse.serializer(), out)
    }

    /** Distinct users who saved or left a visible community footprint; counts below k = 3 are dropped. */
    private fun favouriteCounts(ids: Set<String>): Map<String, Int> {
        val users = mutableMapOf<String, MutableSet<String>>()
        ctx.dao.allActiveWishlist().filter { it.destinationId in ids }.forEach { users.getOrPut(it.destinationId) { mutableSetOf() } += it.userId }
        ctx.dao.communityFootprints().filter { it.destinationId in ids }.forEach { users.getOrPut(it.destinationId) { mutableSetOf() } += it.userId }
        return users.mapValues { it.value.size }.filterValues { it >= COMMUNITY_MIN_COHORT }
    }

    private fun hiddenGems(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        if (!s.commerce.hasActivePlus(p.userId)) throw ApiException.plusRequired()
        val v = Validator()
        val r = call.request
        val lat = v.queryDouble(r, "lat", -90.0, 90.0)
        val lon = v.queryDouble(r, "lon", -180.0, 180.0)
        val radius = v.queryInt(r, "radius_m", 50_000, 50, 50_000)
        val limit = v.queryInt(r, "limit", 20, 1, 50)
        v.check()
        val (la, lo) = requirePoint(lat, lon)
        val cursor = Cursors.decode(r.query("cursor"))
        val rows = ctx.catalog.nearby(la, lo, radius).filter { it.first.isHiddenGem }
        return destinationPage(rows, limit, cursor)
    }

    private fun destinationPage(rows: List<Pair<DestinationRow, Double>>, limit: Int, cursor: Map<String, String>?): DemoResponse {
        val (page, next) = keysetPage(
            rows,
            limit,
            cursor,
            isAfter = { row, c ->
                val d = Cursors.double(c, "d")
                row.second > d || (row.second == d && row.first.id > Cursors.string(c, "id"))
            },
            cursorOf = { mapOf("d" to it.second, "id" to it.first.id) },
        )
        return DemoResponse.json(
            200,
            DestinationPage.serializer(),
            DestinationPage(page.map { s.views.summary(it.first, it.second) }, next, freshness(ctx.now(), null, DISCOVERY_MAX_AGE)),
        )
    }

    private fun listDestinations(call: Call): DemoResponse {
        val v = Validator()
        val r = call.request
        val lat = v.queryDouble(r, "lat", -90.0, 90.0)
        val lon = v.queryDouble(r, "lon", -180.0, 180.0)
        val radius = v.queryInt(r, "radius_m", 10_000, 50, 50_000)
        val limit = v.queryInt(r, "limit", 20, 1, 50)
        val categories = r.queryAll("category")
        v.check()
        val (la, lo) = requirePoint(lat, lon)
        val unknown = categories.filter { it !in Categories.all }
        if (unknown.isNotEmpty()) {
            throw ApiException.validation(listOf(FieldError("category", "unknown", unknown.joinToString(", "))), "Unknown category.")
        }
        val cursor = Cursors.decode(r.query("cursor"))
        val rows = ctx.catalog.nearby(la, lo, radius).filter { categories.isEmpty() || it.first.category in categories }
        return destinationPage(rows, limit, cursor)
    }

    private fun getDestination(call: Call): DemoResponse {
        val v = Validator()
        val id = v.pathUuid("destination_id", call.path("destination_id"))
        v.check()
        val principal = s.auth.optionalPrincipal(call)
        val d = ctx.catalog.byId[id] ?: throw ApiException.notFound("destination")
        val summary = s.views.summary(d)
        val group = Categories.of(d.category).similarityGroup
        val related = ctx.catalog.nearby(d.lat, d.lon, 25_000)
            .filter { it.first.id != d.id && Categories.of(it.first.category).similarityGroup == group }
            .take(6)
            .map { s.views.summary(it.first, it.second) }
        val inWishlist = principal?.let { p -> ctx.dao.wishlistItem(p.userId, d.id)?.let { it.deletedAt == null } ?: false }
        val out = DestinationDetail(
            id = summary.id,
            name = summary.name,
            category = summary.category,
            categoryLabel = summary.categoryLabel,
            location = summary.location,
            place = summary.place,
            countryCode = summary.countryCode,
            distanceM = null,
            primaryPhoto = summary.primaryPhoto,
            isHiddenGem = summary.isHiddenGem,
            crowd = summary.crowd,
            description = d.description,
            descriptionAttribution = d.description?.let { DESCRIPTION_ATTRIBUTION },
            photos = ctx.catalog.photos[d.id].orEmpty().map { s.views.photo(it) },
            // No verified opening-hours source exists for the demo dataset: honest unknown.
            openingHours = OpeningHours("unknown", d.timezone, emptyList(), null, null, null),
            provenance = s.views.provenance(d),
            related = related,
            navigation = Navigation(GeoPoint(d.lat, d.lon), "geo:${d.lat},${d.lon}?q=${d.lat},${d.lon}"),
            inWishlist = inWishlist,
            updatedAt = d.updatedAt.iso(),
        )
        return DemoResponse.json(200, DestinationDetail.serializer(), out)
    }

    private fun search(call: Call): DemoResponse {
        val v = Validator()
        val r = call.request
        val q = v.queryString(r, "q", required = true, minLength = 2, maxLength = 80)
        val lat = v.queryDouble(r, "lat", -90.0, 90.0)
        val lon = v.queryDouble(r, "lon", -180.0, 180.0)
        val type = v.queryEnum(r, "type", setOf("all", "place", "destination"), "all")!!
        val limit = v.queryInt(r, "limit", 20, 1, 50)
        v.check()
        val cursor = Cursors.decode(r.query("cursor"))
        if (cursor != null && Cursors.long(cursor, "o") > 200) {
            throw ApiException.badRequest("invalid_cursor", "Search pagination is limited to 200 results.")
        }
        val ql = q!!.lowercase().trim()
        val results = mutableListOf<Triple<String, Any, Double>>()
        if (type == "all" || type == "place") {
            ctx.catalog.places.values.forEach { p ->
                val sim = Trigram.similarity(p.name.lowercase(), ql)
                val prefix = p.name.lowercase().startsWith(ql)
                if (sim >= Trigram.THRESHOLD || prefix) results += Triple("place", p, sim + if (prefix) 0.3 else 0.0)
            }
        }
        if (type == "all" || type == "destination") {
            ctx.catalog.destinations.forEach { d ->
                val sim = Trigram.similarity(d.name.lowercase(), ql)
                val prefix = d.name.lowercase().startsWith(ql)
                if (sim >= Trigram.THRESHOLD || prefix) {
                    var score = sim + if (prefix) 0.3 else 0.0
                    if (lat != null && lon != null) {
                        score += maxOf(0.0, 0.2 * (1 - minOf(distanceM(lat, lon, d.lat, d.lon), 200_000.0) / 200_000.0))
                    }
                    results += Triple("destination", d, score)
                }
            }
        }
        val sorted = results.sortedWith(compareBy<Triple<String, Any, Double>> { -it.third }.thenBy { idOf(it.second) })
        val (page, next) = offsetPage(sorted, limit, cursor)
        val items = page.map { (kind, row, score) ->
            if (kind == "place") {
                val p = row as com.rova.core.demo.data.PlaceRow
                SearchResult("place", s.views.place(p), null, GeoPoint(p.lat, p.lon), round4(score))
            } else {
                val d = row as DestinationRow
                val dist = if (lat != null && lon != null) distanceM(lat, lon, d.lat, d.lon) else null
                val summary = s.views.summary(d, dist)
                SearchResult("destination", null, summary, summary.location, round4(score))
            }
        }
        return DemoResponse.json(200, SearchResponse.serializer(), SearchResponse(q, items, next))
    }

    private fun idOf(row: Any): String = when (row) {
        is DestinationRow -> row.id
        is com.rova.core.demo.data.PlaceRow -> row.id
        else -> ""
    }

    companion object {
        const val DISCOVERY_MAX_AGE = 300
        const val COMMUNITY_MIN_COHORT = 3
        val DESCRIPTION_ATTRIBUTION = Attribution(
            sourceName = "ROVA demo dataset",
            licenseName = "Demo content (simulated environment)",
            licenseUrl = null,
            text = "Short factual description written for the Goa demo dataset v1. Not production content.",
            sourceUrl = null,
        )
    }
}

/** pg_trgm-style trigram similarity (words padded with two leading and one trailing space). */
object Trigram {
    const val THRESHOLD = 0.3

    fun trigrams(s: String): Set<String> {
        val out = mutableSetOf<String>()
        s.lowercase().split(Regex("[^\\p{L}\\p{N}]+")).filter { it.isNotEmpty() }.forEach { w ->
            val padded = "  $w "
            for (i in 0..padded.length - 3) out += padded.substring(i, i + 3)
        }
        return out
    }

    fun similarity(a: String, b: String): Double {
        val ta = trigrams(a)
        val tb = trigrams(b)
        if (ta.isEmpty() || tb.isEmpty()) return 0.0
        val inter = ta.intersect(tb).size.toDouble()
        return inter / (ta.size + tb.size - inter)
    }
}
