package com.rova.core.demo.backend.handlers

import com.rova.core.demo.backend.CommerceService
import com.rova.core.demo.backend.DomainHandler
import com.rova.core.demo.backend.Services
import com.rova.core.demo.backend.core.distanceM
import com.rova.core.demo.backend.core.freshness
import com.rova.core.demo.backend.core.iso
import com.rova.core.demo.backend.http.ApiException
import com.rova.core.demo.backend.http.Call
import com.rova.core.demo.backend.http.Cursors
import com.rova.core.demo.backend.http.DemoResponse
import com.rova.core.demo.backend.http.Route
import com.rova.core.demo.backend.http.Validator
import com.rova.core.demo.backend.http.keysetPage
import com.rova.core.demo.backend.http.offsetPage
import com.rova.core.demo.backend.wire.CommunityFootprint
import com.rova.core.demo.backend.wire.CommunityFootprintPage
import com.rova.core.demo.backend.wire.CommunitySummary
import com.rova.core.demo.backend.wire.Footprint
import com.rova.core.demo.backend.wire.FootprintPage
import com.rova.core.demo.backend.wire.ReactionCounts
import com.rova.core.demo.backend.wire.TagCount
import com.rova.core.demo.backend.wire.WishlistEntry
import com.rova.core.demo.backend.wire.WishlistPage
import com.rova.core.demo.data.FootprintReactionRow
import com.rova.core.demo.data.FootprintRow
import com.rova.core.demo.data.WishlistRow
import java.time.Instant
import java.time.ZoneOffset
import java.util.UUID

/** `wishlist-footprints` tag: wishlist with `since` sync and tombstones, footprints, reactions. */
class WishlistFootprintsHandler(private val s: Services) : DomainHandler {
    private val ctx = s.ctx

    override fun routes() = listOf(
        Route("GET", "/api/v1/wishlist", "getWishlist", ::getWishlist),
        Route("PUT", "/api/v1/wishlist/{destination_id}", "saveToWishlist", ::save),
        Route("DELETE", "/api/v1/wishlist/{destination_id}", "removeFromWishlist", ::unsave),
        Route("POST", "/api/v1/footprints", "createFootprint", ::createFootprint),
        Route("GET", "/api/v1/footprints", "listMyFootprints", ::myFootprints),
        Route("GET", "/api/v1/footprints/community", "getCommunityFootprints", ::community),
        Route("GET", "/api/v1/footprints/community/summary", "getCommunityFootprintSummary", ::summary),
        Route("PATCH", "/api/v1/footprints/{footprint_id}", "updateFootprint", ::updateFootprint),
        Route("DELETE", "/api/v1/footprints/{footprint_id}", "deleteFootprint", ::deleteFootprint),
        Route("PUT", "/api/v1/footprints/{footprint_id}/reactions/{kind}", "addFootprintReaction") { react(it, add = true) },
        Route("DELETE", "/api/v1/footprints/{footprint_id}/reactions/{kind}", "removeFootprintReaction") { react(it, add = false) },
    )

    // --- wishlist -----------------------------------------------------------------------------

    private fun getWishlist(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val r = call.request
        val since = v.queryDateTime(r, "since")?.toEpochMilli()
        val limit = v.queryInt(r, "limit", 50, 1, 100)
        v.check()
        val now = ctx.now()
        val rows = ctx.dao.wishlistForUser(p.userId)
            .filter { if (since != null) it.updatedAt > since else it.deletedAt == null }
            .sortedWith(compareBy<WishlistRow> { it.updatedAt }.thenBy { it.destinationId })
        val (page, next) = keysetPage(
            rows,
            limit,
            Cursors.decode(r.query("cursor")),
            isAfter = { row, c ->
                val t = Cursors.long(c, "t")
                row.updatedAt > t || (row.updatedAt == t && row.destinationId > Cursors.string(c, "id"))
            },
            cursorOf = { mapOf("t" to it.updatedAt, "id" to it.destinationId) },
        )
        val items = page.map { WishlistEntry(it.destinationId, it.deletedAt == null, it.updatedAt.iso(), if (it.deletedAt == null) s.views.summaryById(it.destinationId) else null) }
        return DemoResponse.json(200, WishlistPage.serializer(), WishlistPage(items, next, now.iso()))
    }

    private fun destinationParam(call: Call): String {
        val v = Validator()
        val id = v.pathUuid("destination_id", call.path("destination_id"))
        v.check()
        return id
    }

