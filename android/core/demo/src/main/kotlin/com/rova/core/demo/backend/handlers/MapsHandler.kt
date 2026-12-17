package com.rova.core.demo.backend.handlers

import com.rova.core.common.config.DemoEnvironment
import com.rova.core.demo.backend.DomainHandler
import com.rova.core.demo.backend.Services
import com.rova.core.demo.backend.core.intersects
import com.rova.core.demo.backend.core.iso
import com.rova.core.demo.backend.http.ApiException
import com.rova.core.demo.backend.http.Call
import com.rova.core.demo.backend.http.Cursors
import com.rova.core.demo.backend.http.DemoBody
import com.rova.core.demo.backend.http.DemoRequest
import com.rova.core.demo.backend.http.DemoResponse
import com.rova.core.demo.backend.http.Route
import com.rova.core.demo.backend.http.Validator
import com.rova.core.demo.backend.http.keysetPage
import com.rova.core.demo.backend.wire.BBox
import com.rova.core.demo.backend.wire.ErrorResponse
import com.rova.core.demo.backend.wire.ManifestAsset
import com.rova.core.demo.backend.wire.MapAttribution
import com.rova.core.demo.backend.wire.MapRegion
import com.rova.core.demo.backend.wire.MapRegionDetail
import com.rova.core.demo.backend.wire.OfflinePolicy
import com.rova.core.demo.backend.wire.PackageManifest
import com.rova.core.demo.backend.wire.PackageSummary
import com.rova.core.demo.backend.wire.RegionPage
import com.rova.core.demo.backend.wire.TerrainManifestResponse
import com.rova.core.demo.maps.DemoAssetSource
import com.rova.core.demo.maps.DemoMapPackage
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import com.rova.core.demo.backend.core.hmacSha256
import java.util.Base64
import java.util.Locale

/**
 * `offline-maps` tag (ADR-A014). Regions and manifests describe the real Goa PMTiles extracts
 * bundled in the demo APK; `GET /maps/files/{token}` streams them with full HTTP Range support.
 * There is no licensed DEM, so the terrain manifest is the contract's honest `unavailable`.
 */
class MapsHandler(private val s: Services) : DomainHandler {
    private val ctx = s.ctx

    override fun routes() = listOf(
        Route("GET", "/api/v1/maps/regions", "listMapRegions", ::listRegions),
        Route("GET", "/api/v1/maps/regions/{region_id}", "getMapRegion", ::getRegion),
        Route("GET", "/api/v1/maps/regions/{region_id}/manifest", "getMapRegionManifest", ::manifest),
        Route("GET", "/api/v1/maps/terrain/manifest", "getTerrainManifest", ::terrain),
        Route("GET", "/api/v1/maps/files/{token}", "downloadMapFile", ::download),
    )

    private val packages get() = ctx.maps.packages

    private fun summary(p: DemoMapPackage) = PackageSummary(p.packageId, "basemap_2d", p.version, p.sizeBytes, "free", p.dataAsOf, p.dataAsOf)

    private fun bounds(p: DemoMapPackage) = BBox(p.bounds.minLon, p.bounds.minLat, p.bounds.maxLon, p.bounds.maxLat)

    private fun quality(p: DemoMapPackage) = if (p.boundary != null) "osm" else "bbox_only"

    private fun region(p: DemoMapPackage) = MapRegion(p.regionId, p.slug, p.name, "area", "IN", bounds(p), quality(p), listOf(summary(p)))

    private fun listRegions(call: Call): DemoResponse {
        val v = Validator()
        val r = call.request
        val q = v.queryString(r, "q", minLength = 2, maxLength = 80)
        val bbox = r.query("bbox")
        val limit = v.queryInt(r, "limit", 20, 1, 50)
        v.check()
        val b = bbox?.let { requireBbox(it) }
        val cursor = Cursors.decode(r.query("cursor"))
        val rows = packages.packages
            .filter { q == null || it.name.lowercase(Locale.ROOT).contains(q.lowercase(Locale.ROOT)) || Trigram.similarity(it.name, q) >= Trigram.THRESHOLD }
            .filter { b == null || b.intersects(doubleArrayOf(it.bounds.minLon, it.bounds.minLat, it.bounds.maxLon, it.bounds.maxLat)) }
            .sortedWith(compareBy<DemoMapPackage> { it.name }.thenBy { it.regionId })
        val (page, next) = keysetPage(
            rows,
            limit,
            cursor,
            isAfter = { row, c -> row.name > Cursors.string(c, "n") || (row.name == Cursors.string(c, "n") && row.regionId > Cursors.string(c, "id")) },
            cursorOf = { mapOf("n" to it.name, "id" to it.regionId) },
        )
        return DemoResponse.json(200, RegionPage.serializer(), RegionPage(page.map { region(it) }, next))
    }

