package com.rova.core.ui

import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class UiStateMappingTest {

    @Test
    fun `failures map to the matching honest state`() {
        assertEquals(UiState.Offline<Nothing>(), RovaError.Offline.toUiState())
        assertEquals(UiState.SessionExpired, RovaError.SessionExpired.toUiState())
        assertEquals(UiState.NotConfigured("api"), RovaError.NotConfigured("api").toUiState())
        assertEquals(UiState.Error(RovaError.NotFound), RovaError.NotFound.toUiState())
    }

    @Test
    fun `only transient failures offer a retry`() {
        assertTrue(RovaError.Offline.isRetryable())
        assertTrue(RovaError.Server(503, null, null, null).isRetryable())
        assertTrue(RovaError.RateLimited(5).isRetryable())
        assertFalse(RovaError.NotFound.isRetryable())
        assertFalse(RovaError.Forbidden("plus_required", null).isRetryable())
        assertFalse(RovaError.SessionExpired.isRetryable())
    }
}
