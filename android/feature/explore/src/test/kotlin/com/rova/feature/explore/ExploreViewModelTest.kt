package com.rova.feature.explore

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.cache.Sourced
import com.rova.core.data.repository.ExploreRepository
import com.rova.core.data.repository.HiddenGemsRepository
import com.rova.core.data.repository.RefreshPolicy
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
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdLevel
import com.rova.core.model.DestinationSummary
import com.rova.core.model.Entitlements
import com.rova.core.model.ExploreFeed
import com.rova.core.model.ExploreSection
import com.rova.core.model.ExploreSectionKey
import com.rova.core.model.Freshness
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
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.FlowCollector
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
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
        vm.onPull()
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

    // ---- Pull-to-refresh lifecycle (C2) ----

    private val manual = AreaSelection.Manual(Area("p1", "X", null, null, null))
    private val t0 = Instant.parse("2026-12-30T10:00:00Z")
    private var clock: Instant = t0

    /** A view model showing network content for the manual area that is due for revalidation at [due]. */
    private fun shown(items: List<DestinationSummary> = listOf(summary), due: Instant = t0.plusSeconds(600)): ExploreViewModel {
        clock = t0
        prefs.area.value = manual
        explore.script = null
        explore.result = DataResult.Success(feed(items))
        explore.revalidateAt = due
        val vm = vm()
        vm.now = { clock }
        // Reload under the test clock so the fetch time and the loop guard use it.
        vm.onPull()
        return vm
    }

    private fun ExploreViewModel.names() = (state.value.feed as UiState.Content).data.sections.single().items.map { it.name }
    private fun ExploreViewModel.offline() = state.value.feed as UiState.Offline<ExploreHome>

    private fun named(name: String) = feed(listOf(summary.copy(name = name)))

    private fun copy(name: String, fetchedAt: Instant, revalidateAt: Instant = fetchedAt) = Sourced(
        DataResult.Success(named(name), Freshness(asOf = fetchedAt, validUntil = revalidateAt)),
        fromCache = true,
        revalidateAt = revalidateAt,
    )

    private fun servedOffline(name: String, fetchedAt: Instant, error: RovaError) = Sourced(
        DataResult.Success(named(name), Freshness(asOf = fetchedAt, validUntil = fetchedAt)),
        fromCache = false,
        revalidateAt = null,
        refreshError = error,
    )

    private fun failure(error: RovaError) = Sourced<ExploreFeed>(DataResult.Failure(error), fromCache = false, revalidateAt = null)

    private fun network(name: String, revalidateAt: Instant) =
        Sourced(DataResult.Success(named(name)), fromCache = false, revalidateAt = revalidateAt)

    private fun script(vararg emissions: Sourced<ExploreFeed>) {
        explore.script = { emissions.forEach { emit(it) } }
    }

    /** The next loads emit [before], then wait for the returned gate. */
    private fun gated(vararg before: Sourced<ExploreFeed>): CompletableDeferred<Sourced<ExploreFeed>> {
        val gate = CompletableDeferred<Sourced<ExploreFeed>>()
        explore.script = {
            before.forEach { emit(it) }
            emit(gate.await())
        }
        return gate
    }

    private val calls get() = explore.requests.size

    @Test
    fun `successful pull keeps content and the indicator until the result`() = runTest {
        val vm = shown()
        val pending = gated()
        vm.onPull()
        assertTrue(vm.state.value.isRefreshing)
        assertEquals(listOf("Cola Beach"), vm.names())
        pending.complete(network("New", t0.plusSeconds(600)))
        assertFalse(vm.state.value.isRefreshing)
        assertEquals(listOf("New"), vm.names())
    }

    @Test
    fun `failed pull clears the indicator for every failure shape`() = runTest {
        val vm = shown()
        var pending = gated()
        vm.onPull()
        pending.complete(servedOffline("Saved copy", t0.minusSeconds(60), RovaError.Server(503, null, null, null)))
        assertFalse(vm.state.value.isRefreshing)
        assertEquals(listOf("Saved copy"), vm.names())

        pending = gated()
        vm.onPull()
        pending.complete(failure(RovaError.Server(500, null, null, null)))
        assertFalse(vm.state.value.isRefreshing)
        assertEquals(listOf("Saved copy"), vm.names())
        assertEquals(t0.minusSeconds(60), vm.state.value.savedAt)

        pending = gated()
        vm.onPull()
        pending.complete(failure(RovaError.Offline))
        assertFalse(vm.state.value.isRefreshing)
        assertEquals("Saved copy", vm.offline().cached?.sections?.single()?.items?.single()?.name)
    }

    @Test
    fun `an area change cancels a pull and a superseded load does not clear a newer indicator`() = runTest {
        val vm = shown()
        gated()
        vm.onPull()
        val areaLoad = gated()
        prefs.area.value = AreaSelection.Manual(Area("p2", "Y", null, null, null))
        assertEquals(1, explore.cancelled)
        assertFalse(vm.state.value.isRefreshing)
        val pull = gated()
        vm.onPull()
        assertEquals(2, explore.cancelled)
        assertTrue(vm.state.value.isRefreshing)
        areaLoad.complete(network("Stale", t0))
        assertTrue(vm.state.value.isRefreshing)
        assertEquals(listOf("Cola Beach"), vm.names())
        pull.complete(network("Area Y", t0.plusSeconds(600)))
        assertFalse(vm.state.value.isRefreshing)
        assertEquals(listOf("Area Y"), vm.names())
    }

    @Test
    fun `concurrent pulls and a reconnect send one request`() = runTest {
        val vm = shown()
        val pending = gated()
        val before = calls
        repeat(3) { vm.onPull() }
        vm.onReconnect()
        assertEquals(before + 1, calls)
        pending.complete(network("New", t0.plusSeconds(600)))
        assertFalse(vm.state.value.isRefreshing)
    }

    @Test
    fun `reconnect during the area load sends nothing`() = runTest {
        prefs.area.value = manual
        gated()
        val vm = vm()
        vm.onReconnect()
        assertEquals(1, calls)
        assertFalse(vm.state.value.isRefreshing)
    }

    @Test
    fun `a request timeout ends the indicator without an added delay`() = runTest {
        val vm = shown()
        explore.script = {
            delay(60_000)
            emit(failure(RovaError.Offline))
        }
        val start = testScheduler.currentTime
        vm.onPull()
        advanceTimeBy(59_999)
        runCurrent()
        assertTrue(vm.state.value.isRefreshing)
        advanceUntilIdle()
        assertFalse(vm.state.value.isRefreshing)
        assertEquals(60_000L, testScheduler.currentTime - start)
    }

    @Test
    fun `retry sends one request without the indicator`() = runTest {
        prefs.area.value = manual
        explore.result = DataResult.Failure(RovaError.Offline)
        val vm = vm()
        val pending = gated()
        vm.retry()
        assertFalse(vm.state.value.isRefreshing)
        assertEquals(2, calls)
        pending.complete(network("Back", t0))
        assertEquals(listOf("Back"), vm.names())
    }

    // ---- Cache-first consumer (NET-02) ----

    @Test
    fun `triggers choose the refresh policy`() = runTest {
        val vm = shown(due = t0.plusSeconds(10))
        explore.policies.clear()
        vm.onPull()
        vm.onReconnect()
        vm.retry()
        clock = t0.plusSeconds(11)
        vm.onStart()
        prefs.area.value = AreaSelection.Manual(Area("p2", "Y", null, null, null))
        val always = RefreshPolicy.Always
        assertEquals(listOf(always, always, always, RefreshPolicy.IfStale, RefreshPolicy.IfStale), explore.policies)
    }

    @Test
    fun `saved copy is shown at once and replaced by the network result without loading`() = runTest {
        prefs.area.value = manual
        val pending = gated(copy("Saved", t0.minusSeconds(3600)))
        val vm = vm()
        val states = mutableListOf<ExploreUiState>()
        backgroundScope.launch(main.testDispatcher) { vm.state.collect { states += it } }
        assertEquals(listOf("Saved"), vm.names())
        assertEquals(t0.minusSeconds(3600), vm.state.value.savedAt)
        pending.complete(network("Fresh", t0.plusSeconds(600)))
        assertEquals(listOf("Fresh"), vm.names())
        assertNull(vm.state.value.savedAt)
        assertTrue(states.all { it.feed is UiState.Content })
    }

    @Test
    fun `valid saved copy is shown without a second result and no copy starts as loading`() = runTest {
        prefs.area.value = manual
        script(copy("Saved", t0, t0.plusSeconds(600)))
        assertEquals(listOf("Saved"), vm().names())
        assertEquals(1, calls)

        val pending = gated()
        val vm = vm()
        assertEquals(UiState.Loading, vm.state.value.feed)
        pending.complete(network("Fresh", t0))
        assertEquals(listOf("Fresh"), vm.names())
    }

    @Test
    fun `a non-servable failure after a saved copy is not dropped`() = runTest {
        prefs.area.value = manual
        script(copy("Saved", t0), failure(RovaError.NotFound))
        val vm = vm()
        assertTrue(vm.state.value.feed is UiState.Error)
        assertNull(vm.state.value.savedAt)
    }

    @Test
    fun `offline startup without a copy shows the offline state and does not retry`() = runTest {
        prefs.area.value = manual
        script(failure(RovaError.Offline))
        val vm = vm()
        vm.onStart()
        assertEquals(UiState.Offline<ExploreHome>(), vm.state.value.feed)
        assertEquals(1, calls)
    }

    @Test
    fun `offline startup with saved content keeps it with its saved time`() = runTest {
        prefs.area.value = manual
        for (error in listOf(RovaError.Offline, RovaError.Server(500, null, null, null))) {
            script(copy("Saved", t0), servedOffline("Saved", t0, error))
            val before = calls
            val vm = vm()
            vm.now = { t0.plusSeconds(3600) }
            vm.onStart()
            assertEquals(listOf("Saved"), vm.names())
            assertEquals(t0, vm.state.value.savedAt)
            assertEquals(before + 1, calls)
        }
    }

    @Test
    fun `onStart revalidates only once due and never during a load`() = runTest {
        val vm = shown(due = t0.plusSeconds(10))
        val before = calls
        vm.onStart()
        assertEquals(before, calls)
        clock = t0.plusSeconds(10)
        val pending = gated()
        vm.onStart()
        vm.onStart()
        assertEquals(before + 1, calls)
        assertFalse(vm.state.value.isRefreshing)
        pending.complete(network("New", t0.plusSeconds(600)))
        vm.onStart()
        assertEquals(before + 1, calls)
    }

    @Test
    fun `pull during an automatic revalidation replaces it`() = runTest {
        val vm = shown(due = t0.plusSeconds(10))
        clock = t0.plusSeconds(11)
        gated()
        vm.onStart()
        val pending = gated()
        val before = calls
        vm.onPull()
        assertEquals(1, explore.cancelled)
        assertEquals(before + 1, calls)
        assertEquals(RefreshPolicy.Always, explore.policies.last())
        assertTrue(vm.state.value.isRefreshing)
        pending.complete(network("New", t0.plusSeconds(600)))
        assertFalse(vm.state.value.isRefreshing)
    }

    @Test
    fun `an equal copy is not re-applied and shows no saved time`() = runTest {
        val vm = shown(due = t0.plusSeconds(10))
        clock = t0.plusSeconds(11)
        val pending = gated(copy("Cola Beach", t0.plusSeconds(11)))
        val saved = mutableListOf<Instant?>()
        backgroundScope.launch(main.testDispatcher) { vm.state.collect { saved += it.savedAt } }
        vm.onStart()
        pending.complete(network("Cola Beach", t0.plusSeconds(600)))
        assertTrue(saved.all { it == null })
        assertEquals(listOf("Cola Beach"), vm.names())
    }

    @Test
    fun `a newer valid copy replaces the content`() = runTest {
        val vm = shown(due = t0.plusSeconds(10))
        clock = t0.plusSeconds(100)
        script(copy("Newer", t0.plusSeconds(50), t0.plusSeconds(340)))
        vm.onStart()
        assertEquals(listOf("Newer"), vm.names())
        assertEquals(t0.plusSeconds(50), vm.state.value.savedAt)
        val before = calls
        vm.onStart()
        assertEquals(before, calls)
    }

    @Test
    fun `a stale but different copy is applied while the network is pending`() = runTest {
        val vm = shown(due = t0.plusSeconds(10))
        clock = t0.plusSeconds(100)
        val pending = gated(copy("Other", t0.plusSeconds(50)))
        vm.onStart()
        assertEquals(listOf("Other"), vm.names())
        assertEquals(t0.plusSeconds(50), vm.state.value.savedAt)
        pending.complete(network("Fresh", t0.plusSeconds(600)))
        assertEquals(listOf("Fresh"), vm.names())
        assertNull(vm.state.value.savedAt)
    }

    @Test
    fun `an older copy does not replace newer network content`() = runTest {
        val vm = shown(due = t0.plusSeconds(10))
        clock = t0.plusSeconds(11)
        script(copy("Older", t0.minusSeconds(60), t0.plusSeconds(900)))
        vm.onStart()
        assertEquals(listOf("Cola Beach"), vm.names())
        assertNull(vm.state.value.savedAt)
        // Its validity is still recorded: nothing is due before it.
        clock = t0.plusSeconds(800)
        val before = calls
        vm.onStart()
        assertEquals(before, calls)
    }

    @Test
    fun `device fixes 10 m apart are the same area for an equal copy`() = runTest {
        location.fix = LocationFix.Available(palolem, 10f, 0)
        explore.result = DataResult.Success(feed())
        explore.revalidateAt = t0.plusSeconds(10)
        val vm = vm()
        vm.now = { clock }
        vm.onPull()
        val moved = Coordinates(15.01009, 73.9230)
        location.fix = LocationFix.Available(moved, 12f, 0)
        clock = t0.plusSeconds(11)
        script(copy("Cola Beach", t0.plusSeconds(11)))
        vm.onStart()
        assertEquals(AreaSelection.DeviceLocation(moved, 12f), explore.requests.last())
        assertNull(vm.state.value.savedAt)
    }

    @Test
    fun `failed automatic refresh of saved content keeps it and stops automatic requests`() = runTest {
        val vm = shown(due = t0.plusSeconds(10))
        clock = t0.plusSeconds(11)
        script(copy("Cola Beach", t0), servedOffline("Cola Beach", t0, RovaError.Offline))
        vm.onStart()
        assertEquals(listOf("Cola Beach"), vm.names())
        assertEquals(t0, vm.state.value.savedAt)
        val before = calls
        vm.onStart()
        assertEquals(before, calls)
    }

    @Test
    fun `failed manual refresh of saved content keeps it`() = runTest {
        prefs.area.value = manual
        script(copy("Saved", t0))
        val vm = vm()
        script(failure(RovaError.Unknown(null)))
        vm.onPull()
        assertEquals(listOf("Saved"), vm.names())
        assertEquals(t0, vm.state.value.savedAt)
        assertFalse(vm.state.value.isRefreshing)
    }

    @Test
    fun `crowd level expires while offline and the content stays`() = runTest {
        val crowd = CrowdCondition(
            classification = CrowdClassification.ESTIMATED, level = CrowdLevel.LOW, confidence = null,
            occupancyPercent = null, asOf = t0, validUntil = t0.plusSeconds(60),
        )
        val vm = shown(listOf(summary.copy(crowd = crowd)), due = t0.plusSeconds(60))
        clock = t0.plusSeconds(61)
        script(failure(RovaError.Offline))
        vm.onStart()
        val item = vm.offline().cached!!.sections.single().items.single()
        assertEquals("Cola Beach", item.name)
        assertNull(item.crowd!!.currentLevelAt(clock))
    }

    @Test
    fun `reconnect after offline refreshes the content`() = runTest {
        val vm = shown()
        script(failure(RovaError.Offline))
        vm.onPull()
        script(network("Fresh", t0.plusSeconds(600)))
        vm.onReconnect()
        assertEquals(listOf("Fresh"), vm.names())
        assertFalse(vm.state.value.isRefreshing)
    }

    @Test
    fun `offline with content survives a reconnect without a fix and an unknown failure`() = runTest {
        location.fix = LocationFix.Available(palolem, 10f, 0)
        explore.result = DataResult.Success(feed())
        val vm = vm()
        vm.now = { clock }
        vm.onPull()
        script(failure(RovaError.Offline))
        vm.onPull()
        val offline = vm.offline()

        location.fix = LocationFix.Unavailable
        vm.onReconnect()
        assertEquals(offline, vm.state.value.feed)
        assertFalse(vm.state.value.areaRequired)
        assertEquals(t0, vm.state.value.savedAt)
        assertFalse(vm.state.value.isRefreshing)

        location.fix = LocationFix.Available(palolem, 10f, 0)
        script(failure(RovaError.Unknown(null)))
        vm.onReconnect()
        assertEquals(offline, vm.state.value.feed)
        assertEquals(t0, vm.state.value.savedAt)
    }

    @Test
    fun `missing device fix keeps content for start reconnect and pull`() = runTest {
        gate.access.value = FeatureAccess.Granted
        gems.result = DataResult.Success(Page(listOf(HiddenGem("d1", summary, null, null)), null))
        location.fix = LocationFix.Available(palolem, 10f, 0)
        explore.result = DataResult.Success(feed())
        explore.revalidateAt = t0.plusSeconds(10)
        val vm = vm()
        vm.now = { clock }
        vm.onPull()
        val content = vm.state.value.feed
        clock = t0.plusSeconds(11)
        location.fix = LocationFix.Unavailable
        val before = calls
        val triggers: List<() -> Unit> = listOf({ vm.onStart() }, { vm.onReconnect() }, { vm.onPull() })
        for (trigger in triggers) {
            trigger()
            assertEquals(content, vm.state.value.feed)
            assertFalse(vm.state.value.areaRequired)
            assertFalse(vm.state.value.isRefreshing)
            assertEquals("Cola Beach", vm.state.value.featured?.name)
            assertEquals(t0, vm.state.value.savedAt)
        }
        location.fix = LocationFix.Available(palolem, 10f, 0)
        vm.onStart()
        assertEquals(before, calls)
    }

    @Test
    fun `background failures keep content`() = runTest {
        for (error in listOf(
            RovaError.Validation(null, code = "bad_query"),
            RovaError.Validation(null, code = "location_required"),
            RovaError.Unknown(null),
        )) {
            val vm = shown(due = t0.plusSeconds(10))
            clock = t0.plusSeconds(11)
            script(failure(error))
            vm.onStart()
            assertEquals(listOf("Cola Beach"), vm.names())
            assertFalse(vm.state.value.areaRequired)
            assertEquals(t0, vm.state.value.savedAt)
            val before = calls
            vm.onStart()
            assertEquals(before, calls)
        }
    }

    @Test
    fun `removed or forbidden data is not kept`() = runTest {
        for (error in listOf(RovaError.NotFound, RovaError.Forbidden(null, null))) {
            val vm = shown()
            script(failure(error))
            vm.onPull()
            assertTrue(vm.state.value.feed is UiState.Error)
            assertNull(vm.state.value.savedAt)
        }
    }

    @Test
    fun `a failed background load leaves the featured gem`() = runTest {
        gate.access.value = FeatureAccess.Granted
        gems.result = DataResult.Success(Page(listOf(HiddenGem("d1", summary, null, null)), null))
        val vm = shown()
        gems.result = DataResult.Failure(RovaError.Offline)
        val before = gems.calls
        script(failure(RovaError.Unknown(null)))
        vm.onPull()
        assertEquals("Cola Beach", vm.state.value.featured?.name)
        assertEquals(before, gems.calls)
    }

    @Test
    fun `a response for the previous area is never applied`() = runTest {
        val vm = shown(due = t0.plusSeconds(10))
        clock = t0.plusSeconds(11)
        val a = gated()
        vm.onStart()
        val b = gated()
        prefs.area.value = AreaSelection.Manual(Area("p2", "B", null, null, null))
        b.complete(network("B", t0.plusSeconds(600)))
        a.complete(network("A late", t0.plusSeconds(600)))
        assertEquals(listOf("B"), vm.names())
        assertEquals(1, explore.cancelled)
    }

    @Test
    fun `saved time is cleared on area change, errors and the area prompt`() = runTest {
        prefs.area.value = manual
        script(copy("Saved", t0))
        val vm = vm()
        assertEquals(t0, vm.state.value.savedAt)
        val pending = gated()
        prefs.area.value = AreaSelection.Manual(Area("p2", "Y", null, null, null))
        assertNull(vm.state.value.savedAt)
        pending.complete(failure(RovaError.Server(500, null, null, null)))
        assertNull(vm.state.value.savedAt)

        location.fix = LocationFix.Unavailable
        prefs.area.value = AreaSelection.None
        assertTrue(vm.state.value.areaRequired)
        assertNull(vm.state.value.savedAt)
    }

    @Test
    fun `one request covers the earliest expiry and an already due response stops automatic requests`() = runTest {
        val vm = shown(due = t0.plusSeconds(10))
        clock = t0.plusSeconds(13)
        script(network("Second", t0.plusSeconds(100)))
        val before = calls
        vm.onStart()
        vm.onStart()
        assertEquals(before + 1, calls)
        clock = t0.plusSeconds(100)
        script(network("Third", t0.plusSeconds(100)))
        vm.onStart()
        vm.onStart()
        assertEquals(before + 2, calls)
    }

    @Test
    fun `Retry-After blocks automatic triggers but not a pull`() = runTest {
        val vm = shown(due = t0.plusSeconds(10))
        clock = t0.plusSeconds(11)
        script(copy("Cola Beach", t0), servedOffline("Cola Beach", t0, RovaError.RateLimited(30)))
        vm.onStart()
        val before = calls
        clock = t0.plusSeconds(40)
        vm.onStart()
        vm.onReconnect()
        assertEquals(before, calls)
        script(failure(RovaError.Unknown(null)))
        vm.onPull()
        assertEquals(before + 1, calls)
        clock = t0.plusSeconds(41)
        vm.onReconnect()
        assertEquals(before + 2, calls)
    }

    @Test
    fun `saved time shows the time today and the date otherwise`() {
        val zone = ZoneId.of("UTC")
        val now = Instant.parse("2026-12-30T18:00:00Z")
        val today = Instant.parse("2026-12-30T00:05:00Z")
        val yesterday = Instant.parse("2026-12-29T23:55:00Z")
        assertEquals(DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT).withZone(zone).format(today), savedAtText(today, now, zone))
        assertEquals(
            DateTimeFormatter.ofLocalizedDateTime(FormatStyle.SHORT).withZone(zone).format(yesterday),
            savedAtText(yesterday, now, zone),
        )
    }

    @Test
    fun `access granted while the feed loads asks for Hidden Gems once`() = runTest {
        prefs.area.value = AreaSelection.Manual(Area("p1", "X", null, null, null))
        gems.result = DataResult.Success(Page(listOf(HiddenGem("d1", summary, null, null)), null))
        val pending = gated()
        val vm = vm()
        gate.access.value = FeatureAccess.Granted
        pending.complete(network("Cola Beach", t0.plusSeconds(100)))
        runCurrent()
        assertEquals(1, gems.calls)
        assertEquals("Cola Beach", vm.state.value.featured?.name)
    }

    private class FakeExplore : ExploreRepository {
        var result: DataResult<ExploreFeed> = DataResult.Failure(RovaError.NotFound)
        var revalidateAt: Instant? = null
        var script: (suspend FlowCollector<Sourced<ExploreFeed>>.() -> Unit)? = null
        val requests = mutableListOf<AreaSelection>()
        val policies = mutableListOf<RefreshPolicy>()
        var cancelled = 0

        override suspend fun explore(area: AreaSelection): DataResult<ExploreFeed> = result

        override fun observeExplore(area: AreaSelection, refresh: RefreshPolicy): Flow<Sourced<ExploreFeed>> {
            val current = script
            return flow {
                requests += area
                policies += refresh
                try {
                    if (current != null) current() else emit(Sourced(result, fromCache = false, revalidateAt = revalidateAt))
                } catch (cancellation: CancellationException) {
                    cancelled++
                    throw cancellation
                }
            }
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
