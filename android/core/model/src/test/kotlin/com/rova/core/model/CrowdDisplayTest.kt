package com.rova.core.model

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.time.Instant

class CrowdDisplayTest {
    private val now = Instant.parse("2026-12-18T10:00:00Z")
    private val condition = CrowdCondition(
        classification = CrowdClassification.ESTIMATED,
        level = CrowdLevel.LOW,
        confidence = ConfidenceLevel.MEDIUM,
        occupancyPercent = null,
        asOf = now.minusSeconds(600),
        validUntil = now.plusSeconds(60),
    )

    @Test
    fun currentLevelIsShownBeforeValidUntil() {
        assertEquals(CrowdLevel.LOW, condition.currentLevelAt(now))
    }

    @Test
    fun levelIsStillCurrentExactlyAtValidUntil() {
        assertEquals(CrowdLevel.LOW, condition.currentLevelAt(now.plusSeconds(60)))
    }

    @Test
    fun levelIsNotCurrentOneSecondAfterValidUntil() {
        assertNull(condition.currentLevelAt(now.plusSeconds(61)))
    }

    @Test
    fun nullValidUntilIsNeverCurrent() {
        assertNull(condition.copy(validUntil = null).currentLevelAt(now))
    }

    @Test
    fun unusableConditionHasNoCurrentLevel() {
        assertNull(CrowdCondition.Unavailable.copy(level = CrowdLevel.LOW, validUntil = now.plusSeconds(60)).currentLevelAt(now))
        assertNull(CrowdCondition.unavailable("d1", "no_recent_data").currentLevelAt(now))
    }

    @Test
    fun unknownLevelHasNoCurrentLevel() {
        assertNull(condition.copy(level = CrowdLevel.UNKNOWN).currentLevelAt(now))
    }
}
