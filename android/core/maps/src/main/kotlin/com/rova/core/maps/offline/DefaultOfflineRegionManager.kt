package com.rova.core.maps.offline

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.maps.DownloadRequestResult
import com.rova.core.maps.InstalledPackage
import com.rova.core.maps.OfflineRegionManager
import com.rova.core.maps.manifest.ManifestValidation
import com.rova.core.maps.manifest.OfflinePackageManifest
import com.rova.core.maps.manifest.PackageKind
import com.rova.core.maps.offline.db.OfflineAssetEntity
import com.rova.core.maps.offline.db.OfflinePackageDao
import com.rova.core.maps.offline.db.OfflinePackageEntity
import com.rova.core.model.EntityId
import com.rova.core.model.GeoBounds
import com.rova.core.model.OfflinePackage
import com.rova.core.model.OfflinePackageState
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.File
import java.time.Clock
import java.time.Instant

/**
 * [OfflineRegionManager] over the offline maps Room database, [PackageFiles] and a
 * [DownloadScheduler] (WorkManager in the app). See ADR-A302.
 */
class DefaultOfflineRegionManager(
    private val dao: OfflinePackageDao,
    private val files: PackageFiles,
    private val storage: StorageSpace,
    private val scheduler: DownloadScheduler,
    private val ioDispatcher: CoroutineDispatcher,
    private val clock: Clock = Clock.systemUTC(),
) : OfflineRegionManager {

    private val mutex = Mutex()

    override fun observePackages(): Flow<List<OfflinePackage>> = dao.observeAll()
        .map { rows -> rows.groupBy { it.regionId }.values.mapNotNull(::displayRow).map { it.toModel() } }
        .distinctUntilChanged()

    override fun observePackage(regionId: EntityId): Flow<OfflinePackage?> = dao.observeRegion(regionId)
        .map { rows -> displayRow(rows)?.toModel() }
        .distinctUntilChanged()

    override suspend fun download(manifest: OfflinePackageManifest): DataResult<DownloadRequestResult> {
        val problems = ManifestValidation.problems(manifest)
        if (problems.isNotEmpty()) {
            return DataResult.Failure(RovaError.Validation("invalid_manifest: " + problems.joinToString(",") { it.code }))
        }
        if (manifest.kind != PackageKind.BASEMAP_2D) {
            // Terrain packages need the Plus offline proof and a terrain renderer (Task 25).
            return DataResult.Failure(RovaError.Validation("unsupported_package_kind"))
        }
        return mutex.withLock {
            val rows = dao.forRegion(manifest.regionId)
            val sameVersion = rows.firstOrNull { it.version == manifest.version }
            if (sameVersion != null && sameVersion.state != OfflinePackageState.FAILED) {
                return@withLock DataResult.Success(DownloadRequestResult.AlreadyPresent)
            }
            if (rows.any { it.state in IN_PROGRESS }) {
                return@withLock DataResult.Success(DownloadRequestResult.AlreadyPresent)
            }
            val sharedOnDisk = withContext(ioDispatcher) {
                manifest.assets.filter { it.isShared && files.isSharedReady(it.sha256) }.sumOf { it.sizeBytes }
            }
            val alreadyOnDisk = (sameVersion?.let { onDiskBytes(it) } ?: 0L).coerceAtLeast(sharedOnDisk)
            val available = storage.availableBytes(files.root)
            val required = StorageRules.requiredBytes(manifest.totalSizeBytes - alreadyOnDisk)
            if (available < required) {
                return@withLock DataResult.Success(DownloadRequestResult.InsufficientStorage(required, available))
            }
            val key = packageKey(manifest.regionId, manifest.version)
            if (sameVersion != null) {
                // Retry of a failed attempt with a fresh manifest: new URLs, same files.
                dao.upsertAssets(assetsFor(key, manifest, previous = dao.assets(key)))
                dao.setState(key, OfflinePackageState.QUEUED, null, now())
            } else {
                dao.insertPackageWithAssets(entityFor(key, manifest), assetsFor(key, manifest, previous = emptyList()))
            }
            scheduler.enqueue(manifest.regionId, key)
            DataResult.Success(DownloadRequestResult.Enqueued)
        }
    }

    override suspend fun pause(regionId: EntityId) = mutex.withLock {
        val row = activeRow(regionId) ?: return@withLock
        val changed = dao.transition(
            row.key,
            listOf(OfflinePackageState.QUEUED, OfflinePackageState.DOWNLOADING),
            OfflinePackageState.PAUSED,
            null,
            now(),
        )
        if (changed > 0) scheduler.cancel(regionId)
    }

    override suspend fun resume(regionId: EntityId) = mutex.withLock {
        val row = dao.forRegion(regionId).firstOrNull { it.state == OfflinePackageState.PAUSED } ?: return@withLock
        if (dao.transition(row.key, listOf(OfflinePackageState.PAUSED), OfflinePackageState.QUEUED, null, now()) > 0) {
            scheduler.enqueue(regionId, row.key)
        }
    }

    override suspend fun cancel(regionId: EntityId) = mutex.withLock {
        val pending = dao.forRegion(regionId).filter { it.state !in INSTALLED }
        if (pending.isEmpty()) return@withLock
        scheduler.cancel(regionId)
        pending.forEach { row ->
            dao.delete(row.key)
            withContext(ioDispatcher) { files.deleteStaging(row.regionId, row.version) }
        }
        sweepShared()
    }

    override suspend fun retry(regionId: EntityId) = mutex.withLock {
        val row = dao.forRegion(regionId).lastOrNull { it.state == OfflinePackageState.FAILED } ?: return@withLock
        if (dao.transition(row.key, listOf(OfflinePackageState.FAILED), OfflinePackageState.QUEUED, null, now()) > 0) {
            scheduler.enqueue(regionId, row.key)
        }
    }

    override suspend fun delete(regionId: EntityId) = mutex.withLock {
        scheduler.cancel(regionId)
        dao.forRegion(regionId).forEach { row ->
            dao.delete(row.key)
            withContext(ioDispatcher) {
                files.deleteStaging(row.regionId, row.version)
                files.deleteInstalled(row.regionId, row.version)
            }
        }
        withContext(ioDispatcher) { files.deleteRegion(regionId) }
        sweepShared()
    }

    /** Removes shared style/glyph/sprite assets that no remaining package refers to. */
    private suspend fun sweepShared() {
        val keep = dao.all().flatMap { dao.assets(it.key) }
            .filter { ManifestValidation.isShared(it.installPath) }
            .map { it.sha256 }
            .toSet()
        withContext(ioDispatcher) { files.sweepShared(keep) }
    }

    override suspend fun onLatestVersionKnown(regionId: EntityId, latestVersion: String) {
        val installed = dao.forRegion(regionId).firstOrNull { it.state == OfflinePackageState.INSTALLED } ?: return
        if (compareVersions(latestVersion, installed.version) > 0) {
            dao.markUpdateAvailable(installed.key, latestVersion, now())
        }
    }

    override suspend fun installedPackage(regionId: EntityId): InstalledPackage? {
        val row = dao.forRegion(regionId).lastOrNull { it.state in INSTALLED && it.localPath != null } ?: return null
        val dir = File(row.localPath!!)
        val present = withContext(ioDispatcher) { File(dir, ManifestValidation.TILES_FILE).isFile }
        if (!present) return null
        return InstalledPackage(
            regionId = row.regionId,
            version = row.version,
            directory = dir.absolutePath,
            attribution = row.attribution,
            licenseName = row.licenseName,
            bounds = row.bounds(),
            minZoom = row.minZoom,
            maxZoom = row.maxZoom,
        )
    }

    override suspend fun availableStorageBytes(): Long = withContext(ioDispatcher) { storage.availableBytes(files.root) }

    /**
     * Process-start recovery: re-enqueues interrupted downloads (unique work with KEEP, so a job
     * WorkManager already restored is not duplicated) and removes files no row refers to.
     */
    suspend fun recover() = mutex.withLock {
        val rows = dao.all()
        rows.filter { it.state in INTERRUPTED }.forEach { row ->
            dao.transition(row.key, INTERRUPTED.toList(), OfflinePackageState.QUEUED, null, now())
            scheduler.enqueue(row.regionId, row.key)
        }
        withContext(ioDispatcher) { files.sweepOrphans(rows.map { it.regionId to it.version }.toSet()) }
        sweepShared()
    }

    private suspend fun activeRow(regionId: EntityId): OfflinePackageEntity? =
        dao.forRegion(regionId).firstOrNull { it.state == OfflinePackageState.QUEUED || it.state == OfflinePackageState.DOWNLOADING }

    private suspend fun onDiskBytes(row: OfflinePackageEntity): Long = withContext(ioDispatcher) {
        dao.assets(row.key).sumOf { if (it.verified) it.sizeBytes else files.partialLength(row.regionId, row.version, it.installPath) }
    }

    private fun displayRow(rows: List<OfflinePackageEntity>): OfflinePackageEntity? =
        rows.lastOrNull { it.state !in INSTALLED } ?: rows.lastOrNull()

    private fun entityFor(key: String, manifest: OfflinePackageManifest): OfflinePackageEntity {
        val now = now()
        val bounds = manifest.regionBounds
        return OfflinePackageEntity(
            key = key,
            regionId = manifest.regionId,
            regionName = manifest.regionName,
            version = manifest.version,
            packageId = manifest.packageId,
            format = manifest.format,
            tileType = manifest.tileType,
            minZoom = manifest.minZoom,
            maxZoom = manifest.maxZoom,
            state = OfflinePackageState.QUEUED,
            bytesDownloaded = 0,
            totalBytes = manifest.totalSizeBytes,
            sha256 = manifest.tilesAsset!!.sha256,
            attribution = manifest.attribution.text,
            licenseName = manifest.attribution.licenseName,
            licenseUrl = manifest.attribution.licenseUrl,
            boundsSouth = bounds?.south,
            boundsWest = bounds?.west,
            boundsNorth = bounds?.north,
            boundsEast = bounds?.east,
            localPath = null,
            installedAtMillis = null,
            failureReason = null,
            latestVersion = null,
            createdAtMillis = now,
            updatedAtMillis = now,
        )
    }

    private fun assetsFor(key: String, manifest: OfflinePackageManifest, previous: List<OfflineAssetEntity>): List<OfflineAssetEntity> =
        manifest.assets.map { asset ->
            val path = ManifestValidation.installPath(asset)!!
            val old = previous.firstOrNull { it.installPath == path && it.sha256 == asset.sha256 }
            OfflineAssetEntity(
                packageKey = key,
                installPath = path,
                role = asset.role.wire,
                url = asset.url,
                urlExpiresAtMillis = asset.urlExpiresAt?.toEpochMilli(),
                sizeBytes = asset.sizeBytes,
                sha256 = asset.sha256,
                contentType = asset.contentType,
                bytesDownloaded = old?.bytesDownloaded ?: 0,
                verified = old?.verified ?: false,
            )
        }

    private fun now(): Long = clock.millis()

    companion object {
        private val INSTALLED = setOf(OfflinePackageState.INSTALLED, OfflinePackageState.UPDATE_AVAILABLE)
        private val IN_PROGRESS = setOf(
            OfflinePackageState.QUEUED,
            OfflinePackageState.DOWNLOADING,
            OfflinePackageState.PAUSED,
            OfflinePackageState.VERIFYING,
        )
        private val INTERRUPTED = setOf(OfflinePackageState.DOWNLOADING, OfflinePackageState.VERIFYING, OfflinePackageState.QUEUED)

        fun packageKey(regionId: String, version: String): String = "$regionId@$version"

        /** Numeric comparison when both are integers (contract versions), otherwise lexical. */
        fun compareVersions(a: String, b: String): Int {
            val x = a.toLongOrNull()
            val y = b.toLongOrNull()
            return if (x != null && y != null) x.compareTo(y) else a.compareTo(b)
        }
    }
}

internal fun OfflinePackageEntity.bounds(): GeoBounds? =
    if (boundsSouth != null && boundsWest != null && boundsNorth != null && boundsEast != null) {
        GeoBounds(south = boundsSouth, west = boundsWest, north = boundsNorth, east = boundsEast)
    } else {
        null
    }

internal fun OfflinePackageEntity.toModel(): OfflinePackage = OfflinePackage(
    regionId = regionId,
    regionName = regionName,
    version = version,
    format = format,
    state = state,
    bytesDownloaded = bytesDownloaded.coerceAtMost(totalBytes),
    totalBytes = totalBytes,
    sha256 = sha256,
    localPath = localPath,
    attribution = attribution,
    installedAt = installedAtMillis?.let(Instant::ofEpochMilli),
    failureReason = failureReason,
)
