package com.rova.feature.search

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Place
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.SearchResult
import com.rova.core.navigation.SearchPurpose
import com.rova.core.ui.UiStateContent
import com.rova.core.ui.VenueDataCredit

@Composable
fun SearchRouteScreen(
    onNavigate: (SearchEvent) -> Unit,
    viewModel: SearchViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    LaunchedEffect(viewModel) { viewModel.navigation.collect(onNavigate) }
    SearchScreen(
        state = state,
        onQueryChange = viewModel::onQueryChange,
        onSelect = viewModel::onResultSelected,
        onLoadMore = viewModel::loadMore,
        onBack = { onNavigate(SearchEvent.Back) },
    )
}

@Composable
fun SearchScreen(
    state: SearchUiState,
    onQueryChange: (String) -> Unit,
    onSelect: (SearchResult) -> Unit,
    onLoadMore: () -> Unit,
    onBack: () -> Unit,
) {
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(
                title = stringResource(if (state.purpose == SearchPurpose.AREA) R.string.search_title_area else R.string.search_title_destination),
                onBack = onBack,
            )
            OutlinedTextField(
                value = state.query,
                onValueChange = onQueryChange,
                singleLine = true,
                label = { Text(stringResource(R.string.search_field_label)) },
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp),
            )
            val results = state.results
            if (results == null) {
                Text(
                    stringResource(R.string.search_idle_hint),
                    style = RovaTheme.typography.bodySmall,
                    color = RovaTheme.colors.textSecondary,
                    modifier = Modifier.padding(16.dp),
                )
            } else {
                UiStateContent(
                    state = results,
                    emptyTitle = stringResource(R.string.search_no_results),
                    modifier = Modifier.fillMaxSize(),
                ) { data ->
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                        contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
                    ) {
                        items(data.items, key = { "${it.kind}-${it.id}" }) { item ->
                            ResultRow(item, onClick = { onSelect(item) })
                        }
                        if (data.nextCursor != null) {
                            item {
                                if (!data.loadingMore) {
                                    RovaSecondaryButton(
                                        text = stringResource(if (data.loadMoreFailed) R.string.search_retry_more else R.string.search_load_more),
                                        onClick = onLoadMore,
                                        modifier = Modifier.fillMaxWidth(),
                                    )
                                }
                                LaunchedEffect(data.items.size) { if (!data.loadMoreFailed) onLoadMore() }
                            }
                        }
                        // Results list OSM-derived venues and places without a map (B-31).
                        if (data.items.isNotEmpty()) {
                            item(key = "venue-data-credit") { VenueDataCredit(Modifier.fillMaxWidth(), attributions = data.attributions) }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ResultRow(item: SearchResult, onClick: () -> Unit) {
    RovaCard(modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp), onClick = onClick) {
        Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Icon(Icons.Outlined.Place, contentDescription = null, tint = RovaTheme.colors.primary)
            Column {
                Text(item.title, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
                val subtitle = item.subtitle ?: item.place?.adminName
                if (subtitle != null) {
                    Text(subtitle, style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
                }
            }
        }
    }
}
