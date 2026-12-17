package com.rova.core.maps.offline

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.work.Configuration
import androidx.work.ListenableWorker
import androidx.work.NetworkType
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.WorkerFactory
import androidx.work.WorkerParameters
import androidx.work.testing.SynchronousExecutor
import androidx.work.testing.TestListenableWorkerBuilder
import androidx.work.testing.WorkManagerTestInitHelper
import androidx.work.workDataOf
import com.rova.core.maps.network.MapsHttp
import com.rova.core.maps.offline.db.OfflineMapsDatabase
import com.rova.core.maps.testing.FakeStorage
import com.rova.core.maps.testing.RecordingScheduler
import com.rova.core.maps.testing.SOUTH_GOA_ID
import com.rova.core.maps.testing.fakeArchive
import com.rova.core.maps.testing.inMemoryDatabase
import com.rova.core.maps.testing.testManifest
import com.rova.core.model.OfflinePackageState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okio.Buffer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class OfflineDownloadWorkerTest {

    @get:Rule
    val temp = TemporaryFolder()

    private val context = ApplicationProvider.getApplicationContext<Context>()
    private val tiles = fakeArchive(80_000)
    private lateinit var server: MockWebServer
    private lateinit var db: OfflineMapsDatabase
    private lateinit var files: PackageFiles
    private lateinit var downloader: PackageDownloader
    private val key = DefaultOfflineRegionManager.packageKey(SOUTH_GOA_ID, "20261217")

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        db = inMemoryDatabase()
        files = PackageFiles(temp.newFolder("files"))
        val client = MapsHttp.build(emptySet(), "test")
        downloader = PackageDownloader(db.packages(), files, client, FakeStorage(), null, Dispatchers.IO)
    }

    @After
    fun tearDown() {
        server.close()
        db.close()
    }

    private fun worker(attempt: Int = 0): OfflineDownloadWorker =
        TestListenableWorkerBuilder<OfflineDownloadWorker>(context)
            .setInputData(workDataOf(OfflineDownloadWorker.KEY_PACKAGE to key))
            .setRunAttemptCount(attempt)
            .setWorkerFactory(
                object : WorkerFactory() {
                    override fun createWorker(appContext: Context, workerClassName: String, workerParameters: WorkerParameters): ListenableWorker =
                        OfflineDownloadWorker(appContext, workerParameters, OfflineDownloadWorker.Dependencies(downloader, notifications = null))
                },
            )
            .build()

    private suspend fun seed() {
        DefaultOfflineRegionManager(db.packages(), files, FakeStorage(), RecordingScheduler(), Dispatchers.IO)
            .download(testManifest(server.url("/tiles").toString(), tiles))
    }

    @Test
    fun `worker installs the package and reports success`() = runTest {
        server.enqueue(MockResponse.Builder().code(200).body(Buffer().write(tiles)).build())
        seed()

        val result = worker().doWork()

        assertEquals(ListenableWorker.Result.success(), result)
        assertEquals(OfflinePackageState.INSTALLED, db.packages().get(key)!!.state)
    }

    @Test
    fun `transient server errors are retried by WorkManager, then fail`() = runTest {
        repeat(2) { server.enqueue(MockResponse.Builder().code(503).build()) }
        seed()

        assertEquals(ListenableWorker.Result.retry(), worker(attempt = 0).doWork())
        assertEquals(OfflinePackageState.QUEUED, db.packages().get(key)!!.state)

        val last = worker(attempt = OfflineDownloadWorker.MAX_ATTEMPTS - 1).doWork()
        assertTrue(last is ListenableWorker.Result.Failure)
        assertEquals(OfflinePackageState.FAILED, db.packages().get(key)!!.state)
    }

    @Test
    fun `scheduler keeps one unique job per region with a network constraint`() {
        WorkManagerTestInitHelper.initializeTestWorkManager(
            context,
            Configuration.Builder().setExecutor(SynchronousExecutor()).build(),
        )
        val scheduler = WorkManagerDownloadScheduler(context)

        scheduler.enqueue(SOUTH_GOA_ID, key)
        scheduler.enqueue(SOUTH_GOA_ID, key)

        val infos = WorkManager.getInstance(context)
            .getWorkInfosForUniqueWork(WorkManagerDownloadScheduler.uniqueName(SOUTH_GOA_ID)).get()
        assertEquals(1, infos.size)
        assertEquals(WorkInfo.State.ENQUEUED, infos.single().state)
        assertEquals(NetworkType.CONNECTED, infos.single().constraints.requiredNetworkType)

        scheduler.cancel(SOUTH_GOA_ID)
        val cancelled = WorkManager.getInstance(context)
            .getWorkInfosForUniqueWork(WorkManagerDownloadScheduler.uniqueName(SOUTH_GOA_ID)).get()
        assertEquals(WorkInfo.State.CANCELLED, cancelled.single().state)
    }
}
