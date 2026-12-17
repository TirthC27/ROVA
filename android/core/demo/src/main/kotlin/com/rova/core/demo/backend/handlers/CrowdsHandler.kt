package com.rova.core.demo.backend.handlers

import com.rova.core.demo.backend.DomainHandler
import com.rova.core.demo.backend.Services
import com.rova.core.demo.backend.core.Categories
import com.rova.core.demo.backend.core.CrowdSimulator
import com.rova.core.demo.backend.core.IST
import com.rova.core.demo.backend.core.contains
import com.rova.core.demo.backend.core.distanceM
import com.rova.core.demo.backend.core.freshness
import com.rova.core.demo.backend.core.iso
import com.rova.core.demo.backend.core.round1
import com.rova.core.demo.backend.core.round4
import com.rova.core.demo.backend.core.sha256Hex
import com.rova.core.demo.backend.http.ApiException
import com.rova.core.demo.backend.http.Call
import com.rova.core.demo.backend.http.DemoResponse
import com.rova.core.demo.backend.http.Route
import com.rova.core.demo.backend.http.Validator
import com.rova.core.demo.backend.wire.AlertSubscription
import com.rova.core.demo.backend.wire.BestTime
import com.rova.core.demo.backend.wire.ConditionsResponse
import com.rova.core.demo.backend.wire.CrowdCondition
import com.rova.core.demo.backend.wire.FieldError
import com.rova.core.demo.backend.wire.GeoPoint
import com.rova.core.demo.backend.wire.HeatCell
import com.rova.core.demo.backend.wire.HeatmapResponse
import com.rova.core.demo.backend.wire.ObservationResult
import com.rova.core.demo.backend.wire.PredictionResponse
import com.rova.core.demo.backend.wire.PredictionWindow
import com.rova.core.demo.backend.wire.QuietAlternative
import com.rova.core.demo.backend.wire.QuietNearbyResponse
import com.rova.core.demo.backend.wire.QuietReason
import com.rova.core.demo.data.CrowdAlertRow
import com.rova.core.demo.data.CrowdObservationRow
import com.rova.core.demo.data.DestinationRow
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import java.time.Instant
import java.util.Locale
import java.util.UUID

/** Parses a contract `bbox` (`min_lon,min_lat,max_lon,max_lat`, at most 4 deg²) or throws 422. */
internal fun requireBbox(raw: String): DoubleArray {
    val parts = raw.split(',').map { it.trim().toDoubleOrNull() }
    fun err(msg: String) = ApiException.validation(listOf(FieldError("bbox", "invalid_bbox", msg)), msg)
    if (parts.size != 4 || parts.any { it == null }) throw err("bbox must be 'min_lon,min_lat,max_lon,max_lat'")
    val b = parts.map { it!! }.toDoubleArray()
    if (!(-180 <= b[0] && b[0] < b[2] && b[2] <= 180 && -90 <= b[1] && b[1] < b[3] && b[3] <= 90)) throw err("bbox coordinates out of range or inverted")
    if ((b[2] - b[0]) * (b[3] - b[1]) > 4.0) throw err("bbox area too large")
    return b
}

/**
 * `crowds` tag. Conditions come from the deterministic [CrowdSimulator] (labelled
 * `reason = demo_simulation`); Quiet Nearby ranking is ported from backend crowds/quiet.py.
 */
class CrowdsHandler(private val s: Services) : DomainHandler {
    private val ctx = s.ctx

    override fun routes() = listOf(
        Route("POST", "/api/v1/crowds/observations", "submitCrowdObservations", ::observations),
        Route("GET", "/api/v1/crowds/conditions", "getCrowdConditions", ::conditions),
        Route("GET", "/api/v1/crowds/heatmap", "getCrowdHeatmap", ::heatmap),
        Route("GET", "/api/v1/crowds/predictions", "getCrowdPredictions", ::predictions),
        Route("GET", "/api/v1/quiet-nearby", "getQuietNearby", ::quietNearby),
        Route("GET", "/api/v1/crowd-alerts", "listCrowdAlerts", ::listAlerts),
        Route("POST", "/api/v1/crowd-alerts", "createCrowdAlert", ::createAlert),
        Route("DELETE", "/api/v1/crowd-alerts/{alert_id}", "deleteCrowdAlert", ::deleteAlert),
    )

