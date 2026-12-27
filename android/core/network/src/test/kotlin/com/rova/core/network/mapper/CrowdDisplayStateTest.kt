package com.rova.core.network.mapper

import com.rova.core.model.CrowdDisplayState
import com.rova.core.model.CrowdLevel
import com.rova.core.model.creditsBestTime
import com.rova.core.model.displayState
import com.rova.core.network.dto.CrowdBasisDto
import com.rova.core.network.dto.CrowdConditionDto
import com.rova.core.network.dto.CrowdLevelDto
import com.rova.core.network.dto.CrowdSourceDto
import com.rova.core.network.dto.CrowdStatusDto
import com.rova.core.network.dto.TypicalNowDto
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

class CrowdDisplayStateTest {
    private val now = Instant.parse("2026-12-26T10:30:00Z")
    private val later = now.plusSeconds(1800)

    private fun dto(status: CrowdStatusDto = CrowdStatusDto.UNAVAILABLE, reason: String? = null, typical: TypicalNowDto? = null) =
        CrowdConditionDto(
            destinationId = "d1", status = status, level = null, basis = null, estimatedVisitors = null,
            confidence = null, reason = reason, asOf = null, validUntil = "2026-12-26T11:00:00Z",
            source = CrowdSourceDto.BESTTIME, typical = typical,
        )

    private val usual = TypicalNowDto(
        level = CrowdLevelDto.LOW, relativeBusyness = 20, hourStart = "2026-12-26T10:00:00Z",
        validUntil = "2026-12-26T11:00:00Z", retrievedAt = "2026-12-20T00:00:00Z",
    )

    @Test
    fun `provider live is kept, credited and expires`() {
        val live = dto(CrowdStatusDto.ESTIMATED).copy(level = CrowdLevelDto.HIGH, basis = CrowdBasisDto.PROVIDER_LIVE).toDomain()
        assertEquals(CrowdDisplayState.Live(CrowdLevel.HIGH), live.displayState(now))
        assertTrue(live.creditsBestTime(now))
        assertEquals(CrowdDisplayState.Unavailable, live.displayState(later))
        assertFalse(live.creditsBestTime(later))
    }

    @Test
    fun `typical is never a current level and ends with its hour`() {
        val state = dto(reason = "provider_outage", typical = usual).toDomain().displayState(now)
        assertEquals(CrowdDisplayState.Typical(CrowdLevel.LOW, liveTemporarilyUnavailable = true), state)
        assertNull(state.currentLevel)
        assertEquals(CrowdDisplayState.Unavailable, dto(typical = usual).toDomain().displayState(later))
    }

    @Test
    fun `closed and temporary states expire to unavailable`() {
        val expected = mapOf(
            "closed" to CrowdDisplayState.Closed,
            "typically_closed" to CrowdDisplayState.TypicallyClosed,
            "budget_limited" to CrowdDisplayState.TemporarilyUnavailable,
            "no_recent_data" to CrowdDisplayState.Unavailable,
        )
        expected.forEach { (reason, state) ->
            val condition = dto(reason = reason).toDomain()
            assertEquals(reason, state, condition.displayState(now))
            assertEquals(reason, CrowdDisplayState.Unavailable, condition.displayState(later))
        }
    }
}
