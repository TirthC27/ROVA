package com.rova.core.demo.backend.handlers

import com.rova.core.demo.backend.DomainHandler
import com.rova.core.demo.backend.Services
import com.rova.core.demo.backend.core.LocalAwarenessCategories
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
import com.rova.core.demo.backend.wire.GeoPoint
import com.rova.core.demo.backend.wire.LocalAwarenessAuthor
import com.rova.core.demo.backend.wire.LocalAwarenessCategory
import com.rova.core.demo.backend.wire.LocalAwarenessFeed
import com.rova.core.demo.backend.wire.LocalAwarenessItem
import com.rova.core.demo.backend.wire.LocalAwarenessVotes
import com.rova.core.demo.data.LaFlagRow
import com.rova.core.demo.data.LaVoteRow
import com.rova.core.demo.data.LocalAwarenessRow
import java.util.UUID

/**
 * `local-awareness` tag (ADR-B011): community-contributed, place-scoped tips in the approved
 * categories Transport / Expenses / Food. Coverage is `community_reports`; nothing is presented
 * as live or official. Seeded tips come from fictional demo contributors.
 */
class LocalAwarenessHandler(private val s: Services) : DomainHandler {
    private val ctx = s.ctx

    override fun routes() = listOf(
        Route("GET", "/api/v1/local-awareness", "getLocalAwareness", ::feed),
        Route("POST", "/api/v1/local-awareness", "createLocalAwarenessReport", ::create),
        Route("PUT", "/api/v1/local-awareness/{report_id}/vote", "voteLocalAwareness", ::vote),
        Route("DELETE", "/api/v1/local-awareness/{report_id}/vote", "unvoteLocalAwareness", ::unvote),
        Route("POST", "/api/v1/local-awareness/{report_id}/flags", "flagLocalAwareness", ::flag),
        Route("DELETE", "/api/v1/local-awareness/{report_id}", "deleteLocalAwarenessReport", ::remove),
    )

    private fun votes(r: LocalAwarenessRow, viewer: String?): LocalAwarenessVotes {
        val rows = ctx.dao.votesFor(r.id)
        return LocalAwarenessVotes(
            up = r.baseUp + rows.count { it.value == 1 },
            down = r.baseDown + rows.count { it.value == -1 },
            myVote = viewer?.let { v -> rows.firstOrNull { it.userId == v }?.value },
        )
    }

    private fun item(r: LocalAwarenessRow, viewer: String?): LocalAwarenessItem = LocalAwarenessItem(
        id = r.id,
        category = r.category,
        categoryLabel = LocalAwarenessCategories.label(r.category),
        title = r.title,
        body = r.body,
        locationLabel = r.locationLabel,
        location = GeoPoint(r.lat, r.lon),
        place = s.views.place(r.placeId?.let { ctx.catalog.places[it] }),
        destinationId = r.destinationId,
        photoUrl = null,
        author = LocalAwarenessAuthor(ctx.dao.user(r.authorUserId)?.displayName),
        locationVerified = r.locationVerified,
        votes = votes(r, viewer),
        createdAt = r.createdAt.iso(),
        validUntil = r.validUntil.iso(),
        isMine = viewer == r.authorUserId,
    )

    private fun feed(call: Call): DemoResponse {
        val principal = s.auth.optionalPrincipal(call)
        val v = Validator()
        val r = call.request
        val placeId = v.queryUuid(r, "place_id")
        val lat = v.queryDouble(r, "lat", -90.0, 90.0)
        val lon = v.queryDouble(r, "lon", -180.0, 180.0)
        val radius = v.queryInt(r, "radius_m", 25_000, 500, 50_000)
        val limit = v.queryInt(r, "limit", 20, 1, 50)
        val categories = r.queryAll("category")
        v.check()
        if (categories.any { it !in LocalAwarenessCategories.codes }) {
            throw ApiException.unprocessable("unknown_category", "Unknown Local Awareness category.")
        }
        val now = ctx.now()
        val center = when {
            placeId != null -> ctx.catalog.places[placeId]?.let { it.lat to it.lon } ?: throw ApiException.notFound("place")
            lat != null && lon != null -> lat to lon
            else -> throw ApiException.unprocessable("location_required", "Provide place_id or lat/lon.")
        }
        val rows = ctx.dao.allReports()
            .filter { it.status == "published" && it.validUntil > now }
            .filter { distanceM(center.first, center.second, it.lat, it.lon) <= radius }
            .filter { categories.isEmpty() || it.category in categories }
            .sortedWith(compareByDescending<LocalAwarenessRow> { it.createdAt }.thenByDescending { it.id })
        val cursor = Cursors.decode(r.query("cursor"))
        val (page, next) = keysetPage(
            rows,
            limit,
            cursor,
            isAfter = { row, c ->
                val t = Cursors.long(c, "t")
                row.createdAt < t || (row.createdAt == t && row.id < Cursors.string(c, "id"))
            },
            cursorOf = { mapOf("t" to it.createdAt, "id" to it.id) },
        )
        val items = page.map { item(it, principal?.userId) }
        return DemoResponse.json(
            200,
            LocalAwarenessFeed.serializer(),
            LocalAwarenessFeed(
                categories = LocalAwarenessCategories.ordered.map { LocalAwarenessCategory(it.first, it.second) },
                items = items,
                nextCursor = next,
                freshness = freshness(now, page.firstOrNull()?.createdAt, 120),
            ),
        )
    }