    private fun observations(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val list = body["observations"] as? JsonArray
        if (list == null) v.error("observations", "missing", "Field required")
        val fixes = list.orEmpty().mapIndexedNotNull { i, e ->
            val o = e as? JsonObject ?: run { v.error("observations.$i", "model_type", "Input should be an object"); return@mapIndexedNotNull null }
            val lat = v.double(o, "lat", required = true, min = -90.0, max = 90.0)
            val lon = v.double(o, "lon", required = true, min = -180.0, max = 180.0)
            val acc = v.double(o, "accuracy_m", required = true, max = 100.0, exclusiveMin = 0.0)
            val at = v.dateTime(o, "observed_at", required = true)
            if (lat == null || lon == null || acc == null || at == null) null else Fix(lat, lon, acc, at)
        }
        v.check()
        if (!s.views.hasConsent(p.userId, "location_contribution")) {
            throw ApiException.consentRequired("Location contribution consent is required to share crowd data.")
        }
        val now = ctx.now()
        var accepted = 0
        var discarded = 0
        for (f in fixes) {
            val t = f.observedAt.toEpochMilli()
            if (t < now - 10 * 60_000L || t > now + 60_000L || f.accuracy > 100) {
                discarded++
                continue
            }
            // Match to the nearest destination geofence; unmatched fixes are discarded, never stored.
            val dest = ctx.catalog.destinations
                .map { it to distanceM(f.lat, f.lon, it.lat, it.lon) }
                .filter { it.second <= it.first.geofenceRadiusM }
                .minByOrNull { it.second }?.first
            if (dest == null) {
                discarded++
                continue
            }
            val window = minOf(t, now).let { it - it % (15 * 60_000L) }
            val day = Instant.ofEpochMilli(window).atZone(IST).toLocalDate()
            val hash = sha256Hex("demo-contributor|${p.userId}|$day")
            if (ctx.dao.insertObservation(CrowdObservationRow(dest.id, window, hash)) == -1L) discarded++ else accepted++
        }
        return DemoResponse.json(200, ObservationResult.serializer(), ObservationResult(accepted, discarded))
    }

    private data class Fix(val lat: Double, val lon: Double, val accuracy: Double, val observedAt: Instant)

    private fun crowdFreshness(conds: List<CrowdCondition>) =
        freshness(ctx.now(), conds.mapNotNull { it.asOf?.let { a -> Instant.parse(a).toEpochMilli() } }.maxOrNull(), CROWD_MAX_AGE)

    private fun conditions(call: Call): DemoResponse {
        val v = Validator()
        val r = call.request
        val ids = v.queryUuidList(r, "destination_id", 100)
        val bbox = r.query("bbox")
        v.check()
        val targets: List<String> = when {
            ids.isNotEmpty() -> ids.distinct()
            bbox != null -> {
                val b = requireBbox(bbox)
                ctx.catalog.destinations.filter { b.contains(it.lat, it.lon) }.take(500).map { it.id }
            }
            else -> throw ApiException.validation(listOf(FieldError("destination_id", "missing", "destination_id or bbox")), "destination_id or bbox is required.")
        }
        val conds = targets.map { id ->
            ctx.catalog.byId[id]?.let { s.views.crowd(it) }
                ?: CrowdCondition(id, "unavailable", null, null, null, null, "no_recent_data", null, null)
        }
        return DemoResponse.json(200, ConditionsResponse.serializer(), ConditionsResponse(conds, crowdFreshness(conds)))
    }

