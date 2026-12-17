package com.rova.core.demo.seed

import com.rova.core.demo.backend.core.IST
import com.rova.core.demo.backend.wire.DemoJson
import com.rova.core.demo.data.ConsentRow
import com.rova.core.demo.data.CreatorApplicationRow
import com.rova.core.demo.data.CreatorRow
import com.rova.core.demo.data.CrowdAlertRow
import com.rova.core.demo.data.DemoDatabase
import com.rova.core.demo.data.DestinationRow
import com.rova.core.demo.data.EntitlementRow
import com.rova.core.demo.data.FootprintRow
import com.rova.core.demo.data.LedgerRow
import com.rova.core.demo.data.LocalAwarenessRow
import com.rova.core.demo.data.MetaRow
import com.rova.core.demo.data.NotificationPrefsRow
import com.rova.core.demo.data.NotificationRow
import com.rova.core.demo.data.PhotoRow
import com.rova.core.demo.data.PlaceRow
import com.rova.core.demo.data.PlanRow
import com.rova.core.demo.data.PreferencesRow
import com.rova.core.demo.data.PurchaseRow
import com.rova.core.demo.data.ReferralRow
import com.rova.core.demo.data.StorePurchaseRow
import com.rova.core.demo.data.UserRow
import com.rova.core.demo.data.WishlistRow
import com.rova.core.demo.maps.DemoAssetSource
import kotlinx.serialization.KSerializer
import kotlinx.serialization.json.JsonObject
import java.time.Clock
import java.time.Instant
import java.time.LocalTime
import java.time.ZonedDateTime

/**
 * Seeds `rova-demo-backend.db` from the versioned JSON files in `assets/demo/seed/` (ADR-A402).
 * Deterministic: fixed UUIDs, generated rows derived from indices, times relative to the seeding
 * instant. Reseeds when the bundled `seed_version` differs from the stored one; a reset clears
 * the app data, so the next launch seeds again.
 */
