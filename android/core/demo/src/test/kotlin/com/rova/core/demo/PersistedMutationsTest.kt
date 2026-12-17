package com.rova.core.demo

import com.google.crypto.tink.subtle.Ed25519Verify
import com.rova.core.demo.DemoTestEnv.Companion.AGONDA
import com.rova.core.demo.DemoTestEnv.Companion.CREATOR
import com.rova.core.demo.DemoTestEnv.Companion.FREE
import com.rova.core.demo.DemoTestEnv.Companion.PALOLEM
import com.rova.core.demo.DemoTestEnv.Companion.PATNEM
import com.rova.core.demo.DemoTestEnv.Companion.PLUS
import com.rova.core.demo.backend.DemoBackend
import com.rova.core.demo.backend.DemoContext
import com.rova.core.demo.backend.wire.DemoJson
import com.rova.core.demo.billing.SimulatedBillingChannel
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.time.Duration
import java.time.Instant
import java.util.Base64

/** Interactions really change the demo database and stay consistent across the API (ADR-A402). */
@RunWith(RobolectricTestRunner::class)
class PersistedMutationsTest {
    private val env = DemoTestEnv()
    private val freeUser = "acc00000-0000-4000-8000-000000000001"

    @After
    fun tearDown() = env.close()

    @Test
    fun wishlistSaveRemoveAndSinceSync() {
        val token = env.signIn(FREE)
        val first = env.call("GET", "/api/v1/wishlist", token)
        val syncToken = first.str("sync_token")
        assertEquals(3, first.json["items"]!!.jsonArray.size)
        env.clock.advance(Duration.ofSeconds(5))
        assertEquals(200, env.call("PUT", "/api/v1/wishlist/$PATNEM", token).code)
        assertNotNull(env.ctx.dao.wishlistItem(freeUser, PATNEM))
        // Restarting the backend over the same database keeps the item.
        val restarted = DemoBackend(DemoContext(env.db, env.clock, env.assets, null))
        assertEquals(1, restarted.ctx.dao.wishlistForUser(freeUser).count { it.destinationId == PATNEM && it.deletedAt == null })
        val changes = env.call("GET", "/api/v1/wishlist?since=$syncToken", token)
        assertEquals(listOf(PATNEM), changes.json["items"]!!.jsonArray.map { it.jsonObject["destination_id"]!!.jsonPrimitive.content })
        env.clock.advance(Duration.ofSeconds(5))
        assertEquals(204, env.call("DELETE", "/api/v1/wishlist/$PATNEM", token).code)
        val tomb = env.call("GET", "/api/v1/wishlist?since=$syncToken", token).json["items"]!!.jsonArray.single().jsonObject
        assertEquals("false", tomb["saved"]!!.jsonPrimitive.content)
        assertEquals("null", tomb["destination"].toString())
        assertNotNull(env.ctx.dao.wishlistItem(freeUser, PATNEM)!!.deletedAt)
        assertEquals("false", env.call("GET", "/api/v1/destinations/$PATNEM", token).json["in_wishlist"]!!.jsonPrimitive.content)
    }

    @Test
    fun notificationReadStateIsPersisted() {
        val token = env.signIn(FREE)
        val before = env.call("GET", "/api/v1/notifications", token)
        assertEquals(2, before.json["unread_count"]!!.jsonPrimitive.content.toInt())
        assertEquals(204, env.call("POST", "/api/v1/notifications/5e000000-0000-4000-8000-000000000101/read", token).code)
        assertNotNull(env.ctx.dao.notification("5e000000-0000-4000-8000-000000000101")!!.readAt)
        assertEquals(1, env.call("GET", "/api/v1/notifications", token).json["unread_count"]!!.jsonPrimitive.content.toInt())
        assertEquals(204, env.call("POST", "/api/v1/notifications/read-all", token).code)
        val after = env.call("GET", "/api/v1/notifications?unread_only=true", token)
        assertEquals(0, after.json["items"]!!.jsonArray.size)
        assertEquals(0, after.json["unread_count"]!!.jsonPrimitive.content.toInt())
    }

