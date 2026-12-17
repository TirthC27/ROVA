package com.rova.core.model

import java.time.Instant

/** A downloadable offline map region (from /maps/regions). */
data class MapRegion(
    val id: EntityId,
    val name: String,
    val parentName: String?,
    val bounds: GeoBounds,
    /** Real boundary geometry as GeoJSON when the server provides it; null means bounds only. */
    val boundaryGeoJson: String?,
    val estimatedSizeBytes: Long?,
    val latestVersion: String?,
)

/** Map package manifest (from /maps/regions/{id}/manifest). */
data class MapRegionManifest(
    val regionId: EntityId,
    val version: String,
    /** Package format, e.g. "pmtiles" or "maplibre-offline-db". Selects the loader. */
    val format: String,
    val sizeBytes: Long,
    val sha256: String,
    val downloadUrl: String,
    val downloadExpiresAt: Instant?,
    val attribution: String,
    val license: String,
    val requiredEntitlement: PlusFeature?,
    val minAppVersion: String?,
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

/** Terrain (raster DEM) manifest for advanced 3D terrain (Plus). */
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
