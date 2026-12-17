package com.rova.core.demo.backend

import com.rova.core.demo.backend.core.OfflineProofSigner
import com.rova.core.demo.backend.core.iso
import com.rova.core.demo.backend.core.sha256Hex
import com.rova.core.demo.backend.wire.EntitlementOut
import com.rova.core.demo.backend.wire.EntitlementsResponse
import com.rova.core.demo.backend.wire.Features
import com.rova.core.demo.data.EntitlementRow
import com.rova.core.demo.data.LedgerRow
import com.rova.core.demo.data.PurchaseRow

/**
 * Server-authoritative entitlements, points ledger and referral conversion, ported from the
 * backend (billing/service.py, creators/service.py, creators/points.py).
 */
class CommerceService(private val ctx: DemoContext) {

    private fun isCurrent(e: EntitlementRow, now: Long): Boolean =
        e.status in ACCESS_STATUSES && e.startsAt <= now && (e.endsAt == null || e.endsAt > now)

    fun hasActivePlus(userId: String): Boolean {
        val now = ctx.now()
        return ctx.dao.entitlementsForUser(userId).any { isCurrent(it, now) }
    }

    fun entitlementsView(userId: String): EntitlementsResponse {
        val now = ctx.now()
        val rows = ctx.dao.entitlementsForUser(userId)
            .filter { isCurrent(it, now) || it.startsAt > now || it.status in setOf("on_hold", "paused") }
            .sortedWith(compareBy<EntitlementRow> { it.startsAt }.thenBy { it.id })
        val current = rows.filter { isCurrent(it, now) }
        val plus = current.isNotEmpty()
        var plusUntil: Long? = null
        if (plus && current.none { it.endsAt == null }) {
            // Contiguous coverage including stacked future Trip Passes.
            var until = current.mapNotNull { it.endsAt }.max()
            for (e in rows) {
                val ends = e.endsAt ?: continue
                if (e.status in ACCESS_STATUSES && e.startsAt <= until && ends > until) until = ends
            }
            plusUntil = until
        }
        var proof: String? = null
        var proofUntil: Long? = null
        if (plus) {
            val grace = now + OfflineProofSigner.OFFLINE_GRACE_DAYS * DAY_MS
            val validUntil = plusUntil?.let { minOf(grace, it) } ?: grace
            proof = ctx.signer.sign(userId, now / 1000, validUntil / 1000)
            proofUntil = validUntil
        }
        return EntitlementsResponse(
            tier = if (plus) "plus" else "free",
            plusUntil = plusUntil?.iso(),
            features = Features(hiddenGems = plus, terrain3d = plus, crowdPredictions = plus),
            entitlements = rows.map { e ->
                val purchase = e.purchaseId?.let { ctx.dao.purchase(it) }
                EntitlementOut(
                    id = e.id,
                    source = e.source,
                    status = e.status,
                    startsAt = e.startsAt.iso(),
                    endsAt = e.endsAt?.iso(),
                    autoRenewing = purchase?.autoRenewing,
                    planCode = purchase?.planCode,
                )
            },
            offlineProof = proof,
            offlineValidUntil = proofUntil?.iso(),
            asOf = now.iso(),
        )
    }

    /** Stable obfuscated account id (no PII) for Play Billing, like the backend. */
    fun billingAccountId(userId: String): String = sha256Hex("demo-play-account:$userId").take(64)

    // --- points ledger (append-only; corrections are reversals) -------------------------------

    fun award(userId: String, delta: Int, reason: String, sourceType: String, sourceId: String, key: String): Long? {
        val id = ctx.dao.insertLedger(
            LedgerRow(userId = userId, delta = delta, reason = reason, sourceType = sourceType, sourceId = sourceId, idempotencyKey = key, reversesEntryId = null, createdAt = ctx.now()),
        )
        return id.takeIf { it > 0 }
    }

    fun reverse(originalKey: String): Long? {
        val orig = ctx.dao.ledgerByKey(originalKey) ?: return null
        val id = ctx.dao.insertLedger(
            LedgerRow(
                userId = orig.userId,
                delta = -orig.delta,
                reason = "reversal",
                sourceType = orig.sourceType,
                sourceId = orig.sourceId,
                idempotencyKey = "reversal:$originalKey",
                reversesEntryId = orig.id,
                createdAt = ctx.now(),
            ),
        )
        return id.takeIf { it > 0 }
    }

    // --- referrals ----------------------------------------------------------------------------

    /** Verified paid conversion (not trial/test) => referral converted + 10 points to the creator. */
    fun onPurchasePaid(purchase: PurchaseRow) {
        val userId = purchase.userId ?: return
        if (!purchase.isPaid) return
        val attr = ctx.dao.referralForReferredUser(userId)?.takeIf { it.status == "joined" } ?: return
        val creator = ctx.dao.creator(attr.creatorId)?.takeIf { it.status == "active" } ?: return
        ctx.dao.upsertReferral(attr.copy(status = "converted", convertedAt = ctx.now(), convertingPurchaseId = purchase.id))
        award(creator.userId, REFERRAL_POINTS, "verified_referral", "referral", attr.id, "referral:${attr.id}")
    }

    /** Referred users with a current, verified, paid subscription entitlement (not Trip Pass). */
    fun activePayingSubscribers(creatorId: String): Int {
        val now = ctx.now()
        val converted = ctx.dao.referralsForCreator(creatorId).filter { it.status == "converted" }.map { it.referredUserId }.toSet()
        return ctx.dao.paidSubscriptionEntitlements()
            .filter { it.userId in converted && isCurrent(it, now) }
            .map { it.userId }
            .distinct()
            .size
    }

    companion object {
        val ACCESS_STATUSES = setOf("active", "grace")
        const val DAY_MS = 24L * 3600 * 1000
        const val FOOTPRINT_POINTS = 1
        const val REFERRAL_POINTS = 10
        const val DAILY_FOOTPRINT_POINT_CAP = 20
        const val TRIP_THRESHOLD = 2500
        const val REFERRAL_WINDOW_DAYS = 14L
        const val CREATOR_CAPACITY = 100
        /** B-14 default `creators_only`: footprint points go to active creators only. */
        const val FOOTPRINT_POINTS_SCOPE = "creators_only"
    }
}
