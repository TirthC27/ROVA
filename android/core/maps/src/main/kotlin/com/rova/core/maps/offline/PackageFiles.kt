package com.rova.core.maps.offline

import com.rova.core.maps.manifest.ManifestValidation
import java.io.File
import java.io.IOException

/**
 * On-disk layout of offline packages (ADR-A302):
 *
 * - `files/offline_maps/<regionId>/<version>/`        installed, verified package (read by MapLibre)
 * - `files/offline_maps/.staging/<regionId>/<version>/` download in progress (`*.part` files)
 * - `files/offline_maps/.trash/`                        directories being deleted
 *
 * Staging and final directories share one filesystem, so the install is a single directory rename.
 */
class PackageFiles(filesDir: File) {
    val root: File = File(filesDir, ROOT)
    private val staging = File(root, STAGING)
    private val trash = File(root, TRASH)

    fun installDir(regionId: String, version: String): File = File(File(root, segment(regionId)), segment(version))

    fun stagingDir(regionId: String, version: String): File = File(File(staging, segment(regionId)), segment(version))

    /** Partial file for an asset; the verified file gets its final name only inside the staging dir. */
    fun partFile(regionId: String, version: String, installPath: String): File =
        File(stagingDir(regionId, version), relative(installPath) + PART_SUFFIX)

    fun stagedFile(regionId: String, version: String, installPath: String): File =
        File(stagingDir(regionId, version), relative(installPath))

    /**
     * Atomically replaces `<regionId>/<version>/` with the staging directory. A previous directory
     * for the same version is moved to trash first and then deleted.
     */
    @Throws(IOException::class)
    fun promote(regionId: String, version: String): File {
        val source = stagingDir(regionId, version)
        val target = installDir(regionId, version)
        if (!source.isDirectory) throw IOException("Staging directory missing")
        target.parentFile?.mkdirs()
        if (target.exists()) moveToTrashAndDelete(target)
        if (!source.renameTo(target)) throw IOException("Atomic install rename failed")
        staging.listFiles()?.filter { it.isDirectory && it.list().isNullOrEmpty() }?.forEach { it.delete() }
        return target
    }

    fun deleteStaging(regionId: String, version: String) {
        val dir = stagingDir(regionId, version)
        if (dir.exists()) moveToTrashAndDelete(dir)
        dir.parentFile?.takeIf { it.list().isNullOrEmpty() }?.delete()
    }

    fun deleteInstalled(regionId: String, version: String) {
        val dir = installDir(regionId, version)
        if (dir.exists()) moveToTrashAndDelete(dir)
        dir.parentFile?.takeIf { it.list().isNullOrEmpty() }?.delete()
    }

    fun deleteRegion(regionId: String) {
        val regionRoot = File(root, segment(regionId))
        if (regionRoot.exists()) moveToTrashAndDelete(regionRoot)
        val regionStaging = File(staging, segment(regionId))
        if (regionStaging.exists()) moveToTrashAndDelete(regionStaging)
    }

    /** Bytes already on disk for an asset: the partial file, or the full size once staged. */
    fun partialLength(regionId: String, version: String, installPath: String): Long {
        val staged = stagedFile(regionId, version, installPath)
        if (staged.isFile) return staged.length()
        val part = partFile(regionId, version, installPath)
        return if (part.isFile) part.length() else 0L
    }

    /**
     * Removes staging and installed directories that no database row refers to (for example after
     * a cancel raced with a running transfer, or a crash during delete). [keep] holds
     * `regionId/version` pairs.
     */
    fun sweepOrphans(keep: Set<Pair<String, String>>) {
        trash.listFiles()?.forEach { it.deleteRecursively() }
        listOf(root, staging).forEach { base ->
            base.listFiles()?.filter { it.isDirectory && it.name != STAGING && it.name != TRASH }?.forEach { regionDir ->
                regionDir.listFiles()?.filter { it.isDirectory }?.forEach { versionDir ->
                    if ((regionDir.name to versionDir.name) !in keep) moveToTrashAndDelete(versionDir)
                }
                if (regionDir.list().isNullOrEmpty()) regionDir.delete()
            }
        }
    }

    private fun moveToTrashAndDelete(dir: File) {
        trash.mkdirs()
        val target = File(trash, "${dir.name}-${System.nanoTime()}")
        val toDelete = if (dir.renameTo(target)) target else dir
        toDelete.deleteRecursively()
    }

    private fun segment(value: String): String {
        require(ManifestValidation.isSafeSegment(value)) { "Unsafe path segment" }
        return value
    }

    private fun relative(path: String): String {
        require(ManifestValidation.isSafeRelativePath(path)) { "Unsafe relative path" }
        return path
    }

    companion object {
        const val ROOT = "offline_maps"
        const val STAGING = ".staging"
        const val TRASH = ".trash"
        const val PART_SUFFIX = ".part"
    }
}
