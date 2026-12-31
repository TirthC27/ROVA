package com.rova.feature.destination

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.AppMode
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.PushProviderKind
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.CrowdRepository
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.data.repository.MapRegionRepository
import com.rova.core.maps.DownloadRequestResult
import com.rova.core.maps.InstalledPackage
import com.rova.core.maps.MapPin
import com.rova.core.maps.OfflineRegionManager
import com.rova.core.maps.manifest.OfflinePackageManifest
import com.rova.core.model.AreaSelection
import com.rova.core.model.CommunityBand
import com.rova.core.model.ConfidenceLevel
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.CrowdBasis
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdFetch
import com.rova.core.model.CrowdForecast
import com.rova.core.model.CrowdHeatCell
import com.rova.core.model.CrowdLevel
import com.rova.core.model.Destination
import com.rova.core.model.DestinationSummary
import com.rova.core.model.EntityId
import com.rova.core.model.GeoBounds
import com.rova.core.model.MapRegion
import com.rova.core.model.MapRegionManifest
import com.rova.core.model.OfflinePackage
import com.rova.core.model.Page
import com.rova.core.model.PredictionDay
import com.rova.core.model.QuietNearbyResult
import com.rova.core.model.TerrainAvailability
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Rule
import org.junit.Test
import java.time.Instant

/** M-01: Crowd Map pin expiry (one ViewModel timer, no request, camera and selection untouched). */
@OptIn(ExperimentalCoroutinesApi::class)
class MapDiscoveryPinsTest {
    @get:Rule val main = MainDispatcherRule()

    private val base = Instant.parse("2026-12-18T10:00:00Z")
    private var skew = 0L

    private val destinations = FakeDestinations()
    private val regions = FakeRegions()
    private val crowds = FakeCrowds()
    private val packages = FakePackages()

    private fun crowd(id: String, validUntil: Instant?, level: CrowdLevel = CrowdLevel.LOW) = CrowdCondition(
        classification = CrowdClassification.ESTIMATED, level = level, confidence = ConfidenceLevel.MEDIUM, occupancyPercent = null,
        asOf = base.minusSeconds(600), validUntil = validUntil, destinationId = id, basis = CrowdBasis.ROVA_CONTRIBUTOR_SAMPLE,
    )

    private fun place(id: String, crowd: CrowdCondition?, lat: Double = 15.0) = DestinationSummary(
        id = id, name = "Place $id", regionName = null, location = Coordinates(lat, 74.0), coverPhoto = null, crowd = crowd,
        distanceMeters = null, travelMinutes = null,
    )

    private fun focus(crowd: CrowdCondition?, related: List<DestinationSummary> = emptyList()) = Destination(
        id = "d1", name = "Place d1", regionName = null, description = null, location = Coordinates(15.0, 74.0), photos = emptyList(),
        crowd = crowd, bestTimeText = null, isWishlisted = false, related = related, updatedAt = null,
    )

    /** The ViewModel with the test clock set before the focus destination arrives (load is gated on it). */
    private fun vm(destination: Destination): MapDiscoveryViewModel {
        val vm = MapDiscoveryViewModel(SavedStateHandle(mapOf("focusDestinationId" to "d1")), destinations, regions, crowds, packages, config)
        vm.now = { base.plusMillis(main.testDispatcher.scheduler.currentTime + skew) }
        destinations.focus.value = destination
        return vm
    }

    private fun MapDiscoveryViewModel.pin(id: String): MapPin = state.value.content.pins.single { it.id == id }

    private fun requests(): Int = destinations.calls + regions.calls + crowds.calls

    // ---- pure function ----

    @Test
    fun pinsAtKeepsUnchangedPinsAndNeutralisesExpiredOnes() {
        val places = listOf(place("a", crowd("a", base.plusSeconds(60))), place("b", crowd("b", base.minusSeconds(1))))
        val pins = listOf(
            MapPin("a", Coordinates(15.0, 74.0), "A", CrowdLevel.LOW),
            MapPin("b", Coordinates(15.0, 74.0), "B", CrowdLevel.LOW),
        )
        val evaluated = pinsAt(places, pins, base)
        assertSame(pins[0], evaluated[0])
        assertNull(evaluated[1].crowdLevel)
        assertSame(evaluated, pinsAt(places, evaluated, base))
    }

    // ---- ViewModel ----

    @Test
    fun validCrowdPinIsColoured() = runTest {
        val vm = vm(focus(crowd("d1", base.plusSeconds(90))))
        vm.onStart()
        assertEquals(CrowdLevel.LOW, vm.pin("d1").crowdLevel)
        assertEquals(CrowdLevel.LOW, crowdDisplay(vm.state.value.places.single().crowd, vm.state.value.crowdNow).level)
    }

