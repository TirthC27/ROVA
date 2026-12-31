package com.rova.feature.offlinemaps

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.MapRegionRepository
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationPermissionController
import com.rova.core.location.LocationPermissionState
import com.rova.core.location.LocationProvider
import com.rova.core.maps.DownloadRequestResult
import com.rova.core.maps.InstalledPackage
import com.rova.core.maps.OfflineRegionManager
import com.rova.core.maps.manifest.OfflineManifestSource
import com.rova.core.maps.manifest.OfflinePackageManifest
import com.rova.core.maps.manifest.PackageAttribution
import com.rova.core.maps.manifest.PackageEntitlement
import com.rova.core.maps.manifest.PackageKind
import com.rova.core.model.Coordinates
import com.rova.core.model.EntityId
import com.rova.core.model.GeoBounds
import com.rova.core.model.MapPackageKind
import com.rova.core.model.MapPackageSummary
import com.rova.core.model.MapRegion
import com.rova.core.model.MapRegionManifest
import com.rova.core.model.OfflinePackage
import com.rova.core.model.OfflinePackageState
import com.rova.core.model.Page
import com.rova.core.model.TerrainAvailability
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

private val BOUNDS = GeoBounds(south = 14.9, west = 73.9, north = 15.3, east = 74.2)

private fun region(id: String = "kushavati", withPackage: Boolean = true) = MapRegion(
    id = id, name = "Kushavati", parentName = null, bounds = BOUNDS, boundaryGeoJson = null, estimatedSizeBytes = null,
    latestVersion = null,
    packages = if (withPackage) listOf(MapPackageSummary("p1", MapPackageKind.BASEMAP_2D, 1, 3_879_731, false, null, null)) else emptyList(),
)

private fun pkg(state: OfflinePackageState, id: String = "kushavati") = OfflinePackage(
    regionId = id, regionName = "Kushavati", version = "1", format = "pmtiles", state = state, bytesDownloaded = 100,
    totalBytes = 1_000, sha256 = "a".repeat(64), localPath = null, attribution = "© OpenStreetMap", installedAt = null, failureReason = null,
)

private fun manifest(id: String) = OfflinePackageManifest(
    regionId = id, regionName = "Kushavati", regionBounds = BOUNDS, packageId = "p1", kind = PackageKind.BASEMAP_2D, version = "1",
    format = "pmtiles", formatVersion = 3, tileType = "mvt", tileEncoding = null, minZoom = 0, maxZoom = 15, minClientSchema = 1,
    totalSizeBytes = 1, dataAsOf = null, entitlement = PackageEntitlement.FREE,
    attribution = PackageAttribution("© OpenStreetMap", "ODbL", null), assets = emptyList(), entitlementCheck = "none", generatedAt = null,
)

private class FakeManager : OfflineRegionManager {
    val packages = MutableStateFlow<List<OfflinePackage>>(emptyList())
    var result: DownloadRequestResult = DownloadRequestResult.Enqueued
    val downloads = mutableListOf<String>()
    val deleted = mutableListOf<String>()
    val calls = mutableListOf<String>()
    var installed: InstalledPackage? = null
    override fun observePackages(): Flow<List<OfflinePackage>> = packages
    override fun observePackage(regionId: EntityId): Flow<OfflinePackage?> = packages.map { l -> l.firstOrNull { it.regionId == regionId } }
    override suspend fun download(manifest: OfflinePackageManifest): DataResult<DownloadRequestResult> {
        downloads += manifest.regionId
        return DataResult.Success(result)
    }
    override suspend fun pause(regionId: EntityId) { calls += "pause" }
    override suspend fun resume(regionId: EntityId) { calls += "resume" }
    override suspend fun cancel(regionId: EntityId) { calls += "cancel" }
    override suspend fun retry(regionId: EntityId) { calls += "retry" }
    override suspend fun delete(regionId: EntityId) { deleted += regionId }
    override suspend fun onLatestVersionKnown(regionId: EntityId, latestVersion: String) = Unit
    override suspend fun installedPackage(regionId: EntityId): InstalledPackage? = installed
    override suspend fun availableStorageBytes(): Long = 5_000_000_000
}

private class FakeManifests(var fail: Boolean = false) : OfflineManifestSource {
    val requested = mutableListOf<String>()
    override suspend fun fetchManifest(regionId: EntityId): DataResult<OfflinePackageManifest> {
        requested += regionId
        return if (fail) DataResult.Failure(RovaError.Offline) else DataResult.Success(manifest(regionId))
    }
}

