package com.rova.core.demo.backend.handlers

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
import com.rova.core.demo.backend.wire.ContactInfo
import com.rova.core.demo.backend.wire.DemoJson
import com.rova.core.demo.backend.wire.FieldError
import com.rova.core.demo.backend.wire.NotificationOut
import com.rova.core.demo.backend.wire.NotificationPage
import com.rova.core.demo.backend.wire.NotificationPrefs
import com.rova.core.demo.backend.wire.SupportCreated
import com.rova.core.demo.data.NotificationPrefsRow
import com.rova.core.demo.data.NotificationRow
import com.rova.core.demo.data.PushTokenRow
import com.rova.core.demo.data.SupportRequestRow
import kotlinx.serialization.json.JsonObject
import java.util.UUID

/** `notifications` tag: inbox with read state, preferences and push-token lifecycle. */
class NotificationsHandler(private val s: Services) : DomainHandler {
    private val ctx = s.ctx

    override fun routes() = listOf(
        Route("GET", "/api/v1/notifications", "listNotifications", ::list),
        Route("POST", "/api/v1/notifications/read-all", "markAllNotificationsRead", ::readAll),
        Route("POST", "/api/v1/notifications/{notification_id}/read", "markNotificationRead", ::read),
        Route("GET", "/api/v1/notifications/preferences", "getNotificationPreferences", ::getPrefs),
        Route("PATCH", "/api/v1/notifications/preferences", "updateNotificationPreferences", ::updatePrefs),
        Route("PUT", "/api/v1/devices/push-token", "registerPushToken", ::registerToken),
        Route("DELETE", "/api/v1/devices/push-token", "unregisterPushToken", ::unregisterToken),
    )

    private fun out(n: NotificationRow) = NotificationOut(
        id = n.id,
        type = n.type,
        title = n.title,
        body = n.body,
        deepLink = n.deepLink,
        data = DemoJson.decodeFromString(JsonObject.serializer(), n.dataJson),
        createdAt = n.createdAt.iso(),
        readAt = n.readAt?.iso(),
    )

    private fun list(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val r = call.request
        val unreadOnly = v.queryBool(r, "unread_only", false)
        val limit = v.queryInt(r, "limit", 30, 1, 100)
        v.check()
        val all = ctx.dao.notificationsForUser(p.userId)
        val rows = all.filter { !unreadOnly || it.readAt == null }
            .sortedWith(compareByDescending<NotificationRow> { it.createdAt }.thenByDescending { it.id })
        val (page, next) = keysetPage(
            rows,
            limit,
            Cursors.decode(r.query("cursor")),
            isAfter = { row, c ->
                val t = Cursors.long(c, "t")
                row.createdAt < t || (row.createdAt == t && row.id < Cursors.string(c, "id"))
            },
            cursorOf = { mapOf("t" to it.createdAt, "id" to it.id) },
        )
        return DemoResponse.json(200, NotificationPage.serializer(), NotificationPage(page.map { out(it) }, next, all.count { it.readAt == null }))
    }

    private fun read(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val id = v.pathUuid("notification_id", call.path("notification_id"))
        v.check()
        val n = ctx.dao.notification(id)
        if (n == null || n.userId != p.userId) throw ApiException.notFound("notification")
        if (n.readAt == null) ctx.dao.upsertNotification(n.copy(readAt = ctx.now()))
        return DemoResponse.noContent()
    }

    private fun readAll(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        ctx.dao.markAllRead(p.userId, ctx.now())
        return DemoResponse.noContent()
    }

    private fun prefs(userId: String): NotificationPrefsRow = ctx.dao.notificationPrefs(userId)
        ?: NotificationPrefsRow(userId, true, false, true, true, true, null, null, null).also { ctx.dao.upsertNotificationPrefs(it) }

    private fun prefsOut(r: NotificationPrefsRow) =
        NotificationPrefs(r.pushEnabled, r.crowdAlerts, r.communityActivity, r.creatorUpdates, r.subscriptionUpdates, r.quietHoursStart, r.quietHoursEnd, r.timezone)

    private fun getPrefs(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        return DemoResponse.json(200, NotificationPrefs.serializer(), prefsOut(prefs(p.userId)))
    }

