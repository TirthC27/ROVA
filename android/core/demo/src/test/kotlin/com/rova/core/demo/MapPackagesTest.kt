package com.rova.core.demo

import com.rova.core.demo.DemoTestEnv.Companion.FREE
import com.rova.core.demo.DemoTestEnv.Companion.NORTH_GOA_REGION
import com.rova.core.demo.DemoTestEnv.Companion.SOUTH_GOA_REGION
import com.rova.core.demo.backend.core.sha256Hex
import com.rova.core.demo.maps.DemoMapCatalog
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.Request
import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.ByteArrayOutputStream
import java.time.Duration

/** Real offline map packages: manifests, Range downloads, checksum and the online demo style (ADR-A014). */
@RunWith(RobolectricTestRunner::class)
class MapPackagesTest {
    private val env = DemoTestEnv()

    @After
    fun tearDown() = env.close()

    private fun get(url: String, range: String? = null): okhttp3.Response {
        val b = Request.Builder().url(url)
        range?.let { b.header("Range", it) }
        return env.client.newCall(b.build()).execute()
    }

    private fun download(regionId: String): Pair<ByteArray, kotlinx.serialization.json.JsonObject> {
        val token = env.signIn(FREE)
        val manifest = env.call("GET", "/api/v1/maps/regions/$regionId/manifest", token).json
        val asset = manifest["assets"]!!.jsonArray.single().jsonObject
        val url = asset["url"]!!.jsonPrimitive.content
        val size = asset["size_bytes"]!!.jsonPrimitive.content.toLong()
        val out = ByteArrayOutputStream()
        var offset = 0L
        val chunk = 1_000_000L
        while (offset < size) {
            val end = minOf(offset + chunk, size) - 1
            get(url, "bytes=$offset-$end").use { r ->
                assertEquals(206, r.code)
                assertEquals("bytes $offset-$end/$size", r.header("Content-Range"))
                assertEquals("bytes", r.header("Accept-Ranges"))
                val bytes = r.body.bytes()
                assertEquals(end - offset + 1, bytes.size.toLong())
                out.write(bytes)
            }
            offset = end + 1
        }
        return out.toByteArray() to asset
    }

    @Test
    fun rangeDownloadReassemblesToTheBuildTimeChecksum() {
        val packages = DemoMapCatalog.load(env.assets).packages.packages
        assertEquals(setOf(SOUTH_GOA_REGION, NORTH_GOA_REGION), packages.map { it.regionId }.toSet())
        for (pkg in packages) {
            val (bytes, asset) = download(pkg.regionId)
            assertEquals(pkg.sizeBytes, bytes.size.toLong())
            assertEquals("sha256 of reassembled bytes == packages.json", pkg.sha256, sha256Hex(bytes))
            assertEquals(pkg.sha256, asset["sha256"]!!.jsonPrimitive.content)
            assertEquals(env.assets.length(pkg.assetPath), pkg.sizeBytes)
            // Real PMTiles v3 archive: magic "PMTiles" followed by spec version 3.
            assertArrayEquals("PMTiles".toByteArray(), bytes.copyOfRange(0, 7))
            assertEquals(3, bytes[7].toInt())
        }
    }

    @Test
    fun rangeEdgeCases() {
        val token = env.signIn(FREE)
        val asset = env.call("GET", "/api/v1/maps/regions/$SOUTH_GOA_REGION/manifest", token).json["assets"]!!.jsonArray.single().jsonObject
        val url = asset["url"]!!.jsonPrimitive.content
        val size = asset["size_bytes"]!!.jsonPrimitive.content.toLong()
        get(url).use { r ->
            assertEquals(200, r.code)
            assertEquals(size.toString(), r.header("Content-Length"))
            assertEquals("application/octet-stream", r.header("Content-Type"))
            assertEquals("\"${asset["sha256"]!!.jsonPrimitive.content}\"", r.header("ETag"))
        }
        get(url, "bytes=-100").use { r ->
            assertEquals(206, r.code)
            assertEquals("bytes ${size - 100}-${size - 1}/$size", r.header("Content-Range"))
            assertEquals(100, r.body.bytes().size)
        }
        get(url, "bytes=${size - 10}-").use { r ->
            assertEquals(206, r.code)
            assertEquals(10, r.body.bytes().size)
        }
        get(url, "bytes=$size-").use { r ->
            assertEquals(416, r.code)
            assertEquals("bytes */$size", r.header("Content-Range"))
        }
        get(url, "bytes=abc").use { assertEquals(416, it.code) }
        // Download links expire after an hour; a fresh manifest is needed.
        env.clock.advance(Duration.ofMinutes(61))
        get(url, "bytes=0-9").use { r ->
            assertEquals(403, r.code)
            assertTrue(r.body.string().contains("download_link_expired"))
        }
    }

