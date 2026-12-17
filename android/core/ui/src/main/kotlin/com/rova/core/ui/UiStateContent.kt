package com.rova.core.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaStatusBanner
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.model.Freshness
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/**
 * Standard rendering of [UiState] so every screen uses the same honest wording.
 *
 * - [content] is shown for `Content` (with a stale banner when the server validity has passed)
 *   and for `Offline` with cached data (with an offline banner).
 * - Every other state renders [RovaStateView]. Actions are shown only when a handler exists.
 */
@Composable
fun <T> UiStateContent(
    state: UiState<T>,
    modifier: Modifier = Modifier,
    onRetry: (() -> Unit)? = null,
    onSignIn: (() -> Unit)? = null,
    onOpenSettings: (() -> Unit)? = null,
    emptyTitle: String? = null,
    emptyMessage: String? = null,
    content: @Composable (data: T) -> Unit,
) {
    when (state) {
        UiState.Loading -> RovaStateView(StateViewKind.LOADING, modifier)
        is UiState.Content -> Column(modifier) {
            if (state.isStale) {
                RovaStatusBanner(text = staleText(state.freshness), kind = StateViewKind.STALE)
            }
            content(state.data)
        }
        UiState.Empty -> RovaStateView(StateViewKind.EMPTY, modifier, title = emptyTitle, message = emptyMessage)
        is UiState.Offline -> {
            val cached = state.cached
            if (cached != null) {
                Column(modifier) {
                    RovaStatusBanner(text = offlineText(state.freshness), kind = StateViewKind.OFFLINE)
                    content(cached)
                }
            } else {
                RovaStateView(
                    StateViewKind.OFFLINE,
                    modifier,
                    actionLabel = onRetry?.let { stringResource(R.string.rova_ui_retry) },
                    onAction = onRetry,
                )
            }
        }
        is UiState.PermissionDenied -> RovaStateView(
            StateViewKind.PERMISSION_DENIED,
            modifier,
            message = stringResource(if (state.permanently) R.string.rova_ui_permission_settings else R.string.rova_ui_permission_denied),
            actionLabel = onOpenSettings?.let { stringResource(R.string.rova_ui_open_settings) },
            onAction = onOpenSettings,
        )
        UiState.SessionExpired -> RovaStateView(
            StateViewKind.SESSION_EXPIRED,
            modifier,
            actionLabel = onSignIn?.let { stringResource(R.string.rova_ui_sign_in) },
            onAction = onSignIn,
        )
        is UiState.NotConfigured -> RovaStateView(StateViewKind.NOT_CONFIGURED, modifier)
        is UiState.Error -> RovaStateView(
            StateViewKind.ERROR,
            modifier,
            message = errorMessage(state.error),
            actionLabel = onRetry?.takeIf { state.error.isRetryable() }?.let { stringResource(R.string.rova_ui_retry) },
            onAction = onRetry?.takeIf { state.error.isRetryable() },
        )
    }
}

/** Maps a repository failure to the matching non-content [UiState]. */
fun RovaError.toUiState(): UiState<Nothing> = when (this) {
    RovaError.Offline -> UiState.Offline()
    RovaError.SessionExpired -> UiState.SessionExpired
    is RovaError.NotConfigured -> UiState.NotConfigured(what)
    else -> UiState.Error(this)
}

fun RovaError.isRetryable(): Boolean = when (this) {
    RovaError.Offline, is RovaError.RateLimited, is RovaError.Server, is RovaError.Unknown -> true
    else -> false
}

@Composable
private fun errorMessage(error: RovaError): String = when (error) {
    RovaError.NotFound -> stringResource(R.string.rova_ui_not_found)
    is RovaError.Forbidden -> stringResource(R.string.rova_ui_forbidden)
    is RovaError.RateLimited -> stringResource(R.string.rova_ui_rate_limited)
    is RovaError.Validation -> error.message ?: stringResource(R.string.rova_ui_error_generic)
    else -> stringResource(R.string.rova_ui_error_generic)
}

private val timeFormatter: DateTimeFormatter =
    DateTimeFormatter.ofLocalizedDateTime(FormatStyle.SHORT).withZone(ZoneId.systemDefault())

@Composable
private fun staleText(freshness: Freshness): String =
    freshness.asOf?.let { stringResource(R.string.rova_ui_stale_as_of, timeFormatter.format(it)) }
        ?: stringResource(R.string.rova_ui_stale)

@Composable
private fun offlineText(freshness: Freshness): String =
    freshness.asOf?.let { stringResource(R.string.rova_ui_offline_as_of, timeFormatter.format(it)) }
        ?: stringResource(R.string.rova_ui_offline_cached)