    @Test
    fun footprintCreateAwardsPointsOnlyToCreators() {
        val now = env.clock.instant().toString()
        val body = """{"destination_id":"$PALOLEM","current_lat":15.00889,"current_lon":74.02278,"accuracy_m":12,"observed_at":"$now","experience_tags":["peaceful","peaceful"],"share_with_community":true}"""
        val creator = env.signIn(CREATOR)
        val created = env.call("POST", "/api/v1/footprints", creator, body)
        assertEquals(201, created.code)
        assertEquals("true", created.str("location_verified"))
        assertEquals(1, created.json["points_awarded"]!!.jsonPrimitive.content.toInt())
        assertEquals(listOf("peaceful"), created.json["experience_tags"]!!.jsonArray.map { it.jsonPrimitive.content })
        val id = created.str("id")
        assertNotNull(env.ctx.dao.footprint(id))
        assertTrue(env.call("GET", "/api/v1/footprints", creator).json["items"]!!.jsonArray.any { it.jsonObject["id"]!!.jsonPrimitive.content == id })
        assertTrue(env.call("GET", "/api/v1/footprints/community?destination_id=$PALOLEM", null).json["items"]!!.jsonArray.any { it.jsonObject["id"]!!.jsonPrimitive.content == id })
        assertEquals(376, env.call("GET", "/api/v1/creators/rewards", creator).json["points_balance"]!!.jsonPrimitive.content.toInt())
        // Deleting reverses the point.
        assertEquals(204, env.call("DELETE", "/api/v1/footprints/$id", creator).code)
        assertEquals(375, env.call("GET", "/api/v1/creators/rewards", creator).json["points_balance"]!!.jsonPrimitive.content.toInt())
        // B-14 default creators_only: a free traveller earns no footprint points.
        val free = env.signIn(FREE)
        val freeFp = env.call("POST", "/api/v1/footprints", free, body.replace("\"share_with_community\":true", "\"share_with_community\":false"))
        assertEquals(201, freeFp.code)
        assertEquals(0, freeFp.json["points_awarded"]!!.jsonPrimitive.content.toInt())
        assertEquals("private", freeFp.str("visibility"))
        // An old fix is not location-verified.
        val stale = body.replace(now, env.clock.instant().minus(Duration.ofHours(2)).toString()).replace("\"share_with_community\":true", "\"share_with_community\":false")
        assertEquals("false", env.call("POST", "/api/v1/footprints", free, stale).str("location_verified"))
    }

    @Test
    fun consentRevocationAppliesImmediately() {
        val token = env.signIn(FREE)
        assertEquals("community", env.ctx.dao.footprint("f0070000-0000-4000-8000-000000000101")!!.visibility)
        val me = env.call("PUT", "/api/v1/me/consents/community_sharing", token, """{"granted":false,"policy_version":"demo-privacy-2026-12"}""")
        assertEquals(200, me.code)
        val consent = me.json["consents"]!!.jsonArray.first { it.jsonObject["purpose"]!!.jsonPrimitive.content == "community_sharing" }.jsonObject
        assertEquals("false", consent["granted"]!!.jsonPrimitive.content)
        assertEquals("private", env.ctx.dao.footprint("f0070000-0000-4000-8000-000000000101")!!.visibility)
        val tip = """{"category":"food","title":"Tea stall","body":"Tea stall near the bus stand opens at 6 am.","location_label":"Chaudi","lat":15.011,"lon":74.037,"current_lat":15.0089,"current_lon":74.0228,"current_accuracy_m":15}"""
        assertEquals("consent_required", env.call("POST", "/api/v1/local-awareness", token, tip).errorCode)
        val alerts = env.call("PUT", "/api/v1/me/consents/crowd_alerts", token, """{"granted":false,"policy_version":"demo-privacy-2026-12"}""")
        assertEquals(200, alerts.code)
        assertEquals(0, env.call("GET", "/api/v1/crowd-alerts", token).element.jsonArray.size)
        assertFalse(env.ctx.dao.notificationPrefs(freeUser)!!.crowdAlerts)
    }