    @Test
    fun regionsAndManifestDescribeTheRealPackages() {
        val regions = env.call("GET", "/api/v1/maps/regions").json["items"]!!.jsonArray.map { it.jsonObject }
        assertEquals(listOf("North Goa", "South Goa"), regions.map { it["name"]!!.jsonPrimitive.content })
        regions.forEach { assertEquals("bbox_only", it["boundary_quality"]!!.jsonPrimitive.content) }
        val detail = env.call("GET", "/api/v1/maps/regions/$SOUTH_GOA_REGION").json
        assertEquals("null", detail["boundary"].toString())
        val token = env.signIn(FREE)
        val manifest = env.call("GET", "/api/v1/maps/regions/$NORTH_GOA_REGION/manifest", token).json
        assertEquals("pmtiles", manifest["format"]!!.jsonPrimitive.content)
        assertEquals("free", manifest["entitlement"]!!.jsonPrimitive.content)
        assertEquals("none", manifest["offline_policy"]!!.jsonObject["entitlement_check"]!!.jsonPrimitive.content)
        assertEquals("false", manifest["offline_policy"]!!.jsonObject["offline_routing"]!!.jsonPrimitive.content)
        assertTrue(manifest["assets"]!!.jsonArray.single().jsonObject["url"]!!.jsonPrimitive.content.startsWith("https://demo.rova.invalid/api/v1/maps/files/"))
    }

    @Test
    fun onlineDemoStyleLoadsThroughTheInterceptor() {
        val style = env.call("GET", "/demo-assets/maps/style.json")
        assertEquals(200, style.code)
        val json = style.json
        assertTrue(json["glyphs"]!!.jsonPrimitive.content.startsWith("https://demo.rova.invalid/demo-assets/maps/fonts/"))
        assertTrue(json["sprite"]!!.jsonPrimitive.content.startsWith("https://demo.rova.invalid/demo-assets/maps/sprites/"))
        val sources = json["sources"]!!.jsonObject
        assertEquals(setOf("south-goa", "north-goa"), sources.keys)
        sources.values.forEach { s ->
            val u = s.jsonObject["url"]!!.jsonPrimitive.content
            assertTrue(u, u.startsWith("pmtiles://https://demo.rova.invalid/demo-assets/maps/tiles/"))
            val tiles = u.removePrefix("pmtiles://")
            get(tiles, "bytes=0-126").use { r -> assertEquals(206, r.code) }
            assertTrue(s.jsonObject["attribution"]!!.jsonPrimitive.content.contains("OpenStreetMap"))
        }
        val glyph = json["glyphs"]!!.jsonPrimitive.content.replace("{fontstack}", "Noto Sans Regular").replace("{range}", "0-255")
        get(glyph).use { r ->
            assertEquals(200, r.code)
            assertEquals("application/x-protobuf", r.header("Content-Type"))
            assertTrue(r.body.bytes().isNotEmpty())
        }
        get(json["sprite"]!!.jsonPrimitive.content + ".json").use { assertEquals(200, it.code) }
        get(json["sprite"]!!.jsonPrimitive.content + "@2x.png").use { assertEquals("image/png", it.header("Content-Type")) }
        assertEquals(404, env.call("GET", "/demo-assets/maps/tiles/missing.pmtiles").code)
        assertEquals(200, env.call("GET", "/demo-assets/creator-terms.html").code)
    }

    @Test
    fun otherHostsPassThroughTheInterceptor() {
        val server = mockwebserver3.MockWebServer()
        server.enqueue(mockwebserver3.MockResponse.Builder().code(200).body("from the network").build())
        server.start()
        env.client.newCall(Request.Builder().url(server.url("/tiles/x.pmtiles")).build()).execute().use { r ->
            assertEquals("from the network", r.body.string())
        }
        assertEquals(1, server.requestCount)
        server.close()
    }
}