private class FakeRegions(var items: List<MapRegion> = listOf(region())) : MapRegionRepository {
    val queries = mutableListOf<String?>()
    override suspend fun regions(query: String?, cursor: String?, bounds: GeoBounds?): DataResult<Page<MapRegion>> {
        queries += query
        return DataResult.Success(Page(items.filter { query == null || it.name.contains(query, ignoreCase = true) }, null))
    }
    override suspend fun region(id: EntityId): DataResult<MapRegion> =
        items.firstOrNull { it.id == id }?.let { DataResult.Success(it) } ?: DataResult.Failure(RovaError.NotFound)
    override suspend fun manifest(regionId: EntityId): DataResult<MapRegionManifest> = DataResult.Failure(RovaError.NotFound)
    override suspend fun terrainManifest(regionId: EntityId): DataResult<TerrainAvailability> = DataResult.Failure(RovaError.NotFound)
}

private class FakeSession(initial: SessionState) : SessionRepository {
    override val state = MutableStateFlow(initial)
    override suspend fun restore() = Unit
    override suspend fun signInWithGoogle(idToken: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.NotFound)
    override suspend fun signInWithDemoAccount(accountKey: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.NotFound)
    override suspend fun logout(): DataResult<Unit> = DataResult.Success(Unit)
    override suspend fun onAccountDeleted() = Unit
}

private class FakePermission(initial: LocationPermissionState) : LocationPermissionController {
    override val state = MutableStateFlow(initial)
    override fun refresh() = Unit
    override fun onPermissionResult(granted: Boolean, precise: Boolean, shouldShowRationale: Boolean) = Unit
}

private class FakeLocation : LocationProvider {
    var updatesRequested = 0
    override suspend fun currentLocation(timeoutMillis: Long): LocationFix = LocationFix.PermissionMissing
    override fun locationUpdates(intervalMillis: Long): Flow<LocationFix> {
        updatesRequested++
        return flowOf(LocationFix.Available(Coordinates(15.0, 74.0), 8f, 0))
    }
}

class OfflineMapsViewModelsTest {
    @get:Rule val main = MainDispatcherRule()

    @Test
    fun `library shows empty, then packages with installed size, and deletes only after confirmation`() = runTest {
        val manager = FakeManager()
        val vm = OfflineLibraryViewModel(manager, FakeManifests())
        advanceUntilIdle()
        assertEquals(UiState.Empty, vm.state.value.packages)

        manager.packages.value = listOf(pkg(OfflinePackageState.INSTALLED), pkg(OfflinePackageState.DOWNLOADING, "goa"))
        advanceUntilIdle()
        assertEquals(2, (vm.state.value.packages as UiState.Content).data.size)
        assertEquals("only installed packages count as used storage", 1_000L, vm.state.value.usedBytes)

        vm.requestDelete(pkg(OfflinePackageState.INSTALLED))
        advanceUntilIdle()
        assertTrue(manager.deleted.isEmpty())
        vm.confirmDelete()
        advanceUntilIdle()
        assertEquals(listOf("kushavati"), manager.deleted)
        assertNull(vm.state.value.pendingDelete)
    }

    @Test
    fun `library update fetches a fresh manifest and downloads it`() = runTest {
        val manager = FakeManager()
        val manifests = FakeManifests()
        val vm = OfflineLibraryViewModel(manager, manifests)
        vm.update(pkg(OfflinePackageState.UPDATE_AVAILABLE))
        advanceUntilIdle()
        assertEquals(listOf("kushavati"), manifests.requested)
        assertEquals(listOf("kushavati"), manager.downloads)
        assertEquals(OfflineNotice.ENQUEUED, vm.state.value.notice)
    }

    @Test
    fun `search is debounced and searches by name only`() = runTest {
        val regions = FakeRegions()
        val vm = OfflineSearchViewModel(regions)
        vm.onQueryChange("k")
        vm.onQueryChange("ku")
        vm.onQueryChange("kush")
        advanceTimeBy(OfflineSearchViewModel.DEBOUNCE_MILLIS / 2)
        assertTrue("no request before the debounce", regions.queries.isEmpty())
        advanceUntilIdle()
        assertEquals(listOf<String?>("kush"), regions.queries)
        assertEquals("Kushavati", (vm.state.value.results as UiState.Content).data.single().name)

        vm.onQueryChange("zzz")
        advanceUntilIdle()
        assertEquals(UiState.Empty, vm.state.value.results)
        vm.onQueryChange("")
        advanceUntilIdle()
        assertNull(vm.state.value.results)
    }