    @Test
    fun simulatedPurchaseGrantsPlusThroughVerify() {
        val token = env.signIn(FREE)
        assertEquals("free", env.call("GET", "/api/v1/entitlements", token).str("tier"))
        assertEquals("plus_required", env.call("GET", "/api/v1/explore/hidden-gems?lat=15.0&lon=74.0", token).errorCode)
        val purchase = SimulatedBillingChannel(env.ctx).record("demo_rova_plus_monthly_in", 1)
        assertTrue(purchase.purchaseToken.startsWith("demo-purchase-"))
        val verify = env.call("POST", "/api/v1/billing/verify", token, """{"provider":"google_play","kind":"subscription","product_id":"demo_rova_plus_monthly_in","purchase_token":"${purchase.purchaseToken}"}""")
        assertEquals(200, verify.code)
        assertEquals("granted", verify.str("result"))
        val ent = env.call("GET", "/api/v1/entitlements", token)
        assertEquals("plus", ent.str("tier"))
        assertNotNull(ent.json["offline_proof"]!!.jsonPrimitive.content)
        assertEquals(200, env.call("GET", "/api/v1/explore/hidden-gems?lat=15.0&lon=74.0", token).code)
        assertEquals("active", env.ctx.dao.purchaseByToken(purchase.purchaseToken)!!.state)
        // Verify is idempotent for the same token.
        assertEquals("granted", env.call("POST", "/api/v1/billing/verify", token, """{"provider":"google_play","kind":"subscription","product_id":"demo_rova_plus_monthly_in","purchase_token":"${purchase.purchaseToken}"}""").str("result"))
        assertEquals(1, env.ctx.dao.entitlementsForUser(freeUser).size)
    }

    @Test
    fun tripPassBelowThreeDaysIsInvalidAndPassesStack() {
        val token = env.signIn(FREE)
        val channel = SimulatedBillingChannel(env.ctx)
        fun verify(t: String) = env.call("POST", "/api/v1/billing/verify", token, """{"provider":"google_play","kind":"trip_pass","product_id":"demo_rova_trip_pass_in_day","purchase_token":"$t"}""")
        val two = channel.record("demo_rova_trip_pass_in_day", 2)
        val rejected = verify(two.purchaseToken)
        assertEquals(422, rejected.code)
        assertEquals("trip_pass_duration_invalid", rejected.errorCode)
        assertEquals("invalid", env.ctx.dao.purchaseByToken(two.purchaseToken)!!.state)
        assertTrue("no entitlement for an invalid pass", env.ctx.dao.entitlementsForUser(freeUser).isEmpty())
        assertEquals("free", env.call("GET", "/api/v1/entitlements", token).str("tier"))
        val three = channel.record("demo_rova_trip_pass_in_day", 3)
        assertEquals("granted", verify(three.purchaseToken).str("result"))
        val five = channel.record("demo_rova_trip_pass_in_day", 5)
        assertEquals("granted", verify(five.purchaseToken).str("result"))
        val ent = env.call("GET", "/api/v1/entitlements", token)
        val now = env.clock.instant()
        assertEquals(now.plus(Duration.ofDays(8)).toString(), Instant.parse(ent.str("plus_until")).toString())
        val passes = ent.json["entitlements"]!!.jsonArray.map { it.jsonObject }
        assertEquals(2, passes.size)
        assertEquals("second pass starts when the first ends", passes[0]["ends_at"], passes[1]["starts_at"])
        // The offline proof never outlives paid access: min(now + 7 d, plus_until).
        assertEquals(now.plus(Duration.ofDays(7)).toString(), Instant.parse(ent.str("offline_valid_until")).toString())
    }

