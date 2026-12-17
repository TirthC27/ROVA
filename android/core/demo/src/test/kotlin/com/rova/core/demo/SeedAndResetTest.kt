package com.rova.core.demo

import android.app.ActivityManager
import androidx.test.core.app.ApplicationProvider
import com.rova.core.demo.DemoTestEnv.Companion.CREATOR
import com.rova.core.demo.DemoTestEnv.Companion.FREE
import com.rova.core.demo.DemoTestEnv.Companion.PATNEM
import com.rova.core.demo.accounts.DemoAccounts
import com.rova.core.demo.backend.DemoBackend
import com.rova.core.demo.backend.DemoContext
import com.rova.core.demo.backend.core.LocalAwarenessCategories
import com.rova.core.demo.controls.DemoControlsImpl
import com.rova.core.demo.data.DemoDatabase
import com.rova.core.demo.data.MetaRow
import com.rova.core.demo.seed.DemoSeeder
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf

/** Seed determinism, content integrity, version-driven reseed and reset (ADR-A402). */
@RunWith(RobolectricTestRunner::class)
class SeedAndResetTest {
    private val tables = listOf(
        "meta", "users", "preferences", "consents", "places", "destinations", "photos", "wishlist", "footprints",
        "la_reports", "notifications", "notification_prefs", "crowd_alerts", "plans", "store_purchases", "purchases",
        "entitlements", "creator_applications", "creators", "referrals", "points_ledger",
    )

    private fun dump(db: DemoDatabase): String = buildString {
        val sql = db.openHelper.readableDatabase
        tables.forEach { t ->
            sql.query("SELECT * FROM $t ORDER BY 1, 2").use { c ->
                append("## $t ${c.count}\n")
                while (c.moveToNext()) {
                    append((0 until c.columnCount).joinToString("|") { i -> if (c.isNull(i)) "∅" else c.getString(i) }).append('\n')
                }
            }
        }
    }

    @Test
    fun seedingTwiceWithTheSameClockIsIdentical() {
        val a = DemoTestEnv()
        val b = DemoTestEnv()
        a.ctx.ensureSeeded()
        b.ctx.ensureSeeded()
        val dumpA = dump(a.db)
        assertEquals(dumpA, dump(b.db))
        assertTrue(dumpA.contains("## destinations 30"))
        a.close()
        b.close()
    }

    @Test
    fun seedContentIsCoherentAndLabelled() {
        val env = DemoTestEnv()
        env.ctx.ensureSeeded()
        val dao = env.ctx.dao
        val destinations = dao.allDestinations()
        assertEquals(30, destinations.size)
        assertEquals(26, destinations.count { it.wikidataQid != null })
        assertEquals(4, destinations.count { it.osmRef != null })
        destinations.forEach { d ->
            assertTrue("${d.name}: Wikidata QID or OSM reference", (d.wikidataQid?.matches(Regex("Q\\d+")) == true) xor (d.osmRef != null))
            assertTrue("${d.name}: labelled demo provenance", d.provenanceText.contains("Goa demo dataset v1"))
            assertTrue(d.lat in 14.8..15.9 && d.lon in 73.6..74.4)
        }
        dao.allPhotos().forEach { p ->
            assertTrue(p.url.startsWith("https://upload.wikimedia.org/") || p.url.startsWith("https://thumb.wikimedia.org/"))
            assertTrue(p.sourcePageUrl!!.startsWith("https://commons.wikimedia.org/wiki/File:"))
            assertTrue(p.author.isNotBlank())
            assertTrue(p.licenseName in setOf("CC0", "CC BY 3.0", "CC BY 4.0", "CC BY-SA 2.0", "CC BY-SA 3.0", "CC BY-SA 4.0"))
        }
        assertEquals("Colva has no photo (P18 file without author)", 0, dao.allPhotos().count { it.destinationId == "de570000-0000-4000-8000-000000000011" })
        val tips = dao.allReports()
        assertEquals(20, tips.size)
        assertTrue(tips.all { it.category in LocalAwarenessCategories.codes })
        tips.forEach { assertTrue(dao.user(it.authorUserId)!!.displayName!!.endsWith("(demo)")) }
        DemoAccounts.ALL.forEach { assertNotNull("seeded account ${it.id}", dao.userByAccountKey(it.id)) }
        val plans = dao.allPlans().associateBy { it.code }
        assertEquals(49900L, plans.getValue("plus_monthly_in").priceMinor)
        assertEquals("INR", plans.getValue("plus_monthly_in").currency)
        assertEquals(500L, plans.getValue("plus_monthly_intl").priceMinor)
        assertEquals("USD", plans.getValue("plus_monthly_intl").currency)
        assertEquals(10000L, plans.getValue("trip_pass_in").priceMinor)
        assertEquals(3, plans.getValue("trip_pass_in").minUnits)
        assertNull(plans.getValue("trip_pass_in").maxUnits)
        assertEquals("day", plans.getValue("trip_pass_in").unit)
        env.close()
    }

