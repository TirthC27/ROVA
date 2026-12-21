package com.rova.core.model

import java.time.Instant

/** Contract `boundary_quality`. [BBOX_ONLY] means no authorized boundary: show a rectangle. */
enum class BoundaryQuality { OFFICIAL, OSM, BBOX_ONLY }

enum class MapPackageKind { BASEMAP_2D, TERRAIN_3D }

/** Contract `PackageSummary`: a published package of a region. */
data class MapPackageSummary(
    val id: EntityId,
    val kind: MapPackageKind,
    val version: Int,
    /** Total bytes of all assets. */
    val sizeBytes: Long,
    val requiresPlus: Boolean,
    val dataAsOf: Instant?,
    val publishedAt: Instant?,
)

/** A downloadable offline map region (from /maps/regions and /maps/regions/{id}). */
data class MapRegion(
    val id: EntityId,
    val name: String,
    /** Not provided by contract 0.2.0; always null from the network. */
    val parentName: String?,
    val bounds: GeoBounds,
    /**
     * Simplified boundary GeoJSON (MultiPolygon) from `GET /maps/regions/{id}`; null in list results
     * and when [boundaryQuality] is [BoundaryQuality.BBOX_ONLY].
     */
    val boundaryGeoJson: String?,
    /** Size of the latest 2D package, when one is published. */
    val estimatedSizeBytes: Long?,
    /** Version of the latest 2D package, as text. */
    val latestVersion: String?,
    val slug: String? = null,
    /** Server region kind, e.g. `district`. */
    val kind: String? = null,
    val countryCode: String? = null,
    val boundaryQuality: BoundaryQuality = BoundaryQuality.BBOX_ONLY,
    val packages: List<MapPackageSummary> = emptyList(),
    val boundaryAttribution: String? = null,
)

enum class MapAssetRole { TILES, STYLE, GLYPHS, SPRITE, ROUTING, RELIEF }

/**
 * One file of a package (contract `ManifestAsset`). [url] is short-lived and supports HTTP Range;
 * when it expires, fetch a new manifest and resume at the same offset.
 */
data class MapPackageAsset(
    val role: MapAssetRole,
    val url: String,
    val urlExpiresAt: Instant,
    val sizeBytes: Long,
    /** Lower-case hex SHA-256 of the complete file. */
    val sha256: String,
    val contentType: String,
    /** Server `details` object as JSON text. */
    val detailsJson: String,
)

/** Contract `OfflinePolicy.entitlement_check`. */
enum class OfflineEntitlementCheck { NONE, OFFLINE_ENTITLEMENT_PROOF }

/**
 * Map package manifest (from /maps/regions/{id}/manifest, or inside the terrain manifest).
 *
 * Contract packages have several files ([assets]): the PMTiles archive plus style, glyphs and
 * sprites. [downloadUrl], [sha256], [sizeBytes] and [downloadExpiresAt] describe the PMTiles
 * (`tiles`) asset; [totalSizeBytes] covers every asset and is the number to check against free storage.
 */
data class MapRegionManifest(
    val regionId: EntityId,
    val version: String,
    /** Package format, always `pmtiles` in 0.2.0. Selects the loader. */
    val format: String,
    val sizeBytes: Long,
    val sha256: String,
    val downloadUrl: String,
    val downloadExpiresAt: Instant?,
    /** Attribution text that must be shown on the map. */
    val attribution: String,
    val license: String,
    /** [PlusFeature.TERRAIN_3D] for Plus terrain packages; null otherwise (see [requiresPlus]). */
    val requiredEntitlement: PlusFeature?,
    /** Not provided by contract 0.2.0 (it uses [minClientSchema]); always null. */
    val minAppVersion: String?,
    val packageId: EntityId? = null,
    val kind: MapPackageKind = MapPackageKind.BASEMAP_2D,
    val formatVersion: Int? = null,
    /** `mvt`, `png` or `webp`. */
    val tileType: String? = null,
    /** `terrarium` or `mapbox` for terrain packages. */
    val tileEncoding: String? = null,
    val minZoom: Int? = null,
    val maxZoom: Int? = null,
    /** Lowest manifest schema the client must understand. */
    val minClientSchema: Int? = null,
    val totalSizeBytes: Long? = null,
    val dataAsOf: Instant? = null,
    val requiresPlus: Boolean = false,
    val licenseUrl: String? = null,
    val assets: List<MapPackageAsset> = emptyList(),
    val entitlementCheck: OfflineEntitlementCheck = OfflineEntitlementCheck.NONE,
    /** Always false: packages contain no routing data. */
    val offlineRoutingAvailable: Boolean = false,
    val generatedAt: Instant? = null,
    val region: MapRegion? = null,
)

enum class OfflinePackageState { QUEUED, DOWNLOADING, PAUSED, VERIFYING, INSTALLED, FAILED, UPDATE_AVAILABLE }

/** A locally owned offline map package. */
data class OfflinePackage(
    val regionId: EntityId,
    val regionName: String,
    val version: String,
    val format: String,
    val state: OfflinePackageState,
    val bytesDownloaded: Long,
    val totalBytes: Long,
    val sha256: String,
    val localPath: String?,
    val attribution: String,
    val installedAt: Instant?,
    val failureReason: String?,
)

/**
 * Plus 3D terrain for a region (contract `TerrainManifestResponse`). Terrain is a raster-dem
 * PMTiles package downloaded like a 2D package; there is no online tile template in 0.2.0.
 */
sealed interface TerrainAvailability {
    data class Available(val manifest: MapRegionManifest) : TerrainAvailability

    /** [reason] e.g. `no_terrain_package_for_region` (B-11). */
    data class Unavailable(val reason: String?) : TerrainAvailability
}

/** Terrain (raster DEM) manifest for advanced 3D terrain (Plus). */
@Deprecated(
    "Contract 0.2.0 delivers terrain as a PMTiles package: use TerrainAvailability / MapRegionManifest " +
        "(MapRegionRepository.terrainManifest(regionId)). Kept so existing references compile.",
)
data class TerrainManifest(
    val version: String,
    val tileUrlTemplate: String,
    val encoding: String,
    val minZoom: Int,
    val maxZoom: Int,
    val coverage: GeoBounds?,
    val attribution: String,
    val license: String,
)
