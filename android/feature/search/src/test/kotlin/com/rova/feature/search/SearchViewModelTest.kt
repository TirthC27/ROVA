package com.rova.feature.search

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.SearchRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.Attribution
import com.rova.core.model.Coordinates
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.Page
import com.rova.core.model.PlaceRef
import com.rova.core.model.SearchResult
import com.rova.core.model.SearchResultKind
import com.rova.core.model.SearchType
import com.rova.core.model.UserPreferences
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.DestinationRoute
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SearchViewModelTest {
    @get:Rule val main = MainDispatcherRule(StandardTestDispatcher())

    private fun result(id: String, kind: SearchResultKind = SearchResultKind.DESTINATION) = SearchResult(
        kind = kind, id = id, title = id, subtitle = null, location = Coordinates(15.0, 74.0), area = null,
        place = if (kind == SearchResultKind.AREA) PlaceRef(id, "Kushavati", "Goa", "IN", "district") else null,
    )

    private val repo = FakeSearch()
    private val prefs = FakePrefs()
    private fun vm(purpose: String = "destination") =
        SearchViewModel(SavedStateHandle(mapOf("purpose" to purpose)), repo, prefs)

    @Test
    fun `typing is debounced and only the last query is sent`() = runTest(main.testDispatcher) {
        val vm = vm()
        vm.onQueryChange("co")
        advanceTimeBy(100)
        vm.onQueryChange("col")
        advanceTimeBy(100)
        vm.onQueryChange("cola")
        advanceTimeBy(299)
        runCurrent()
        assertEquals(emptyList<String>(), repo.queries)
        advanceTimeBy(2)
        advanceUntilIdle()
        assertEquals(listOf("cola"), repo.queries)
        assertTrue(vm.state.value.results is UiState.Content)
    }

    @Test
    fun `a new query cancels the stale in-flight request`() = runTest(main.testDispatcher) {
        val gate = CompletableDeferred<Unit>()
        repo.gate = gate
        val vm = vm()
        vm.onQueryChange("palolem")
        advanceTimeBy(301)
        runCurrent()
        assertEquals(UiState.Loading, vm.state.value.results)
        repo.gate = null
        vm.onQueryChange("cola")
        advanceUntilIdle()
        assertEquals(1, repo.cancelled)
        val content = vm.state.value.results as UiState.Content
        assertEquals(listOf("cola-1"), content.data.items.map { it.id })
    }

    @Test
    fun `short query is idle and sends nothing, and never sends a location`() = runTest(main.testDispatcher) {
        val vm = vm()
        vm.onQueryChange("c")
        advanceUntilIdle()
        assertNull(vm.state.value.results)
        vm.onQueryChange("cola")
        advanceUntilIdle()
        assertEquals(listOf<Coordinates?>(null), repo.nears)
    }

    @Test
    fun `cursor pagination appends the next page`() = runTest(main.testDispatcher) {
        repo.pages = mapOf(null to ("c1" to listOf("a", "b")), "c1" to (null to listOf("c")))
        val vm = vm()
        vm.onQueryChange("cola")
        advanceUntilIdle()
        vm.loadMore()
        advanceUntilIdle()
        val content = vm.state.value.results as UiState.Content
        assertEquals(listOf("a", "b", "c"), content.data.items.map { it.id })
        assertNull(content.data.nextCursor)
        assertEquals(listOf(null, "c1"), repo.cursors)
    }

    @Test
    fun `server attributions of all loaded pages are kept for the credit`() = runTest(main.testDispatcher) {
        val osm = Attribution("OpenStreetMap", "ODbL 1.0", null, "© OpenStreetMap contributors", null)
        val wikidata = Attribution("Wikidata", "CC0 1.0", null, "Data from Wikidata", null)
        repo.pages = mapOf(null to ("c1" to listOf("a")), "c1" to (null to listOf("b")))
        repo.attributions = mapOf(null to listOf(osm), "c1" to listOf(osm, wikidata))
        val vm = vm()
        vm.onQueryChange("cola")
        advanceUntilIdle()
        assertEquals(listOf(osm), (vm.state.value.results as UiState.Content).data.attributions)
        vm.loadMore()
        advanceUntilIdle()
        assertEquals(listOf(osm, wikidata), (vm.state.value.results as UiState.Content).data.attributions)
    }

    @Test
    fun `empty and offline results map to states`() = runTest(main.testDispatcher) {
        repo.pages = mapOf(null to (null to emptyList()))
        val vm = vm()
        vm.onQueryChange("zzz")
        advanceUntilIdle()
        assertEquals(UiState.Empty, vm.state.value.results)
        repo.failure = RovaError.Offline
        vm.onQueryChange("zzzz")
        advanceUntilIdle()
        assertTrue(vm.state.value.results is UiState.Offline)
    }

    @Test
    fun `destination purpose opens the destination`() = runTest(main.testDispatcher) {
        val vm = vm("destination")
        vm.onResultSelected(result("d9"))
        advanceUntilIdle()
        assertEquals(SearchEvent.Navigate(DestinationRoute("d9")), vm.navigation.first())
        assertEquals(SearchType.DESTINATION, repo.lastType ?: SearchType.DESTINATION)
    }

    @Test
    fun `area purpose sets the manual area and goes back`() = runTest(main.testDispatcher) {
        val vm = vm("area")
        vm.onQueryChange("kush")
        advanceUntilIdle()
        assertEquals(SearchType.PLACE, repo.lastType)
        vm.onResultSelected(result("p1", SearchResultKind.AREA))
        advanceUntilIdle()
        assertEquals("p1", prefs.manualArea?.id)
        assertEquals("Kushavati", prefs.manualArea?.name)
        assertEquals(SearchEvent.Back, vm.navigation.first())
    }

    private class FakeSearch : SearchRepository {
        val queries = mutableListOf<String>()
        val cursors = mutableListOf<String?>()
        val nears = mutableListOf<Coordinates?>()
        var lastType: SearchType? = null
        var gate: CompletableDeferred<Unit>? = null
        var cancelled = 0
        var failure: RovaError? = null
        var pages: Map<String?, Pair<String?, List<String>>>? = null
        var attributions: Map<String?, List<Attribution>> = emptyMap()

        override suspend fun search(query: String, near: Coordinates?, cursor: String?, type: SearchType): DataResult<Page<SearchResult>> {
            queries += query
            cursors += cursor
            nears += near
            lastType = type
            gate?.let {
                try {
                    it.await()
                } catch (e: kotlinx.coroutines.CancellationException) {
                    cancelled++
                    throw e
                }
            }
            failure?.let { return DataResult.Failure(it) }
            val page = pages?.get(cursor)
            val ids = page?.second ?: listOf("$query-1")
            return DataResult.Success(
                Page(ids.map { id -> SearchResult(SearchResultKind.DESTINATION, id, id, null, null, null) }, page?.first, attributions[cursor].orEmpty()),
            )
        }
    }
}

private class FakePrefs : UserPreferencesRepository {
    var manualArea: Area? = null
    override val preferences: Flow<UserPreferences> = emptyFlow()
    override val onboarding: Flow<OnboardingProgress> = emptyFlow()
    override val areaSelection: Flow<AreaSelection> = emptyFlow()
    override suspend fun setVisualTheme(theme: VisualTheme) = Unit
    override suspend fun setAppearance(appearance: Appearance) = Unit
    override suspend fun setCrowdContributionConsent(granted: Boolean) = Unit
    override suspend fun setManualArea(area: Area?) {
        manualArea = area
    }
    override suspend fun markIntroCompleted() = Unit
    override suspend fun markNameConfirmed() = Unit
    override suspend fun markThemeChosen() = Unit
    override suspend fun markPermissionsExplained() = Unit
    override suspend fun resetIntro() = Unit
    override suspend fun clearAll() = Unit
}
