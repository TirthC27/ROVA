package com.rova.core.maps.manifest

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant

/** Maps contract 0.2.0 `PackageManifest` JSON (field names from contracts/openapi.yaml). */
class ManifestMappingTest {

    private val sha = "c3ab8ff13720e8ad9047dd39466b3c8974e592c2fa383d4a3960714caef0c4f2"

    private fun json(
        tilesUrl: String = "https://api.example.invalid/api/v1/maps/files/tok1",
        glyphPath: String = "Noto Sans Regular/0-255.pbf",
        total: Long = 4_826_084,
        extraRole: String = "style",
    ) = """
        {
          "manifest_version": 1,
          "region": {
            "id": "2716479d-b724-4ea7-8f23-228bbd5480da", "slug": "south-goa", "name": "South Goa",
            "kind": "district", "country_code": "IN",
            "bounds": {"min_lon": 73.85, "min_lat": 14.85, "max_lon": 74.25, "max_lat": 15.35},
            "boundary_quality": "bbox_only", "packages": []
          },
          "package_id": "6f2c1f9e-0c43-4a36-9d0f-2b1f4f1c9a01",
          "kind": "basemap_2d",
          "version": 3,
          "format": "pmtiles",
          "format_version": 3,
          "tile_type": "mvt",
          "tile_encoding": null,
          "min_zoom": 0,
          "max_zoom": 15,
          "min_client_schema": 1,
          "total_size_bytes": $total,
          "data_as_of": "2026-12-17T00:00:00Z",
          "entitlement": "free",
          "attribution": {"text": "Protomaps © OpenStreetMap contributors", "license_name": "ODbL-1.0", "license_url": "https://www.openstreetmap.org/copyright"},
          "assets": [
            {"role": "tiles", "url": "$tilesUrl", "url_expires_at": "2026-12-17T11:00:00+00:00",
             "size_bytes": 4825884, "sha256": "${sha.uppercase()}", "content_type": "application/vnd.pmtiles", "details": {}},
            {"role": "glyphs", "url": "https://api.example.invalid/api/v1/maps/files/tok2", "url_expires_at": "2026-12-17T11:00:00Z",
             "size_bytes": 100, "sha256": "$sha", "content_type": "application/x-protobuf", "details": {"path": "$glyphPath"}},
            {"role": "$extraRole", "url": "https://api.example.invalid/api/v1/maps/files/tok3", "url_expires_at": "2026-12-17T11:00:00Z",
             "size_bytes": 100, "sha256": "$sha", "content_type": "application/json", "details": {}}
          ],
          "offline_policy": {"works_offline": true, "requires_network": false, "entitlement_check": "none", "offline_routing": false},
          "generated_at": "2026-12-17T10:00:00Z",
          "some_future_field": {"ignored": true}
        }
    """.trimIndent()

    @Test
    fun `maps every contract field used by the downloader`() {
        val manifest = ContractManifestJson.decode(json())
        assertEquals("2716479d-b724-4ea7-8f23-228bbd5480da", manifest.regionId)
        assertEquals("South Goa", manifest.regionName)
        val bounds = manifest.regionBounds!!
        assertEquals(14.85, bounds.south, 0.0)
        assertEquals(74.25, bounds.east, 0.0)
        assertEquals(PackageKind.BASEMAP_2D, manifest.kind)
        assertEquals("3", manifest.version)
        assertEquals("pmtiles", manifest.format)
        assertEquals(3, manifest.formatVersion)
        assertEquals(4_826_084L, manifest.totalSizeBytes)
        assertEquals(PackageEntitlement.FREE, manifest.entitlement)
        assertEquals("none", manifest.entitlementCheck)
        assertEquals("ODbL-1.0", manifest.attribution.licenseName)
        assertEquals("Protomaps © OpenStreetMap contributors", manifest.attribution.text)
        val tiles = manifest.tilesAsset!!
        assertEquals(4_825_884L, tiles.sizeBytes)
        assertEquals("checksums are normalised to lower case", sha, tiles.sha256)
        assertEquals(Instant.parse("2026-12-17T11:00:00Z"), tiles.urlExpiresAt)
        assertNull(tiles.detailsPath)
        assertEquals("Noto Sans Regular/0-255.pbf", manifest.assets.first { it.role == AssetRole.GLYPHS }.detailsPath)
        assertTrue(ManifestValidation.problems(manifest).isEmpty())
    }