class DemoSeeder(
    private val db: DemoDatabase,
    private val assets: DemoAssetSource,
    private val clock: Clock,
) {
    private val dao = db.dao()

    val manifest: SeedManifest by lazy { read(SEED_ROOT + "manifest.json", SeedManifest.serializer()) }

    fun assetSeedVersion(): Int = manifest.seedVersion

    fun storedSeedVersion(): Int? = dao.meta(META_SEED_VERSION)?.toIntOrNull()

    /** True when the database was (re)seeded. */
    fun seedIfNeeded(): Boolean {
        if (storedSeedVersion() == assetSeedVersion()) return false
        reseed()
        return true
    }

    fun reseed() {
        db.clearAllTables()
        // Restart AUTOINCREMENT counters (points ledger ids are part of the contract) so a reseed
        // over an existing file produces exactly the same rows as a fresh install.
        db.openHelper.writableDatabase.execSQL("DELETE FROM sqlite_sequence")
        val seededAt = clock.millis()
        val t = SeedTime(seededAt)
        val places = read(SEED_ROOT + "places.json", PlacesFile.serializer())
        val destinations = read(SEED_ROOT + "destinations.json", DestinationsFile.serializer())
        val accounts = read(SEED_ROOT + "accounts.json", AccountsFile.serializer())
        val community = read(SEED_ROOT + "community.json", CommunityFile.serializer())
        val creator = read(SEED_ROOT + "creator.json", CreatorFile.serializer())
        val plans = read(SEED_ROOT + "plans.json", PlansFile.serializer())
        val versions = listOf(places.seedVersion, destinations.seedVersion, accounts.seedVersion, community.seedVersion, creator.seedVersion, plans.seedVersion)
        check(versions.all { it == manifest.seedVersion }) { "Seed files disagree on seed_version: $versions vs ${manifest.seedVersion}" }

        db.runInTransaction {
            seedCatalogue(places, destinations, seededAt)
            dao.insertPlans(plans.plans.map { PlanRow(it.code, it.name, it.kind, it.market, it.currency, it.priceMinor, it.billingPeriod, it.unit, it.minUnits, it.maxUnits, it.sortOrder, it.productId, it.basePlanId) })
            seedCommunity(community, t)
            val ledger = mutableListOf<LedgerRow>()
            accounts.accounts.forEach { seedAccount(it, accounts.policyVersion, plans, t, ledger) }
            seedReferrals(creator, accounts, plans, t, ledger)
            ledger.sortedWith(compareBy<LedgerRow> { it.createdAt }.thenBy { it.idempotencyKey }).forEach { row ->
                val reverses = row.idempotencyKey.removePrefix("reversal:").takeIf { row.reason == "reversal" }?.let { dao.ledgerByKey(it)?.id }
                dao.insertLedger(row.copy(reversesEntryId = reverses))
            }
            dao.putMeta(MetaRow(META_PROGRAMME, DemoJson.encodeToString(SeedProgramme.serializer(), creator.programme)))
            dao.putMeta(MetaRow(META_SEEDED_AT, seededAt.toString()))
            dao.putMeta(MetaRow(META_DATASET_LABEL, manifest.datasetLabel))
            dao.putMeta(MetaRow(META_SEED_VERSION, manifest.seedVersion.toString()))
        }
    }

    fun programme(): SeedProgramme = dao.meta(META_PROGRAMME)?.let { DemoJson.decodeFromString(SeedProgramme.serializer(), it) }
        ?: read(SEED_ROOT + "creator.json", CreatorFile.serializer()).programme

    private fun <T> read(path: String, serializer: KSerializer<T>): T = DemoJson.decodeFromString(serializer, assets.readText(path))

    private fun seedCatalogue(places: PlacesFile, file: DestinationsFile, seededAt: Long) {
        dao.insertPlaces(places.places.map { PlaceRow(it.id, it.name, it.adminName, it.countryCode, it.kind, it.lat, it.lon, it.wikidataQid) })
        dao.insertDestinations(
            file.destinations.map { d ->
                val (sourceName, licenseName, licenseUrl, text, url) = when (d.source.kind) {
                    "wikidata" -> Provenance(
                        "Wikidata",
                        "CC0 1.0",
                        "https://creativecommons.org/publicdomain/zero/1.0/",
                        "Name and coordinates (P625) from Wikidata item ${d.source.qid} (CC0)." +
                            (d.source.note?.let { " $it" } ?: "") + " Part of the Goa demo dataset v1 (simulated environment).",
                        "https://www.wikidata.org/wiki/${d.source.qid}",
                    )
                    "osm" -> Provenance(
                        "OpenStreetMap",
                        "ODbL 1.0",
                        "https://www.openstreetmap.org/copyright",
                        "Name and coordinates from © OpenStreetMap contributors (${d.source.osmRef}, ODbL); no Wikidata item exists." +
                            (d.source.note?.let { " $it" } ?: "") + " Part of the Goa demo dataset v1 (simulated environment).",
                        "https://www.openstreetmap.org/${d.source.osmRef}",
                    )
                    else -> error("Unknown source kind ${d.source.kind}")
                }
                DestinationRow(
                    id = d.id,
                    name = d.name,
                    category = d.category,
                    lat = d.lat,
                    lon = d.lon,
                    placeId = d.placeId,
                    countryCode = "IN",
                    timezone = "Asia/Kolkata",
                    isHiddenGem = d.isHiddenGem,
                    description = d.description,
                    popularity = d.popularity,
                    crowdProfile = d.crowdProfile,
                    crowdCoverage = d.crowdCoverage,
                    geofenceRadiusM = d.geofenceRadiusM,
                    provenanceSourceName = sourceName,
                    provenanceLicenseName = licenseName,
                    provenanceLicenseUrl = licenseUrl,
                    provenanceText = text,
                    provenanceSourceUrl = url,
                    wikidataQid = d.source.qid,
                    osmRef = d.source.osmRef,
                    updatedAt = DATASET_EPOCH,
                )
            },
        )
        dao.insertPhotos(
            file.destinations.flatMap { d ->
                d.photos.mapIndexed { i, p ->
                    PhotoRow(
                        id = p.id,
                        destinationId = d.id,
                        position = i,
                        url = p.url,
                        thumbnailUrl = p.thumbnailUrl,
                        width = p.width,
                        height = p.height,
                        author = p.author,
                        licenseName = p.licenseName,
                        licenseUrl = p.licenseUrl,
                        attributionText = "${p.author} / ${p.licenseName} / Wikimedia Commons",
                        sourcePageUrl = p.sourcePageUrl,
                    )
                }
            },
        )
        check(seededAt > 0)
    }

    private fun seedCommunity(c: CommunityFile, t: SeedTime) {
        c.contributors.forEach {
            dao.insertUser(UserRow(it.userId, null, it.displayName, null, "IN", t.at(it.createdDaysAgo, "09:00"), t.at(it.createdDaysAgo, "09:05"), synthetic = true))
        }
        c.localAwareness.forEach { tip ->
            val created = t.at(tip.daysAgo, tip.time)
            dao.upsertReport(
                LocalAwarenessRow(
                    id = tip.id,
                    authorUserId = tip.author,
                    category = tip.category,
                    title = tip.title,
                    body = tip.body,
                    locationLabel = tip.locationLabel,
                    lat = tip.lat,
                    lon = tip.lon,
                    placeId = tip.placeId,
                    destinationId = tip.destinationId,
                    locationVerified = true,
                    status = "published",
                    createdAt = created,
                    validUntil = created + LA_VALIDITY_MS,
                    flagCount = 0,
                    baseUp = tip.up,
                    baseDown = tip.down,
                ),
            )
        }
        c.communityFootprints.forEach { f ->
            val at = t.at(f.daysAgo, f.time)
            dao.upsertFootprint(
                FootprintRow(f.id, f.user, f.destinationId, at, true, "community", f.tags.joinToString(","), f.review, "visible", f.sameExperience, f.helpful, at),
            )
        }
        c.saves.forEach { s ->
            s.destinationIds.forEach { d ->
                val at = t.at(s.daysAgo, "12:00")
                dao.upsertWishlist(WishlistRow(s.user, d, at, at, null))
            }
        }
    }

    private fun seedAccount(a: SeedAccount, policyVersion: String, plans: PlansFile, t: SeedTime, ledger: MutableList<LedgerRow>) {
        val created = t.at(a.createdDaysAgo, "10:00")
        dao.insertUser(UserRow(a.userId, a.accountKey, a.displayName, a.email, a.market, created, created + 15 * 60_000L, synthetic = false))
        dao.upsertPreferences(PreferencesRow(a.userId, a.preferences.travelTheme, a.preferences.appearance, a.preferences.locale, a.preferences.distanceUnit, created + 10 * 60_000L))
        a.consents.toSortedMap().forEach { (purpose, granted) ->
            dao.upsertConsent(ConsentRow(a.userId, purpose, granted, policyVersion, created + 12 * 60_000L))
        }
        with(a.notificationPrefs) {
            dao.upsertNotificationPrefs(NotificationPrefsRow(a.userId, pushEnabled, crowdAlerts, communityActivity, creatorUpdates, subscriptionUpdates, quietHoursStart, quietHoursEnd, timezone))
        }
        a.wishlist.forEach { w ->
            val saved = t.at(w.daysAgo, "11:00")
            val removed = w.removedDaysAgo?.let { t.at(it, "16:00") }
            dao.upsertWishlist(WishlistRow(a.userId, w.destinationId, saved, removed ?: saved, removed))
        }
        val creatorActive = a.creator != null
        val awardedDestinations = mutableSetOf<String>()
        a.footprints.sortedWith(compareBy<SeedFootprint> { -it.daysAgo }.thenBy { it.time }.thenBy { it.id }).forEach { f ->
            val at = t.at(f.daysAgo, f.time)
            val moderation = if (f.moderation == "rejected") "removed" else f.moderation
            dao.upsertFootprint(
                FootprintRow(f.id, a.userId, f.destinationId, at, f.verified, f.visibility, f.tags.joinToString(","), f.review, moderation, f.sameExperience, f.helpful, at),
            )
            // B-14 / ADR-B013: 1 point for the first location-verified footprint per destination,
            // creators only (ROVA_FOOTPRINT_POINTS_SCOPE=creators_only).
            if (f.verified && creatorActive && awardedDestinations.add(f.destinationId)) {
                ledger += LedgerRow(userId = a.userId, delta = 1, reason = "qualifying_footprint", sourceType = "footprint", sourceId = f.id, idempotencyKey = "footprint:${a.userId}:${f.destinationId}", reversesEntryId = null, createdAt = at)
            }
        }
        a.crowdAlerts.forEach {
            dao.upsertAlert(CrowdAlertRow(it.id, a.userId, it.destinationId, it.triggerLevel, t.at(it.daysAgo, "09:30"), it.lastNotifiedDaysAgo?.let { d -> t.at(d, "17:30") }))
        }
        a.notifications.forEach { n ->
            val at = t.at(n.daysAgo, n.time)
            dao.upsertNotification(
                NotificationRow(n.id, a.userId, n.type, n.title, n.body, n.deepLink, DemoJson.encodeToString(JsonObject.serializer(), n.data), at, if (n.read) at + 30 * 60_000L else null),
            )
        }
        a.purchases.forEach { p ->
            val plan = plans.plans.first { it.code == p.planCode }
            val started = t.at(p.daysAgo, p.time)
            val ends = if (p.kind == "subscription") ZonedDateTime.ofInstant(Instant.ofEpochMilli(started), IST).plusMonths(1).toInstant().toEpochMilli()
            else started + p.quantity * DAY_MS
            dao.upsertStorePurchase(StorePurchaseRow(p.token, p.productId, p.quantity, p.orderId, started, consumed = p.kind == "trip_pass", acknowledged = true))
            dao.upsertPurchase(PurchaseRow(p.id, a.userId, p.token, plan.productId, plan.code, p.kind, "active", p.quantity, started, ends, p.autoRenewing, isPaid = true, orderId = p.orderId))
            dao.upsertEntitlement(EntitlementRow(p.entitlementId, a.userId, p.kind, p.id, null, "active", isPaid = true, startsAt = started, endsAt = ends))
        }
        a.creatorApplications.forEach { app ->
            dao.upsertApplication(
                CreatorApplicationRow(app.id, a.userId, app.status, app.fullName, app.contactEmail, app.instagramHandle, app.xHandle, app.audienceRange, TERMS_VERSION, t.at(app.submittedDaysAgo, "20:15"), app.reviewedDaysAgo?.let { t.at(it, "11:30") }),
            )
        }
        a.creator?.let { c ->
            val approved = t.at(c.approvedDaysAgo, "11:30")
            dao.upsertCreator(CreatorRow(c.id, a.userId, c.applicationId, c.referralCode, "active", approved))
            dao.upsertEntitlement(EntitlementRow(c.entitlementId, a.userId, "creator_grant", null, c.id, "active", isPaid = false, startsAt = approved, endsAt = null))
        }
    }

    /**
     * Anonymous referral history for the demo creator. Every referred user is a synthetic row;
     * converted users have a verified paid India monthly subscription, lapsed ones have expired,
     * reversed ones were refunded (points reversed), pending ones have not bought anything.
     */
    private fun seedReferrals(file: CreatorFile, accounts: AccountsFile, plans: PlansFile, t: SeedTime, ledger: MutableList<LedgerRow>) {
        val spec = file.referrals
        val creatorAccount = accounts.accounts.first { it.accountKey == spec.creatorAccount }
        val creator = requireNotNull(creatorAccount.creator) { "Referral creator must be an approved creator" }
        val plan = plans.plans.first { it.code == spec.planCode }
        val groups = listOf(
            "active" to spec.convertedActive,
            "lapsed" to spec.convertedLapsed,
            "reversed" to spec.reversed,
            "pending" to spec.joinedPending,
        ).flatMap { (kind, n) -> List(n) { kind } }
        val total = groups.size
        groups.forEachIndexed { index, kind ->
            val i = index + 1
            val userId = generatedId("c0de0000", 100 + i)
            // Spread attributions from firstDaysAgo to ~2 days ago, oldest first.
            val attributedDaysAgo = spec.firstDaysAgo - ((spec.firstDaysAgo - 2) * index) / total
            val attributed = t.at(attributedDaysAgo, "%02d:%02d".format(8 + i % 12, (i * 7) % 60))
            dao.insertUser(UserRow(userId, null, null, null, "IN", attributed - 3_600_000L, attributed - 3_000_000L, synthetic = true))
            val referralId = generatedId("4ef00000", i)
            if (kind == "pending") {
                dao.insertReferral(ReferralRow(referralId, creator.id, userId, "joined", attributed, null, null, null))
                return@forEachIndexed
            }
            val converted = attributed + (1 + i % 3) * DAY_MS
            val purchaseId = generatedId("9c100000", i)
            val token = "demo-purchase-seed-referral-%04d".format(i)
            val ends = when (kind) {
                "active" -> t.seededAt + (3 + (i * 5) % 26) * DAY_MS
                else -> minOf(converted + 30 * DAY_MS, t.seededAt - (2 + i % 5) * DAY_MS)
            }
            val state = when (kind) {
                "active" -> "active"
                "lapsed" -> "expired"
                else -> "refunded"
            }
            dao.upsertStorePurchase(StorePurchaseRow(token, plan.productId, 1, "DEMO.REF-%04d".format(i), converted, consumed = false, acknowledged = true))
            dao.upsertPurchase(PurchaseRow(purchaseId, userId, token, plan.productId, plan.code, "subscription", state, 1, converted, ends, kind == "active", isPaid = true, orderId = "DEMO.REF-%04d".format(i)))
            dao.upsertEntitlement(
                EntitlementRow(generatedId("e7100000", i), userId, "subscription", purchaseId, null, if (kind == "reversed") "refunded" else if (kind == "lapsed") "expired" else "active", isPaid = true, startsAt = converted, endsAt = ends),
            )
            val reversedAt = if (kind == "reversed") converted + 5 * DAY_MS else null
            dao.insertReferral(ReferralRow(referralId, creator.id, userId, if (kind == "reversed") "reversed" else "converted", attributed, converted, purchaseId, reversedAt))
            ledger += LedgerRow(userId = creatorAccount.userId, delta = 10, reason = "verified_referral", sourceType = "referral", sourceId = referralId, idempotencyKey = "referral:$referralId", reversesEntryId = null, createdAt = converted)
            if (reversedAt != null) {
                ledger += LedgerRow(userId = creatorAccount.userId, delta = -10, reason = "reversal", sourceType = "referral", sourceId = referralId, idempotencyKey = "reversal:referral:$referralId", reversesEntryId = null, createdAt = reversedAt)
            }
        }
    }

    private data class Provenance(val sourceName: String, val licenseName: String, val licenseUrl: String?, val text: String, val url: String?)

    /** Converts relative seed times to instants; never later than one minute before seeding. */
    class SeedTime(val seededAt: Long) {
        private val anchorDate = Instant.ofEpochMilli(seededAt).atZone(IST).toLocalDate()

        fun at(daysAgo: Int, time: String): Long {
            val t = anchorDate.minusDays(daysAgo.toLong()).atTime(LocalTime.parse(time)).atZone(IST).toInstant().toEpochMilli()
            return minOf(t, seededAt - 60_000L)
        }
    }

    companion object {
        const val SEED_ROOT = "demo/seed/"
        const val META_SEED_VERSION = "seed_version"
        const val META_SEEDED_AT = "seeded_at"
        const val META_DATASET_LABEL = "dataset_label"
        const val META_PROGRAMME = "creator_programme"
        const val TERMS_VERSION = "demo-terms-2026-12"
        const val DAY_MS = 24L * 3600 * 1000
        const val LA_VALIDITY_MS = 30L * DAY_MS

        /** Fixed "data as of" for the catalogue: the Wikidata/Commons/OSM lookups on 2026-12-17. */
        val DATASET_EPOCH: Long = Instant.parse("2026-12-17T12:00:00Z").toEpochMilli()

        fun generatedId(prefix: String, n: Int): String = "$prefix-0000-4000-8000-%012d".format(n)
    }
}