    private fun heatmap(call: Call): DemoResponse {
        val v = Validator()
        val raw = v.queryString(call.request, "bbox", required = true)
        v.check()
        val b = requireBbox(raw!!)
        // Venue-level aggregates only: one cell per destination with current evidence, no individual points.
        val cells = ctx.catalog.destinations.filter { b.contains(it.lat, it.lon) }
            .map { it to s.views.crowd(it) }
            .filter { it.second.status in setOf("observed", "estimated") }
            .map { (d, c) -> HeatCell(d.id, GeoPoint(d.lat, d.lon), c.level!!, c.status, c.confidence!!) to c }
        return DemoResponse.json(200, HeatmapResponse.serializer(), HeatmapResponse(cells.map { it.first }, crowdFreshness(cells.map { it.second })))
    }

    private fun predictions(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        if (!s.commerce.hasActivePlus(p.userId)) throw ApiException.plusRequired()
        val v = Validator()
        val r = call.request
        val id = v.queryUuid(r, "destination_id", required = true)
        val day = r.query("day") ?: "today"
        if (day != "today" && day != "tomorrow") v.error("day", "string_pattern_mismatch", "String should match pattern '^(today|tomorrow)$'")
        v.check()
        val d = ctx.catalog.byId[id!!] ?: throw ApiException.notFound("destination")
        val trainedAt = ctx.dao.meta(com.rova.core.demo.seed.DemoSeeder.META_SEEDED_AT)?.toLongOrNull()
        if (d.crowdCoverage == "none") {
            return DemoResponse.json(
                200,
                PredictionResponse.serializer(),
                PredictionResponse(d.id, "unavailable", "insufficient_history", null, null, emptyList(), null, null, DEMO_DISCLAIMER),
            )
        }
        val date = Instant.ofEpochMilli(ctx.now()).atZone(IST).toLocalDate().plusDays(if (day == "tomorrow") 1 else 0)
        val windows = ctx.simulator.forecast(d, date).map { (start, sample) ->
            PredictionWindow(start.toInstant().iso(), start.plusHours(1).toInstant().iso(), sample.level!!, sample.confidence!!)
        }
        val out = PredictionResponse(
            destinationId = d.id,
            status = if (windows.isEmpty()) "unavailable" else "predicted",
            reason = if (windows.isEmpty()) "outside_prediction_horizon" else null,
            method = METHOD,
            holdoutAccuracy = null,
            windows = windows,
            bestTime = bestTime(windows),
            trainedAt = trainedAt?.iso(),
            disclaimer = DEMO_DISCLAIMER,
        )
        return DemoResponse.json(200, PredictionResponse.serializer(), out)
    }

    /** Longest contiguous run of the lowest predicted level (backend `_best_time`). */
    private fun bestTime(windows: List<PredictionWindow>): BestTime? {
        if (windows.isEmpty()) return null
        val rank = CrowdSimulator.LEVEL_RANK
        val best = windows.minOf { rank.getValue(it.level) }
        var bestRun: Pair<Int, Int>? = null
        var i = 0
        while (i < windows.size) {
            if (rank.getValue(windows[i].level) == best) {
                var j = i
                while (j + 1 < windows.size && rank.getValue(windows[j + 1].level) == best && windows[j + 1].windowStart == windows[j].windowEnd) j++
                if (bestRun == null || (j - i) > (bestRun.second - bestRun.first)) bestRun = i to j
                i = j + 1
            } else {
                i++
            }
        }
        val (a, b) = bestRun!!
        return BestTime(windows[a].windowStart, windows[b].windowEnd, windows[a].level)
    }

