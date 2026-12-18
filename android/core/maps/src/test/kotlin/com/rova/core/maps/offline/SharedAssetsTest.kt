package com.rova.core.maps.offline

import com.rova.core.common.result.DataResult
import com.rova.core.maps.DownloadRequestResult
import com.rova.core.maps.manifest.AssetRole
import com.rova.core.maps.manifest.ContractManifestJson
import com.rova.core.maps.manifest.ManifestAsset
import com.rova.core.maps.manifest.ManifestValidation
import com.rova.core.maps.network.MapsHttp
import com.rova.core.maps.offline.db.OfflineMapsDatabase
import com.rova.core.maps.style.OfflineStyleWriter
import com.rova.core.maps.testing.FakeStorage
import com.rova.core.maps.testing.RecordingScheduler
import com.rova.core.maps.testing.fakeArchive
import com.rova.core.maps.testing.inMemoryDatabase
import com.rova.core.maps.testing.sha256Hex
import com.rova.core.maps.testing.testManifest
import com.rova.core.model.OfflinePackageState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import okio.Buffer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.Collections
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/** Contract 0.3.0 shared assets: style-light/dark.json, glyphs.zip, sprites.zip (download once, unzip safely). */
@RunWith(RobolectricTestRunner::class)
class SharedAssetsTest {
    @get:Rule
    val temp = TemporaryFolder()

    private lateinit var server: MockWebServer
    private lateinit var db: OfflineMapsDatabase
    private lateinit var files: PackageFiles
    private val storage = FakeStorage()
    private val scheduler = RecordingScheduler()
    private val requested = Collections.synchronizedList(mutableListOf<String>())
    private val bodies = mutableMapOf<String, ByteArray>()

    private val style = """{"version":8,"glyphs":"{ROVA_GLYPHS}","sprite":"{ROVA_SPRITE}","sources":{"protomaps":{"type":"vector","url":"{ROVA_TILES}"}},"layers":[{"id":"places","type":"symbol","source":"protomaps","source-layer":"places","layout":{"text-field":"{name}"}}]}"""
    private val glyphsZip = zip("Noto Sans Regular/0-255.pbf" to byteArrayOf(1, 2, 3), "OFL.txt" to "licence".toByteArray())
    private val spritesZip = zip("light.json" to "{}".toByteArray(), "light.png" to byteArrayOf(9), "dark.json" to "{}".toByteArray())

