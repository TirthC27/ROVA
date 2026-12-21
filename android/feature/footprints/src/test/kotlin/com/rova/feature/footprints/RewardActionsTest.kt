package com.rova.feature.footprints

import com.rova.core.network.dto.RewardDto
import org.junit.Assert.assertEquals
import org.junit.Test

class RewardActionsTest {
    @Test fun actionsRespectInventoryBalanceAndPendingRequests() {
        val reward = RewardDto("bag", "ROVA Travel Bag", 5000, "", true)
        assertEquals("View reward", reward.action(4999, false))
        assertEquals("Redeem", reward.action(5000, false))
        assertEquals("Processing", reward.action(5000, true))
        assertEquals("Unavailable", reward.copy(available = false).action(9000, false))
    }
}