    @Test
    fun referralConvertsOnVerifiedPaidPurchase() {
        val creator = env.signIn(CREATOR)
        // A deleted-and-recreated account is brand new, inside the 14-day referral window.
        val old = env.signIn(FREE)
        env.call("POST", "/api/v1/me/delete", old, """{"confirm":"DELETE"}""")
        val newcomer = env.signIn(FREE)
        assertEquals(201, env.call("POST", "/api/v1/creators/referrals", newcomer, """{"code":"ROVA-MEERA"}""").code)
        val before = env.call("GET", "/api/v1/creators/referrals", creator)
        assertEquals(47, before.json["joined"]!!.jsonPrimitive.content.toInt())
        val p = SimulatedBillingChannel(env.ctx).record("demo_rova_plus_monthly_in", 1)
        env.call("POST", "/api/v1/billing/verify", newcomer, """{"provider":"google_play","kind":"subscription","product_id":"demo_rova_plus_monthly_in","purchase_token":"${p.purchaseToken}"}""")
        val after = env.call("GET", "/api/v1/creators/referrals", creator)
        assertEquals(38, after.json["subscribed"]!!.jsonPrimitive.content.toInt())
        assertEquals(30, after.json["active_paying_subscribers"]!!.jsonPrimitive.content.toInt())
        assertEquals(385, env.call("GET", "/api/v1/creators/rewards", creator).json["points_balance"]!!.jsonPrimitive.content.toInt())
    }

    @Test
    fun offlineProofVerifiesAgainstTheJwks() {
        val token = env.signIn(PLUS)
        val ent = env.call("GET", "/api/v1/entitlements", token)
        val jwt = ent.str("offline_proof")
        val parts = jwt.split('.')
        assertEquals(3, parts.size)
        val jwk = env.call("GET", "/api/v1/entitlements/keys").json["keys"]!!.jsonArray.single().jsonObject
        val header = DemoJson.parseToJsonElement(String(Base64.getUrlDecoder().decode(parts[0]))).jsonObject
        assertEquals("EdDSA", header["alg"]!!.jsonPrimitive.content)
        assertEquals(jwk["kid"], header["kid"])
        val publicKey = Base64.getUrlDecoder().decode(jwk["x"]!!.jsonPrimitive.content)
        Ed25519Verify(publicKey).verify(Base64.getUrlDecoder().decode(parts[2]), "${parts[0]}.${parts[1]}".toByteArray())
        val claims = DemoJson.parseToJsonElement(String(Base64.getUrlDecoder().decode(parts[1]))).jsonObject
        assertEquals("rova", claims["iss"]!!.jsonPrimitive.content)
        assertEquals("rova-android-offline", claims["aud"]!!.jsonPrimitive.content)
        assertEquals("acc00000-0000-4000-8000-000000000002", claims["sub"]!!.jsonPrimitive.content)
        assertEquals("plus", claims["tier"]!!.jsonPrimitive.content)
        val exp = claims["exp"]!!.jsonPrimitive.long
        assertTrue(exp <= env.clock.instant().epochSecond + 7 * 24 * 3600)
        // Deterministic per seed: a second backend publishes the same key.
        val other = DemoTestEnv()
        assertEquals(jwk["x"], other.call("GET", "/api/v1/entitlements/keys").json["keys"]!!.jsonArray.single().jsonObject["x"])
        other.close()
        // Free users get no proof.
        assertEquals("null", env.call("GET", "/api/v1/entitlements", env.signIn(FREE)).json["offline_proof"].toString())
    }

    @Test
    fun crowdAlertUpsertAndNotificationPrefs() {
        val token = env.signIn(PLUS)
        val a = env.call("POST", "/api/v1/crowd-alerts", token, """{"destination_id":"$AGONDA","trigger_level":"high"}""")
        assertEquals(201, a.code)
        assertEquals("a1e70000-0000-4000-8000-000000000003", a.str("id"))
        assertEquals("high", env.ctx.dao.alert("a1e70000-0000-4000-8000-000000000003")!!.triggerLevel)
        val prefs = env.call("PATCH", "/api/v1/notifications/preferences", token, """{"community_activity":false,"timezone":null}""")
        assertEquals("false", prefs.str("community_activity"))
        assertNull(env.ctx.dao.notificationPrefs("acc00000-0000-4000-8000-000000000002")!!.timezone)
    }
}