    @Before
    fun setUp() {
        bodies["/style-light"] = style.toByteArray()
        bodies["/glyphs"] = glyphsZip
        bodies["/sprites"] = spritesZip
        bodies["/tiles-a"] = fakeArchive(50_000, seed = 1)
        bodies["/tiles-b"] = fakeArchive(40_000, seed = 2)
        server = MockWebServer()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.url.encodedPath
                requested += path
                val body = bodies[path] ?: return MockResponse.Builder().code(404).build()
                return MockResponse.Builder().code(200).body(Buffer().write(body)).build()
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

    private fun shared(role: AssetRole, path: String, flavor: String? = null) = ManifestAsset(
        role = role,
        url = server.url(path).toString(),
        urlExpiresAt = null,
        sizeBytes = bodies.getValue(path).size.toLong(),
        sha256 = sha256Hex(bodies.getValue(path)),
        contentType = if (role == AssetRole.STYLE) "application/json" else "application/zip",
        detailsPath = null,
        flavor = flavor,
    )

    private fun manifest(regionId: String, tilesPath: String) = testManifest(
        tilesUrl = server.url(tilesPath).toString(),
        tiles = bodies.getValue(tilesPath),
        extraAssets = listOf(
            shared(AssetRole.STYLE, "/style-light", "light"),
            shared(AssetRole.GLYPHS, "/glyphs"),
            shared(AssetRole.SPRITE, "/sprites"),
        ),
    ).copy(regionId = regionId)

    private fun manager() = DefaultOfflineRegionManager(db.packages(), files, storage, scheduler, Dispatchers.IO)

    private fun downloader() = PackageDownloader(
        db.packages(), files, MapsHttp.build(emptySet(), MapsHttp.userAgent("test")), storage, null, Dispatchers.IO,
    )

    @Test
    fun `0_3_0 manifest maps flavor and archive install paths`() {
        val json = """{"region":{"id":"r1","name":"South Goa"},"package_id":"p","kind":"basemap_2d","version":1,"format":"pmtiles",
            "format_version":3,"tile_type":"mvt","min_zoom":0,"max_zoom":15,"min_client_schema":1,"total_size_bytes":4,"entitlement":"free",
            "attribution":{"text":"© OpenStreetMap","license_name":"ODbL"},"offline_policy":{"entitlement_check":"none"},
            "assets":[
             {"role":"tiles","url":"https://x/t","size_bytes":1,"sha256":"${"a".repeat(64)}","content_type":"application/vnd.pmtiles","details":{}},
             {"role":"style","url":"https://x/l","size_bytes":1,"sha256":"${"b".repeat(64)}","content_type":"application/json","details":{"flavor":"light"}},
             {"role":"style","url":"https://x/d","size_bytes":1,"sha256":"${"c".repeat(64)}","content_type":"application/json","details":{"flavor":"dark"}},
             {"role":"glyphs","url":"https://x/g","size_bytes":1,"sha256":"${"d".repeat(64)}","content_type":"application/zip","details":{"layout":"{fontstack}/{range}.pbf"}}]}"""
        val m = ContractManifestJson.decode(json)
        assertEquals(
            listOf("tiles.pmtiles", "style-light.json", "style-dark.json", "glyphs.zip"),
            m.assets.map { ManifestValidation.installPath(it) },
        )
        assertEquals(listOf(false, true, true, true), m.assets.map { it.isShared })
        assertTrue(ManifestValidation.problems(m).isEmpty())
    }

    @Test
    fun `shared assets download once and are reused by a second region`() = runTest {
        val m = manager()
        assertEquals(DataResult.Success(DownloadRequestResult.Enqueued), m.download(manifest("region-a", "/tiles-a")))
        assertEquals(DownloadOutcome.Installed, downloader().run(DefaultOfflineRegionManager.packageKey("region-a", "20261217")))
        assertEquals(listOf("/tiles-a", "/glyphs", "/sprites", "/style-light").sorted(), requested.sorted())

        requested.clear()
        assertEquals(DataResult.Success(DownloadRequestResult.Enqueued), m.download(manifest("region-b", "/tiles-b")))
        val progress = mutableListOf<Long>()
        val outcome = downloader().run(DefaultOfflineRegionManager.packageKey("region-b", "20261217")) { done, _ -> progress += done }
        assertEquals(DownloadOutcome.Installed, outcome)
        assertEquals("only the region's own tiles are fetched", listOf("/tiles-b"), requested.toList())
        assertEquals(OfflinePackageState.INSTALLED, db.packages().get(DefaultOfflineRegionManager.packageKey("region-b", "20261217"))!!.state)

        val glyphSha = sha256Hex(glyphsZip)
        assertTrue(File(files.sharedDir(glyphSha), "glyphs/Noto Sans Regular/0-255.pbf").isFile)
        assertTrue(File(files.sharedDir(sha256Hex(spritesZip)), "sprites/light.json").isFile)
        val refs = files.readSharedRefs(files.installDir("region-b", "20261217"))
        assertEquals(glyphSha, refs["glyphs.zip"])

        // Deleting one region keeps the shared assets the other still uses; deleting both removes them.
        m.delete("region-a")
        assertTrue(files.isSharedReady(glyphSha))
        m.delete("region-b")
        assertFalse(files.isSharedReady(glyphSha))
    }

    @Test
    fun `zip slip entries reject the whole archive`() {
        val evil = temp.newFile("evil.zip").apply { writeBytes(zip("../escape.txt" to byteArrayOf(1))) }
        val dest = temp.newFolder("out")
        try {
            SafeUnzip.extract(evil, dest)
            fail("expected UnsafeArchiveException")
        } catch (expected: UnsafeArchiveException) {
            // expected
        }
        assertFalse(File(dest.parentFile, "escape.txt").exists())
        val absolute = temp.newFile("abs.zip").apply { writeBytes(zip("/etc/x" to byteArrayOf(1))) }
        try {
            SafeUnzip.extract(absolute, temp.newFolder("out2"))
            fail("expected UnsafeArchiveException")
        } catch (expected: UnsafeArchiveException) {
            // expected
        }
    }

    @Test
    fun `a bad archive fails the download as invalid_archive`() = runTest {
        bodies["/glyphs"] = zip("../../x.pbf" to byteArrayOf(1))
        manager().download(manifest("region-a", "/tiles-a"))
        val outcome = downloader().run(DefaultOfflineRegionManager.packageKey("region-a", "20261217"))
        assertEquals(DownloadOutcome.Failed(FailureReasons.INVALID_ARCHIVE), outcome)
        assertFalse(files.installDir("region-a", "20261217").exists())
    }

    @Test
    fun `placeholders are replaced with local files`() {
        val out = OfflineStyleWriter.fillPlaceholders(
            style = style,
            tilesPath = "/data/files/offline_maps/r/1/tiles.pmtiles",
            glyphsUrl = "file:///data/shared/glyphs/{fontstack}/{range}.pbf",
            spriteUrl = "file:///data/shared/sprites/light",
            attribution = "© OpenStreetMap",
        )
        val root = Json.parseToJsonElement(out).jsonObject
        assertEquals("file:///data/shared/glyphs/{fontstack}/{range}.pbf", root["glyphs"]!!.jsonPrimitive.content)
        assertEquals("file:///data/shared/sprites/light", root["sprite"]!!.jsonPrimitive.content)
        val source = root["sources"]!!.jsonObject["protomaps"]!!.jsonObject
        assertEquals("pmtiles://file:///data/files/offline_maps/r/1/tiles.pmtiles", source["url"]!!.jsonPrimitive.content)
        assertFalse(out.contains("{ROVA_"))
    }

    private fun zip(vararg entries: Pair<String, ByteArray>): ByteArray {
        val bytes = ByteArrayOutputStream()
        ZipOutputStream(bytes).use { z ->
            entries.forEach { (name, data) ->
                z.putNextEntry(ZipEntry(name))
                z.write(data)
                z.closeEntry()
            }
        }
        return bytes.toByteArray()
    }
}
