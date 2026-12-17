package com.rova.core.maps.offline

import android.database.sqlite.SQLiteConstraintException
import app.cash.turbine.test
import com.rova.core.maps.offline.db.OfflineAssetEntity
import com.rova.core.maps.offline.db.OfflineMapsDatabase
import com.rova.core.maps.offline.db.OfflinePackageEntity
import com.rova.core.maps.testing.inMemoryDatabase
import com.rova.core.model.OfflinePackageState
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class OfflinePackageDaoTest {

    private lateinit var db: OfflineMapsDatabase

    @Before
    fun setUp() {
        db = inMemoryDatabase()
    }

    @After
    fun tearDown() = db.close()

    private fun row(version: String, state: OfflinePackageState = OfflinePackageState.QUEUED) = OfflinePackageEntity(
        key = "r1@$version", regionId = "r1", regionName = "South Goa", version = version, packageId = "p",
        format = "pmtiles", tileType = "mvt", minZoom = 0, maxZoom = 15, state = state, bytesDownloaded = 0,
        totalBytes = 100, sha256 = "a".repeat(64), attribution = "OSM", licenseName = "ODbL-1.0", licenseUrl = null,
        boundsSouth = 1.0, boundsWest = 2.0, boundsNorth = 3.0, boundsEast = 4.0, localPath = null,
        installedAtMillis = null, failureReason = null, latestVersion = null, createdAtMillis = 1, updatedAtMillis = 1,
    )

    private fun asset(key: String) = OfflineAssetEntity(
        packageKey = key, installPath = "tiles.pmtiles", role = "tiles", url = "https://x.invalid/t", urlExpiresAtMillis = 5,
        sizeBytes = 100, sha256 = "a".repeat(64), contentType = "application/vnd.pmtiles", bytesDownloaded = 0, verified = false,
    )

    @Test
    fun `package and assets round trip`() = runTest {
        db.packages().insertPackageWithAssets(row("1"), listOf(asset("r1@1")))
        assertEquals(row("1"), db.packages().get("r1@1"))
        assertEquals(listOf(asset("r1@1")), db.packages().assets("r1@1"))
    }

    @Test
    fun `region and version are unique`() = runTest {
        db.packages().insertPackage(row("1"))
        try {
            db.packages().insertPackage(row("1").copy(key = "other"))
            fail("duplicate region/version must be rejected")
        } catch (expected: SQLiteConstraintException) {
            // unique index on (region_id, version)
        }
    }

    @Test
    fun `transition only applies from the expected states`() = runTest {
        db.packages().insertPackage(row("1", OfflinePackageState.PAUSED))
        val notApplied = db.packages().transition("r1@1", listOf(OfflinePackageState.DOWNLOADING), OfflinePackageState.FAILED, "x", 2)
        assertEquals(0, notApplied)
        assertEquals(OfflinePackageState.PAUSED, db.packages().get("r1@1")!!.state)
        assertEquals(1, db.packages().transition("r1@1", listOf(OfflinePackageState.PAUSED), OfflinePackageState.QUEUED, null, 3))
    }

    @Test
    fun `markInstalled records path and full progress`() = runTest {
        db.packages().insertPackage(row("1", OfflinePackageState.VERIFYING))
        db.packages().markInstalled("r1@1", "/files/offline_maps/r1/1", 9)
        val installed = db.packages().get("r1@1")!!
        assertEquals(OfflinePackageState.INSTALLED, installed.state)
        assertEquals("/files/offline_maps/r1/1", installed.localPath)
        assertEquals(100L, installed.bytesDownloaded)
        assertEquals(9L, installed.installedAtMillis)
    }

    @Test
    fun `refreshAssetUrl matches by checksum`() = runTest {
        db.packages().insertPackageWithAssets(row("1"), listOf(asset("r1@1")))
        assertEquals(1, db.packages().refreshAssetUrl("r1@1", "a".repeat(64), "https://x.invalid/new", 99))
        assertEquals("https://x.invalid/new", db.packages().assets("r1@1").single().url)
        assertEquals(0, db.packages().refreshAssetUrl("r1@1", "b".repeat(64), "https://x.invalid/other", 99))
    }

    @Test
    fun `deleting a package cascades to its assets`() = runTest {
        db.packages().insertPackageWithAssets(row("1"), listOf(asset("r1@1")))
        db.packages().delete("r1@1")
        assertNull(db.packages().get("r1@1"))
        assertTrue(db.packages().assets("r1@1").isEmpty())
    }

    @Test
    fun `observeRegion emits changes`() = runTest {
        db.packages().observeRegion("r1").test {
            assertTrue(awaitItem().isEmpty())
            db.packages().insertPackage(row("1"))
            assertEquals(listOf("1"), awaitItem().map { it.version })
            db.packages().setState("r1@1", OfflinePackageState.DOWNLOADING, null, 2)
            assertEquals(OfflinePackageState.DOWNLOADING, awaitItem().single().state)
            cancelAndIgnoreRemainingEvents()
        }
    }
}