    private fun quietNearby(call: Call): DemoResponse {
        val principal = s.auth.optionalPrincipal(call)
        val v = Validator()
        val r = call.request
        val destinationId = v.queryUuid(r, "destination_id")
        val lat = v.queryDouble(r, "lat", -90.0, 90.0)
        val lon = v.queryDouble(r, "lon", -180.0, 180.0)
        val radius = v.queryInt(r, "radius_m", 15_000, 500, 50_000)
        val limit = v.queryInt(r, "limit", 10, 1, 30)
        v.check()
        var origin: DestinationRow? = null
        var originCrowd: CrowdCondition? = null
        val point: Pair<Double, Double> = when {
            destinationId != null -> {
                val d = ctx.catalog.byId[destinationId] ?: throw ApiException.notFound("destination")
                origin = d
                originCrowd = s.views.crowd(d)
                d.lat to d.lon
            }
            lat != null && lon != null -> lat to lon
            else -> throw ApiException.unprocessable("location_required", "Provide destination_id or lat/lon.")
        }
        val theme = principal?.let { s.views.ensurePreferences(it.userId).travelTheme }
        val alternatives = rank(point.first, point.second, radius, origin, originCrowd, theme, limit)
        val availability = when {
            alternatives.isEmpty() -> "no_candidates"
            alternatives.any { it.verification != "unverified" } -> "available"
            else -> "unverified_only"
        }
        val out = QuietNearbyResponse(
            origin = GeoPoint(point.first, point.second),
            originDestinationId = destinationId,
            originCrowd = originCrowd,
            alternatives = alternatives,
            availability = availability,
            freshness = crowdFreshness(alternatives.map { it.crowd }),
        )
        return DemoResponse.json(200, QuietNearbyResponse.serializer(), out)
    }

    /** Port of backend `quiet.rank` (score = 0.45 crowd + 0.25 proximity + 0.20 category + 0.10 theme). */
    fun rank(
        lat: Double,
        lon: Double,
        radiusM: Int,
        origin: DestinationRow?,
        originCrowd: CrowdCondition?,
        theme: String?,
        limit: Int,
    ): List<QuietAlternative> {
        val conf = mapOf("high" to 1.0, "medium" to 0.85, "low" to 0.7)
        val levelRank = CrowdSimulator.LEVEL_RANK
        fun available(c: CrowdCondition?) = c != null && c.status in setOf("observed", "estimated") && c.level != null
        val originCat = origin?.let { Categories.of(it.category) }
        val out = mutableListOf<QuietAlternative>()
        for ((d, dist) in ctx.catalog.nearby(lat, lon, radiusM).take(200)) {
            if (origin != null && d.id == origin.id) continue
            // Opening hours are unknown for every demo destination, so none is excluded as closed.
            val c = s.views.crowd(d)
            val reasons = mutableListOf<QuietReason>()
            val verification: String
            val crowdScore: Double
            if (available(c)) {
                if (available(originCrowd)) {
                    if (levelRank.getValue(c.level!!) >= levelRank.getValue(originCrowd!!.level!!)) continue
                    verification = "verified_quieter"
                    crowdScore = (if (c.level == "low") 1.0 else 0.5) * conf.getValue(c.confidence!!)
                    reasons += QuietReason("less_crowded", "${c.level.replaceFirstChar { it.titlecase(Locale.ROOT) }} crowd now vs ${originCrowd.level} at your selected place")
                } else if (c.level == "low") {
                    verification = "verified_low"
                    crowdScore = conf.getValue(c.confidence!!)
                    reasons += QuietReason("less_crowded", "Low crowd right now")
                } else {
                    continue
                }
            } else {
                verification = "unverified"
                crowdScore = 0.2
                reasons += QuietReason("unverified_crowd", "No current crowd data; shown as a nearby alternative only")
            }
            val proximity = maxOf(0.0, 1 - dist / radiusM)
            if (dist <= minOf(5_000, radiusM)) reasons += QuietReason("nearby", String.format(Locale.ROOT, "%.1f km away", dist / 1000))
            val cat = Categories.of(d.category)
            var sim = 0.3
            if (originCat != null) {
                if (d.category == originCat.code) {
                    sim = 1.0
                    reasons += QuietReason("similar_category", "Also a ${cat.label.lowercase(Locale.ROOT)}")
                } else if (cat.similarityGroup == originCat.similarityGroup) {
                    sim = 0.7
                    reasons += QuietReason("similar_category", "Similar type: ${cat.label}")
                }
            }
            val themeScore = if (theme != null && cat.theme == theme) 1.0 else 0.0
            if (themeScore > 0) reasons += QuietReason("matches_theme", "Matches your $theme preference")
            val score = 0.45 * crowdScore + 0.25 * proximity + 0.20 * sim + 0.10 * themeScore
            out += QuietAlternative(
                destinationId = d.id,
                name = d.name,
                category = d.category,
                location = GeoPoint(d.lat, d.lon),
                distanceM = round1(dist),
                distanceFromOriginM = origin?.let { round1(dist) },
                crowd = c,
                verification = verification,
                reasons = reasons,
                score = round4(score),
                primaryPhotoUrl = ctx.catalog.photos[d.id]?.firstOrNull()?.let { it.thumbnailUrl ?: it.url },
            )
        }
        val order = mapOf("verified_quieter" to 0, "verified_low" to 0, "unverified" to 1)
        return out.sortedWith(compareBy<QuietAlternative> { order.getValue(it.verification) }.thenBy { -it.score }.thenBy { it.destinationId }).take(limit)
    }

