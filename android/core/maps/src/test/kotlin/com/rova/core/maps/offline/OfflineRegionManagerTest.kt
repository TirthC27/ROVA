package com.rova.core.maps.offline

import app.cash.turbine.test
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.maps.DownloadRequestResult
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
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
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
class OfflineRegionManagerTest {

    @get:Rule
    val temp = TemporaryFolder()

    private val tiles = fakeArchive(64_000)
    private lateinit var db: OfflineMapsDatabase
    private lateinit var files: PackageFiles
    private val storage = FakeStorage()
    private val scheduler = RecordingScheduler()
    private lateinit var manager: DefaultOfflineRegionManager

    @Before
    fun setUp() {
        db = inMemoryDatabase()
        files = PackageFiles(temp.newFolder("files"))
        manager = DefaultOfflineRegionManager(db.packages(), files, storage, scheduler, Dispatchers.IO)
    }

    @After
    fun tearDown() = db.close()

    private val key = DefaultOfflineRegionManager.packageKey(SOUTH_GOA_ID, "20261217")

    private fun manifest(version: String = "20261217") = testManifest("https://maps.example.invalid/f/$version", tiles, version = version)

    /** Simulates an installed package on disk and in the database. */
    private suspend fun install(version: String) {
        manager.download(manifest(version))
        val k = DefaultOfflineRegionManager.packageKey(SOUTH_GOA_ID, version)
        val staged = files.stagedFile(SOUTH_GOA_ID, version, "tiles.pmtiles")
        staged.parentFile!!.mkdirs()
        staged.writeBytes(tiles)
        val dir = files.promote(SOUTH_GOA_ID, version)
        db.packages().markInstalled(k, dir.absolutePath, 1)
    }

    @Test
    fun `duplicate download requests enqueue one job`() = runTest {
        assertEquals(DataResult.Success(DownloadRequestResult.Enqueued), manager.download(manifest()))
        assertEquals(DataResult.Success(DownloadRequestResult.AlreadyPresent), manager.download(manifest()))
        // A different version while the first is still running is also refused.
        assertEquals(DataResult.Success(DownloadRequestResult.AlreadyPresent), manager.download(manifest("20261218")))
        assertEquals(listOf(SOUTH_GOA_ID to key), scheduler.enqueued)
        assertEquals(1, db.packages().all().size)
    }

    @Test
    fun `an installed version is AlreadyPresent`() = runTest {
        install("20261217")
        assertEquals(DataResult.Success(DownloadRequestResult.AlreadyPresent), manager.download(manifest()))
    }

    @Test
    fun `low storage pre-check refuses the download without creating a row`() = runTest {
        storage.available = 10_000
        val result = manager.download(manifest()) as DataResult.Success
        val refused = result.data as DownloadRequestResult.InsufficientStorage
        assertEquals(10_000L, refused.availableBytes)
        assertTrue(refused.requiredBytes > tiles.size)
        assertTrue(db.packages().all().isEmpty())
        assertTrue(scheduler.enqueued.isEmpty())
    }

    @Test
    fun `invalid manifests are rejected before anything is stored`() = runTest {
        val traversal = manifest().copy(regionId = "../escape")
        val result = manager.download(traversal)
        assertTrue(result is DataResult.Failure && result.error is RovaError.Validation)
        assertTrue(db.packages().all().isEmpty())
    }

    @Test
    fun `cancel stops the job and deletes partial files`() = runTest {
        manager.download(manifest())
        val part = files.partFile(SOUTH_GOA_ID, "20261217", "tiles.pmtiles")
        part.parentFile!!.mkdirs()
        part.writeBytes(tiles.copyOfRange(0, 1000))

        manager.cancel(SOUTH_GOA_ID)

        assertEquals(listOf(SOUTH_GOA_ID), scheduler.cancelled)
        assertNull(db.packages().get(key))
        assertFalse(part.exists())
        assertFalse(files.stagingDir(SOUTH_GOA_ID, "20261217").exists())
    }

    @Test
    fun `cancelling an update keeps the installed version`() = runTest {
        install("1")
        manager.download(manifest("2"))
        manager.cancel(SOUTH_GOA_ID)
        assertNotNull(manager.installedPackage(SOUTH_GOA_ID))
        assertEquals("1", manager.installedPackage(SOUTH_GOA_ID)!!.version)
    }

