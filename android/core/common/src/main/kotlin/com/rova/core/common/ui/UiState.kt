package com.rova.core.common.ui

import com.rova.core.common.result.RovaError
import com.rova.core.model.Freshness

/**
 * Screen state shared by every feature ViewModel. Each journey must handle the variants that
 * apply to it: loading, content, empty, offline, stale, permission denied, expired session,
 * not configured and failure.
 */
sealed interface UiState<out T> {
    data object Loading : UiState<Nothing>

    data class Content<T>(val data: T, val freshness: Freshness = Freshness.Unknown) : UiState<T> {
        val isStale: Boolean get() = freshness.isStale
    }

    data object Empty : UiState<Nothing>

    /** No connectivity. [cached] holds previously stored data when the screen supports it. */
    data class Offline<T>(val cached: T? = null, val freshness: Freshness = Freshness.Unknown) : UiState<T>

    data class PermissionDenied(val permanently: Boolean) : UiState<Nothing>

    data object SessionExpired : UiState<Nothing>

    data class NotConfigured(val what: String) : UiState<Nothing>

    data class Error(val error: RovaError) : UiState<Nothing>
}
