package com.rova.core.maps

import com.rova.core.common.result.DataResult
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdHeatCell
import com.rova.core.model.CrowdLevel
import com.rova.core.model.EntityId
import com.rova.core.model.GeoBounds
import com.rova.core.model.MapRegionManifest
import com.rova.core.model.OfflinePackage
import kotlinx.coroutines.flow.Flow

/*
 * Published map interfaces (Task 2). Lane D implements the MapLibre-backed RovaMap composable
 * and the offline package manager in this module. Features only use these types.
 */

/** A destination pin. Pins carry semantic crowd level for the marker style (never colour-only). */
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
    /** Online style from configuration (AppConfig.mapStyleUrl). */
    data object ConfiguredOnline : MapSource

    /** A verified, locally installed offline package. Works without network. */
    data class OfflinePackageSource(val regionId: EntityId) : MapSource
}

/** Declarative map content consumed by the RovaMap composable. */
data class RovaMapContent(
    val source: MapSource = MapSource.ConfiguredOnline,
    val pins: List<MapPin> = emptyList(),
    /** Anonymous aggregate crowd layer only. */
    val heatCells: List<CrowdHeatCell> = emptyList(),
    val regionOutlineGeoJson: String? = null,
    val showUserLocation: Boolean = false,
    val terrain3d: Boolean = false,
)

/** Download progress for an offline package. Values reflect real bytes only. */
data class DownloadProgress(val regionId: EntityId, val bytesDownloaded: Long, val totalBytes: Long) {
    val fraction: Float get() = if (totalBytes > 0) (bytesDownloaded.toFloat() / totalBytes).coerceIn(0f, 1f) else 0f
}

sealed interface DownloadRequestResult {
    data object Enqueued : DownloadRequestResult

    /** The same region/version is already installed or downloading. */
    data object AlreadyPresent : DownloadRequestResult

    data class InsufficientStorage(val requiredBytes: Long, val availableBytes: Long) : DownloadRequestResult
}

/**
 * Offline map package manager (Lane D). Downloads run in WorkManager with resumable range
 * requests, SHA-256 verification and atomic install.
 */
interface OfflineRegionManager {
    fun observePackages(): Flow<List<OfflinePackage>>
    fun observePackage(regionId: EntityId): Flow<OfflinePackage?>
    suspend fun download(manifest: MapRegionManifest, regionName: String): DataResult<DownloadRequestResult>
    suspend fun pause(regionId: EntityId)
    suspend fun resume(regionId: EntityId)
    suspend fun cancel(regionId: EntityId)
    suspend fun retry(regionId: EntityId)
    suspend fun delete(regionId: EntityId)
    suspend fun availableStorageBytes(): Long
}