    @Test
    fun `pause and resume move between PAUSED and QUEUED`() = runTest {
        manager.download(manifest())
        manager.pause(SOUTH_GOA_ID)
        assertEquals(OfflinePackageState.PAUSED, db.packages().get(key)!!.state)
        assertEquals(listOf(SOUTH_GOA_ID), scheduler.cancelled)

        manager.resume(SOUTH_GOA_ID)
        assertEquals(OfflinePackageState.QUEUED, db.packages().get(key)!!.state)
        assertEquals(2, scheduler.enqueued.size)
    }

    @Test
    fun `retry re-enqueues a failed package`() = runTest {
        manager.download(manifest())
        db.packages().setState(key, OfflinePackageState.FAILED, FailureReasons.CHECKSUM_MISMATCH, 1)
        manager.retry(SOUTH_GOA_ID)
        val row = db.packages().get(key)!!
        assertEquals(OfflinePackageState.QUEUED, row.state)
        assertNull(row.failureReason)
        assertEquals(2, scheduler.enqueued.size)
    }

    @Test
    fun `delete removes every version and its files`() = runTest {
        install("1")
        val preview = files.previewFile(SOUTH_GOA_ID, "1", "BEACH")
        preview.parentFile!!.mkdirs()
        preview.writeBytes(byteArrayOf(1))
        manager.delete(SOUTH_GOA_ID)
        assertFalse(preview.exists())
        assertTrue(db.packages().all().isEmpty())
        assertFalse(File(files.root, SOUTH_GOA_ID).exists())
        assertNull(manager.installedPackage(SOUTH_GOA_ID))
    }

    @Test
    fun `recovery after process death re-enqueues interrupted downloads and sweeps orphans`() = runTest {
        manager.download(manifest())
        db.packages().setState(key, OfflinePackageState.DOWNLOADING, null, 1) // the process died mid-transfer
        val orphan = files.installDir("orphan-region", "1")
        orphan.mkdirs()
        File(orphan, "tiles.pmtiles").writeBytes(byteArrayOf(1))
        scheduler.enqueued.clear()

        manager.recover()

        assertEquals(listOf(SOUTH_GOA_ID to key), scheduler.enqueued)
        assertEquals(OfflinePackageState.QUEUED, db.packages().get(key)!!.state)
        assertFalse(orphan.exists())
    }

    @Test
    fun `newer server version marks the installed package UPDATE_AVAILABLE`() = runTest {
        install("9")
        manager.onLatestVersionKnown(SOUTH_GOA_ID, "8")
        assertEquals(OfflinePackageState.INSTALLED, db.packages().get(DefaultOfflineRegionManager.packageKey(SOUTH_GOA_ID, "9"))!!.state)
        manager.onLatestVersionKnown(SOUTH_GOA_ID, "10")
        assertEquals(OfflinePackageState.UPDATE_AVAILABLE, db.packages().get(DefaultOfflineRegionManager.packageKey(SOUTH_GOA_ID, "9"))!!.state)
        assertNotNull("an update-available package still renders", manager.installedPackage(SOUTH_GOA_ID))
    }

    @Test
    fun `observePackages shows one entry per region, preferring the running update`() = runTest {
        install("1")
        manager.observePackages().test {
            assertEquals(listOf("1" to OfflinePackageState.INSTALLED), awaitItem().map { it.version to it.state })
            manager.download(manifest("2"))
            assertEquals(listOf("2" to OfflinePackageState.QUEUED), awaitItem().map { it.version to it.state })
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun `installedPackage exposes attribution and bounds for offline rendering`() = runTest {
        install("1")
        val installed = manager.installedPackage(SOUTH_GOA_ID)!!
        assertEquals("Protomaps \u00A9 OpenStreetMap contributors", installed.attribution)
        assertEquals("ODbL-1.0", installed.licenseName)
        assertEquals(14.85, installed.bounds!!.south, 0.0)
        assertTrue(File(installed.directory, "tiles.pmtiles").isFile)
    }
}
