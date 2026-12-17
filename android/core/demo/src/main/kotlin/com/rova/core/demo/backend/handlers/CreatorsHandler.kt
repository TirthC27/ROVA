package com.rova.core.demo.backend.handlers

import com.rova.core.demo.backend.CommerceService
import com.rova.core.demo.backend.DomainHandler
import com.rova.core.demo.backend.Services
import com.rova.core.demo.backend.core.iso
import com.rova.core.demo.backend.http.ApiException
import com.rova.core.demo.backend.http.Call
import com.rova.core.demo.backend.http.Cursors
import com.rova.core.demo.backend.http.DemoResponse
import com.rova.core.demo.backend.http.Route
import com.rova.core.demo.backend.http.Validator
import com.rova.core.demo.backend.http.keysetPage
import com.rova.core.demo.backend.wire.Application
import com.rova.core.demo.backend.wire.CreatorMe
import com.rova.core.demo.backend.wire.CreatorProfile
import com.rova.core.demo.backend.wire.LedgerEntry
import com.rova.core.demo.backend.wire.Programme
import com.rova.core.demo.backend.wire.ReferralApplied
import com.rova.core.demo.backend.wire.ReferralItem
import com.rova.core.demo.backend.wire.ReferralStats
import com.rova.core.demo.backend.wire.Rewards
import com.rova.core.demo.data.CreatorApplicationRow
import com.rova.core.demo.data.LedgerRow
import com.rova.core.demo.data.ReferralRow
import kotlinx.serialization.builtins.ListSerializer
import java.util.UUID

/**
 * `creators` tag: applications, approval status, referrals and the rewards ledger. Trip
 * eligibility is recorded for manual review only ("eligible for review"); nothing is booked.
 */
class CreatorsHandler(private val s: Services) : DomainHandler {
    private val ctx = s.ctx

    override fun routes() = listOf(
        Route("GET", "/api/v1/creators/me", "getCreatorMe", ::me),
        Route("POST", "/api/v1/creators/applications", "submitCreatorApplication", ::apply),
        Route("GET", "/api/v1/creators/applications", "listMyCreatorApplications", ::applications),
        Route("POST", "/api/v1/creators/applications/{application_id}/withdraw", "withdrawCreatorApplication", ::withdraw),
        Route("POST", "/api/v1/creators/referrals", "applyReferralCode", ::applyReferral),
        Route("GET", "/api/v1/creators/referrals", "getMyReferrals", ::referrals),
        Route("GET", "/api/v1/creators/rewards", "getRewards", ::rewards),
    )

    private fun programme(): Programme {
        val prog = ctx.seeder.programme()
        val active = ctx.dao.activeCreatorCount()
        return Programme(prog.capacity, active, active >= prog.capacity, prog.termsVersion, prog.termsUrl, prog.tripThreshold)
    }

    private fun appOut(a: CreatorApplicationRow) =
        Application(a.id, a.status, a.fullName, a.instagramHandle, a.xHandle, a.audienceRange, a.submittedAt.iso(), a.reviewedAt?.iso())

    private fun me(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val latest = ctx.dao.applicationsForUser(p.userId).maxWithOrNull(compareBy<CreatorApplicationRow> { it.submittedAt }.thenBy { it.id })
        val c = ctx.dao.creatorForUser(p.userId)
        val out = CreatorMe(
            applicationStatus = latest?.status ?: "none",
            application = latest?.let { appOut(it) },
            creator = c?.let { CreatorProfile(it.id, it.referralCode, it.status, it.approvedAt.iso(), it.status == "active" && s.commerce.hasActivePlus(p.userId)) },
            programme = programme(),
        )
        return DemoResponse.json(200, CreatorMe.serializer(), out)
    }

    private fun normaliseHandle(v: String?): String? =
        v?.takeIf { it.isNotBlank() }?.trimEnd('/')?.substringAfterLast('/')?.removePrefix("@")?.lowercase()