    private fun save(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val id = destinationParam(call)
        ctx.catalog.byId[id] ?: throw ApiException.notFound("destination")
        val now = ctx.now()
        val existing = ctx.dao.wishlistItem(p.userId, id)
        val row = when {
            existing == null -> WishlistRow(p.userId, id, now, now, null)
            existing.deletedAt != null -> existing.copy(deletedAt = null, updatedAt = now)
            else -> existing
        }
        if (row != existing) ctx.dao.upsertWishlist(row)
        return DemoResponse.json(200, WishlistEntry.serializer(), WishlistEntry(id, true, row.updatedAt.iso(), s.views.summaryById(id)))
    }

    private fun unsave(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val id = destinationParam(call)
        val now = ctx.now()
        ctx.dao.wishlistItem(p.userId, id)?.takeIf { it.deletedAt == null }?.let {
            ctx.dao.upsertWishlist(it.copy(deletedAt = now, updatedAt = now))
        }
        return DemoResponse.noContent()
    }

    // --- personal footprints ------------------------------------------------------------------

    private fun tags(fp: FootprintRow): List<String> = fp.experienceTags.split(',').filter { it.isNotEmpty() }

    private fun counts(fp: FootprintRow): Pair<Int, Int> {
        val reactions = ctx.dao.reactionsFor(fp.id)
        return (fp.baseSameExperience + reactions.count { it.kind == "same_experience" }) to (fp.baseHelpful + reactions.count { it.kind == "helpful" })
    }

    private fun footprintOut(fp: FootprintRow): Footprint {
        val entry = ctx.dao.ledgerByKey("footprint:${fp.userId}:${fp.destinationId}")
        val (same, helpful) = counts(fp)
        return Footprint(
            id = fp.id,
            destination = s.views.summaryById(fp.destinationId) ?: throw ApiException.notFound("destination"),
            visitedAt = fp.visitedAt.iso(),
            locationVerified = fp.locationVerified,
            visibility = fp.visibility,
            experienceTags = tags(fp),
            review = fp.review,
            photoUrl = null,
            pointsAwarded = if (entry != null && entry.sourceId == fp.id) entry.delta else 0,
            sameExperienceCount = same,
            helpfulCount = helpful,
            createdAt = fp.createdAt.iso(),
        )
    }

    private fun createFootprint(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val destinationId = v.uuidField(body, "destination_id", required = true)
        val curLat = v.double(body, "current_lat", required = true, min = -90.0, max = 90.0)
        val curLon = v.double(body, "current_lon", required = true, min = -180.0, max = 180.0)
        val accuracy = v.double(body, "accuracy_m", required = true, max = 200.0, exclusiveMin = 0.0)
        val observedAt = v.dateTime(body, "observed_at", required = true)
        val tags = v.enumList(body, "experience_tags", EXPERIENCE_TAGS) ?: emptyList()
        val review = v.str(body, "review", required = false, maxLength = 200)
        val share = v.bool(body, "share_with_community", required = false) ?: false
        v.check()
        return s.idempotency.run(call, p.userId, body) {
            val d = ctx.catalog.byId[destinationId!!] ?: throw ApiException.notFound("destination")
            val now = ctx.now()
            val observed = observedAt!!.toEpochMilli()
            val fresh = observed in (now - VERIFY_MAX_AGE_MS)..(now + 60_000L)
            val dist = distanceM(curLat!!, curLon!!, d.lat, d.lon)
            val verified = fresh && dist <= d.geofenceRadiusM + accuracy!!
            if (share) {
                if (!verified) throw ApiException.unprocessable("location_not_verified", "Only location-verified footprints can be shared with the community.")
                if (!s.views.hasConsent(p.userId, "community_sharing")) throw ApiException.consentRequired("Community sharing consent is required.")
            }
            val fp = FootprintRow(
                id = UUID.randomUUID().toString(),
                userId = p.userId,
                destinationId = d.id,
                visitedAt = minOf(observed, now),
                locationVerified = verified,
                visibility = if (share) "community" else "private",
                experienceTags = tags.distinct().joinToString(","),
                review = review?.trim()?.ifEmpty { null },
                moderationStatus = "visible",
                baseSameExperience = 0,
                baseHelpful = 0,
                createdAt = now,
            )
            ctx.dao.upsertFootprint(fp)
            maybeAward(fp)
            DemoResponse.json(201, Footprint.serializer(), footprintOut(fp))
        }
    }