    private fun updatePrefs(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val hhmm = Regex("^([01]\\d|2[0-3]):[0-5]\\d$")
        val push = v.bool(body, "push_enabled", required = false)
        val crowd = v.bool(body, "crowd_alerts", required = false)
        val community = v.bool(body, "community_activity", required = false)
        val creator = v.bool(body, "creator_updates", required = false)
        val subscription = v.bool(body, "subscription_updates", required = false)
        val qs = v.str(body, "quiet_hours_start", required = false, pattern = hhmm)
        val qe = v.str(body, "quiet_hours_end", required = false, pattern = hhmm)
        val tz = v.str(body, "timezone", required = false, maxLength = 64)
        v.check()
        // exclude_unset semantics: only fields present in the body change (an explicit null clears).
        val cur = prefs(p.userId)
        val updated = cur.copy(
            pushEnabled = if (body.containsKey("push_enabled")) push ?: cur.pushEnabled else cur.pushEnabled,
            crowdAlerts = if (body.containsKey("crowd_alerts")) crowd ?: cur.crowdAlerts else cur.crowdAlerts,
            communityActivity = if (body.containsKey("community_activity")) community ?: cur.communityActivity else cur.communityActivity,
            creatorUpdates = if (body.containsKey("creator_updates")) creator ?: cur.creatorUpdates else cur.creatorUpdates,
            subscriptionUpdates = if (body.containsKey("subscription_updates")) subscription ?: cur.subscriptionUpdates else cur.subscriptionUpdates,
            quietHoursStart = if (body.containsKey("quiet_hours_start")) qs else cur.quietHoursStart,
            quietHoursEnd = if (body.containsKey("quiet_hours_end")) qe else cur.quietHoursEnd,
            timezone = if (body.containsKey("timezone")) tz else cur.timezone,
        )
        ctx.dao.upsertNotificationPrefs(updated)
        return DemoResponse.json(200, NotificationPrefs.serializer(), prefsOut(updated))
    }

    private fun tokenBody(call: Call): String {
        val v = Validator()
        val body = v.body(call.request)
        val token = v.str(body, "token", required = true, minLength = 20, maxLength = 4096)
        val platform = v.str(body, "platform", required = false)
        if (platform != null && platform != "android") v.error("platform", "literal_error", "Input should be 'android'")
        v.check()
        return token!!
    }

    private fun registerToken(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val token = tokenBody(call)
        // A token moves to the newest user/session that registers it.
        ctx.dao.upsertPushToken(PushTokenRow(token, p.userId, p.sessionId, "android", ctx.now(), null))
        return DemoResponse.noContent()
    }

    private fun unregisterToken(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        val token = tokenBody(call)
        ctx.dao.pushToken(token)?.takeIf { it.userId == p.userId }?.let { ctx.dao.upsertPushToken(it.copy(invalidatedAt = ctx.now())) }
        return DemoResponse.noContent()
    }
}

/** `support` tag. Contact addresses use the reserved `.invalid` domain: clearly demo, never deliverable. */
class SupportHandler(private val s: Services) : DomainHandler {
    private val ctx = s.ctx

    override fun routes() = listOf(
        Route("GET", "/api/v1/support/contact", "getSupportContact", ::contact),
        Route("POST", "/api/v1/support", "createSupportRequest", ::create),
    )

    private fun contact(call: Call): DemoResponse = DemoResponse.json(
        200,
        ContactInfo.serializer(),
        ContactInfo(
            supportEmail = "support@demo.rova.invalid",
            travelAgencyEmail = "agencies@demo.rova.invalid",
            helpTopics = listOf("account", "billing", "maps", "crowds", "content", "privacy", "creator"),
        ),
    )

    private fun create(call: Call): DemoResponse {
        val principal = s.auth.optionalPrincipal(call)
        val v = Validator()
        val body = v.body(call.request)
        val category = v.enumStr(body, "category", setOf("account", "billing", "maps", "crowds", "content", "privacy", "creator", "other"), required = true)
        val subject = v.str(body, "subject", required = true, minLength = 3, maxLength = 120)
        val message = v.str(body, "message", required = true, minLength = 10, maxLength = 4000)
        val email = v.str(body, "contact_email", required = false, pattern = Regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$"))
        val appVersion = v.str(body, "app_version", required = false, maxLength = 40)
        v.check()
        val scope = principal?.userId ?: "anonymous"
        return s.idempotency.run(call, scope, body) {
            if (principal == null && email == null) {
                throw ApiException.validation(listOf(FieldError("contact_email", "missing", "required")), "contact_email is required when not signed in.")
            }
            val now = ctx.now()
            val row = SupportRequestRow(UUID.randomUUID().toString(), principal?.userId, category!!, subject!!, message!!, email, appVersion, "open", now)
            ctx.dao.insertSupportRequest(row)
            DemoResponse.json(201, SupportCreated.serializer(), SupportCreated(id = row.id, createdAt = now.iso()))
        }
    }
}
