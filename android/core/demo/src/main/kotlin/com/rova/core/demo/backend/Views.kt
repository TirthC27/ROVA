package com.rova.core.demo.backend

import com.rova.core.demo.backend.core.Categories
import com.rova.core.demo.backend.core.iso
import com.rova.core.demo.backend.core.round1
import com.rova.core.demo.backend.wire.Attribution
import com.rova.core.demo.backend.wire.Consent
import com.rova.core.demo.backend.wire.CrowdCondition
import com.rova.core.demo.backend.wire.DestinationSummary
import com.rova.core.demo.backend.wire.GeoPoint
import com.rova.core.demo.backend.wire.Me
import com.rova.core.demo.backend.wire.Photo
import com.rova.core.demo.backend.wire.PlaceRef
import com.rova.core.demo.backend.wire.Preferences
import com.rova.core.demo.data.DestinationRow
import com.rova.core.demo.data.PhotoRow
import com.rova.core.demo.data.PlaceRow
import com.rova.core.demo.data.PreferencesRow

/** Builds contract views shared by several handlers. */
class Views(private val ctx: DemoContext) {
    fun place(p: PlaceRow?): PlaceRef? = p?.let { PlaceRef(it.id, it.name, it.adminName, it.countryCode, it.kind) }

    fun photo(p: PhotoRow): Photo = Photo(
        id = p.id,
        url = p.url,
        thumbnailUrl = p.thumbnailUrl,
        width = p.width,
        height = p.height,
        author = p.author,
        attribution = Attribution(
            sourceName = "Wikimedia Commons",
            licenseName = p.licenseName,
            licenseUrl = p.licenseUrl,
            text = p.attributionText,
            sourceUrl = p.sourcePageUrl,
        ),
    )

    fun crowd(d: DestinationRow): CrowdCondition = ctx.simulator.condition(d, ctx.now())

    fun summary(d: DestinationRow, distanceM: Double? = null, withCrowd: Boolean = true): DestinationSummary {
        val primary = ctx.catalog.photos[d.id]?.firstOrNull()
        return DestinationSummary(
            id = d.id,
            name = d.name,
            category = d.category,
            categoryLabel = Categories.of(d.category).label,
            location = GeoPoint(d.lat, d.lon),
            place = place(d.placeId?.let { ctx.catalog.places[it] }),
            countryCode = d.countryCode,
            distanceM = distanceM?.let { round1(it) },
            primaryPhoto = primary?.let { photo(it) },
            isHiddenGem = d.isHiddenGem,
            crowd = if (withCrowd) crowd(d) else null,
        )
    }

    fun summaryById(id: String): DestinationSummary? = ctx.catalog.byId[id]?.let { summary(it) }

    fun provenance(d: DestinationRow): Attribution = Attribution(
        sourceName = d.provenanceSourceName,
        licenseName = d.provenanceLicenseName,
        licenseUrl = d.provenanceLicenseUrl,
        text = d.provenanceText,
        sourceUrl = d.provenanceSourceUrl,
    )

    fun preferences(row: PreferencesRow): Preferences =
        Preferences(row.travelTheme, row.appearance, row.locale, row.distanceUnit, row.updatedAt.iso())

    fun ensurePreferences(userId: String): PreferencesRow = ctx.dao.preferences(userId)
        ?: PreferencesRow(userId, null, "system", null, "km", ctx.now()).also { ctx.dao.upsertPreferences(it) }

    fun me(userId: String): Me {
        val user = ctx.dao.user(userId) ?: throw com.rova.core.demo.backend.http.ApiException.notFound("user")
        val consents = ctx.dao.consents(userId).associateBy { it.purpose }
        return Me(
            id = user.id,
            displayName = user.displayName,
            email = user.email,
            setupRequired = user.displayName == null,
            onboardingCompletedAt = user.onboardingCompletedAt?.iso(),
            createdAt = user.createdAt.iso(),
            roles = emptyList(),
            isCreator = ctx.dao.creatorForUser(userId)?.status == "active",
            preferences = preferences(ensurePreferences(userId)),
            consents = CONSENT_PURPOSES.map { p ->
                val c = consents[p]
                Consent(purpose = p, granted = c?.granted ?: false, policyVersion = c?.policyVersion, updatedAt = c?.updatedAt?.iso())
            },
        )
    }

    fun hasConsent(userId: String, purpose: String): Boolean = ctx.dao.consents(userId).any { it.purpose == purpose && it.granted }

    companion object {
        val CONSENT_PURPOSES = listOf("location_contribution", "community_sharing", "crowd_alerts", "push_notifications")
    }
}
