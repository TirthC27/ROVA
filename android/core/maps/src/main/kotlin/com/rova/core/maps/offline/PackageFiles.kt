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
    private val shared = File(root, SHARED)

    fun installDir(regionId: String, version: String): File = File(File(root, segment(regionId)), segment(version))

    /** `offline_maps/.previews/<regionId>/<version>-<theme>.webp`: rendered list thumbnail. */
    fun previewFile(regionId: String, version: String, theme: String): File =
        File(File(File(root, PREVIEWS), segment(regionId)), segment(version) + "-" + segment(theme) + ".webp")

    fun stagingDir(regionId: String, version: String): File = File(File(staging, segment(regionId)), segment(version))

    /** Partial file for an asset; the verified file gets its final name only inside the staging dir. */
    fun partFile(regionId: String, version: String, installPath: String): File =
        File(stagingDir(regionId, version), relative(installPath) + PART_SUFFIX)

    fun stagedFile(regionId: String, version: String, installPath: String): File =
        File(stagingDir(regionId, version), relative(installPath))

    /** `offline_maps/.shared/<sha256>/`: one verified shared asset (style, glyphs, sprites), reused by every region. */
    fun sharedDir(sha256: String): File = File(shared, segment(sha256))

    /** The verified shared file, for example `.shared/<sha256>/style-light.json`. */
    fun sharedFile(sha256: String, installPath: String): File = File(sharedDir(sha256), relative(installPath))

    /** True once the shared asset was verified, unpacked (archives) and committed. */
    fun isSharedReady(sha256: String): Boolean = File(sharedDir(sha256), SHARED_READY).isFile

    /**
     * Commits a verified shared asset: the file (and, for `glyphs.zip`/`sprites.zip`, its unpacked
     * contents, via [SafeUnzip]) is assembled in a temporary directory that is renamed to
     * `.shared/<sha256>/` in one step. If another download committed the same asset first, the
     * copy is discarded. [verified] is consumed (moved or deleted).
     */
    @Throws(IOException::class)
    fun commitShared(sha256: String, installPath: String, verified: File) {
        val target = sharedDir(sha256)
        if (isSharedReady(sha256)) {
            verified.delete()
            return
        }
        shared.mkdirs()
        val tmp = File(shared, ".tmp-${segment(sha256)}-${System.nanoTime()}")
        try {
            val file = File(tmp, relative(installPath))
            file.parentFile?.mkdirs()
            if (!verified.renameTo(file)) throw IOException("Shared asset move failed")
            when (installPath) {
                ManifestValidation.GLYPHS_ZIP -> SafeUnzip.extract(file, File(tmp, ManifestValidation.GLYPHS_UNZIPPED))
                ManifestValidation.SPRITES_ZIP -> SafeUnzip.extract(file, File(tmp, ManifestValidation.SPRITES_UNZIPPED))
            }
            File(tmp, SHARED_READY).writeText(installPath)
            if (target.exists()) moveToTrashAndDelete(target) // incomplete leftover without the marker
            if (!tmp.renameTo(target)) {
                if (isSharedReady(sha256)) return // a parallel download won the race
                throw IOException("Shared asset commit failed")
            }
        } finally {
            if (tmp.exists()) tmp.deleteRecursively()
        }
    }

    /** Deletes shared assets that no package row refers to. */
    fun sweepShared(keep: Set<String>) {
        shared.listFiles()?.forEach { dir ->
            if (dir.name.startsWith(".tmp-") || dir.name !in keep) moveToTrashAndDelete(dir)
        }
    }

    /**
     * `shared.json` inside an installed package: install path → sha256 of each shared asset
     * (written before the atomic promote, read by the style resolver).
     */
    fun writeSharedRefs(regionId: String, version: String, refs: Map<String, String>) {
        val dir = stagingDir(regionId, version)
        dir.mkdirs()
        File(dir, SHARED_REFS).writeText(refs.entries.joinToString("\n") { "${relative(it.key)}=${segment(it.value)}" })
    }

    fun readSharedRefs(installDir: File): Map<String, String> {
        val file = File(installDir, SHARED_REFS)
        if (!file.isFile) return emptyMap()
        return file.readLines().mapNotNull { line ->
            val path = line.substringBefore('=', "")
            val sha = line.substringAfter('=', "")
            if (ManifestValidation.isSafeRelativePath(path) && ManifestValidation.isSafeSegment(sha)) path to sha else null
        }.toMap()
    }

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
        File(File(root, PREVIEWS), segment(regionId)).deleteRecursively()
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
            base.listFiles()?.filter { it.isDirectory && it.name != STAGING && it.name != TRASH && it.name != SHARED && it.name != PREVIEWS }?.forEach { regionDir ->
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
        const val SHARED = ".shared"
        const val PREVIEWS = ".previews"
        const val SHARED_READY = ".ready"
        const val SHARED_REFS = "shared.refs"
    }
}
