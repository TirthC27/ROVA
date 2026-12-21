package com.rova.core.maps

import com.rova.core.common.result.DataResult
import com.rova.core.maps.manifest.OfflinePackageManifest
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdHeatCell
import com.rova.core.model.CrowdLevel
import com.rova.core.model.EntityId
import com.rova.core.model.GeoBounds
import com.rova.core.model.OfflinePackage
import kotlinx.coroutines.flow.Flow

/*
 * Published map interfaces (Task 2, completed in Task 10). Lane D implements the MapLibre-backed
 * RovaMap composable and the offline package manager in this module. Features only use these
 * types, `RovaMap` and `OfflinePackageManifest`.
 */

/**
 * A destination pin. The crowd level is drawn as a distinct marker shape as well as a colour
 * (circle = low, diamond = moderate, triangle = high, ring = unknown), never colour only.
 */
data class MapPin(
    val id: EntityId,
    val position: Coordinates,
    val title: String,
    val crowdLevel: CrowdLevel?,
    val selected: Boolean = false,
)

/** Camera request for the map facade. */
sealed interface MapCamera {
    data class Center(val target: Coordinates, val zoom: Double) : MapCamera

    data class Fit(val bounds: GeoBounds, val paddingDp: Int = 32) : MapCamera
}

/** Where the map's tiles come from. */
sealed interface MapSource {
    /**
     * Online style from configuration (`AppConfig.mapStyleUrl`). DEMO configures the demo host;
     * LIVE uses only `rova.maps.styleUrl` and shows an honest "not configured" state without it.
     */
    data object ConfiguredOnline : MapSource

    /** A verified, locally installed offline package. Renders without any network request. */
    data class OfflinePackageSource(val regionId: EntityId) : MapSource
}

/** Declarative map content consumed by the RovaMap composable. */
data class RovaMapContent(
    val source: MapSource = MapSource.ConfiguredOnline,
    val pins: List<MapPin> = emptyList(),
    /** Anonymous aggregate crowd layer only. Cells without usable data are not drawn. */
    val heatCells: List<CrowdHeatCell> = emptyList(),
    /** GeoJSON Polygon/MultiPolygon/Feature of a real boundary. Null draws nothing (never invented). */
    val regionOutlineGeoJson: String? = null,
    /**
     * Shows the location dot at [userLocation]. The dot is drawn only while the app holds a
     * location permission, whatever this flag says.
     */
    val showUserLocation: Boolean = false,
    /** Position from the environment's `LocationProvider` (device or labelled demo location). */
    val userLocation: Coordinates? = null,
    val userLocationAccuracyMeters: Float? = null,
    /**
     * Reserved for Task 25. MapLibre Native Android 13.8.0 has no 3D terrain
     * (docs/android/research/TERRAIN_RENDERER.md); RovaMap ignores this flag.
     */
    val terrain3d: Boolean = false,
    val route: List<Coordinates> = emptyList(),
    val quietLabels: Boolean = false,
)

/** Download progress for an offline package. Values reflect real bytes only. */
data class DownloadProgress(val regionId: EntityId, val bytesDownloaded: Long, val totalBytes: Long) {
    val fraction: Float get() = if (totalBytes > 0) (bytesDownloaded.toFloat() / totalBytes).coerceIn(0f, 1f) else 0f
}

sealed interface DownloadRequestResult {
    data object Enqueued : DownloadRequestResult

    /** The same region/version is already installed, or a download for the region is running. */
    data object AlreadyPresent : DownloadRequestResult

    data class InsufficientStorage(val requiredBytes: Long, val availableBytes: Long) : DownloadRequestResult
}

/** An installed, verified package that can be rendered offline. */
data class InstalledPackage(
    val regionId: EntityId,
    val version: String,
    /** Absolute directory `files/offline_maps/<regionId>/<version>/`. */
    val directory: String,
    val attribution: String,
    val licenseName: String,
    val bounds: GeoBounds?,
    val minZoom: Int,
    val maxZoom: Int,
)

/**
 * Offline map package manager (Lane D, ADR-A302). Downloads run in WorkManager with resumable
 * Range requests, streaming SHA-256 verification and an atomic install. Identical in DEMO and
 * LIVE: only the manifest source differs.
 */
interface OfflineRegionManager {
    /** One entry per region: the running download or update if any, otherwise the installed package. */
    fun observePackages(): Flow<List<OfflinePackage>>

    fun observePackage(regionId: EntityId): Flow<OfflinePackage?>

    /** Starts (or updates to) the manifest's version. Checks free storage first. */
    suspend fun download(manifest: OfflinePackageManifest): DataResult<DownloadRequestResult>

    /** Stops the transfer and keeps the verified-so-far bytes for [resume]. */
    suspend fun pause(regionId: EntityId)

    suspend fun resume(regionId: EntityId)

    /** Stops the transfer and deletes partial files. An older installed version stays usable. */
    suspend fun cancel(regionId: EntityId)

    /** Restarts a FAILED download; it resumes from verified partial bytes when they exist. */
    suspend fun retry(regionId: EntityId)

    /** Deletes every version of the region and its files. */
    suspend fun delete(regionId: EntityId)

    /** Marks the installed package UPDATE_AVAILABLE when [latestVersion] (from `GET /maps/regions`) is newer. */
    suspend fun onLatestVersionKnown(regionId: EntityId, latestVersion: String)

    /** The installed package used for offline rendering, or null. */
    suspend fun installedPackage(regionId: EntityId): InstalledPackage?

    suspend fun availableStorageBytes(): Long
}