    /** 1 point for the first location-verified footprint per destination, creators only (B-14), capped daily. */
    private fun maybeAward(fp: FootprintRow) {
        if (!fp.locationVerified) return
        if (CommerceService.FOOTPRINT_POINTS_SCOPE == "creators_only" && ctx.dao.creatorForUser(fp.userId)?.status != "active") return
        val today = ctx.dao.ledgerForUser(fp.userId).count { it.reason == "qualifying_footprint" && it.createdAt > ctx.now() - DAY_MS }
        if (today >= CommerceService.DAILY_FOOTPRINT_POINT_CAP) return
        s.commerce.award(fp.userId, CommerceService.FOOTPRINT_POINTS, "qualifying_footprint", "footprint", fp.id, "footprint:${fp.userId}:${fp.destinationId}")
    }

    private fun myFootprints(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val limit = v.queryInt(call.request, "limit", 20, 1, 100)
        v.check()
        val rows = ctx.dao.footprintsForUser(p.userId).sortedWith(compareByDescending<FootprintRow> { it.createdAt }.thenByDescending { it.id })
        val (page, next) = keysetPage(
            rows,
            limit,
            Cursors.decode(call.request.query("cursor")),
            isAfter = { row, c ->
                val t = Cursors.long(c, "t")
                row.createdAt < t || (row.createdAt == t && row.id < Cursors.string(c, "id"))
            },
            cursorOf = { mapOf("t" to it.createdAt, "id" to it.id) },
        )
        return DemoResponse.json(200, FootprintPage.serializer(), FootprintPage(page.map { footprintOut(it) }, next))
    }

    private fun own(call: Call, userId: String): FootprintRow {
        val v = Validator()
        val id = v.pathUuid("footprint_id", call.path("footprint_id"))
        v.check()
        val fp = ctx.dao.footprint(id)
        if (fp == null || fp.userId != userId) throw ApiException.notFound("footprint")
        return fp
    }

    private fun updateFootprint(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        var fp = own(call, p.userId)
        val v = Validator()
        val body = v.body(call.request)
        val tags = v.enumList(body, "experience_tags", EXPERIENCE_TAGS)
        val review = v.str(body, "review", required = false, maxLength = 200)
        val share = v.bool(body, "share_with_community", required = false)
        v.check()
        if (tags != null) fp = fp.copy(experienceTags = tags.distinct().joinToString(","))
        if (body.containsKey("review")) fp = fp.copy(review = review?.trim()?.ifEmpty { null })
        if (share != null) {
            if (share) {
                if (!fp.locationVerified) throw ApiException.unprocessable("location_not_verified", "Only verified footprints can be shared.")
                if (!s.views.hasConsent(p.userId, "community_sharing")) throw ApiException.consentRequired("Community sharing consent is required.")
            }
            fp = fp.copy(visibility = if (share) "community" else "private")
        }
        ctx.dao.upsertFootprint(fp)
        return DemoResponse.json(200, Footprint.serializer(), footprintOut(fp))
    }

    private fun deleteFootprint(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val fp = own(call, p.userId)
        val key = "footprint:${fp.userId}:${fp.destinationId}"
        val entry = ctx.dao.ledgerByKey(key)
        if (entry != null && entry.sourceId == fp.id) s.commerce.reverse(key)
        ctx.dao.deleteReactionsFor(fp.id)
        ctx.dao.deleteFootprint(fp.id)
        return DemoResponse.noContent()
    }

    // --- community ----------------------------------------------------------------------------

