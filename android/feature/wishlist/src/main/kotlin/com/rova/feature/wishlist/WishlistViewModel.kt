package com.rova.feature.wishlist

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.model.WishlistItem
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

enum class WishlistSyncStatus { IDLE, SYNCING, OFFLINE, SESSION_EXPIRED, FAILED }

data class WishlistUiState(
    /** Null until Room emits the first time. */
    val items: List<WishlistItem>? = null,
    val query: String = "",
    val sync: WishlistSyncStatus = WishlistSyncStatus.IDLE,
    /** Last removed entry, offered for undo until the snackbar closes. */
    val lastRemoved: WishlistItem? = null,
    /** A remove or undo could not be queued (for example, signed out). */
    val actionFailed: Boolean = false,
) {
    val loading: Boolean get() = items == null
    val visible: List<WishlistItem>
        get() {
            val all = items.orEmpty()
            val q = query.trim()
            if (q.isEmpty()) return all
            return all.filter { item ->
                item.destination.name.contains(q, ignoreCase = true) ||
                    item.destination.regionName?.contains(q, ignoreCase = true) == true
            }
        }
}

/**
 * INV-PRF-04 Wishlist. Reads the Room copy through [WishlistRepository.observeWishlist], so the
 * grid works offline; [WishlistRepository.sync] runs best effort. Removal is optimistic in the
 * repository (pending-sync rows are queued) and Undo re-adds with the idempotent PUT.
 */
@HiltViewModel
class WishlistViewModel @Inject constructor(
    private val wishlist: WishlistRepository,
    private val savedState: SavedStateHandle,
) : ViewModel() {
    private val _state = MutableStateFlow(WishlistUiState(query = savedState.get<String>(KEY_QUERY).orEmpty()))
    val state: StateFlow<WishlistUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            wishlist.observeWishlist().collect { items -> _state.update { it.copy(items = items) } }
        }
        sync()
    }

    fun sync() {
        if (_state.value.sync == WishlistSyncStatus.SYNCING) return
        _state.update { it.copy(sync = WishlistSyncStatus.SYNCING) }
        viewModelScope.launch {
            val status = when (val result = wishlist.sync()) {
                is DataResult.Success -> WishlistSyncStatus.IDLE
                is DataResult.Failure -> when (result.error) {
                    RovaError.Offline -> WishlistSyncStatus.OFFLINE
                    RovaError.SessionExpired -> WishlistSyncStatus.SESSION_EXPIRED
                    else -> WishlistSyncStatus.FAILED
                }
            }
            _state.update { it.copy(sync = status) }
        }
    }

    fun onQueryChange(query: String) {
        savedState[KEY_QUERY] = query
        _state.update { it.copy(query = query) }
    }

    fun remove(item: WishlistItem) {
        _state.update { it.copy(lastRemoved = item, actionFailed = false) }
        viewModelScope.launch {
            val result = wishlist.remove(item.destination.id)
            if (result is DataResult.Failure && result.error != RovaError.Offline) {
                _state.update { it.copy(lastRemoved = null, actionFailed = true) }
            }
        }
    }

    fun undoRemove() {
        val item = _state.value.lastRemoved ?: return
        _state.update { it.copy(lastRemoved = null) }
        viewModelScope.launch {
            val result = wishlist.add(item.destination.id)
            if (result is DataResult.Failure && result.error != RovaError.Offline) {
                _state.update { it.copy(actionFailed = true) }
            }
        }
    }

    fun onUndoDismissed() {
        _state.update { it.copy(lastRemoved = null) }
    }

    fun onActionFailureShown() {
        _state.update { it.copy(actionFailed = false) }
    }

    internal companion object {
        const val KEY_QUERY = "wishlist_query"
    }
}
