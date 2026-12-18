package com.rova.core.maps.offline

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.maps.manifest.ManifestValidation
import com.rova.core.maps.manifest.OfflineManifestSource
import com.rova.core.maps.offline.db.OfflineAssetEntity
import com.rova.core.maps.offline.db.OfflinePackageDao
import com.rova.core.maps.offline.db.OfflinePackageEntity
import com.rova.core.model.OfflinePackageState
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.IOException
import java.security.MessageDigest
import java.time.Clock
import java.util.concurrent.ConcurrentHashMap

/** Result of one download run (one WorkManager attempt). */
sealed interface DownloadOutcome {
    data object Installed : DownloadOutcome

    /** Terminal; the package row is FAILED with [reason]. */
    data class Failed(val reason: String) : DownloadOutcome

    /** Transient (network, server busy); WorkManager retries with backoff. Partial bytes are kept. */
    data class Retryable(val reason: String) : DownloadOutcome

    /** Paused, cancelled or deleted while running; nothing more to do. */
    data object Stopped : DownloadOutcome
}

/** Failure reason codes stored in `offline_packages.failure_reason`. */
object FailureReasons {
    const val CHECKSUM_MISMATCH = "checksum_mismatch"
    const val SIZE_MISMATCH = "size_mismatch"
    const val INSUFFICIENT_STORAGE = "insufficient_storage"
    const val URL_EXPIRED = "url_expired"
    const val MANIFEST_REFRESH_UNAVAILABLE = "manifest_refresh_unavailable"
    const val MANIFEST_REFRESH_FAILED = "manifest_refresh_failed"
    const val MANIFEST_CHANGED = "manifest_changed"
    const val NOT_FOUND = "not_found"
    const val NETWORK = "network"
    const val INSTALL_FAILED = "install_failed"
    const val INVALID_ARCHIVE = "invalid_archive"
    const val RETRYING = "retrying"
    fun server(code: Int) = "server_$code"
}

/**
 * Downloads, verifies and installs one offline package (ADR-A302). Used by
 * [OfflineDownloadWorker]; the same code runs in DEMO and LIVE.
 *
 * - Resume: each asset streams into `<staging>/<path>.part`. A new run continues at the partial
 *   file's length with `Range: bytes=<n>-` (process death, pause, network loss). A 200 reply to a
 *   range request restarts the file from zero.
 * - Streaming SHA-256: the digest is updated while bytes are written. After a resume, the existing
 *   partial bytes are hashed once before the transfer continues, so the final hash always covers
 *   the whole file. A mismatch deletes the partial file and fails the package; nothing is installed.
 * - Atomic install: verified files are renamed inside the staging directory, which is then renamed
 *   to `files/offline_maps/<regionId>/<version>/` in one step.
 * - Expired signed URL (before the request, or 401/403/410 during it): the manifest is fetched
 *   again through [OfflineManifestSource] and the transfer resumes at the same offset.
 * - Storage: free space is checked before the transfer; ENOSPC fails with
 *   `insufficient_storage` and keeps the verified-so-far bytes for a later retry.
 * - Progress: only bytes actually written to disk are reported.
 */
