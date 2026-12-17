package com.rova.core.demo.backend.handlers

import com.rova.core.demo.accounts.DemoAccounts
import com.rova.core.demo.backend.DomainHandler
import com.rova.core.demo.backend.Services
import com.rova.core.demo.backend.Views
import com.rova.core.demo.backend.core.iso
import com.rova.core.demo.backend.http.ApiException
import com.rova.core.demo.backend.http.Call
import com.rova.core.demo.backend.http.DemoResponse
import com.rova.core.demo.backend.http.Route
import com.rova.core.demo.backend.http.Validator
import com.rova.core.demo.backend.wire.DataExport
import com.rova.core.demo.backend.wire.DeleteAccountResult
import com.rova.core.demo.backend.wire.Me
import com.rova.core.demo.backend.wire.Preferences
import com.rova.core.demo.backend.wire.SignInResponse
import com.rova.core.demo.backend.wire.TokenPair
import com.rova.core.demo.data.ConsentRow
import com.rova.core.demo.data.NotificationPrefsRow
import com.rova.core.demo.data.PreferencesRow
import com.rova.core.demo.data.UserRow
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.util.UUID

/** `auth` tag: Google-only sign-in (demo tokens), refresh rotation, logout. */
class AuthHandler(private val s: Services) : DomainHandler {
    override fun routes() = listOf(
        Route("POST", "/api/v1/auth/google", "signInWithGoogle", ::signIn),
        Route("POST", "/api/v1/auth/refresh", "refreshSession", ::refresh),
        Route("POST", "/api/v1/auth/logout", "logout", ::logout),
    )

    private fun signIn(call: Call): DemoResponse {
        val v = Validator()
        val body = v.body(call.request)
        val idToken = v.str(body, "id_token", required = true, minLength = 20, maxLength = 4096)
        val deviceLabel = v.str(body, "device_label", required = false, maxLength = 100)
        v.check()
        val accountId = DemoAccounts.accountIdFrom(idToken!!)
            ?: throw ApiException.unauthorized("invalid_id_token", "This ID token is not accepted. The demo backend only accepts demo test account tokens.")
        val ctx = s.ctx
        val now = ctx.now()
        var isNew = false
        val user = ctx.dao.userByAccountKey(accountId) ?: run {
            // The account was deleted: the same demo identity signs up again as a new, empty user.
            isNew = true
            UserRow(UUID.randomUUID().toString(), accountId, null, "$accountId@demo.rova.invalid", "IN", now, null, synthetic = false).also {
                ctx.dao.insertUser(it)
                ctx.dao.upsertPreferences(PreferencesRow(it.id, null, "system", null, "km", now))
                ctx.dao.upsertNotificationPrefs(NotificationPrefsRow(it.id, true, false, true, true, true, null, null, "Asia/Kolkata"))
            }
        }
        val tokens = s.auth.createSession(user.id, deviceLabel)
        val out = SignInResponse(
            accessToken = tokens.accessToken,
            accessExpiresAt = tokens.accessExpiresAt,
            refreshToken = tokens.refreshToken,
            refreshExpiresAt = tokens.refreshExpiresAt,
            isNewUser = isNew,
            user = s.views.me(user.id),
        )
        return DemoResponse.json(200, SignInResponse.serializer(), out)
    }

    private fun refresh(call: Call): DemoResponse {
        val v = Validator()
        val body = v.body(call.request)
        val token = v.str(body, "refresh_token", required = true, minLength = 20, maxLength = 200)
        v.check()
        return DemoResponse.json(200, TokenPair.serializer(), s.auth.rotate(token!!))
    }

    private fun logout(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        s.auth.revoke(p.sessionId, "logout")
        return DemoResponse.noContent()
    }
}

/** `profile` tag: Me, preferences, consents, export and account deletion. */
class ProfileHandler(private val s: Services) : DomainHandler {
    private val ctx = s.ctx

    override fun routes() = listOf(
        Route("GET", "/api/v1/me", "getMe", ::getMe),
        Route("PATCH", "/api/v1/me", "updateMe", ::updateMe),
        Route("GET", "/api/v1/me/preferences", "getPreferences", ::getPreferences),
        Route("PATCH", "/api/v1/me/preferences", "updatePreferences", ::updatePreferences),
        Route("PUT", "/api/v1/me/consents/{purpose}", "setConsent", ::setConsent),
        Route("GET", "/api/v1/me/export", "exportMyData", ::export),
        Route("POST", "/api/v1/me/delete", "deleteAccount", ::delete),
    )

    private fun getMe(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        return DemoResponse.json(200, Me.serializer(), s.views.me(p.userId))
    }