    private fun community(call: Call): DemoResponse {
        val principal = s.auth.optionalPrincipal(call)
        val v = Validator()
        val r = call.request
        var lat = v.queryDouble(r, "lat", -90.0, 90.0)
        var lon = v.queryDouble(r, "lon", -180.0, 180.0)
        val placeId = v.queryUuid(r, "place_id")
        val destinationId = v.queryUuid(r, "destination_id")
        val radius = v.queryInt(r, "radius_m", 25_000, 500, 50_000)
        val sort = v.queryEnum(r, "sort", setOf("nearby", "recent", "discoveries"), "recent")!!
        val limit = v.queryInt(r, "limit", 20, 1, 100)
        v.check()
        val all = ctx.dao.communityFootprints().filter { ctx.catalog.byId.containsKey(it.destinationId) }
        var rows = all
        if (destinationId != null) {
            rows = rows.filter { it.destinationId == destinationId }
        } else if (placeId != null) {
            val place = ctx.catalog.places[placeId] ?: throw ApiException.notFound("place")
            lat = place.lat
            lon = place.lon
        }
        val originLat = lat
        val originLon = lon
        if (destinationId == null) {
            if (originLat == null || originLon == null) throw ApiException.unprocessable("location_required", "Provide destination_id, place_id or lat/lon.")
            rows = rows.filter { ctx.catalog.byId.getValue(it.destinationId).let { d -> distanceM(originLat, originLon, d.lat, d.lon) } <= radius }
        }
        if (sort == "discoveries") {
            val perDestination = all.groupingBy { it.destinationId }.eachCount()
            rows = rows.filter { (perDestination[it.destinationId] ?: 0) < 10 || "hidden_gem" in tags(it) }
        }
        rows = if (sort == "nearby" && originLat != null && originLon != null) {
            rows.sortedWith(compareBy<FootprintRow> { ctx.catalog.byId.getValue(it.destinationId).let { d -> distanceM(originLat, originLon, d.lat, d.lon) } }.thenBy { it.id })
        } else {
            rows.sortedWith(compareByDescending<FootprintRow> { it.createdAt }.thenByDescending { it.id })
        }
        val (page, next) = offsetPage(rows, limit, Cursors.decode(r.query("cursor")))
        val mine = principal?.let { p -> ctx.dao.reactionsByUser(p.userId).groupBy({ it.footprintId }, { it.kind }) } ?: emptyMap()
        val items = page.map { fp ->
            val (same, helpful) = counts(fp)
            CommunityFootprint(
                id = fp.id,
                destination = s.views.summaryById(fp.destinationId)!!,
                experienceTags = tags(fp),
                review = fp.review,
                photoUrl = null,
                verified = fp.locationVerified,
                visitedOn = Instant.ofEpochMilli(fp.visitedAt).atZone(ZoneOffset.UTC).toLocalDate().toString(),
                sameExperienceCount = same,
                helpfulCount = helpful,
                myReactions = mine[fp.id].orEmpty().sorted(),
            )
        }
        return DemoResponse.json(200, CommunityFootprintPage.serializer(), CommunityFootprintPage(items, next, freshness(ctx.now(), page.firstOrNull()?.createdAt, 120)))
    }

    private fun summary(call: Call): DemoResponse {
        val v = Validator()
        val id = v.queryUuid(call.request, "destination_id", required = true)
        v.check()
        val rows = ctx.dao.communityFootprints().filter { it.destinationId == id }
        val users = rows.map { it.userId }.toSet()
        if (users.size < COMMUNITY_MIN_COHORT) {
            return DemoResponse.json(200, CommunitySummary.serializer(), CommunitySummary(id!!, null, emptyList(), true))
        }
        val tagUsers = mutableMapOf<String, MutableSet<String>>()
        rows.forEach { fp -> tags(fp).forEach { t -> tagUsers.getOrPut(t) { mutableSetOf() } += fp.userId } }
        val tags = tagUsers.filterValues { it.size >= COMMUNITY_MIN_COHORT }
            .map { TagCount(it.key, it.value.size) }
            .sortedWith(compareBy<TagCount> { -it.count }.thenBy { it.tag })
        return DemoResponse.json(200, CommunitySummary.serializer(), CommunitySummary(id!!, users.size, tags, false))
    }

    private fun react(call: Call, add: Boolean): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val id = v.pathUuid("footprint_id", call.path("footprint_id"))
        val kind = call.path("kind")
        if (kind !in REACTIONS) v.error("kind", "literal_error", "Input should be 'same_experience' or 'helpful'")
        v.check()
        val fp = ctx.dao.footprint(id)
        if (fp == null || fp.visibility != "community" || fp.moderationStatus != "visible") throw ApiException.notFound("footprint")
        if (fp.userId == p.userId) throw ApiException.forbidden("cannot_react_own", "You cannot react to your own footprint.")
        if (add) ctx.dao.insertReaction(FootprintReactionRow(fp.id, p.userId, kind)) else ctx.dao.deleteReaction(fp.id, p.userId, kind)
        val (same, helpful) = counts(fp)
        val mine = ctx.dao.reactionsFor(fp.id).filter { it.userId == p.userId }.map { it.kind }.sorted()
        return DemoResponse.json(200, ReactionCounts.serializer(), ReactionCounts(same, helpful, mine))
    }

    companion object {
        val EXPERIENCE_TAGS = setOf("peaceful", "hidden_gem", "worth_visiting", "overcrowded", "difficult_to_reach", "beautiful_views")
        val REACTIONS = setOf("same_experience", "helpful")
        const val COMMUNITY_MIN_COHORT = 3
        const val VERIFY_MAX_AGE_MS = 30 * 60_000L
        const val DAY_MS = 24L * 3600 * 1000
    }
}