    @Test
    fun creatorDashboardIsCoherent() {
        val env = DemoTestEnv()
        val token = env.signIn(CREATOR)
        val referrals = env.call("GET", "/api/v1/creators/referrals?limit=100", token)
        assertEquals(46, referrals.json["joined"]!!.jsonPrimitive.content.toInt())
        assertEquals(37, referrals.json["subscribed"]!!.jsonPrimitive.content.toInt())
        assertEquals(29, referrals.json["active_paying_subscribers"]!!.jsonPrimitive.content.toInt())
        val statuses = referrals.json["items"]!!.jsonArray.groupingBy { it.jsonObject["status"]!!.jsonPrimitive.content }.eachCount()
        assertEquals(mapOf("converted" to 37, "reversed" to 3, "joined" to 6), statuses)
        val rewards = env.call("GET", "/api/v1/creators/rewards?limit=100", token)
        // 40 verified referrals x 10, 3 reversed (-10 each), 5 qualifying footprints x 1.
        assertEquals(375, rewards.json["points_balance"]!!.jsonPrimitive.content.toInt())
        assertEquals(29, rewards.json["active_paying_subscribers"]!!.jsonPrimitive.content.toInt())
        assertEquals(2471, rewards.json["remaining_to_threshold"]!!.jsonPrimitive.content.toInt())
        assertEquals("null", rewards.json["eligibility"].toString())
        val reasons = rewards.json["recent_entries"]!!.jsonArray.groupingBy { it.jsonObject["reason"]!!.jsonPrimitive.content }.eachCount()
        assertEquals(mapOf("verified_referral" to 40, "reversal" to 3, "qualifying_footprint" to 5), reasons)
        val me = env.call("GET", "/api/v1/creators/me", token)
        assertEquals("true", me.json["creator"]!!.jsonObject["plus_included"]!!.jsonPrimitive.content)
        assertEquals(1, me.json["programme"]!!.jsonObject["active_creators"]!!.jsonPrimitive.content.toInt())
        env.close()
    }

    @Test
    fun reseedsWhenTheSeedVersionChanges() {
        val env = DemoTestEnv()
        val token = env.signIn(FREE)
        assertEquals(200, env.call("PUT", "/api/v1/wishlist/$PATNEM", token).code)
        assertNotNull(env.ctx.dao.wishlistItem("acc00000-0000-4000-8000-000000000001", PATNEM))
        // Simulate an older bundled dataset: the stored version no longer matches the assets.
        env.ctx.dao.putMeta(MetaRow(DemoSeeder.META_SEED_VERSION, "0"))
        val restarted = DemoBackend(DemoContext(env.db, env.clock, env.assets, null))
        restarted.ctx.ensureSeeded()
        assertNull("mutation discarded by the reseed", env.ctx.dao.wishlistItem("acc00000-0000-4000-8000-000000000001", PATNEM))
        assertEquals("1", env.ctx.dao.meta(DemoSeeder.META_SEED_VERSION))
        env.close()
    }

    @Test
    fun mutationsSurviveARestartWithoutAVersionChange() {
        val env = DemoTestEnv()
        val token = env.signIn(FREE)
        assertEquals(200, env.call("PUT", "/api/v1/wishlist/$PATNEM", token).code)
        val restarted = DemoContext(env.db, env.clock, env.assets, null)
        restarted.ensureSeeded()
        assertNotNull(env.ctx.dao.wishlistItem("acc00000-0000-4000-8000-000000000001", PATNEM))
        env.close()
    }

    @Test
    fun resetClearsAppDataAndTheNextLaunchReseedsTheSameDataset() {
        val env = DemoTestEnv()
        env.ctx.ensureSeeded()
        val fresh = dump(env.db)
        val token = env.signIn(FREE)
        env.call("PUT", "/api/v1/wishlist/$PATNEM", token)
        env.call("POST", "/api/v1/notifications/read-all", token)
        assertNotEquals(fresh, dump(env.db))
        // DemoControls.resetDemoData() clears the whole app sandbox through ActivityManager.
        val controls = DemoControlsImpl(ApplicationProvider.getApplicationContext())
        runBlocking { controls.resetDemoData() }
        val am = ApplicationProvider.getApplicationContext<android.content.Context>().getSystemService(ActivityManager::class.java)
        assertTrue(shadowOf(am).isApplicationUserDataCleared)
        // After clearApplicationUserData the database is empty; the next launch seeds it again.
        env.db.clearAllTables()
        assertFalse(dump(env.db).contains("## destinations 30"))
        DemoContext(env.db, env.clock, env.assets, null).ensureSeeded()
        assertEquals(fresh, dump(env.db))
        env.close()
    }

    @Test
    fun datasetLabelAndAccountsArePublished() {
        val controls = DemoControlsImpl(ApplicationProvider.getApplicationContext())
        assertEquals("Goa demo dataset v1", controls.datasetLabel)
        assertEquals(3, DemoAccounts.ALL.size)
        DemoAccounts.ALL.forEach {
            assertEquals("demo-id-token:${it.id}", DemoAccounts.idTokenFor(it.id))
            assertEquals(it.id, DemoAccounts.accountIdFrom(DemoAccounts.idTokenFor(it.id)))
        }
        assertNull(DemoAccounts.accountIdFrom("demo-id-token:someone-else"))
    }
}
