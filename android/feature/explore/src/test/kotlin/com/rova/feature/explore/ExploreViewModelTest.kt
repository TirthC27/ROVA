package com.rova.feature.explore

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.ExploreRepository
import com.rova.core.data.repository.HiddenGemsRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.entitlements.PlusGate
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationProvider
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.Attribution
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdCondition
import com.rova.core.model.DestinationSummary
import com.rova.core.model.Entitlements
import com.rova.core.model.ExploreFeed
import com.rova.core.model.ExploreSection
import com.rova.core.model.ExploreSectionKey
import com.rova.core.model.HiddenGem
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.Page
import com.rova.core.model.PlaceRef
import com.rova.core.model.PlusFeature
import com.rova.core.model.RankingBasis
import com.rova.core.model.SectionAvailability
import com.rova.core.model.SectionAvailabilityStatus
import com.rova.core.model.UserPreferences
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.HiddenGemsRoute
import com.rova.core.navigation.PlusUpgradeRoute
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.util.Optional

class ExploreViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private val palolem = Coordinates(15.0100, 73.9230)
    private val summary = DestinationSummary(
        id = "d1", name = "Cola Beach", regionName = null, location = null, coverPhoto = null,
        crowd = CrowdCondition.Unavailable, distanceMeters = null, travelMinutes = null,
    )
    private fun feed(items: List<DestinationSummary> = listOf(summary)) = ExploreFeed(
        area = null, featured = null, nearbyFavourites = emptyList(), discovery = emptyList(),
        localAwarenessPreview = emptyList(), communityFootprintsPreview = null,
        place = PlaceRef("p1", "Kushavati", null, "IN", "district"),
        sections = listOf(
            ExploreSection(ExploreSectionKey.NEARBY_FAVOURITES, "Nearby favourites", RankingBasis.DISTANCE,
                SectionAvailability(SectionAvailabilityStatus.AVAILABLE, null), items),
            ExploreSection(ExploreSectionKey.DISCOVER, "Discover", RankingBasis.DISTANCE,
                SectionAvailability(SectionAvailabilityStatus.UNAVAILABLE, "location_not_provided"), emptyList()),
        ),
    )

    private val explore = FakeExplore()
    private val gems = FakeGems()
    private val prefs = FakePrefs()
    private val location = FakeLocation()
    private val gate = FakeGate()

    private fun vm() = ExploreViewModel(explore, gems, prefs, location, gate, Optional.empty())

    @Test
    fun `no area and no device location asks for an area and never calls explore`() = runTest {
        location.fix = LocationFix.PermissionMissing
        val vm = vm()
        assertTrue(vm.state.value.areaRequired)
        assertEquals(emptyList<AreaSelection>(), explore.requests)
    }

    @Test
    fun `no saved area uses the device fix when available`() = runTest {
        location.fix = LocationFix.Available(palolem, 10f, 0)
        explore.result = DataResult.Success(feed())
        val vm = vm()
        assertEquals(AreaSelection.DeviceLocation(palolem, 10f), explore.requests.single())
        val content = vm.state.value.feed as UiState.Content
        assertEquals("Kushavati", content.data.placeName)
        // Sections without items are hidden, never faked.
        assertEquals(listOf(ExploreSectionKey.NEARBY_FAVOURITES), content.data.sections.map { it.key })
    }

    @Test
    fun `manual area is used without asking for location`() = runTest {
        prefs.area.value = AreaSelection.Manual(Area("p1", "Kushavati", null, null, null))
        explore.result = DataResult.Success(feed())
        vm()
        assertEquals(0, location.calls)
        assertTrue(explore.requests.single() is AreaSelection.Manual)
    }

    @Test
    fun `location_required validation shows the area picker`() = runTest {
        prefs.area.value = AreaSelection.Manual(Area("p1", "X", null, null, null))
        explore.result = DataResult.Failure(RovaError.Validation(null, code = "location_required"))
        assertTrue(vm().state.value.areaRequired)
    }

    @Test
    fun `offline after content keeps cached data`() = runTest {
        prefs.area.value = AreaSelection.Manual(Area("p1", "X", null, null, null))
        explore.result = DataResult.Success(feed())
        val vm = vm()
        explore.result = DataResult.Failure(RovaError.Offline)
        vm.refresh()
        val offline = vm.state.value.feed as UiState.Offline
        assertEquals("Kushavati", offline.cached?.placeName)
        assertEquals(false, vm.state.value.isRefreshing)
    }

    @Test
    fun `offline without cache and server errors map to state views`() = runTest {
        prefs.area.value = AreaSelection.Manual(Area("p1", "X", null, null, null))
        explore.result = DataResult.Failure(RovaError.Offline)
        assertEquals(UiState.Offline<ExploreHome>(), vm().state.value.feed)
        explore.result = DataResult.Failure(RovaError.NotConfigured("api"))
        assertEquals(UiState.NotConfigured("api"), vm().state.value.feed)
        explore.result = DataResult.Failure(RovaError.Server(500, null, null, null))
        assertTrue(vm().state.value.feed is UiState.Error)
    }

    @Test
    fun `plus users get the featured gem and open Hidden Gems`() = runTest {
        prefs.area.value = AreaSelection.Manual(Area("p1", "X", null, null, null))
        explore.result = DataResult.Success(feed())
        gate.access.value = FeatureAccess.Granted
        gems.result = DataResult.Success(Page(listOf(HiddenGem("d1", summary, null, null)), null))
        val vm = vm()
        assertEquals("Cola Beach", vm.state.value.featured?.name)
        assertEquals(HiddenGemsRoute, vm.heroTarget())
        assertEquals("no server attributions: the screen keeps the static OSM credit", emptyList<Attribution>(), vm.state.value.featuredAttributions)
    }

    @Test
    fun `the featured gem carries the server attributions of its page`() = runTest {
        prefs.area.value = AreaSelection.Manual(Area("p1", "X", null, null, null))
        explore.result = DataResult.Success(feed())
        gate.access.value = FeatureAccess.Granted
        val osm = Attribution("OpenStreetMap", "ODbL 1.0", null, "© OpenStreetMap contributors", null)
        gems.result = DataResult.Success(Page(listOf(HiddenGem("d1", summary, null, null)), null, attributions = listOf(osm)))
        val vm = vm()
        assertEquals(listOf(osm), vm.state.value.featuredAttributions)
        gate.access.value = FeatureAccess.Locked
        assertNull(vm.state.value.featured)
        assertEquals(emptyList<Attribution>(), vm.state.value.featuredAttributions)
    }

    @Test
    fun `free and signed-out users see a blank teaser and the Plus popup`() = runTest {
        prefs.area.value = AreaSelection.Manual(Area("p1", "X", null, null, null))
        explore.result = DataResult.Success(feed())
        gate.access.value = FeatureAccess.Locked
        val vm = vm()
        assertNull(vm.state.value.featured)
        assertEquals(0, gems.calls)
        assertEquals(PlusUpgradeRoute(PlusFeature.HIDDEN_GEMS.name), vm.heroTarget())
        gate.access.value = FeatureAccess.SignInRequired
        assertEquals(PlusUpgradeRoute("HIDDEN_GEMS"), vm.heroTarget())
    }

    @Test
    fun `checking and offline-expired access never show a paywall`() {
        assertNull(ExploreViewModel.heroTarget(HeroAccess.CHECKING))
        assertNull(ExploreViewModel.heroTarget(HeroAccess.OFFLINE_EXPIRED))
        assertNull(ExploreViewModel.heroTarget(HeroAccess.UNKNOWN))
    }

    private class FakeExplore : ExploreRepository {
        var result: DataResult<ExploreFeed> = DataResult.Failure(RovaError.NotFound)
        val requests = mutableListOf<AreaSelection>()
        override suspend fun explore(area: AreaSelection): DataResult<ExploreFeed> {
            requests += area
            return result
        }
    }

    private class FakeGems : HiddenGemsRepository {
        var result: DataResult<Page<HiddenGem>> = DataResult.Failure(RovaError.NotFound)
        var calls = 0
        override suspend fun hiddenGems(area: AreaSelection, cursor: String?): DataResult<Page<HiddenGem>> {
            calls++
            return result
        }
        override suspend fun hiddenGem(id: String): DataResult<HiddenGem> = DataResult.Failure(RovaError.NotFound)
    }

    private class FakeLocation : LocationProvider {
        var fix: LocationFix = LocationFix.Unavailable
        var calls = 0
        override suspend fun currentLocation(timeoutMillis: Long): LocationFix {
            calls++
            return fix
        }
        override fun locationUpdates(intervalMillis: Long): Flow<LocationFix> = emptyFlow()
    }

    private class FakeGate : PlusGate {
        val access = MutableStateFlow<FeatureAccess>(FeatureAccess.Locked)
        override val entitlements: StateFlow<Entitlements?> = MutableStateFlow(null)
        override fun access(feature: PlusFeature): Flow<FeatureAccess> = access
        override suspend fun refresh(): DataResult<Entitlements> = DataResult.Failure(RovaError.Offline)
    }
}

internal class FakePrefs : UserPreferencesRepository {
    val area = MutableStateFlow<AreaSelection>(AreaSelection.None)
    var manualArea: Area? = null
    override val preferences: Flow<UserPreferences> = emptyFlow()
    override val onboarding: Flow<OnboardingProgress> = emptyFlow()
    override val areaSelection: Flow<AreaSelection> = area
    override suspend fun setVisualTheme(theme: VisualTheme) = Unit
    override suspend fun setAppearance(appearance: Appearance) = Unit
    override suspend fun setCrowdContributionConsent(granted: Boolean) = Unit
    override suspend fun setManualArea(area: Area?) {
        manualArea = area
        this.area.value = area?.let { AreaSelection.Manual(it) } ?: AreaSelection.None
    }
    override suspend fun markIntroCompleted() = Unit
    override suspend fun markNameConfirmed() = Unit
    override suspend fun markThemeChosen() = Unit
    override suspend fun markPermissionsExplained() = Unit
    override suspend fun resetIntro() = Unit
    override suspend fun clearAll() = Unit
}