    private fun regionVm(
        manager: FakeManager = FakeManager(),
        manifests: FakeManifests = FakeManifests(),
        session: SessionState = SessionState.SignedIn("u1", "Tirth", null),
        regions: FakeRegions = FakeRegions(),
    ) = OfflineRegionViewModel(SavedStateHandle(mapOf("regionId" to "kushavati")), regions, manager, manifests, FakeSession(session))

    @Test
    fun `region shows the real package size and downloads through the manifest`() = runTest {
        val manager = FakeManager()
        val manifests = FakeManifests()
        val vm = regionVm(manager, manifests)
        advanceUntilIdle()
        assertEquals(3_879_731L, vm.state.value.estimatedBytes)
        vm.download()
        advanceUntilIdle()
        assertEquals(listOf("kushavati"), manifests.requested)
        assertEquals(listOf("kushavati"), manager.downloads)
        assertEquals(OfflineNotice.ENQUEUED, vm.state.value.notice)
    }

    @Test
    fun `signed out users get a sign-in prompt and no manifest request`() = runTest {
        val manifests = FakeManifests()
        val vm = regionVm(manifests = manifests, session = SessionState.SignedOut)
        advanceUntilIdle()
        vm.download()
        advanceUntilIdle()
        assertEquals(OfflineNotice.SIGN_IN_REQUIRED, vm.state.value.notice)
        assertTrue(manifests.requested.isEmpty())
    }

    @Test
    fun `low storage, duplicate and missing package are reported honestly`() = runTest {
        val manager = FakeManager().apply { result = DownloadRequestResult.InsufficientStorage(10, 1) }
        val vm = regionVm(manager)
        advanceUntilIdle()
        vm.download()
        advanceUntilIdle()
        assertEquals(OfflineNotice.LOW_STORAGE, vm.state.value.notice)

        manager.packages.value = listOf(pkg(OfflinePackageState.DOWNLOADING))
        advanceUntilIdle()
        assertEquals(false, vm.state.value.canDownload)
        vm.download()
        advanceUntilIdle()
        assertEquals("no second download while one runs", 1, manager.downloads.size)
        vm.pause(); vm.resume(); vm.cancel(); vm.retry()
        advanceUntilIdle()
        assertEquals(listOf("pause", "resume", "cancel", "retry"), manager.calls)

        val noPackage = regionVm(regions = FakeRegions(listOf(region(withPackage = false))))
        advanceUntilIdle()
        assertNull(noPackage.state.value.estimatedBytes)
        assertEquals(false, noPackage.state.value.canDownload)
    }

    @Test
    fun `viewer reports a missing package and shows location only with permission`() = runTest {
        val manager = FakeManager()
        val location = FakeLocation()
        val denied = OfflineViewerViewModel(SavedStateHandle(mapOf("regionId" to "kushavati")), manager, FakePermission(LocationPermissionState.Denied), location)
        advanceUntilIdle()
        assertEquals(ViewerContent.Missing, denied.state.value.content)
        assertEquals(0, location.updatesRequested)
        assertNull(denied.state.value.userLocation)

        manager.installed = InstalledPackage("kushavati", "1", "/data/x", "© OpenStreetMap", "ODbL", BOUNDS, 0, 15)
        val granted = OfflineViewerViewModel(
            SavedStateHandle(mapOf("regionId" to "kushavati")), manager, FakePermission(LocationPermissionState.Granted(true)), location,
        )
        advanceUntilIdle()
        assertTrue(granted.state.value.content is ViewerContent.Ready)
        assertEquals("granted but not resumed", 0, location.updatesRequested)
        assertNull(granted.state.value.userLocation)

        granted.onResume()
        advanceUntilIdle()
        assertEquals(1, location.updatesRequested)
        assertEquals(Coordinates(15.0, 74.0), granted.state.value.userLocation)
    }

    @Test
    fun `viewer stops location updates on pause and restarts them on resume`() = runTest {
        var active = 0
        var started = 0
        val location = object : LocationProvider by FakeLocation() {
            override fun locationUpdates(intervalMillis: Long): Flow<LocationFix> = flow {
                started++
                active++
                try { awaitCancellation() } finally { active-- }
            }
        }
        val viewer = OfflineViewerViewModel(
            SavedStateHandle(mapOf("regionId" to "kushavati")), FakeManager(), FakePermission(LocationPermissionState.Granted(true)), location,
        )
        viewer.onResume()
        advanceUntilIdle()
        assertEquals(1, active)
        viewer.onPause()
        advanceUntilIdle()
        assertEquals(0, active)
        viewer.onResume()
        advanceUntilIdle()
        assertEquals(1, active)
        assertEquals(2, started)
        viewer.onPause()
    }
}
