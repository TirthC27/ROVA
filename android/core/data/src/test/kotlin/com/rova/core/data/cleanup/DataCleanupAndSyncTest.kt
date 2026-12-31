package com.rova.core.data.cleanup

import android.content.Context
import androidx.room.withTransaction
import androidx.test.core.app.ApplicationProvider
import androidx.work.ListenableWorker
import androidx.work.WorkerFactory
import androidx.work.WorkerParameters
import androidx.work.testing.TestListenableWorkerBuilder
import com.rova.core.common.result.DataResult
import com.rova.core.data.community.CommunityIndexes
import com.rova.core.data.discovery.DestinationSnapshots
import com.rova.core.data.discovery.DeviceAreaMemo
import com.rova.core.data.discovery.NetworkExploreRepository
import com.rova.core.data.notifications.CachedNotificationRepository
import com.rova.core.data.preferences.DataStoreUserPreferencesRepository
import com.rova.core.data.preferences.hostPreferencesDataStore
import com.rova.core.data.sync.DataSync
import com.rova.core.data.sync.SyncOutcome
import com.rova.core.data.sync.UserDataSyncWorker
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.Fixtures
import com.rova.core.data.testing.json
import com.rova.core.data.wishlist.OfflineFirstWishlistRepository
import com.rova.core.database.CacheDatabaseCleaner
import com.rova.core.database.cache.CacheKey
import com.rova.core.datastore.RovaPreferencesDataSource
import com.rova.core.maps.DownloadRequestResult
import com.rova.core.maps.InstalledPackage
import com.rova.core.maps.OfflineRegionManager
import com.rova.core.maps.manifest.OfflinePackageManifest
import com.rova.core.model.AreaSelection
import com.rova.core.model.Coordinates
import com.rova.core.model.EntityId
import com.rova.core.model.OfflinePackage
import com.rova.core.model.OfflinePackageState
import com.rova.core.model.VisualTheme
import com.rova.core.network.service.ExploreService
import com.rova.core.network.service.NotificationsService
import com.rova.core.network.service.WishlistService
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File

