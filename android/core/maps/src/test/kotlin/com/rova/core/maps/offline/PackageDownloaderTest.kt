package com.rova.core.maps.offline

import com.rova.core.common.result.DataResult
import com.rova.core.maps.DownloadRequestResult
import com.rova.core.maps.manifest.OfflineManifestSource
import com.rova.core.maps.manifest.OfflinePackageManifest
import com.rova.core.maps.network.MapsHttp
import com.rova.core.maps.offline.db.OfflineMapsDatabase
import com.rova.core.maps.testing.FakeStorage
import com.rova.core.maps.testing.RecordingScheduler
import com.rova.core.maps.testing.SOUTH_GOA_ID
import com.rova.core.maps.testing.fakeArchive
import com.rova.core.maps.testing.inMemoryDatabase
import com.rova.core.maps.testing.sha256Hex
import com.rova.core.maps.testing.testManifest
import com.rova.core.model.OfflinePackageState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.runTest
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import okhttp3.Interceptor
import okio.Buffer
import org.junit.After
import org.junit.Assert.assertArrayEquals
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
import java.time.Instant
import java.util.Collections

@RunWith(RobolectricTestRunner::class)
class PackageDownloaderTest {

    @get:Rule
    val temp = TemporaryFolder()

    private val tiles = fakeArchive(300_000)
    private lateinit var server: MockWebServer
    private lateinit var db: OfflineMapsDatabase
    private lateinit var files: PackageFiles
    private val storage = FakeStorage()
    private val scheduler = RecordingScheduler()
    private val requests = Collections.synchronizedList(mutableListOf<RecordedRequest>())
    private val seenByEnvironment = Collections.synchronizedList(mutableListOf<String>())
    private val environmentInterceptor = Interceptor { chain ->
        seenByEnvironment += chain.request().url.encodedPath
        chain.proceed(chain.request())
    }
    private val client = MapsHttp.build(setOf(environmentInterceptor), MapsHttp.userAgent("test"))

    /** Default server: serves [tiles] at /tiles and honours `Range: bytes=n-`. */
    private var handler: (RecordedRequest) -> MockResponse = { serveRange(it, tiles) }