    @Test
    fun `install paths follow the asset roles`() {
        val manifest = ContractManifestJson.decode(json())
        val paths = manifest.assets.map { ManifestValidation.installPath(it) }
        assertEquals(listOf("tiles.pmtiles", "glyphs/Noto Sans Regular/0-255.pbf", "style.json"), paths)
    }

    @Test
    fun `unknown asset roles from a newer server are ignored`() {
        val manifest = ContractManifestJson.decode(json(extraRole = "hologram", total = 4_825_984))
        assertEquals(listOf(AssetRole.TILES, AssetRole.GLYPHS), manifest.assets.map { it.role })
        assertTrue(ManifestValidation.problems(manifest).isEmpty())
    }

    @Test
    fun `asset paths that escape the package directory are rejected`() {
        val manifest = ContractManifestJson.decode(json(glyphPath = "../../databases/offline-maps.db"))
        assertEquals(listOf(ManifestProblem.INVALID_ASSET_PATH), ManifestValidation.problems(manifest))
    }

    @Test
    fun `size totals, checksums, schemes and formats are validated`() {
        val manifest = ContractManifestJson.decode(json())
        assertTrue(ManifestProblem.SIZE_MISMATCH in ManifestValidation.problems(manifest.copy(totalSizeBytes = 1)))
        val badSha = manifest.copy(assets = manifest.assets.map { it.copy(sha256 = "xyz") })
        assertTrue(ManifestProblem.INVALID_CHECKSUM in ManifestValidation.problems(badSha))
        val fileUrl = manifest.copy(assets = manifest.assets.map { it.copy(url = "file:///etc/passwd") })
        assertTrue(ManifestProblem.INVALID_URL in ManifestValidation.problems(fileUrl))
        assertTrue(ManifestProblem.UNSUPPORTED_FORMAT in ManifestValidation.problems(manifest.copy(format = "mbtiles")))
        assertTrue(ManifestProblem.UNSUPPORTED_CLIENT_SCHEMA in ManifestValidation.problems(manifest.copy(minClientSchema = 2)))
        val noTiles = manifest.copy(assets = manifest.assets.filter { it.role != AssetRole.TILES })
        assertTrue(ManifestProblem.MISSING_TILES in ManifestValidation.problems(noTiles))
    }

    /** The dev map stack (devtools/maps/manifest.ps1) must emit manifests the app accepts. Skipped without local data. */
    @Test
    fun `dev map stack manifests decode and validate`() {
        val dir = java.io.File("../../devtools/maps/data/api/regions")
        val templates = dir.listFiles()?.mapNotNull { java.io.File(it, "manifest.template.json").takeIf(java.io.File::isFile) }.orEmpty()
        org.junit.Assume.assumeTrue("run devtools/maps/manifest.ps1 to generate dev manifests", templates.isNotEmpty())
        templates.forEach { file ->
            val body = file.readText()
                .replace("{{BASE}}", "http://10.0.2.2:8090")
                .replace("{{EXPIRES_UNIX}}", "1797523021")
                .replace("{{EXPIRES_AT}}", "2026-12-17T15:57:01Z")
            val manifest = ContractManifestJson.decode(body)
            assertEquals(emptyList<ManifestProblem>(), ManifestValidation.problems(manifest))
            assertEquals("ODbL-1.0", manifest.attribution.licenseName)
            assertTrue(manifest.tilesAsset!!.url.startsWith("http://10.0.2.2:8090/api/v1/maps/files/"))
        }
    }

    @Test
    fun `terrain manifests map kind, encoding and Plus entitlement`() {
        val terrain = json()
            .replace("\"basemap_2d\"", "\"terrain_3d\"")
            .replace("\"tile_encoding\": null", "\"tile_encoding\": \"terrarium\"")
            .replace("\"entitlement\": \"free\"", "\"entitlement\": \"plus\"")
            .replace("\"entitlement_check\": \"none\"", "\"entitlement_check\": \"offline_entitlement_proof\"")
        val manifest = ContractManifestJson.decode(terrain)
        assertEquals(PackageKind.TERRAIN_3D, manifest.kind)
        assertEquals("terrarium", manifest.tileEncoding)
        assertEquals(PackageEntitlement.PLUS, manifest.entitlement)
        assertEquals("offline_entitlement_proof", manifest.entitlementCheck)
    }
}
