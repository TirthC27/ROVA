package com.rova.feature.notifications

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.NotificationRepository
import com.rova.core.model.AppNotification
import com.rova.core.navigation.DeepLinks
import com.rova.core.navigation.RovaRoute
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import javax.inject.Inject

enum class InboxMessage { LINK_UNAVAILABLE, MARK_ALL_FAILED, LOAD_MORE_FAILED, OFFLINE }

data class NotificationsUiState(
    val inbox: UiState<List<AppNotification>> = UiState.Loading,
    val nextCursor: String? = null,
    val loadingMore: Boolean = false,
    val markingAll: Boolean = false,
    val message: InboxMessage? = null,
    /** One-shot navigation to a validated deep-link target. */
    val destination: RovaRoute? = null,
) {
    val items: List<AppNotification>
        get() = when (val s = inbox) {
            is UiState.Content -> s.data
            is UiState.Offline -> s.cached.orEmpty()
            else -> emptyList()
        }
    val hasUnread: Boolean get() = items.any { !it.isRead }
    val canLoadMore: Boolean get() = nextCursor != null && !loadingMore
}

/**
 * INV-PRF-05 Notifications inbox (`GET /notifications`, cursor paging). The inbox works without
 * push (push is skipped in the demo). A tap marks the item read, then opens the deep link only
 * when [DeepLinks.parse] accepts it; otherwise the user stays on the inbox.
 */
@HiltViewModel
class NotificationsViewModel @Inject constructor(
    private val notifications: NotificationRepository,
) : ViewModel() {
    private val _state = MutableStateFlow(NotificationsUiState())
    val state: StateFlow<NotificationsUiState> = _state.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            if (_state.value.items.isEmpty()) _state.update { it.copy(inbox = UiState.Loading) }
            when (val result = notifications.inbox(cursor = null)) {
                is DataResult.Success -> _state.update {
                    it.copy(inbox = contentOf(result.data.items), nextCursor = result.data.nextCursor)
                }
                is DataResult.Failure -> _state.update { current ->
                    val cached = current.items
                    when {
                        result.error == RovaError.SessionExpired -> current.copy(inbox = UiState.SessionExpired)
                        result.error == RovaError.Offline -> current.copy(inbox = UiState.Offline(cached.ifEmpty { null }))
                        cached.isNotEmpty() -> current
                        else -> current.copy(inbox = result.error.toUiState())
                    }
                }
            }
        }
    }

    fun loadMore() {
        val cursor = _state.value.nextCursor ?: return
        if (_state.value.loadingMore) return
        _state.update { it.copy(loadingMore = true) }
        viewModelScope.launch {
            when (val result = notifications.inbox(cursor = cursor)) {
                is DataResult.Success -> _state.update { current ->
                    val known = current.items.map { it.id }.toSet()
                    val merged = current.items + result.data.items.filterNot { it.id in known }
                    current.copy(inbox = contentOf(merged), nextCursor = result.data.nextCursor, loadingMore = false)
                }
                is DataResult.Failure -> _state.update { it.copy(loadingMore = false, message = InboxMessage.LOAD_MORE_FAILED) }
            }
        }
    }

    fun markAllRead() {
        if (_state.value.markingAll || !_state.value.hasUnread) return
        _state.update { it.copy(markingAll = true) }
        viewModelScope.launch {
            when (val result = notifications.markAllRead()) {
                is DataResult.Success -> _state.update { current ->
                    val now = Instant.now()
                    current.copy(inbox = contentOf(current.items.map { if (it.isRead) it else it.copy(readAt = now) }), markingAll = false)
                }
                is DataResult.Failure -> _state.update {
                    it.copy(
                        markingAll = false,
                        message = if (result.error == RovaError.Offline) InboxMessage.OFFLINE else InboxMessage.MARK_ALL_FAILED,
                    )
                }
            }
        }
    }

    fun open(notification: AppNotification) {
        viewModelScope.launch {
            if (!notification.isRead) {
                val result = notifications.markRead(notification.id)
                if (result is DataResult.Success) {
                    _state.update { current ->
                        val now = Instant.now()
                        current.copy(inbox = contentOf(current.items.map { if (it.id == notification.id) it.copy(readAt = now) else it }))
                    }
                }
            }
            val route = DeepLinks.parse(notification.deepLink)
            _state.update {
                if (route != null) it.copy(destination = route) else it.copy(message = InboxMessage.LINK_UNAVAILABLE)
            }
        }
    }

    fun onNavigated() {
        _state.update { it.copy(destination = null) }
    }

    fun onMessageShown() {
        _state.update { it.copy(message = null) }
    }

    private fun contentOf(items: List<AppNotification>): UiState<List<AppNotification>> =
        if (items.isEmpty()) UiState.Empty else UiState.Content(items)
}

enum class InboxSection { TODAY, EARLIER }

/** Groups by the local date of `created_at`, newest first (INV-PRF-05 "TODAY" / "EARLIER"). */
internal fun sectionsOf(
    items: List<AppNotification>,
    today: LocalDate,
    zone: ZoneId,
): List<Pair<InboxSection, List<AppNotification>>> {
    val sorted = items.sortedByDescending { it.createdAt }
    val (todayItems, earlier) = sorted.partition { it.createdAt.atZone(zone).toLocalDate() == today }
    return buildList {
        if (todayItems.isNotEmpty()) add(InboxSection.TODAY to todayItems)
        if (earlier.isNotEmpty()) add(InboxSection.EARLIER to earlier)
    }
}
