package com.rova.feature.quietnearby

import com.rova.core.model.CrowdBasis
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdLevel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.time.Instant

class CrowdSourceLabelTest {
    private val now: Instant = Instant.parse("2026-12-30T10:00:00Z")

    private fun condition(
        classification: CrowdClassification = CrowdClassification.OBSERVED,
        basis: CrowdBasis? = CrowdBasis.AUTHORIZED_SOURCE,
        level: CrowdLevel = CrowdLevel.HIGH,
        validUntil: Instant? = now.plusSeconds(600),
        asOf: Instant? = now.minusSeconds(60),
    ) = CrowdCondition(classification, level, null, null, asOf, validUntil, basis = basis)

    private fun label(condition: CrowdCondition?) = crowdSourceLabel(condition, expired = false)

    @Test
    fun `source labels follow classification and basis and are never live`() {
        assertEquals("Observed", label(condition()))
        // Old but still valid observations stay "Observed", and so does a cached copy.
        assertEquals("Observed", label(condition(asOf = now.minusSeconds(5 * 3600))))
        assertEquals("Observed", label(condition(asOf = null)))
        assertEquals("Estimated", label(condition(CrowdClassification.ESTIMATED, CrowdBasis.ROVA_CONTRIBUTOR_SAMPLE, asOf = now)))
        assertEquals("Typical", label(condition(CrowdClassification.PREDICTED, CrowdBasis.HISTORICAL_MODEL)))
        assertEquals("Typical", label(condition(CrowdClassification.ESTIMATED, CrowdBasis.HISTORICAL_MODEL)))
        assertEquals("Demo", label(condition(CrowdClassification.ESTIMATED, CrowdBasis.SIMULATED)))
        assertEquals("Expired", crowdSourceLabel(condition(), expired = true))
    }

    @Test
    fun `missing or inconsistent evidence has no source`() {
        assertNull(label(null))
        assertNull(label(CrowdCondition.Unavailable))
        assertNull(label(condition(validUntil = null)))
        assertNull(label(condition(basis = null)))
        assertNull(label(condition(basis = CrowdBasis.ROVA_CONTRIBUTOR_SAMPLE)))
        assertNull(crowdSourceLabel(CrowdCondition.Unavailable.copy(validUntil = now.minusSeconds(1)), expired = true))
    }

    @Test
    fun `meter draws a level only until valid_until`() {
        assertEquals(segmentCount(CrowdLevel.HIGH), crowdMeterCount(condition(), expired = false, now))
        assertEquals(0, crowdMeterCount(condition(validUntil = null), expired = false, now))
        assertEquals(0, crowdMeterCount(condition(), expired = false, now.plusSeconds(601)))
        assertEquals(0, crowdMeterCount(condition(), expired = true, now))
        assertEquals(0, crowdMeterCount(CrowdCondition.Unavailable, expired = false, now))
        assertEquals(0, crowdMeterCount(null, expired = false, now))
    }

    @Test
    fun `already expired at first composition is never shown as observed`() {
        val condition = condition(validUntil = now.minusSeconds(1))
        // The rule reading() applies before its timer has fired.
        val expiredNow = false || condition.validUntil?.let { now.isAfter(it) } == true
        assertEquals(0, crowdMeterCount(condition, expiredNow, now))
        assertEquals("Expired", crowdSourceLabel(condition, expiredNow))
    }
}
