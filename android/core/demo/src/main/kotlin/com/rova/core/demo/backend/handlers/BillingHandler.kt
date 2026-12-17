package com.rova.core.demo.backend.handlers

import com.rova.core.demo.backend.CommerceService
import com.rova.core.demo.backend.DomainHandler
import com.rova.core.demo.backend.Services
import com.rova.core.demo.backend.core.IST
import com.rova.core.demo.backend.http.ApiException
import com.rova.core.demo.backend.http.Call
import com.rova.core.demo.backend.http.DemoResponse
import com.rova.core.demo.backend.http.Route
import com.rova.core.demo.backend.http.Validator
import com.rova.core.demo.backend.wire.EntitlementsResponse
import com.rova.core.demo.backend.wire.Jwks
import com.rova.core.demo.backend.wire.Money
import com.rova.core.demo.backend.wire.PlanOut
import com.rova.core.demo.backend.wire.PlansResponse
import com.rova.core.demo.backend.wire.ProviderProduct
import com.rova.core.demo.backend.wire.VerifyPurchaseResponse
import com.rova.core.demo.data.EntitlementRow
import com.rova.core.demo.data.PlanRow
import com.rova.core.demo.data.PurchaseRow
import java.time.Instant
import java.time.ZonedDateTime
import java.util.UUID

/**
 * `subscriptions` tag. The plan catalogue is the server catalogue (INR 499 / USD 5 monthly,
 * Trip Pass INR 100/day, minimum 3 days, no maximum). `POST /billing/verify` re-reads the
 * purchase from the simulated store ([com.rova.core.demo.data.StorePurchaseRow]), the stand-in
 * for the Google Play Developer API, and applies the backend's state rules.
 */
class BillingHandler(private val s: Services) : DomainHandler {
    private val ctx = s.ctx

    override fun routes() = listOf(
        Route("GET", "/api/v1/plans", "listPlans", ::plans),
        Route("GET", "/api/v1/entitlements", "getEntitlements", ::entitlements),
        Route("GET", "/api/v1/entitlements/keys", "getEntitlementKeys", ::keys),
        Route("POST", "/api/v1/billing/verify", "verifyPurchase", ::verify),
    )

    private fun plans(call: Call): DemoResponse {
        val principal = s.auth.optionalPrincipal(call)
        val v = Validator()
        val requested = v.queryEnum(call.request, "market", setOf("IN", "INTL"), null)
        v.check()
        val market = requested ?: principal?.let { ctx.dao.user(it.userId)?.market } ?: "INTL"
        val plans = ctx.dao.allPlans().filter { it.market == market }
        val out = PlansResponse(
            market = market,
            plans = plans.map { planOut(it) },
            billingAccountId = principal?.let { s.commerce.billingAccountId(it.userId) },
        )
        return DemoResponse.json(200, PlansResponse.serializer(), out)
    }

    private fun planOut(p: PlanRow) = PlanOut(
        code = p.code,
        name = p.name,
        kind = p.kind,
        market = p.market,
        price = Money(p.priceMinor, p.currency),
        billingPeriod = p.billingPeriod,
        unit = p.unit,
        minUnits = p.minUnits,
        maxUnits = p.maxUnits,
        purchasable = true,
        unavailableReason = null,
        providerProducts = listOf(ProviderProduct(productId = p.productId, basePlanId = p.basePlanId)),
    )

    private fun entitlements(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        return DemoResponse.json(200, EntitlementsResponse.serializer(), s.commerce.entitlementsView(p.userId))
    }

    private fun keys(call: Call): DemoResponse = DemoResponse.json(200, Jwks.serializer(), Jwks(listOf(ctx.signer.jwk())))

