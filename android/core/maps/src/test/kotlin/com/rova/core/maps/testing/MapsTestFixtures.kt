package com.rova.core.maps.testing

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import com.rova.core.maps.manifest.AssetRole
import com.rova.core.maps.manifest.ManifestAsset
import com.rova.core.maps.manifest.OfflinePackageManifest
import com.rova.core.maps.manifest.PackageAttribution
import com.rova.core.maps.manifest.PackageEntitlement
import com.rova.core.maps.manifest.PackageKind
import com.rova.core.maps.offline.DownloadScheduler
import com.rova.core.maps.offline.StorageSpace
import com.rova.core.maps.offline.db.OfflineMapsDatabase
import com.rova.core.model.GeoBounds
import java.io.File
import java.security.MessageDigest
import java.time.Instant
import kotlin.random.Random

const val SOUTH_GOA_ID = "2716479d-b724-4ea7-8f23-228bbd5480da"

fun sha256Hex(bytes: ByteArray): String =
    MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }

/** Deterministic stand-in for a PMTiles archive (content is irrelevant to the downloader). */
fun fakeArchive(size: Int, seed: Int = 7): ByteArray = Random(seed).nextBytes(size)

fun inMemoryDatabase(): OfflineMapsDatabase = Room.inMemoryDatabaseBuilder(
    ApplicationProvider.getApplicationContext<Context>(),
    OfflineMapsDatabase::class.java,
).allowMainThreadQueries().build()

fun testManifest(
    tilesUrl: String,
    tiles: ByteArray,
    version: String = "20261217",
    expiresAt: Instant? = Instant.parse("2099-01-01T00:00:00Z"),
    extraAssets: List<ManifestAsset> = emptyList(),
    sha256: String = sha256Hex(tiles),
): OfflinePackageManifest {
    val tilesAsset = ManifestAsset(
        role = AssetRole.TILES,
        url = tilesUrl,
        urlExpiresAt = expiresAt,
        sizeBytes = tiles.size.toLong(),
        sha256 = sha256,
        contentType = "application/vnd.pmtiles",
        detailsPath = null,
    )
    val assets = listOf(tilesAsset) + extraAssets
    return OfflinePackageManifest(
        regionId = SOUTH_GOA_ID,
        regionName = "South Goa",
        regionBounds = GeoBounds(south = 14.85, west = 73.85, north = 15.35, east = 74.25),
        packageId = "6f2c1f9e-0c43-4a36-9d0f-2b1f4f1c9a01",
        kind = PackageKind.BASEMAP_2D,
        version = version,
        format = "pmtiles",
        formatVersion = 3,
        tileType = "mvt",
        tileEncoding = null,
        minZoom = 0,
        maxZoom = 15,
        minClientSchema = 1,
        totalSizeBytes = assets.sumOf { it.sizeBytes },
        dataAsOf = null,
        entitlement = PackageEntitlement.FREE,
        attribution = PackageAttribution("Protomaps \u00A9 OpenStreetMap contributors", "ODbL-1.0", "https://www.openstreetmap.org/copyright"),
        assets = assets,
        entitlementCheck = "none",
        generatedAt = null,
    )
}

class RecordingScheduler : DownloadScheduler {
    val enqueued = mutableListOf<Pair<String, String>>()
    val cancelled = mutableListOf<String>()

    override fun enqueue(regionId: String, packageKey: String) {
        enqueued += regionId to packageKey
    }

    override fun cancel(regionId: String) {
        cancelled += regionId
    }
}

class FakeStorage(var available: Long = 10L * 1024 * 1024 * 1024) : StorageSpace {
    override fun availableBytes(dir: File): Long = available
}