    @Before
    fun setUp() {
        server = MockWebServer()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                requests += request
                return handler(request)
            }
        }
        server.start()
        db = inMemoryDatabase()
        files = PackageFiles(temp.newFolder("files"))
    }

    @After
    fun tearDown() {
        server.close()
        db.close()
    }

    private fun manager() = DefaultOfflineRegionManager(db.packages(), files, storage, scheduler, Dispatchers.IO)

    private fun downloader(source: OfflineManifestSource? = null, step: Long = 16 * 1024) =
        PackageDownloader(db.packages(), files, client, storage, source, Dispatchers.IO, progressStepBytes = step)

    private suspend fun enqueue(manifest: OfflinePackageManifest): String {
        assertEquals(DataResult.Success(DownloadRequestResult.Enqueued), manager().download(manifest))
        return DefaultOfflineRegionManager.packageKey(manifest.regionId, manifest.version)
    }

    private fun tilesUrl(path: String = "/tiles") = server.url(path).toString()

    private fun installedTiles(version: String = "20261217") = File(files.installDir(SOUTH_GOA_ID, version), "tiles.pmtiles")

    @Test
    fun `downloads, verifies and installs atomically`() = runTest {
        val key = enqueue(testManifest(tilesUrl(), tiles))
        val progress = mutableListOf<Long>()

        val outcome = downloader().run(key) { done, _ -> progress += done }

        assertEquals(DownloadOutcome.Installed, outcome)
        assertArrayEquals(tiles, installedTiles().readBytes())
        assertFalse("staging must be gone after install", files.stagingDir(SOUTH_GOA_ID, "20261217").exists())
        val row = db.packages().get(key)!!
        assertEquals(OfflinePackageState.INSTALLED, row.state)
        assertEquals(files.installDir(SOUTH_GOA_ID, "20261217").absolutePath, row.localPath)
        assertEquals(tiles.size.toLong(), row.bytesDownloaded)
        // Progress is real bytes: monotonic, never above the total, ends at the total.
        assertEquals(progress.sorted(), progress)
        assertTrue(progress.all { it <= tiles.size })
        assertEquals(tiles.size.toLong(), progress.last())
    }

    @Test
    fun `resumes from the partial file with a Range request`() = runTest {
        val key = enqueue(testManifest(tilesUrl(), tiles))
        val half = tiles.size / 2
        val part = files.partFile(SOUTH_GOA_ID, "20261217", "tiles.pmtiles")
        part.parentFile!!.mkdirs()
        part.writeBytes(tiles.copyOfRange(0, half)) // bytes left by a previous run before process death

        assertEquals(DownloadOutcome.Installed, downloader().run(key))

        assertEquals(1, requests.size)
        assertEquals("bytes=$half-", requests.single().headers["Range"])
        assertArrayEquals(tiles, installedTiles().readBytes())
    }

    @Test
    fun `an interrupted transfer resumes in the same run`() = runTest {
        var first = true
        handler = { request ->
            if (first) {
                first = false
                // Connection dropped after 100 000 bytes: a complete response that is too short.
                MockResponse.Builder().code(200).body(Buffer().write(tiles.copyOfRange(0, 100_000))).build()
            } else {
                serveRange(request, tiles)
            }
        }
        val key = enqueue(testManifest(tilesUrl(), tiles))

        assertEquals(DownloadOutcome.Installed, downloader().run(key))
        assertEquals("bytes=100000-", requests[1].headers["Range"])
        assertArrayEquals(tiles, installedTiles().readBytes())
    }

    @Test
    fun `a server that ignores Range restarts the file from zero`() = runTest {
        handler = { MockResponse.Builder().code(200).body(Buffer().write(tiles)).build() }
        val key = enqueue(testManifest(tilesUrl(), tiles))
        val part = files.partFile(SOUTH_GOA_ID, "20261217", "tiles.pmtiles")
        part.parentFile!!.mkdirs()
        part.writeBytes(ByteArray(1000) { 1 }) // stale bytes that must not end up in the file

        assertEquals(DownloadOutcome.Installed, downloader().run(key))
        assertArrayEquals(tiles, installedTiles().readBytes())
    }

    @Test
    fun `checksum mismatch fails the package and installs nothing`() = runTest {
        val key = enqueue(testManifest(tilesUrl(), tiles, sha256 = sha256Hex(byteArrayOf(1, 2, 3))))

        val outcome = downloader().run(key)

        assertEquals(DownloadOutcome.Failed(FailureReasons.CHECKSUM_MISMATCH), outcome)
        val row = db.packages().get(key)!!
        assertEquals(OfflinePackageState.FAILED, row.state)
        assertEquals(FailureReasons.CHECKSUM_MISMATCH, row.failureReason)
        assertNull(row.localPath)
        assertFalse(files.installDir(SOUTH_GOA_ID, "20261217").exists())
        assertFalse("corrupt partial file is discarded", files.partFile(SOUTH_GOA_ID, "20261217", "tiles.pmtiles").exists())
    }

    @Test
    fun `low storage fails before any request`() = runTest {
        val key = enqueue(testManifest(tilesUrl(), tiles))
        storage.available = 1024

        assertEquals(DownloadOutcome.Failed(FailureReasons.INSUFFICIENT_STORAGE), downloader().run(key))
        assertEquals(0, requests.size)
        assertEquals(FailureReasons.INSUFFICIENT_STORAGE, db.packages().get(key)!!.failureReason)
    }

    @Test
    fun `ENOSPC is recognised through the cause chain`() {
        val enospc = android.system.ErrnoException("write", android.system.OsConstants.ENOSPC)
        assertTrue(isNoSpaceLeft(java.io.IOException("write failed", enospc)))
        assertTrue(isNoSpaceLeft(java.io.IOException("write failed: ENOSPC (No space left on device)")))
        assertFalse(isNoSpaceLeft(java.io.IOException("Connection reset")))
    }

    @Test
    fun `expired signed URL refreshes the manifest and resumes at the same offset`() = runTest {
        val half = tiles.size / 2
        handler = { request ->
            when (request.url.encodedPath) {
                "/expired" -> MockResponse.Builder().code(403).build()
                else -> serveRange(request, tiles)
            }
        }
        val key = enqueue(testManifest(tilesUrl("/expired"), tiles))
        val part = files.partFile(SOUTH_GOA_ID, "20261217", "tiles.pmtiles")
        part.parentFile!!.mkdirs()
        part.writeBytes(tiles.copyOfRange(0, half))
        var refreshes = 0
        val source = OfflineManifestSource { regionId ->
            refreshes++
            assertEquals(SOUTH_GOA_ID, regionId)
            DataResult.Success(testManifest(tilesUrl("/fresh"), tiles))
        }

        assertEquals(DownloadOutcome.Installed, downloader(source).run(key))

        assertEquals(1, refreshes)
        assertEquals(listOf("/expired", "/fresh"), requests.map { it.url.encodedPath })
        assertEquals("bytes=$half-", requests[1].headers["Range"])
        assertArrayEquals(tiles, installedTiles().readBytes())
        assertEquals(tilesUrl("/fresh"), db.packages().assets(key).single().url)
    }

    @Test
    fun `URL past its expiry time is refreshed before the request`() = runTest {
        val key = enqueue(testManifest(tilesUrl("/old"), tiles, expiresAt = Instant.parse("2020-01-01T00:00:00Z")))
        val source = OfflineManifestSource { DataResult.Success(testManifest(tilesUrl("/new"), tiles)) }

        assertEquals(DownloadOutcome.Installed, downloader(source).run(key))
        assertEquals(listOf("/new"), requests.map { it.url.encodedPath })
    }

    @Test
    fun `expired URL without a manifest source fails honestly`() = runTest {
        handler = { MockResponse.Builder().code(403).build() }
        val key = enqueue(testManifest(tilesUrl(), tiles))

        assertEquals(DownloadOutcome.Failed(FailureReasons.MANIFEST_REFRESH_UNAVAILABLE), downloader(source = null).run(key))
        assertFalse(files.installDir(SOUTH_GOA_ID, "20261217").exists())
    }

    @Test
    fun `a new package version during the download fails instead of mixing versions`() = runTest {
        handler = { MockResponse.Builder().code(403).build() }
        val key = enqueue(testManifest(tilesUrl(), tiles))
        val source = OfflineManifestSource { DataResult.Success(testManifest(tilesUrl("/v2"), tiles, version = "20261218")) }

        assertEquals(DownloadOutcome.Failed(FailureReasons.MANIFEST_CHANGED), downloader(source).run(key))
    }

    @Test
    fun `server errors are retryable and keep partial bytes`() = runTest {
        var calls = 0
        handler = { request ->
            calls++
            if (calls == 1) MockResponse.Builder().code(200).body(Buffer().write(tiles.copyOfRange(0, 50_000))).build()
            else MockResponse.Builder().code(503).build()
        }
        val key = enqueue(testManifest(tilesUrl(), tiles))

        assertEquals(DownloadOutcome.Retryable(FailureReasons.server(503)), downloader().run(key))
        assertEquals(OfflinePackageState.QUEUED, db.packages().get(key)!!.state)
        assertEquals(50_000L, files.partialLength(SOUTH_GOA_ID, "20261217", "tiles.pmtiles"))
    }

    @Test
    fun `pause during the transfer stops and keeps the partial file`() = runTest {
        val key = DefaultOfflineRegionManager.packageKey(SOUTH_GOA_ID, "20261217")
        handler = { request ->
            // The user pauses while the response is being written.
            runBlocking { db.packages().setState(key, OfflinePackageState.PAUSED, null, 0) }
            serveRange(request, tiles)
        }
        enqueue(testManifest(tilesUrl(), tiles))

        assertEquals(DownloadOutcome.Stopped, downloader(step = 8 * 1024).run(key))
        assertEquals(OfflinePackageState.PAUSED, db.packages().get(key)!!.state)
        assertTrue(files.partialLength(SOUTH_GOA_ID, "20261217", "tiles.pmtiles") in 1 until tiles.size)
        assertFalse(files.installDir(SOUTH_GOA_ID, "20261217").exists())
    }

    @Test
    fun `installing an update replaces the older version only at the end`() = runTest {
        val v1 = enqueue(testManifest(tilesUrl(), tiles, version = "1"))
        assertEquals(DownloadOutcome.Installed, downloader().run(v1))
        val newer = fakeArchive(120_000, seed = 9)
        handler = { serveRange(it, newer) }
        val v2 = enqueue(testManifest(tilesUrl(), newer, version = "2"))
        assertTrue("old version still installed while the update downloads", installedTiles("1").isFile)

        assertEquals(DownloadOutcome.Installed, downloader().run(v2))

        assertFalse(installedTiles("1").exists())
        assertArrayEquals(newer, installedTiles("2").readBytes())
        assertNull(db.packages().get(v1))
    }

    @Test
    fun `environment interceptors see every download request`() = runTest {
        val key = enqueue(testManifest(tilesUrl(), tiles))
        downloader().run(key)
        assertEquals(listOf("/tiles"), seenByEnvironment.toList())
        assertTrue(client.interceptors.last() === environmentInterceptor)
    }

    private fun serveRange(request: RecordedRequest, bytes: ByteArray): MockResponse {
        val range = request.headers["Range"]
        if (range == null) {
            return MockResponse.Builder().code(200).addHeader("Accept-Ranges", "bytes").body(Buffer().write(bytes)).build()
        }
        val start = range.removePrefix("bytes=").substringBefore('-').toInt()
        if (start >= bytes.size) {
            return MockResponse.Builder().code(416).addHeader("Content-Range", "bytes */${bytes.size}").build()
        }
        return MockResponse.Builder()
            .code(206)
            .addHeader("Content-Range", "bytes $start-${bytes.size - 1}/${bytes.size}")
            .body(Buffer().write(bytes.copyOfRange(start, bytes.size)))
            .build()
    }
}