@RunWith(RobolectricTestRunner::class)
class DataCleanupAndSyncTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private lateinit var server: MockWebServer
    private lateinit var harness: DataTestHarness

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        if (::harness.isInitialized) harness.close()
        server.close()
    }

    private class Fixture(
        val harness: DataTestHarness,
        val wishlist: OfflineFirstWishlistRepository,
        val notifications: CachedNotificationRepository,
        val preferences: DataStoreUserPreferencesRepository,
        val regions: FakeOfflineRegions,
        val snapshots: DestinationSnapshots,
        val cleanup: DataCleanup,
        val sync: DataSync,
        val memo: DeviceAreaMemo,
    )

    private fun TestScope.fixture(): Fixture {
        val h = DataTestHarness(server, backgroundScope).also { harness = it }
        val snapshots = DestinationSnapshots(h.cache)
        val wishlist = OfflineFirstWishlistRepository(
            h.service<WishlistService>(), h.database.wishlistDao(), h.database.pendingMutationDao(), h.database.syncStateDao(),
            h.account, snapshots, h.triggers, h.keys, h.dataClock,
        )
        val notifications = CachedNotificationRepository(
            h.service<NotificationsService>(), h.database.notificationDao(), h.database.syncStateDao(), h.cache, h.triggers, h.dataClock,
        )
        val preferences = DataStoreUserPreferencesRepository(
            RovaPreferencesDataSource(hostPreferencesDataStore(backgroundScope, File(tmp.root, "prefs.preferences_pb"))),
        )
        val database = h.database
        val cleaner = object : CacheDatabaseCleaner {
            override suspend fun clearAll() {
                database.withTransaction {
                    database.cachedDocumentDao().deleteAll()
                    database.wishlistDao().deleteAll()
                    database.pendingMutationDao().deleteAll()
                    database.notificationDao().deleteAll()
                    database.syncStateDao().deleteAll()
                }
            }
        }
        val regions = FakeOfflineRegions(listOf("r-south-goa", "r-north-goa"))
        val memo = DeviceAreaMemo()
        val cleanup = DataCleanup(cleaner, preferences, regions, h.triggers, snapshots, CommunityIndexes(), memo)
        return Fixture(h, wishlist, notifications, preferences, regions, snapshots, cleanup, DataSync(wishlist, notifications, h.account, h.triggers), memo)
    }

    private suspend fun Fixture.seedUserData() {
        harness.cacheStore.put(CacheKey("profile", "me"), Fixtures.me(), asOf = null, validUntil = null)
        server.enqueue(json(200, Fixtures.notificationPage(Fixtures.notification("n1"), unread = 1)))
        notifications.inbox()
        harness.offline = true
        wishlist.add("d1")
        harness.offline = false
        preferences.setVisualTheme(VisualTheme.MOUNTAIN)
        preferences.markIntroCompleted()
    }

    @Test
    fun signOutClearsUserDataButKeepsPreferencesAndMapPackages() = runTest {
        val f = fixture()
        f.seedUserData()

        f.cleanup.onSignedOut()

        assertNull(f.harness.cacheStore.get(CacheKey("profile", "me")))
        assertTrue(f.wishlist.observeWishlist().first().isEmpty())
        assertEquals(0, f.harness.database.pendingMutationDao().count())
        assertTrue(f.harness.database.notificationDao().latest(10).isEmpty())
        assertNull(f.harness.database.syncStateDao().get(CachedNotificationRepository.UNREAD_COUNT))
        assertEquals(1, f.harness.scheduler.cancels.get())
        assertEquals(VisualTheme.MOUNTAIN, f.preferences.preferences.first().visualTheme)
        assertTrue(f.preferences.onboarding.first().introCompleted)
        assertTrue(f.regions.deleted.isEmpty())
    }

    @Test
    fun signOutClearsTheDeviceAreaMemo() = runTest {
        val f = fixture()
        val explore = NetworkExploreRepository(f.harness.service<ExploreService>(), f.harness.cache, f.snapshots, f.memo)
        val device = AreaSelection.DeviceLocation(Coordinates(15.299_412, 74.123_996), accuracyMeters = 12f)
        server.enqueue(json(200, Fixtures.explore("d1")))
        server.enqueue(json(200, Fixtures.explore("d1")))
        assertEquals(1, explore.observeExplore(device).toList().size)
        assertTrue(explore.observeExplore(device).toList().single().fromCache)
        assertEquals(1, server.requestCount)

        f.cleanup.onSignedOut()

        val afterSignOut = explore.observeExplore(device).toList()
        assertEquals(1, afterSignOut.size)
        assertFalse(afterSignOut[0].fromCache)
        assertEquals(2, server.requestCount)
    }

    @Test
    fun accountDeletionAlsoClearsPreferencesAndDeletesEveryMapPackage() = runTest {
        val f = fixture()
        f.seedUserData()

        f.cleanup.onAccountDeleted()

        assertTrue(f.wishlist.observeWishlist().first().isEmpty())
        assertEquals(VisualTheme.BEACH, f.preferences.preferences.first().visualTheme)
        assertEquals(false, f.preferences.onboarding.first().introCompleted)
        assertEquals(listOf("r-south-goa", "r-north-goa"), f.regions.deleted)
        assertTrue(f.regions.observePackages().first().isEmpty())
    }

    @Test
    fun cleanupFinishesEveryStepAndRethrowsTheFirstFailure() = runTest {
        val f = fixture()
        f.seedUserData()
        f.regions.failDeletes = true

        val failure = runCatching { f.cleanup.onAccountDeleted() }.exceptionOrNull()

        assertTrue(failure is IllegalStateException)
        assertTrue(f.wishlist.observeWishlist().first().isEmpty())
        assertEquals(VisualTheme.BEACH, f.preferences.preferences.first().visualTheme)
    }

    @Test
    fun syncNowReportsOutcomesAndTheWorkerRetriesOnlyTransientFailures() = runTest {
        val f = fixture()
        val context = ApplicationProvider.getApplicationContext<Context>()
        fun worker() = TestListenableWorkerBuilder<UserDataSyncWorker>(context)
            .setWorkerFactory(
                object : WorkerFactory() {
                    override fun createWorker(appContext: Context, workerClassName: String, workerParameters: WorkerParameters): ListenableWorker =
                        UserDataSyncWorker(appContext, workerParameters, f.sync)
                },
            )
            .build()

        f.harness.offline = true
        f.wishlist.add("d1")
        assertEquals(SyncOutcome.RETRY_LATER, f.sync.syncNow())
        assertEquals(ListenableWorker.Result.retry(), worker().doWork())

        f.harness.offline = false
        server.enqueue(json(200, Fixtures.wishlistEntry("d1")))
        server.enqueue(json(200, Fixtures.wishlistPage(Fixtures.wishlistEntry("d1"))))
        assertEquals(ListenableWorker.Result.success(), worker().doWork())
        assertEquals(false, f.wishlist.hasPendingChanges())

        f.harness.tokenSource.token = null
        assertEquals(SyncOutcome.NOT_SIGNED_IN, f.sync.syncNow())
        assertEquals(DataResult.Failure(com.rova.core.common.result.RovaError.SessionExpired), f.wishlist.sync())
    }

    @Test
    fun startPrunesDocumentsPastTheirRetention() = runTest {
        val f = fixture()
        f.harness.cacheStore.put(CacheKey("profile", "me"), Fixtures.me(), asOf = null, validUntil = null)
        f.harness.clock.now = f.harness.clock.now.plus(java.time.Duration.ofDays(400))
        f.sync.start()
        testScheduler.runCurrent()
        // Room runs the delete on its own executor.
        kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) { kotlinx.coroutines.delay(500) }
        testScheduler.runCurrent()
        assertEquals("nothing left to prune", 0, f.harness.cacheStore.prune())
    }
    @Test
    fun startRequestsASyncWhenSignedInAndOnEveryReconnect() = runTest {
        val f = fixture()
        f.sync.start()
        f.sync.start()
        testScheduler.runCurrent()
        assertEquals(1, f.harness.scheduler.requests.get())

        f.harness.connectivity.online.value = false
        testScheduler.runCurrent()
        f.harness.connectivity.online.value = true
        testScheduler.runCurrent()
        assertEquals(2, f.harness.scheduler.requests.get())

        f.sync.onSignedIn()
        assertEquals(3, f.harness.scheduler.requests.get())
    }
}

