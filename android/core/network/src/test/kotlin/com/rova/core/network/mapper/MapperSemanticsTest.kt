package com.rova.core.network.mapper

import com.rova.core.model.AreaSelection
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdBasis
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdLevel
import com.rova.core.model.FootprintUpdate
import com.rova.core.model.NotificationPreferences
import com.rova.core.model.PlusFeature
import com.rova.core.model.QuietReasonCode
import com.rova.core.model.QuietVerification
import com.rova.core.model.SubscriptionTier
import com.rova.core.network.RovaJson
import com.rova.core.network.dto.ConditionsResponseDto
import com.rova.core.network.dto.CrowdConditionDto
import com.rova.core.network.dto.EntitlementsResponseDto
import com.rova.core.network.dto.FootprintUpdateDto
import com.rova.core.network.dto.MeUpdateDto
import com.rova.core.network.dto.NotificationPrefsUpdateDto
import com.rova.core.network.dto.PreferencesUpdateDto
import com.rova.core.network.dto.QuietAlternativeDto
import com.rova.core.network.dto.WishlistPageDto
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Contract semantics the mappers must keep (CROWD_METHODOLOGY.md, OFFLINE_ENTITLEMENTS.md). */
class MapperSemanticsTest {
    private val json = RovaJson.instance

    private fun crowd(status: String, level: String?, visitors: Int? = null, basis: String? = null): CrowdConditionDto =
        json.decodeFromString(
            CrowdConditionDto.serializer(),
            """{"destination_id":"d1","status":"$status","level":${level?.let { "\"$it\"" }},
               "basis":${basis?.let { "\"$it\"" }},"estimated_visitors":$visitors,"confidence":"medium","reason":null,
               "as_of":"2026-12-17T10:00:00Z","valid_until":"2026-12-17T11:00:00Z"}""",
        )

    @Test
    fun missingCrowdDataIsUnavailableNeverLow() {
        val absent = (null as CrowdConditionDto?).toDomain()
        assertEquals(CrowdClassification.UNAVAILABLE, absent.classification)
        assertEquals(CrowdLevel.UNKNOWN, absent.level)
        assertFalse(absent.isUsable)

        val unavailable = crowd("unavailable", null).toDomain()
        assertEquals(CrowdClassification.UNAVAILABLE, unavailable.classification)
        assertEquals(CrowdLevel.UNKNOWN, unavailable.level)

        val estimatedWithoutLevel = crowd("estimated", null).toDomain()
        assertEquals(CrowdLevel.UNKNOWN, estimatedWithoutLevel.level)
        assertFalse(estimatedWithoutLevel.isUsable)
    }

    @Test
    fun crowdLevelsAreRelativeAndPercentagesAreNeverInvented() {
        val estimated = crowd("estimated", "low", visitors = 120, basis = "rova_contributor_sample").toDomain()
        assertEquals(CrowdClassification.ESTIMATED, estimated.classification)
        assertEquals(CrowdLevel.LOW, estimated.level)
        assertEquals(CrowdBasis.ROVA_CONTRIBUTOR_SAMPLE, estimated.basis)
        assertNull("visitor counts only for observed data", estimated.estimatedVisitors)
        assertNull("the contract has no denominator", estimated.occupancyPercent)

        val observed = crowd("observed", "high", visitors = 850, basis = "authorized_source").toDomain()
        assertEquals(850, observed.estimatedVisitors)
        assertNull(observed.occupancyPercent)
    }

    @Test
    fun conditionsForRequestedIdsWithoutDataAreUnavailable() {
        val response = ConditionsResponseDto(
            items = listOf(crowd("estimated", "moderate")),
            freshness = com.rova.core.network.dto.FreshnessDto("2026-12-17T10:00:00Z", null, null, 60),
        )
        val map = response.toDomain(listOf("d1", "d2"))
        assertEquals(CrowdLevel.MODERATE, map.getValue("d1").level)
        assertEquals(CrowdClassification.UNAVAILABLE, map.getValue("d2").classification)
    }