    private fun alertOut(a: CrowdAlertRow) = AlertSubscription(
        id = a.id,
        destinationId = a.destinationId,
        destinationName = ctx.catalog.byId[a.destinationId]?.name ?: "",
        triggerLevel = a.triggerLevel,
        createdAt = a.createdAt.iso(),
        lastNotifiedAt = a.lastNotifiedAt?.iso(),
    )

    private fun listAlerts(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val rows = ctx.dao.alertsForUser(p.userId).sortedWith(compareBy<CrowdAlertRow> { it.createdAt }.thenBy { it.id })
        return DemoResponse.json(200, ListSerializer(AlertSubscription.serializer()), rows.map { alertOut(it) })
    }

    private fun createAlert(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val destinationId = v.uuidField(body, "destination_id", required = true)
        val trigger = v.enumStr(body, "trigger_level", setOf("low", "high"), required = true)
        v.check()
        if (!s.views.hasConsent(p.userId, "crowd_alerts")) throw ApiException.consentRequired("Crowd alert consent is required.")
        if (ctx.catalog.byId[destinationId!!] == null) throw ApiException.notFound("destination")
        val existing = ctx.dao.alertsForUser(p.userId)
        val current = existing.firstOrNull { it.destinationId == destinationId }
        if (current == null && existing.size >= 50) throw ApiException.conflict("alert_limit_reached", "You can follow up to 50 destinations.")
        // Creating an existing subscription updates it.
        val row = current?.copy(triggerLevel = trigger!!) ?: CrowdAlertRow(UUID.randomUUID().toString(), p.userId, destinationId, trigger!!, ctx.now(), null)
        ctx.dao.upsertAlert(row)
        ctx.dao.notificationPrefs(p.userId)?.let { ctx.dao.upsertNotificationPrefs(it.copy(crowdAlerts = true)) }
        return DemoResponse.json(201, AlertSubscription.serializer(), alertOut(row))
    }

    private fun deleteAlert(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val id = v.pathUuid("alert_id", call.path("alert_id"))
        v.check()
        val a = ctx.dao.alert(id)
        if (a == null || a.userId != p.userId) throw ApiException.notFound("alert")
        ctx.dao.deleteAlert(id)
        return DemoResponse.noContent()
    }

    companion object {
        const val CROWD_MAX_AGE = 120
        const val METHOD = "demo_simulation_v1"
        const val DEMO_DISCLAIMER = "Simulated demo forecast (Goa demo dataset v1). Not based on real visitor or contributor data."
    }
}