class PackageDownloader(
    private val dao: OfflinePackageDao,
    private val files: PackageFiles,
    private val client: OkHttpClient,
    private val storage: StorageSpace,
    private val manifestSource: OfflineManifestSource?,
    private val ioDispatcher: CoroutineDispatcher,
    private val clock: Clock = Clock.systemUTC(),
    private val progressStepBytes: Long = 256L * 1024,
) {

    suspend fun regionName(key: String): String? = dao.get(key)?.regionName

    suspend fun run(key: String, onProgress: suspend (downloaded: Long, total: Long) -> Unit = { _, _ -> }): DownloadOutcome =
        lockFor(key).withLock { runLocked(key, onProgress) }

    private suspend fun runLocked(key: String, onProgress: suspend (Long, Long) -> Unit): DownloadOutcome {
        val pkg = dao.get(key) ?: return DownloadOutcome.Stopped
        when (pkg.state) {
            OfflinePackageState.INSTALLED, OfflinePackageState.UPDATE_AVAILABLE -> return DownloadOutcome.Installed
            OfflinePackageState.PAUSED, OfflinePackageState.FAILED -> return DownloadOutcome.Stopped
            else -> Unit
        }
        val started = dao.transition(
            key,
            listOf(OfflinePackageState.QUEUED, OfflinePackageState.DOWNLOADING, OfflinePackageState.VERIFYING),
            OfflinePackageState.DOWNLOADING,
            null,
            now(),
        )
        if (started == 0) return DownloadOutcome.Stopped

        var assets = dao.assets(key)
        val onDisk = files.partialLengthsTotal(pkg, assets)
        dao.setProgress(key, onDisk, now())
        onProgress(onDisk, pkg.totalBytes)

        val available = storage.availableBytes(files.root)
        val required = StorageRules.requiredBytes(pkg.totalBytes - onDisk)
        if (available < required) return fail(key, FailureReasons.INSUFFICIENT_STORAGE)

        val progress = ProgressTracker(key, pkg.totalBytes, onDisk, onProgress)
        for (index in assets.indices) {
            val asset = assets[index]
            if (ManifestValidation.isShared(asset.installPath)) {
                // Shared style/glyphs/sprites (same sha256 for every region): download once, reuse.
                if (withContext(ioDispatcher) { files.isSharedReady(asset.sha256) }) {
                    if (!asset.verified) dao.updateAsset(asset.copy(bytesDownloaded = asset.sizeBytes, verified = true))
                    continue
                }
            } else if (asset.verified && files.stagedFile(pkg.regionId, pkg.version, asset.installPath).isFile) {
                continue
            }
            when (val result = downloadAsset(pkg, asset, progress)) {
                AssetResult.Done -> Unit
                is AssetResult.Terminal -> return fail(key, result.reason)
                is AssetResult.Transient -> return retryable(key, result.reason)
                AssetResult.Stopped -> return DownloadOutcome.Stopped
            }
            assets = dao.assets(key)
        }
        return install(pkg)
    }

    private suspend fun install(pkg: OfflinePackageEntity): DownloadOutcome {
        val moved = dao.transition(pkg.key, listOf(OfflinePackageState.DOWNLOADING), OfflinePackageState.VERIFYING, null, now())
        if (moved == 0) return DownloadOutcome.Stopped
        val sharedRefs = dao.assets(pkg.key).filter { ManifestValidation.isShared(it.installPath) }.associate { it.installPath to it.sha256 }
        val dir = try {
            withContext(ioDispatcher) {
                if (sharedRefs.values.any { !files.isSharedReady(it) }) throw IOException("Shared asset missing")
                files.writeSharedRefs(pkg.regionId, pkg.version, sharedRefs)
                files.promote(pkg.regionId, pkg.version)
            }
        } catch (e: IOException) {
            return fail(pkg.key, FailureReasons.INSTALL_FAILED)
        }
        dao.markInstalled(pkg.key, dir.absolutePath, now())
        // The new version replaces older installed versions only once it is installed.
        dao.forRegion(pkg.regionId)
            .filter { it.key != pkg.key && it.state in INSTALLED_STATES }
            .forEach { old ->
                withContext(ioDispatcher) { files.deleteInstalled(old.regionId, old.version) }
                dao.delete(old.key)
            }
        return DownloadOutcome.Installed
    }

    private suspend fun downloadAsset(pkg: OfflinePackageEntity, initial: OfflineAssetEntity, progress: ProgressTracker): AssetResult {
        var asset = initial
        var refreshedForExpiry = false
        var shortReads = 0
        while (true) {
            currentCoroutineContext().ensureActive()
            if (!isStillDownloading(pkg.key)) return AssetResult.Stopped

            val expiresAt = asset.urlExpiresAtMillis
            if (expiresAt != null && now() >= expiresAt - EXPIRY_SKEW_MILLIS && !refreshedForExpiry) {
                refreshedForExpiry = true
                when (val refreshed = refreshUrl(pkg, asset)) {
                    is Refresh.Ok -> asset = refreshed.asset
                    is Refresh.Problem -> return refreshed.result
                    Refresh.Unavailable -> Unit // Try the URL anyway; the server decides.
                }
            }

            val part = files.partFile(pkg.regionId, pkg.version, asset.installPath)
            val step = try {
                withContext(ioDispatcher) { transfer(pkg, asset, part, progress) }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (e: IOException) {
                if (isNoSpaceLeft(e)) return AssetResult.Terminal(FailureReasons.INSUFFICIENT_STORAGE)
                TransferStep.ShortRead
            }
            when (step) {
                TransferStep.Complete -> {
                    val finalFile = files.stagedFile(pkg.regionId, pkg.version, asset.installPath)
                    val renamed = withContext(ioDispatcher) {
                        finalFile.parentFile?.mkdirs()
                        finalFile.delete()
                        part.renameTo(finalFile)
                    }
                    if (!renamed) return AssetResult.Terminal(FailureReasons.INSTALL_FAILED)
                    if (ManifestValidation.isShared(asset.installPath)) {
                        try {
                            withContext(ioDispatcher) { files.commitShared(asset.sha256, asset.installPath, finalFile) }
                        } catch (e: UnsafeArchiveException) {
                            return AssetResult.Terminal(FailureReasons.INVALID_ARCHIVE)
                        } catch (e: java.util.zip.ZipException) {
                            return AssetResult.Terminal(FailureReasons.INVALID_ARCHIVE)
                        } catch (e: IOException) {
                            return AssetResult.Terminal(if (isNoSpaceLeft(e)) FailureReasons.INSUFFICIENT_STORAGE else FailureReasons.INSTALL_FAILED)
                        }
                    }
                    dao.updateAsset(asset.copy(bytesDownloaded = asset.sizeBytes, verified = true))
                    return AssetResult.Done
                }
                TransferStep.ChecksumMismatch -> {
                    withContext(ioDispatcher) { part.delete() }
                    progress.reset(files.partialLengthsTotal(pkg, dao.assets(pkg.key)))
                    return AssetResult.Terminal(FailureReasons.CHECKSUM_MISMATCH)
                }
                TransferStep.TooLong -> {
                    withContext(ioDispatcher) { part.delete() }
                    return AssetResult.Terminal(FailureReasons.SIZE_MISMATCH)
                }
                TransferStep.ShortRead -> {
                    shortReads++
                    if (shortReads >= MAX_SHORT_READS_PER_RUN) return AssetResult.Transient(FailureReasons.NETWORK)
                }
                TransferStep.Restart -> {
                    withContext(ioDispatcher) { part.delete() }
                    progress.reset(files.partialLengthsTotal(pkg, dao.assets(pkg.key)))
                    shortReads++
                    if (shortReads >= MAX_SHORT_READS_PER_RUN) return AssetResult.Transient(FailureReasons.NETWORK)
                }
                TransferStep.Stopped -> return AssetResult.Stopped
                TransferStep.Expired -> {
                    if (refreshedForExpiry) return AssetResult.Terminal(FailureReasons.URL_EXPIRED)
                    refreshedForExpiry = true
                    when (val refreshed = refreshUrl(pkg, asset)) {
                        is Refresh.Ok -> asset = refreshed.asset
                        is Refresh.Problem -> return refreshed.result
                        Refresh.Unavailable -> return AssetResult.Terminal(FailureReasons.MANIFEST_REFRESH_UNAVAILABLE)
                    }
                }
                is TransferStep.Http -> return when (step.code) {
                    404 -> AssetResult.Terminal(FailureReasons.NOT_FOUND)
                    408, 429, in 500..599 -> AssetResult.Transient(FailureReasons.server(step.code))
                    else -> AssetResult.Terminal(FailureReasons.server(step.code))
                }
            }
        }
    }

    /** One HTTP exchange for an asset. Runs on the IO dispatcher. */
    private suspend fun transfer(pkg: OfflinePackageEntity, asset: OfflineAssetEntity, part: File, progress: ProgressTracker): TransferStep {
        part.parentFile?.mkdirs()
        var offset = if (part.isFile) part.length() else 0L
        if (offset > asset.sizeBytes) {
            part.delete()
            offset = 0L
        }
        val digest = MessageDigest.getInstance("SHA-256")
        if (offset > 0) hashExisting(part, digest)
        if (offset == asset.sizeBytes) {
            return if (digest.hex() == asset.sha256) TransferStep.Complete else TransferStep.ChecksumMismatch
        }

        val request = Request.Builder()
            .url(asset.url)
            .header("Accept-Encoding", "identity") // byte offsets must refer to the stored file
            .apply { if (offset > 0) header("Range", "bytes=$offset-") }
            .build()
        val call = client.newCall(request)
        return coroutineScope {
            // Cancelling the coroutine (pause, cancel, WorkManager stop) aborts the blocking read.
            val watcher = launch {
                try {
                    awaitCancellation()
                } finally {
                    call.cancel()
                }
            }
            try {
                call.execute().use { response -> handleResponse(pkg, asset, part, offset, digest, response, progress) }
            } finally {
                watcher.cancel()
            }
        }
    }

    private suspend fun handleResponse(
        pkg: OfflinePackageEntity,
        asset: OfflineAssetEntity,
        part: File,
        requestedOffset: Long,
        digest: MessageDigest,
        response: Response,
        progress: ProgressTracker,
    ): TransferStep {
        var offset = requestedOffset
        when (response.code) {
            206 -> {
                val range = ContentRange.parse(response.header("Content-Range"))
                if (range == null || range.start != offset || (range.total != null && range.total != asset.sizeBytes)) {
                    return TransferStep.Restart
                }
            }
            200 -> if (offset > 0) {
                // The server ignored Range: start the file again from the first byte.
                part.delete()
                digest.reset()
                progress.reset(files.partialLengthsTotal(pkg, dao.assets(pkg.key)))
                offset = 0
            }
            416 -> return TransferStep.Restart
            401, 403, 410 -> return TransferStep.Expired
            else -> return TransferStep.Http(response.code)
        }
        val body = response.body
        var written = offset
        FileOutputStream(part, offset > 0).use { out ->
            body.byteStream().use { input ->
                val buffer = ByteArray(BUFFER_BYTES)
                while (true) {
                    currentCoroutineContext().ensureActive()
                    val read = input.read(buffer)
                    if (read < 0) break
                    if (written + read > asset.sizeBytes) return TransferStep.TooLong
                    out.write(buffer, 0, read)
                    digest.update(buffer, 0, read)
                    written += read
                    if (progress.add(read.toLong())) {
                        out.flush()
                        if (!isStillDownloading(pkg.key)) return TransferStep.Stopped
                    }
                }
                out.flush()
                out.fd.sync()
            }
        }
        dao.updateAsset(asset.copy(bytesDownloaded = written))
        progress.flush()
        if (written < asset.sizeBytes) return TransferStep.ShortRead
        return if (digest.hex() == asset.sha256) TransferStep.Complete else TransferStep.ChecksumMismatch
    }

    private suspend fun refreshUrl(pkg: OfflinePackageEntity, asset: OfflineAssetEntity): Refresh {
        val source = manifestSource ?: return Refresh.Unavailable
        return when (val result = source.fetchManifest(pkg.regionId)) {
            is DataResult.Failure -> Refresh.Problem(
                if (result.error is RovaError.Offline) {
                    AssetResult.Transient(FailureReasons.NETWORK)
                } else {
                    AssetResult.Terminal(FailureReasons.MANIFEST_REFRESH_FAILED)
                },
            )
            is DataResult.Success -> {
                val manifest = result.data
                if (manifest.version != pkg.version || manifest.regionId != pkg.regionId) {
                    return Refresh.Problem(AssetResult.Terminal(FailureReasons.MANIFEST_CHANGED))
                }
                manifest.assets.forEach { fresh ->
                    dao.refreshAssetUrl(pkg.key, fresh.sha256, fresh.url, fresh.urlExpiresAt?.toEpochMilli())
                }
                val match = manifest.assets.firstOrNull {
                    it.sha256 == asset.sha256 && ManifestValidation.installPath(it) == asset.installPath
                } ?: return Refresh.Problem(AssetResult.Terminal(FailureReasons.MANIFEST_CHANGED))
                Refresh.Ok(asset.copy(url = match.url, urlExpiresAtMillis = match.urlExpiresAt?.toEpochMilli()))
            }
        }
    }

    private suspend fun isStillDownloading(key: String): Boolean = dao.get(key)?.state == OfflinePackageState.DOWNLOADING

    private suspend fun fail(key: String, reason: String): DownloadOutcome {
        val changed = dao.transition(key, ACTIVE_STATES, OfflinePackageState.FAILED, reason, now())
        return if (changed == 0) DownloadOutcome.Stopped else DownloadOutcome.Failed(reason)
    }

    private suspend fun retryable(key: String, reason: String): DownloadOutcome {
        val changed = dao.transition(key, listOf(OfflinePackageState.DOWNLOADING), OfflinePackageState.QUEUED, FailureReasons.RETRYING, now())
        return if (changed == 0) DownloadOutcome.Stopped else DownloadOutcome.Retryable(reason)
    }

    /** Marks a package FAILED after WorkManager gave up retrying. */
    suspend fun giveUp(key: String, reason: String) {
        dao.transition(key, ACTIVE_STATES, OfflinePackageState.FAILED, reason, now())
    }

    private fun now(): Long = clock.millis()

    private fun hashExisting(file: File, digest: MessageDigest) {
        FileInputStream(file).use { input ->
            val buffer = ByteArray(BUFFER_BYTES)
            while (true) {
                val read = input.read(buffer)
                if (read < 0) break
                digest.update(buffer, 0, read)
            }
        }
    }

    private fun PackageFiles.partialLengthsTotal(pkg: OfflinePackageEntity, assets: List<OfflineAssetEntity>): Long =
        assets.sumOf {
            when {
                ManifestValidation.isShared(it.installPath) && isSharedReady(it.sha256) -> it.sizeBytes
                it.verified && !ManifestValidation.isShared(it.installPath) -> it.sizeBytes
                else -> partialLength(pkg.regionId, pkg.version, it.installPath)
            }
        }

    /** Throttles DB/progress writes to every [progressStepBytes] of real bytes. */
    private inner class ProgressTracker(
        private val key: String,
        private val total: Long,
        start: Long,
        private val onProgress: suspend (Long, Long) -> Unit,
    ) {
        private var current = start
        private var lastReported = start

        suspend fun add(bytes: Long): Boolean {
            current += bytes
            if (current - lastReported < progressStepBytes) return false
            flush()
            return true
        }

        suspend fun flush() {
            lastReported = current
            dao.setProgress(key, current, now())
            onProgress(current, total)
        }

        suspend fun reset(onDisk: Long) {
            current = onDisk
            flush()
        }
    }

    private sealed interface AssetResult {
        data object Done : AssetResult
        data class Terminal(val reason: String) : AssetResult
        data class Transient(val reason: String) : AssetResult
        data object Stopped : AssetResult
    }

    private sealed interface TransferStep {
        data object Complete : TransferStep
        data object ChecksumMismatch : TransferStep
        data object TooLong : TransferStep
        data object ShortRead : TransferStep
        data object Restart : TransferStep
        data object Stopped : TransferStep
        data object Expired : TransferStep
        data class Http(val code: Int) : TransferStep
    }

    private sealed interface Refresh {
        data class Ok(val asset: OfflineAssetEntity) : Refresh
        data class Problem(val result: AssetResult) : Refresh
        data object Unavailable : Refresh
    }

    companion object {
        private const val BUFFER_BYTES = 64 * 1024
        private const val EXPIRY_SKEW_MILLIS = 30_000L
        private const val MAX_SHORT_READS_PER_RUN = 3
        private val INSTALLED_STATES = setOf(OfflinePackageState.INSTALLED, OfflinePackageState.UPDATE_AVAILABLE)
        private val ACTIVE_STATES = listOf(OfflinePackageState.QUEUED, OfflinePackageState.DOWNLOADING, OfflinePackageState.VERIFYING)

        // Serializes runs per package in this process, so a cancelled worker that is still
        // unwinding never writes the same partial file as its replacement.
        private val locks = ConcurrentHashMap<String, Mutex>()

        private fun lockFor(key: String): Mutex = locks.getOrPut(key) { Mutex() }
    }
}

/** `Content-Range: bytes <start>-<end>/<total|*>` */
internal data class ContentRange(val start: Long, val end: Long, val total: Long?) {
    companion object {
        private val PATTERN = Regex("^bytes (\\d+)-(\\d+)/(\\d+|\\*)$")

        fun parse(value: String?): ContentRange? {
            val match = value?.trim()?.let(PATTERN::matchEntire) ?: return null
            val (start, end, total) = match.destructured
            return ContentRange(start.toLong(), end.toLong(), total.toLongOrNull())
        }
    }
}

internal fun MessageDigest.hex(): String = digest().joinToString("") { "%02x".format(it) }