    private fun verify(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val provider = v.str(body, "provider", required = true)
        if (provider != null && provider != "google_play") v.error("provider", "literal_error", "Input should be 'google_play'")
        val kind = v.enumStr(body, "kind", setOf("subscription", "trip_pass"), required = true)
        val productId = v.str(body, "product_id", required = true, minLength = 1, maxLength = 150)
        val token = v.str(body, "purchase_token", required = true, minLength = 10, maxLength = 2048)
        v.check()
        return s.idempotency.run(call, p.userId, body) {
            val plan = ctx.dao.allPlans().firstOrNull { it.productId == productId }
                ?: throw ApiException.unprocessable("unknown_product", "This product is not part of the ROVA plan catalogue.")
            if (plan.kind != kind) throw ApiException.unprocessable("product_kind_mismatch", "Product does not match the requested purchase kind.")
            val store = ctx.dao.storePurchase(token!!)
                ?: throw ApiException.unprocessable("purchase_not_found", "The simulated store does not recognise this purchase token.")
            if (store.productId != productId) throw ApiException.unprocessable("product_mismatch", "Purchase token belongs to a different product.")
            val existing = ctx.dao.purchaseByToken(token)
            if (existing?.userId != null && existing.userId != p.userId) {
                throw ApiException.conflict("purchase_belongs_to_another_account", "This purchase is linked to another ROVA account.")
            }
            val now = ctx.now()
            var purchase = existing ?: PurchaseRow(UUID.randomUUID().toString(), p.userId, token, productId, plan.code, plan.kind, "pending", store.quantity, null, null, null, isPaid = true, orderId = store.orderId)
            purchase = purchase.copy(userId = p.userId)
            if (plan.kind == "subscription") {
                val started = purchase.startedAt ?: store.purchaseTimeMillis
                val expires = purchase.expiresAt ?: ZonedDateTime.ofInstant(Instant.ofEpochMilli(started), IST).plusMonths(1).toInstant().toEpochMilli()
                purchase = purchase.copy(state = if (expires > now) "active" else "expired", startedAt = started, expiresAt = expires, autoRenewing = true)
                ctx.dao.upsertPurchase(purchase)
                upsertEntitlement(purchase, if (purchase.state == "active") "active" else null, started, expires)
                if (!store.acknowledged) ctx.dao.upsertStorePurchase(store.copy(acknowledged = true))
            } else {
                purchase = purchase.copy(quantity = store.quantity)
                val min = plan.minUnits
                val max = plan.maxUnits
                if ((min != null && store.quantity < min) || (max != null && store.quantity > max)) {
                    // B-16: below the 3-day minimum the purchase is invalid and grants nothing.
                    ctx.dao.upsertPurchase(purchase.copy(state = "invalid"))
                    throw ApiException.unprocessable("trip_pass_duration_invalid", "Trip Pass requires at least $min days. Contact support for a refund.")
                }
                if (ctx.dao.entitlementForPurchase(purchase.id) == null) {
                    // Passes stack after any Trip Pass that is active or queued for this user.
                    val latestEnd = ctx.dao.entitlementsForUser(p.userId)
                        .filter { it.source == "trip_pass" && it.status in CommerceService.ACCESS_STATUSES && (it.endsAt ?: 0) > now }
                        .mapNotNull { it.endsAt }
                        .maxOrNull()
                    val starts = maxOf(now, latestEnd ?: now)
                    val ends = starts + store.quantity * CommerceService.DAY_MS
                    purchase = purchase.copy(state = "active", startedAt = starts, expiresAt = ends, autoRenewing = null)
                    ctx.dao.upsertPurchase(purchase)
                    upsertEntitlement(purchase, "active", starts, ends)
                } else {
                    purchase = purchase.copy(state = "active")
                    ctx.dao.upsertPurchase(purchase)
                }
                if (!store.consumed) ctx.dao.upsertStorePurchase(store.copy(consumed = true, acknowledged = true))
            }
            if (purchase.state == "active" && purchase.isPaid) s.commerce.onPurchasePaid(purchase)
            val result = when (purchase.state) {
                "active" -> "granted"
                "pending" -> "pending"
                else -> "not_entitled"
            }
            DemoResponse.json(200, VerifyPurchaseResponse.serializer(), VerifyPurchaseResponse(result, purchase.state, s.commerce.entitlementsView(p.userId)))
        }
    }

    private fun upsertEntitlement(purchase: PurchaseRow, status: String?, starts: Long, ends: Long?) {
        val userId = purchase.userId ?: return
        val ent = ctx.dao.entitlementForPurchase(purchase.id)
        if (status == null) {
            if (ent != null && ent.status in CommerceService.ACCESS_STATUSES) ctx.dao.upsertEntitlement(ent.copy(status = "expired"))
            return
        }
        if (ent == null) {
            ctx.dao.upsertEntitlement(EntitlementRow(UUID.randomUUID().toString(), userId, purchase.kind, purchase.id, null, status, purchase.isPaid, starts, ends))
        } else if (ent.status !in setOf("refunded", "revoked")) {
            ctx.dao.upsertEntitlement(ent.copy(status = status, endsAt = ends, isPaid = purchase.isPaid))
        }
    }
}
