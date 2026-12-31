package com.rova.feature.search

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.SearchRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.model.Area
import com.rova.core.model.Attribution
import com.rova.core.model.SearchResult
import com.rova.core.model.SearchType
import com.rova.core.navigation.DestinationRoute
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.SearchPurpose
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class SearchResults(
    val items: List<SearchResult>,
    val nextCursor: String?,
    val loadingMore: Boolean = false,
    val loadMoreFailed: Boolean = false,
    /** Data sources of the loaded pages (contract 0.6.0 `attributions`), for the list credit. */
    val attributions: List<Attribution> = emptyList(),
)

data class SearchUiState(
    val purpose: String,
    val query: String = "",
    /** Null while idle (query shorter than [SearchViewModel.MIN_QUERY]). */
    val results: UiState<SearchResults>? = null,
)

sealed interface SearchEvent {
    data class Navigate(val route: RovaRoute) : SearchEvent
    data object Back : SearchEvent
}

/**
 * Debounced search (about 300 ms). A new query cancels the in-flight request and any page load.
 * Never requests GPS: `near` is always null.
 */
@OptIn(FlowPreview::class)
@HiltViewModel
class SearchViewModel @Inject constructor(
    private val savedStateHandle: SavedStateHandle,
    private val search: SearchRepository,
    private val preferences: UserPreferencesRepository,
) : ViewModel() {

    private val purpose: String = savedStateHandle.get<String>("purpose")
        ?.takeIf { it == SearchPurpose.AREA || it == SearchPurpose.DESTINATION } ?: SearchPurpose.DESTINATION
    private val query = MutableStateFlow(savedStateHandle.get<String>(KEY_QUERY).orEmpty())
    private val _state = MutableStateFlow(SearchUiState(purpose = purpose, query = query.value))
    val state: StateFlow<SearchUiState> = _state.asStateFlow()

    private val events = Channel<SearchEvent>(Channel.BUFFERED)
    val navigation: Flow<SearchEvent> = events.receiveAsFlow()

    private var pageJob: Job? = null
    private val type = if (purpose == SearchPurpose.AREA) SearchType.PLACE else SearchType.DESTINATION

    init {
        viewModelScope.launch {
            query.debounce(DEBOUNCE_MS).map { it.trim() }.distinctUntilChanged().collectLatest { q ->
                pageJob?.cancel()
                if (q.length < MIN_QUERY) {
                    _state.update { it.copy(results = null) }
                    return@collectLatest
                }
                _state.update { it.copy(results = UiState.Loading) }
                val result = search.search(query = q, near = null, cursor = null, type = type)
                _state.update {
                    it.copy(
                        results = when (result) {
                            is DataResult.Success ->
                                if (result.data.items.isEmpty()) UiState.Empty
                                else UiState.Content(SearchResults(result.data.items, result.data.nextCursor, attributions = result.data.attributions))
                            is DataResult.Failure -> result.error.toUiState()
                        },
                    )
                }
            }
        }
    }

    fun onQueryChange(value: String) {
        val bounded = value.take(MAX_QUERY)
        savedStateHandle[KEY_QUERY] = bounded
        _state.update { it.copy(query = bounded) }
        query.value = bounded
    }

    fun loadMore() {
        val current = (_state.value.results as? UiState.Content)?.data ?: return
        val cursor = current.nextCursor ?: return
        if (current.loadingMore) return
        val q = query.value.trim()
        _state.update { it.copy(results = UiState.Content(current.copy(loadingMore = true, loadMoreFailed = false))) }
        pageJob = viewModelScope.launch {
            val result = search.search(query = q, near = null, cursor = cursor, type = type)
            if (query.value.trim() != q) return@launch
            _state.update { state ->
                val latest = (state.results as? UiState.Content)?.data ?: return@update state
                state.copy(
                    results = UiState.Content(
                        when (result) {
                            is DataResult.Success -> latest.copy(
                                items = latest.items + result.data.items.filter { new -> latest.items.none { it.id == new.id } },
                                nextCursor = result.data.nextCursor,
                                loadingMore = false,
                                attributions = (latest.attributions + result.data.attributions).distinct(),
                            )
                            is DataResult.Failure -> latest.copy(loadingMore = false, loadMoreFailed = true)
                        },
                    ),
                )
            }
        }
    }

    fun onResultSelected(result: SearchResult) {
        viewModelScope.launch {
            if (purpose == SearchPurpose.AREA) {
                val area = result.toArea() ?: return@launch
                preferences.setManualArea(area)
                events.send(SearchEvent.Back)
            } else {
                events.send(SearchEvent.Navigate(DestinationRoute(result.destination?.id ?: result.id)))
            }
        }
    }

    companion object {
        const val DEBOUNCE_MS = 300L
        const val MIN_QUERY = 2
        const val MAX_QUERY = 100
        private const val KEY_QUERY = "search_query"
    }
}

internal fun SearchResult.toArea(): Area? {
    area?.let { return it }
    val p = place ?: return null
    return Area(id = p.id, name = p.name, parentName = p.adminName, center = location, bounds = null)
}