    private fun apply(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val handle = Regex("^@?[A-Za-z0-9._]{1,30}$|^https://(www\\.)?(instagram\\.com|x\\.com|twitter\\.com)/[A-Za-z0-9._]{1,30}/?$")
        val fullName = v.str(body, "full_name", required = true, minLength = 2, maxLength = 120)
        val email = v.str(body, "contact_email", required = true, pattern = Regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$"))
        val instagram = v.str(body, "instagram_handle", required = false, pattern = handle)
        val x = v.str(body, "x_handle", required = false, pattern = handle)
        val audience = v.enumStr(body, "audience_range", setOf("under_1k", "1k_10k", "10k_50k", "50k_100k", "100k_500k", "500k_plus"), required = true)
        val terms = v.str(body, "accepted_terms_version", required = true, minLength = 1, maxLength = 32)
        if (instagram.isNullOrBlank() && x.isNullOrBlank()) {
            v.error("request", "value_error", "Value error, At least one social profile is required.")
        }
        v.check()
        return s.idempotency.run(call, p.userId, body) {
            val prog = ctx.seeder.programme()
            val current = prog.termsVersion ?: throw ApiException(503, "creator_terms_not_published", "Creator programme terms are not yet published.")
            if (terms != current) throw ApiException.unprocessable("terms_version_mismatch", "Please review and accept the current programme terms.")
            if (ctx.dao.applicationsForUser(p.userId).any { it.status in setOf("pending", "approved") }) {
                throw ApiException.conflict("application_exists", "You already have an open or approved application.")
            }
            val row = CreatorApplicationRow(
                id = UUID.randomUUID().toString(),
                userId = p.userId,
                status = "pending",
                fullName = fullName!!.trim(),
                contactEmail = email!!,
                instagramHandle = normaliseHandle(instagram),
                xHandle = normaliseHandle(x),
                audienceRange = audience!!,
                termsVersion = current,
                submittedAt = ctx.now(),
                reviewedAt = null,
            )
            ctx.dao.upsertApplication(row)
            DemoResponse.json(201, Application.serializer(), appOut(row))
        }
    }

    private fun applications(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val rows = ctx.dao.applicationsForUser(p.userId).sortedWith(compareByDescending<CreatorApplicationRow> { it.submittedAt }.thenByDescending { it.id })
        return DemoResponse.json(200, ListSerializer(Application.serializer()), rows.map { appOut(it) })
    }

    private fun withdraw(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val id = v.pathUuid("application_id", call.path("application_id"))
        v.check()
        val row = ctx.dao.application(id)
        if (row == null || row.userId != p.userId) throw ApiException.notFound("application")
        if (row.status != "pending") throw ApiException.conflict("application_not_pending", "Application is ${row.status}.")
        val updated = row.copy(status = "withdrawn")
        ctx.dao.upsertApplication(updated)
        return DemoResponse.json(200, Application.serializer(), appOut(updated))
    }

    private fun applyReferral(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val code = v.str(body, "code", required = true, minLength = 6, maxLength = 24, pattern = Regex("^[A-Za-z0-9-]+$"))
        v.check()
        val creator = ctx.dao.creatorByCode(code!!.trim().uppercase())?.takeIf { it.status == "active" }
            ?: throw ApiException(404, "invalid_referral_code", "This referral code is not valid.")
        if (creator.userId == p.userId) throw ApiException.unprocessable("self_referral", "You cannot use your own referral code.")
        if (ctx.dao.creatorForUser(p.userId) != null) throw ApiException.unprocessable("creators_cannot_be_referred", "Creator accounts cannot use referral codes.")
        val user = ctx.dao.user(p.userId) ?: throw ApiException.notFound("user")
        val now = ctx.now()
        if (now - user.createdAt > CommerceService.REFERRAL_WINDOW_DAYS * CommerceService.DAY_MS) {
            throw ApiException.unprocessable("referral_window_closed", "Referral codes must be added soon after joining.")
        }
        if (ctx.dao.purchasesForUser(p.userId).any { it.isPaid }) {
            throw ApiException.unprocessable("already_subscribed", "Referral codes can only be used before your first purchase.")
        }
        if (ctx.dao.referralForReferredUser(p.userId) != null) {
            throw ApiException.conflict("referral_already_applied", "A referral code has already been applied to this account.")
        }
        val row = ReferralRow(UUID.randomUUID().toString(), creator.id, p.userId, "joined", now, null, null, null)
        ctx.dao.insertReferral(row)
        return DemoResponse.json(201, ReferralApplied.serializer(), ReferralApplied(attributedAt = now.iso()))
    }

    private fun referrals(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val limit = v.queryInt(call.request, "limit", 30, 1, 100)
        v.check()
        val c = ctx.dao.creatorForUser(p.userId) ?: throw ApiException.forbidden("not_a_creator", "Only approved creators have referral statistics.")
        val all = ctx.dao.referralsForCreator(c.id)
        val rows = all.sortedWith(compareByDescending<ReferralRow> { it.attributedAt }.thenByDescending { it.id })
        val (page, next) = keysetPage(
            rows,
            limit,
            Cursors.decode(call.request.query("cursor")),
            isAfter = { row, cur ->
                val t = Cursors.long(cur, "t")
                row.attributedAt < t || (row.attributedAt == t && row.id < Cursors.string(cur, "id"))
            },
            cursorOf = { mapOf("t" to it.attributedAt, "id" to it.id) },
        )
        val out = ReferralStats(
            referralCode = c.referralCode,
            joined = all.size,
            subscribed = all.count { it.status == "converted" },
            activePayingSubscribers = s.commerce.activePayingSubscribers(c.id),
            // Anonymous: referred users are never identified to creators.
            items = page.map { ReferralItem(it.status, it.attributedAt.iso(), it.convertedAt?.iso()) },
            nextCursor = next,
        )
        return DemoResponse.json(200, ReferralStats.serializer(), out)
    }

    private fun rewards(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val limit = v.queryInt(call.request, "limit", 30, 1, 100)
        v.check()
        val ledger = ctx.dao.ledgerForUser(p.userId)
        val (page, next) = keysetPage(
            ledger,
            limit,
            Cursors.decode(call.request.query("cursor")),
            isAfter = { row, cur -> row.id < Cursors.long(cur, "id") },
            cursorOf = { mapOf("id" to it.id) },
        )
        val c = ctx.dao.creatorForUser(p.userId)
        val threshold = ctx.seeder.programme().tripThreshold
        val aps = c?.let { s.commerce.activePayingSubscribers(it.id) }
        val out = Rewards(
            pointsBalance = ctx.dao.pointsBalance(p.userId),
            recentEntries = page.map { e: LedgerRow -> LedgerEntry(e.id, e.delta, e.reason, e.sourceType, e.createdAt.iso()) },
            nextCursor = next,
            isCreator = c != null,
            activePayingSubscribers = aps,
            tripThreshold = threshold,
            remainingToThreshold = aps?.let { maxOf(0, threshold - it) },
            // Eligibility is recorded only when the threshold is reached, for manual review.
            eligibility = null,
        )
        return DemoResponse.json(200, Rewards.serializer(), out)
    }
}