    @Test
    fun alreadyExpiredPinIsNeutral() = runTest {
        val vm = vm(focus(crowd("d1", base.minusSeconds(1))))
        vm.onStart()
        assertNull(vm.pin("d1").crowdLevel)
        val card = crowdDisplay(vm.state.value.places.single().crowd, vm.state.value.crowdNow)
        assertNull(card.level)
        assertEquals(R.string.crowd_stale, crowdStatusText(card, CrowdClassification.ESTIMATED))
    }

    @Test
    fun pinExpiringWhileOpenTurnsNeutralWithoutRequestCameraOrSelectionChange() = runTest {
        val vm = vm(focus(crowd("d1", base.plusSeconds(90))))
        vm.onStart()
        val before = vm.state.value
        val sent = requests()
        assertEquals(CrowdLevel.LOW, vm.pin("d1").crowdLevel)

        advanceTimeBy(91_000)

        assertNull(vm.pin("d1").crowdLevel)
        val after = vm.state.value
        assertEquals(before.camera, after.camera)
        assertSame(before.selected, after.selected)
        assertEquals(before.content.source, after.content.source)
        assertSame(before.places, after.places)
        assertEquals(sent, requests())
    }

    @Test
    fun pinsWithDifferentExpiriesTurnNeutralAtTheirOwnTime() = runTest {
        val related = listOf(
            place("a", crowd("a", base.plusSeconds(60)), lat = 15.01),
            place("b", crowd("b", base.plusSeconds(120)), lat = 15.02),
            place("c", crowd("c", base.plusSeconds(180)), lat = 15.03),
        )
        val vm = vm(focus(crowd("d1", null), related))
        vm.onStart()
        val sent = requests()
        val b0 = vm.pin("b")
        val c0 = vm.pin("c")

        advanceTimeBy(61_000)
        assertNull(vm.pin("a").crowdLevel)
        assertSame(b0, vm.pin("b"))
        assertSame(c0, vm.pin("c"))

        advanceTimeBy(60_000)
        assertNull(vm.pin("b").crowdLevel)
        assertSame(c0, vm.pin("c"))

        advanceTimeBy(60_000)
        assertNull(vm.pin("c").crowdLevel)
        assertEquals(sent, requests())
    }

    @Test
    fun backgroundStopsTheTimerAndResumeReEvaluatesImmediately() = runTest {
        val vm = vm(focus(crowd("d1", base.plusSeconds(90))))
        vm.onStart()
        vm.onStop()

        advanceTimeBy(91_000)
        // No timer while stopped.
        assertEquals(CrowdLevel.LOW, vm.pin("d1").crowdLevel)

        skew = 60_000
        vm.onStart()
        assertNull(vm.pin("d1").crowdLevel)
    }

    @Test
    fun offlineExpiryStillNeutralisesThePin() = runTest {
        val vm = vm(focus(crowd("d1", base.plusSeconds(90))))
        vm.onStart()
        crowds.next = DataResult.Failure(RovaError.Offline)

        vm.refreshCrowds()
        assertEquals(CrowdLevel.LOW, vm.pin("d1").crowdLevel)

        advanceTimeBy(91_000)
        assertNull(vm.pin("d1").crowdLevel)
        vm.refreshCrowds()
        assertNull(vm.pin("d1").crowdLevel)
    }

    @Test
    fun missingValidUntilIsNeutralAndStartsNoTimer() = runTest {
        val vm = vm(focus(crowd("d1", null)))
        vm.onStart()
        assertNull(vm.pin("d1").crowdLevel)
        val evaluatedAt = vm.state.value.crowdNow

        advanceTimeBy(24 * 3_600_000L)

        assertEquals(evaluatedAt, vm.state.value.crowdNow)
        assertNull(nextCrowdExpiry(vm.state.value.places.map { it.crowd }, evaluatedAt))
    }

    @Test
    fun freshCrowdAfterExpiryColoursThePinAgain() = runTest {
        val vm = vm(focus(crowd("d1", base.plusSeconds(90))))
        vm.onStart()
        advanceTimeBy(91_000)
        assertNull(vm.pin("d1").crowdLevel)

        crowds.next = DataResult.Success(mapOf("d1" to crowd("d1", base.plusSeconds(3_600), CrowdLevel.HIGH)))
        vm.refreshCrowds()

        assertEquals(CrowdLevel.HIGH, vm.pin("d1").crowdLevel)
        assertEquals(1, crowds.calls)
    }

    @Test
    fun aFailedFocusReadIsNotRequestedTwice() = runTest {
        destinations.failure = RovaError.Offline
        MapDiscoveryViewModel(SavedStateHandle(mapOf("focusDestinationId" to "d1")), destinations, regions, crowds, packages, config)
        assertEquals(1, destinations.calls)
    }