    private fun updateMe(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val name = v.str(body, "display_name", required = false, minLength = 1, maxLength = 60)
        val onboarded = v.bool(body, "onboarding_completed", required = false)
        v.check()
        val user = ctx.dao.user(p.userId) ?: throw ApiException.notFound("user")
        ctx.dao.upsertUser(
            user.copy(
                displayName = name ?: user.displayName,
                onboardingCompletedAt = if (onboarded == true) ctx.now() else user.onboardingCompletedAt,
            ),
        )
        return DemoResponse.json(200, Me.serializer(), s.views.me(p.userId))
    }

    private fun getPreferences(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        return DemoResponse.json(200, Preferences.serializer(), s.views.preferences(s.views.ensurePreferences(p.userId)))
    }

    private fun updatePreferences(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val theme = v.enumStr(body, "travel_theme", setOf("beach", "mountain"), required = false)
        val appearance = v.enumStr(body, "appearance", setOf("light", "dark", "system"), required = false)
        val locale = v.str(body, "locale", required = false, maxLength = 35, pattern = Regex("^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$"))
        val unit = v.enumStr(body, "distance_unit", setOf("km", "mi"), required = false)
        v.check()
        val current = s.views.ensurePreferences(p.userId)
        val updated = current.copy(
            // As in the backend, travel_theme may be cleared with an explicit null.
            travelTheme = if (body.containsKey("travel_theme")) theme else current.travelTheme,
            appearance = appearance ?: current.appearance,
            locale = locale ?: current.locale,
            distanceUnit = unit ?: current.distanceUnit,
            updatedAt = ctx.now(),
        )
        ctx.dao.upsertPreferences(updated)
        return DemoResponse.json(200, Preferences.serializer(), s.views.preferences(updated))
    }

    private fun setConsent(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val purpose = call.path("purpose")
        if (purpose !in Views.CONSENT_PURPOSES) v.error("purpose", "enum", "Input should be ${Views.CONSENT_PURPOSES.joinToString(", ") { "'$it'" }}")
        val body = v.body(call.request)
        val granted = v.bool(body, "granted", required = true)
        val policy = v.str(body, "policy_version", required = true, minLength = 1, maxLength = 32)
        v.check()
        val now = ctx.now()
        ctx.dao.upsertConsent(ConsentRow(p.userId, purpose, granted!!, policy, now))
        if (!granted) {
            // Revocation applies immediately to everything that depended on the consent.
            when (purpose) {
                "community_sharing" -> {
                    ctx.dao.footprintsForUser(p.userId).filter { it.visibility == "community" }.forEach { ctx.dao.upsertFootprint(it.copy(visibility = "private")) }
                    ctx.dao.allReports().filter { it.authorUserId == p.userId && it.status != "removed" }.forEach { ctx.dao.upsertReport(it.copy(status = "removed")) }
                }
                "crowd_alerts" -> {
                    ctx.dao.deleteAlertsForUser(p.userId)
                    ctx.dao.notificationPrefs(p.userId)?.let { ctx.dao.upsertNotificationPrefs(it.copy(crowdAlerts = false)) }
                }
                "push_notifications" -> ctx.dao.notificationPrefs(p.userId)?.let { ctx.dao.upsertNotificationPrefs(it.copy(pushEnabled = false)) }
            }
        }
        return DemoResponse.json(200, Me.serializer(), s.views.me(p.userId))
    }