/** In-memory [OfflineRegionManager] that records deletions. */
class FakeOfflineRegions(regionIds: List<EntityId>) : OfflineRegionManager {
    private val packages = MutableStateFlow(regionIds.map(::installed))
    val deleted = mutableListOf<EntityId>()
    var failDeletes = false

    override fun observePackages(): Flow<List<OfflinePackage>> = packages

    override fun observePackage(regionId: EntityId): Flow<OfflinePackage?> = packages.map { list -> list.firstOrNull { it.regionId == regionId } }

    override suspend fun download(manifest: OfflinePackageManifest): DataResult<DownloadRequestResult> =
        DataResult.Success(DownloadRequestResult.Enqueued)

    override suspend fun pause(regionId: EntityId) = Unit

    override suspend fun resume(regionId: EntityId) = Unit

    override suspend fun cancel(regionId: EntityId) = Unit

    override suspend fun retry(regionId: EntityId) = Unit

    override suspend fun delete(regionId: EntityId) {
        check(!failDeletes) { "storage error" }
        deleted += regionId
        packages.value = packages.value.filterNot { it.regionId == regionId }
    }

    override suspend fun onLatestVersionKnown(regionId: EntityId, latestVersion: String) = Unit

    override suspend fun installedPackage(regionId: EntityId): InstalledPackage? = null

    override suspend fun availableStorageBytes(): Long = Long.MAX_VALUE

    private fun installed(regionId: EntityId) = OfflinePackage(
        regionId = regionId,
        regionName = regionId,
        version = "1",
        format = "pmtiles",
        state = OfflinePackageState.INSTALLED,
        bytesDownloaded = 1,
        totalBytes = 1,
        sha256 = "0".repeat(64),
        localPath = null,
        attribution = "© OpenStreetMap contributors",
        installedAt = null,
        failureReason = null,
    )
}