    // ---- fakes ----

    private val config = AppConfig(
        environment = BuildEnvironment.DEBUG, apiBaseUrl = null, googleWebClientId = null, mapStyleUrl = null, terrainSourceUrl = null,
        billingChannel = BillingChannelKind.NONE, pushProvider = PushProviderKind.NONE, supportEmail = null, agencyContactEmail = null,
        versionName = "test", mode = AppMode.DEMO,
    )

    private class FakeDestinations : DestinationRepository {
        val focus = MutableStateFlow<Destination?>(null)
        var calls = 0
        var failure: RovaError? = null
        override fun observeDestination(id: EntityId): Flow<DataResult<Destination>> {
            calls++
            failure?.let { return flowOf(DataResult.Failure(it)) }
            return focus.filterNotNull().map { DataResult.Success(it) }
        }
        override suspend fun refresh(id: EntityId): DataResult<Destination> {
            calls++
            return DataResult.Failure(RovaError.Offline)
        }
        override suspend fun nearby(center: Coordinates, radiusMeters: Int?, categories: Set<String>, cursor: String?): DataResult<Page<DestinationSummary>> {
            calls++
            return DataResult.Success(Page(emptyList(), null))
        }
    }

    private class FakeRegions : MapRegionRepository {
        var calls = 0
        override suspend fun regions(query: String?, cursor: String?, bounds: GeoBounds?): DataResult<Page<MapRegion>> { calls++; return DataResult.Failure(RovaError.Offline) }
        override suspend fun region(id: EntityId): DataResult<MapRegion> { calls++; return DataResult.Failure(RovaError.Offline) }
        override suspend fun manifest(regionId: EntityId): DataResult<MapRegionManifest> { calls++; return DataResult.Failure(RovaError.Offline) }
        override suspend fun terrainManifest(regionId: EntityId): DataResult<TerrainAvailability> { calls++; return DataResult.Failure(RovaError.Offline) }
    }

    private class FakeCrowds : CrowdRepository {
        var calls = 0
        var next: DataResult<Map<EntityId, CrowdCondition>> = DataResult.Failure(RovaError.Offline)
        override suspend fun conditions(destinationIds: List<EntityId>): DataResult<Map<EntityId, CrowdCondition>> { calls++; return next }
        override suspend fun conditionsIn(bounds: GeoBounds): DataResult<Map<EntityId, CrowdCondition>> { calls++; return DataResult.Failure(RovaError.Offline) }
        override suspend fun heatmap(bounds: GeoBounds): DataResult<List<CrowdHeatCell>> { calls++; return DataResult.Failure(RovaError.Offline) }
        override suspend fun quietNearby(area: AreaSelection, referenceDestinationId: EntityId?, fetch: CrowdFetch): DataResult<QuietNearbyResult> { calls++; return DataResult.Failure(RovaError.Offline) }
        override suspend fun requestCondition(destinationId: EntityId): DataResult<CrowdCondition> { calls++; return DataResult.Failure(RovaError.Offline) }
        override suspend fun communityPresence(destinationId: EntityId): DataResult<CommunityBand?> { calls++; return DataResult.Failure(RovaError.Offline) }
        override suspend fun forecast(destinationId: EntityId, day: PredictionDay): DataResult<CrowdForecast> { calls++; return DataResult.Failure(RovaError.Offline) }
        override fun observeAlertSubscriptions(): Flow<DataResult<List<CrowdAlertSubscription>>> = emptyFlow()
        override suspend fun subscribeAlert(destinationId: EntityId, threshold: CrowdLevel): DataResult<CrowdAlertSubscription> { calls++; return DataResult.Failure(RovaError.Offline) }
        override suspend fun unsubscribeAlert(subscriptionId: EntityId): DataResult<Unit> { calls++; return DataResult.Failure(RovaError.Offline) }
    }

    private class FakePackages : OfflineRegionManager {
        override fun observePackages(): Flow<List<OfflinePackage>> = flowOf(emptyList())
        override fun observePackage(regionId: EntityId): Flow<OfflinePackage?> = flowOf(null)
        override suspend fun download(manifest: OfflinePackageManifest): DataResult<DownloadRequestResult> = DataResult.Failure(RovaError.Offline)
        override suspend fun pause(regionId: EntityId) = Unit
        override suspend fun resume(regionId: EntityId) = Unit
        override suspend fun cancel(regionId: EntityId) = Unit
        override suspend fun retry(regionId: EntityId) = Unit
        override suspend fun delete(regionId: EntityId) = Unit
        override suspend fun onLatestVersionKnown(regionId: EntityId, latestVersion: String) = Unit
        override suspend fun installedPackage(regionId: EntityId): InstalledPackage? = null
        override suspend fun availableStorageBytes(): Long = 0
    }
}