    private fun packageFor(call: Call): DemoMapPackage {
        val v = Validator()
        val id = v.pathUuid("region_id", call.path("region_id"))
        v.check()
        return ctx.maps.byRegion(id) ?: throw ApiException.notFound("region")
    }

    private fun getRegion(call: Call): DemoResponse {
        val p = packageFor(call)
        val out = MapRegionDetail(p.regionId, p.slug, p.name, "area", "IN", bounds(p), quality(p), listOf(summary(p)), p.boundary, p.boundaryAttribution)
        return DemoResponse.json(200, MapRegionDetail.serializer(), out)
    }

    private fun manifest(call: Call): DemoResponse {
        s.auth.requirePrincipal(call)
        val p = packageFor(call)
        val now = ctx.now()
        val expires = now + URL_TTL_MS
        val override = ctx.mapServerUrl?.trimEnd('/')
        val url = if (override != null) "$override/tiles/${p.fileName}" else "${DemoEnvironment.BASE_URL}api/v1/maps/files/${token(p.packageId, expires / 1000)}"
        val asset = ManifestAsset(
            role = "tiles",
            url = url,
            urlExpiresAt = expires.iso(),
            sizeBytes = p.sizeBytes,
            sha256 = p.sha256,
            contentType = PMTILES_TYPE,
            details = JsonObject(
                mapOf(
                    "file_name" to JsonPrimitive(p.fileName),
                    "source" to JsonPrimitive("Protomaps basemap daily build ${packages.build} (${packages.basemapSchema})"),
                    "source_url" to JsonPrimitive(packages.sourceUrl),
                    "served_by" to JsonPrimitive(if (override != null) "dev map server (rova.demo.mapServerUrl)" else "in-app demo backend (bundled extract)"),
                    "demo" to JsonPrimitive(true),
                ),
            ),
        )
        val out = PackageManifest(
            region = region(p),
            packageId = p.packageId,
            kind = "basemap_2d",
            version = p.version,
            formatVersion = 3,
            tileType = "mvt",
            tileEncoding = null,
            minZoom = p.minZoom,
            maxZoom = p.maxZoom,
            minClientSchema = 1,
            totalSizeBytes = p.sizeBytes,
            dataAsOf = p.dataAsOf,
            entitlement = "free",
            attribution = MapAttribution(packages.attribution, packages.licenseName, packages.licenseUrl),
            assets = listOf(asset),
            offlinePolicy = OfflinePolicy(entitlementCheck = "none"),
            generatedAt = now.iso(),
        )
        return DemoResponse.json(200, PackageManifest.serializer(), out)
    }

    private fun terrain(call: Call): DemoResponse {
        val p = s.auth.requirePrincipal(call)
        if (!s.commerce.hasActivePlus(p.userId)) throw ApiException.plusRequired()
        val v = Validator()
        val id = v.queryUuid(call.request, "region_id", required = true)
        v.check()
        ctx.maps.byRegion(id!!) ?: throw ApiException.notFound("region")
        // No licensed DEM source has been chosen (B-11): honest unavailable, never a fake package.
        return DemoResponse.json(
            200,
            TerrainManifestResponse.serializer(),
            TerrainManifestResponse(availability = "unavailable", reason = "no_terrain_package_for_region", manifest = null),
        )
    }

    private fun download(call: Call): DemoResponse {
        val token = call.path("token")
        val decoded = try {
            String(Base64.getUrlDecoder().decode(token), Charsets.UTF_8).split('|')
        } catch (e: IllegalArgumentException) {
            emptyList()
        }
        if (decoded.size != 3 || decoded[2] != sign(decoded[0], decoded[1])) {
            throw ApiException.forbidden("invalid_download_token", "This download link is invalid. Fetch a new manifest.")
        }
        val exp = decoded[1].toLongOrNull() ?: throw ApiException.forbidden("invalid_download_token", "This download link is invalid. Fetch a new manifest.")
        if (exp * 1000 <= ctx.now()) throw ApiException.forbidden("download_link_expired", "This download link has expired. Fetch a new manifest.")
        val p = ctx.maps.byPackage(decoded[0]) ?: throw ApiException.notFound("file")
        // The contract declares the download body as application/octet-stream.
        return RangeResponder.respond(call.request, call.requestId, ctx.assets, p.assetPath, "application/octet-stream", "\"${p.sha256}\"")
    }

    private fun token(packageId: String, expEpochSeconds: Long): String =
        Base64.getUrlEncoder().withoutPadding().encodeToString("$packageId|$expEpochSeconds|${sign(packageId, expEpochSeconds.toString())}".toByteArray())

    private fun sign(packageId: String, exp: String): String =
        hmacSha256("rova-demo-map-file-links".toByteArray(), "$packageId|$exp".toByteArray()).joinToString("") { "%02x".format(it) }.take(32)