    private fun export(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val u = p.userId
        val d = ctx.dao
        fun obj(vararg pairs: Pair<String, Any?>): JsonObject = JsonObject(pairs.associate { (k, value) -> k to json(value) })
        val data = JsonObject(
            mapOf(
                "profile" to com.rova.core.demo.backend.wire.DemoJson.encodeToJsonElement(Me.serializer(), s.views.me(u)),
                "wishlist" to JsonArray(d.wishlistForUser(u).filter { it.deletedAt == null }.sortedBy { it.createdAt }.map { obj("destination_id" to it.destinationId, "created_at" to it.createdAt.iso()) }),
                "footprints" to JsonArray(d.footprintsForUser(u).sortedBy { it.createdAt }.map { obj("id" to it.id, "destination_id" to it.destinationId, "visited_at" to it.visitedAt.iso(), "location_verified" to it.locationVerified, "visibility" to it.visibility, "experience_tags" to it.experienceTags.split(',').filter { t -> t.isNotEmpty() }, "review" to it.review, "created_at" to it.createdAt.iso()) }),
                "local_awareness_reports" to JsonArray(d.allReports().filter { it.authorUserId == u }.sortedBy { it.createdAt }.map { obj("id" to it.id, "category" to it.category, "title" to it.title, "body" to it.body, "location_label" to it.locationLabel, "status" to it.status, "created_at" to it.createdAt.iso()) }),
                "crowd_alerts" to JsonArray(d.alertsForUser(u).sortedBy { it.createdAt }.map { obj("destination_id" to it.destinationId, "trigger_level" to it.triggerLevel, "created_at" to it.createdAt.iso()) }),
                "notification_preferences" to JsonArray(listOfNotNull(d.notificationPrefs(u)).map { obj("push_enabled" to it.pushEnabled, "crowd_alerts" to it.crowdAlerts, "community_activity" to it.communityActivity, "creator_updates" to it.creatorUpdates, "subscription_updates" to it.subscriptionUpdates) }),
                "notifications" to JsonArray(d.notificationsForUser(u).sortedBy { it.createdAt }.map { obj("id" to it.id, "type" to it.type, "title" to it.title, "created_at" to it.createdAt.iso(), "read_at" to it.readAt?.iso()) }),
                "entitlements" to JsonArray(d.entitlementsForUser(u).sortedBy { it.startsAt }.map { obj("source" to it.source, "status" to it.status, "starts_at" to it.startsAt.iso(), "ends_at" to it.endsAt?.iso()) }),
                "purchases" to JsonArray(d.purchasesForUser(u).sortedBy { it.startedAt ?: 0 }.map { obj("provider" to "google_play", "product_id" to it.productId, "kind" to it.kind, "state" to it.state, "started_at" to it.startedAt?.iso(), "expires_at" to it.expiresAt?.iso()) }),
                "creator_applications" to JsonArray(d.applicationsForUser(u).sortedBy { it.submittedAt }.map { obj("id" to it.id, "status" to it.status, "instagram_handle" to it.instagramHandle, "x_handle" to it.xHandle, "audience_range" to it.audienceRange, "submitted_at" to it.submittedAt.iso()) }),
                "points_ledger" to JsonArray(d.ledgerForUser(u).sortedBy { it.id }.map { obj("delta" to it.delta, "reason" to it.reason, "created_at" to it.createdAt.iso()) }),
                "support_requests" to JsonArray(d.supportRequestsForUser(u).sortedBy { it.createdAt }.map { obj("id" to it.id, "category" to it.category, "subject" to it.subject, "created_at" to it.createdAt.iso(), "status" to it.status) }),
                "demo_notice" to JsonPrimitive("Exported from the in-app DEMO backend (Goa demo dataset v1). Simulated data."),
            ),
        )
        return DemoResponse.json(200, DataExport.serializer(), DataExport(ctx.now().iso(), data))
    }

    private fun delete(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val confirm = v.str(body, "confirm", required = true)
        if (confirm != null && confirm != "DELETE") v.error("confirm", "literal_error", "Input should be 'DELETE'")
        v.check()
        val u = p.userId
        val d = ctx.dao
        val renewing = d.purchasesForUser(u).any { it.kind == "subscription" && it.autoRenewing == true && it.state in setOf("active", "in_grace", "on_hold") }
        ctx.db.runInTransaction {
            val now = ctx.now()
            d.revokeSessionsForUser(u, now)
            d.deletePreferences(u)
            d.deleteConsents(u)
            d.deleteWishlist(u)
            d.footprintsForUser(u).forEach { d.deleteReactionsFor(it.id) }
            d.deleteReactionsByUser(u)
            d.deleteFootprintsForUser(u)
            d.deleteVotesByUser(u)
            d.deleteReportsByUser(u)
            d.deleteNotifications(u)
            d.deleteNotificationPrefs(u)
            d.deletePushTokens(u)
            d.deleteAlertsForUser(u)
            d.deleteEntitlements(u)
            d.unlinkPurchases(u)
            d.deleteApplications(u)
            d.creatorForUser(u)?.let { d.deleteReferralsOfCreator(it.id) }
            d.deleteCreator(u)
            d.deleteLedger(u)
            d.deleteReferralOf(u)
            d.deleteSupportRequests(u)
            d.deleteUser(u)
        }
        val notice = if (renewing) "Your Google Play subscription is still active. Cancel it in Google Play to stop future charges." else null
        return DemoResponse.json(200, DeleteAccountResult.serializer(), DeleteAccountResult(subscriptionNotice = notice))
    }

    private fun json(value: Any?): JsonElement = when (value) {
        null -> JsonNull
        is String -> JsonPrimitive(value)
        is Number -> JsonPrimitive(value)
        is Boolean -> JsonPrimitive(value)
        is List<*> -> JsonArray(value.map { json(it) })
        is JsonElement -> value
        else -> JsonPrimitive(value.toString())
    }
}