    private fun create(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val category = v.enumStr(body, "category", LocalAwarenessCategories.codes, required = true)
        val title = v.str(body, "title", required = true, minLength = 3, maxLength = 60)
        val text = v.str(body, "body", required = true, minLength = 3, maxLength = 280)
        val label = v.str(body, "location_label", required = true, minLength = 2, maxLength = 80)
        val lat = v.double(body, "lat", required = true, min = -90.0, max = 90.0)
        val lon = v.double(body, "lon", required = true, min = -180.0, max = 180.0)
        val curLat = v.double(body, "current_lat", required = true, min = -90.0, max = 90.0)
        val curLon = v.double(body, "current_lon", required = true, min = -180.0, max = 180.0)
        val accuracy = v.double(body, "current_accuracy_m", required = true, max = 500.0, exclusiveMin = 0.0)
        val placeId = v.uuidField(body, "place_id", required = false)
        val destinationId = v.uuidField(body, "destination_id", required = false)
        v.check()
        return s.idempotency.run(call, p.userId, body) {
            if (!s.views.hasConsent(p.userId, "community_sharing")) {
                throw ApiException.consentRequired("Community sharing consent is required to post.")
            }
            val now = ctx.now()
            val today = ctx.dao.allReports().count { it.authorUserId == p.userId && it.createdAt > now - DAY_MS }
            if (today >= DAILY_LIMIT) {
                throw ApiException(429, "rate_limited", "Too many posts today. Try again later.", headers = listOf("Retry-After" to "3600"))
            }
            if (placeId != null && ctx.catalog.places[placeId] == null) throw ApiException.notFound("place")
            if (destinationId != null && ctx.catalog.byId[destinationId] == null) throw ApiException.notFound("destination")
            val d = distanceM(lat!!, lon!!, curLat!!, curLon!!)
            if (d - minOf(accuracy!!, 500.0) > MAX_VERIFY_DISTANCE_M) {
                throw ApiException.unprocessable("location_not_verified", "You need to be near the place you are reporting on to post.")
            }
            val row = LocalAwarenessRow(
                id = UUID.randomUUID().toString(),
                authorUserId = p.userId,
                category = category!!,
                title = title!!.trim(),
                body = text!!.trim(),
                locationLabel = label!!.trim(),
                // Snapped to ~100 m; the device fix itself is never stored.
                lat = Math.round(lat * 1000.0) / 1000.0,
                lon = Math.round(lon * 1000.0) / 1000.0,
                placeId = placeId,
                destinationId = destinationId,
                locationVerified = true,
                status = "published",
                createdAt = now,
                validUntil = now + VALIDITY_MS,
                flagCount = 0,
                baseUp = 0,
                baseDown = 0,
            )
            ctx.dao.upsertReport(row)
            DemoResponse.json(201, LocalAwarenessItem.serializer(), item(row, p.userId))
        }
    }

    private fun visible(call: Call): LocalAwarenessRow {
        val v = Validator()
        val id = v.pathUuid("report_id", call.path("report_id"))
        v.check()
        return ctx.dao.report(id)?.takeIf { it.status == "published" } ?: throw ApiException.notFound("report")
    }

    private fun vote(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val rep = visible(call)
        val v = Validator()
        val body = v.body(call.request)
        val value = v.int(body, "value", required = true, allowed = setOf(-1L, 1L))
        v.check()
        if (rep.authorUserId == p.userId) throw ApiException.forbidden("cannot_vote_own", "You cannot vote on your own tip.")
        ctx.dao.upsertVote(LaVoteRow(rep.id, p.userId, value!!.toInt()))
        return DemoResponse.json(200, LocalAwarenessVotes.serializer(), votes(rep, p.userId))
    }

    private fun unvote(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val rep = visible(call)
        ctx.dao.deleteVote(rep.id, p.userId)
        return DemoResponse.json(200, LocalAwarenessVotes.serializer(), votes(rep, p.userId))
    }

    private fun flag(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val rep = visible(call)
        val v = Validator()
        val body = v.body(call.request)
        val reason = v.enumStr(body, "reason", setOf("inaccurate", "outdated", "offensive", "spam", "personal_info", "other"), required = true)
        v.check()
        if (ctx.dao.insertFlag(LaFlagRow(rep.id, p.userId, reason!!, ctx.now())) != -1L) {
            val count = rep.flagCount + 1
            ctx.dao.upsertReport(rep.copy(flagCount = count, status = if (count >= FLAGS_TO_HIDE) "hidden_pending_review" else rep.status))
        }
        return DemoResponse.noContent()
    }

    private fun remove(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val id = v.pathUuid("report_id", call.path("report_id"))
        v.check()
        val rep = ctx.dao.report(id)
        // Same response for others' reports: no existence oracle.
        if (rep == null || rep.authorUserId != p.userId) throw ApiException.notFound("report")
        ctx.dao.deleteReport(id)
        return DemoResponse.noContent()
    }

    companion object {
        const val DAY_MS = 24L * 3600 * 1000
        const val VALIDITY_MS = 30L * DAY_MS
        const val MAX_VERIFY_DISTANCE_M = 5_000.0
        const val FLAGS_TO_HIDE = 3
        const val DAILY_LIMIT = 10
    }
}