    companion object {
        const val URL_TTL_MS = 3_600_000L
        const val PMTILES_TYPE = "application/vnd.pmtiles"
    }
}

/** Static demo assets for the online demo map (style, PMTiles, glyphs, sprites) and demo pages. */
class DemoAssetsHandler(private val s: Services) : DomainHandler {
    override fun routes() = listOf(
        Route("GET", "/demo-assets/maps/style.json", "demoAssetStyle") { serve(it, "demo/maps/style.json") },
        Route("GET", "/demo-assets/maps/tiles/{file}", "demoAssetTiles") { serve(it, "demo/maps/tiles/${it.path("file")}") },
        Route("GET", "/demo-assets/maps/fonts/{stack}/{range}", "demoAssetGlyphs") { serve(it, "demo/maps/fonts/${it.path("stack")}/${it.path("range")}") },
        Route("GET", "/demo-assets/maps/sprites/{file}", "demoAssetSprites") { serve(it, "demo/maps/sprites/${it.path("file")}") },
        Route("GET", "/demo-assets/maps/ATTRIBUTION.txt", "demoAssetAttribution") { serve(it, "demo/maps/ATTRIBUTION.txt") },
        Route("GET", "/demo-assets/creator-terms.html", "demoAssetCreatorTerms") { serve(it, "demo/static/creator-terms.html") },
    )

    private fun serve(call: Call, assetPath: String): DemoResponse {
        if (call.request.segments.any { it == ".." || it.contains('\\') } || !s.ctx.assets.exists(assetPath)) {
            throw ApiException.notFound("asset")
        }
        return RangeResponder.respond(call.request, call.requestId, s.ctx.assets, assetPath, contentType(assetPath), null)
    }

    private fun contentType(path: String): String = when (path.substringAfterLast('.').lowercase(Locale.ROOT)) {
        "json" -> "application/json"
        "pbf" -> "application/x-protobuf"
        "pmtiles" -> MapsHandler.PMTILES_TYPE
        "png" -> "image/png"
        "html" -> "text/html; charset=utf-8"
        "txt" -> "text/plain; charset=utf-8"
        else -> "application/octet-stream"
    }
}

/** Single-range HTTP `Range` support: 200 full, 206 partial with `Content-Range`, 416 unsatisfiable. */
object RangeResponder {
    private val RANGE = Regex("^bytes=(\\d*)-(\\d*)$")

    fun respond(req: DemoRequest, requestId: String, assets: DemoAssetSource, path: String, contentType: String, etag: String?): DemoResponse {
        val size = assets.length(path)
        val base = buildList {
            add("Accept-Ranges" to "bytes")
            add("Cache-Control" to "private, max-age=3600")
            etag?.let { add("ETag" to it) }
        }
        val rangeHeader = req.header("Range")
        val ifRange = req.header("If-Range")
        if (rangeHeader == null || (ifRange != null && etag != null && ifRange != etag)) {
            return DemoResponse(200, DemoBody.Stream(contentType, size) { assets.open(path, 0) }, base)
        }
        val m = RANGE.matchEntire(rangeHeader.trim())
        val range: LongRange? = m?.let {
            val (a, b) = it.destructured
            when {
                a.isEmpty() && b.isEmpty() -> null
                a.isEmpty() -> {
                    val suffix = b.toLong()
                    if (suffix <= 0) null else maxOf(0, size - suffix)..(size - 1)
                }
                else -> {
                    val start = a.toLong()
                    val end = if (b.isEmpty()) size - 1 else minOf(b.toLong(), size - 1)
                    if (start >= size || end < start) null else start..end
                }
            }
        }
        if (range == null) {
            val err = DemoResponse.json(416, ErrorResponse.serializer(), ErrorResponse("range_not_satisfiable", "Requested range not satisfiable.", requestId, null))
            return DemoResponse(416, err.body, base + ("Content-Range" to "bytes */$size"))
        }
        val length = range.last - range.first + 1
        return DemoResponse(
            206,
            DemoBody.Stream(contentType, length) { LimitedInputStream(assets.open(path, range.first), length) },
            base + ("Content-Range" to "bytes ${range.first}-${range.last}/$size"),
        )
    }
}

private class LimitedInputStream(private val delegate: java.io.InputStream, private var remaining: Long) : java.io.InputStream() {
    override fun read(): Int {
        if (remaining <= 0) return -1
        val b = delegate.read()
        if (b >= 0) remaining--
        return b
    }

    override fun read(b: ByteArray, off: Int, len: Int): Int {
        if (remaining <= 0) return -1
        val n = delegate.read(b, off, minOf(len.toLong(), remaining).toInt())
        if (n > 0) remaining -= n
        return n
    }

    override fun close() = delegate.close()
}