    @Test
    fun unverifiedAlternativesNeverClaimToBeQuieter() {
        val dto = json.decodeFromString(
            QuietAlternativeDto.serializer(),
            """{"destination_id":"a1","name":"Agonda","category":"beach","location":{"lat":15.04,"lon":73.98},
               "distance_m":2400.0,"distance_from_origin_m":null,
               "crowd":{"destination_id":"a1","status":"unavailable","level":null,"basis":null,"estimated_visitors":null,
                        "confidence":null,"reason":"insufficient_sample","as_of":null,"valid_until":null},
               "verification":"unverified","reasons":[{"code":"less_crowded","text":"Less crowded"},{"code":"nearby","text":"2 km away"}],
               "score":0.4,"primary_photo_url":null}""",
        )
        val alternative = dto.toDomainOrNull()!!
        assertEquals(QuietVerification.UNVERIFIED, alternative.verification)
        assertEquals(listOf(QuietReasonCode.NEARBY), alternative.reasons.map { it.code })
        assertNull(alternative.relativeReductionPercent)
        assertNull(alternative.extraTravelMinutes)
        assertEquals("insufficient_sample", alternative.destination.crowd?.unavailableReason)
    }

    @Test
    fun entitlementsComeOnlyFromTheServerTier() {
        fun response(tier: String) = json.decodeFromString(
            EntitlementsResponseDto.serializer(),
            """{"tier":"$tier","plus_until":null,"features":{"hidden_gems":true,"terrain_3d":true,"crowd_predictions":false},
               "entitlements":[],"offline_proof":"header.payload.sig","offline_valid_until":"2026-12-24T10:00:00Z","simulated":false,
               "as_of":"2026-12-17T10:00:00Z"}""",
        ).toDomain()
        val plus = response("plus")
        assertEquals(SubscriptionTier.PLUS, plus.tier)
        assertEquals(setOf(PlusFeature.HIDDEN_GEMS, PlusFeature.TERRAIN_3D), plus.features)
        assertEquals("header.payload.sig", plus.offlineProof)
        assertFalse("the proof never appears in toString", plus.toString().contains("payload"))

        val unknownTier = response("gold")
        assertEquals(SubscriptionTier.FREE, unknownTier.tier)
        assertTrue(unknownTier.features.isEmpty())
        assertFalse(unknownTier.isPlus)
    }

    @Test
    fun wishlistTombstonesAreKept() {
        val page = json.decodeFromString(
            WishlistPageDto.serializer(),
            """{"items":[{"destination_id":"d9","saved":false,"updated_at":"2026-12-17T10:00:00Z","destination":null}],
               "next_cursor":null,"sync_token":"2026-12-17T10:05:00Z"}""",
        ).toDomain()
        assertFalse(page.changes.single().saved)
        assertNull(page.changes.single().toWishlistItemOrNull())
    }

    @Test
    fun patchRequestsOmitUnsetFieldsAndSendExplicitNulls() {
        assertEquals("{}", json.encodeToString(MeUpdateDto.serializer(), MeUpdateDto()))
        assertEquals("""{"display_name":"Tirth"}""", json.encodeToString(MeUpdateDto.serializer(), displayNameUpdate("Tirth")))
        assertEquals(
            """{"travel_theme":null}""",
            json.encodeToString(PreferencesUpdateDto.serializer(), PreferencesUpdateDto(travelTheme = com.rova.core.network.dto.PatchField.of(null))),
        )
        assertEquals(
            """{"review":null}""",
            json.encodeToString(FootprintUpdateDto.serializer(), FootprintUpdate(clearReview = true).toDto()),
        )
        val prefs = NotificationPreferences(true, true, false, false, true, null, null, "Asia/Kolkata")
        val encoded = json.encodeToString(NotificationPrefsUpdateDto.serializer(), prefs.toUpdateDto())
        assertTrue("full state, explicit nulls: $encoded", encoded.contains("\"quiet_hours_start\":null") && encoded.contains("\"push_enabled\":true"))
    }

    @Test
    fun locationIsNeverAssumedAndDiscoveryCoordinatesAreCoarsened() {
        assertNull(AreaQuery.withPlace(AreaSelection.None))
        assertNull(AreaQuery.pointOnly(AreaSelection.None))
        val query = AreaQuery.withPlace(AreaSelection.DeviceLocation(Coordinates(15.123456, 73.987654), 5f))!!
        assertEquals(15.123, query.lat!!, 0.0)
        assertEquals(73.988, query.lon!!, 0.0)
        assertFalse(query.toString().contains("15.12"))
        assertEquals("73.9,15,74.1,15.2", com.rova.core.model.GeoBounds(15.0, 73.9, 15.2, 74.1).toBboxQuery())
    }
}
