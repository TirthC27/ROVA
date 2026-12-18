package com.rova.core.maps.offline

import com.rova.core.maps.manifest.ManifestValidation
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.util.zip.ZipInputStream

/** The archive is malformed, too large, or has an entry that would escape the target directory. */
class UnsafeArchiveException(message: String) : IOException(message)

/**
 * Unpacks the contract 0.3.0 `glyphs.zip` and `sprites.zip` (ADR-A302 addendum).
 *
 * Zip-slip protection: every entry name must be a safe relative path (no `..`, no leading `/`,
 * no `\`, no drive letters) AND its canonical target must stay inside [dest]. Any violation
 * rejects the whole archive. Entry count and total uncompressed size are capped against zip bombs.
 */
object SafeUnzip {
    const val MAX_ENTRIES = 50_000
    const val MAX_TOTAL_BYTES = 512L * 1024 * 1024

    @Throws(IOException::class)
    fun extract(zip: File, dest: File, maxEntries: Int = MAX_ENTRIES, maxTotalBytes: Long = MAX_TOTAL_BYTES): Int {
        dest.mkdirs()
        val root = dest.canonicalFile
        var entries = 0
        var total = 0L
        ZipInputStream(zip.inputStream().buffered()).use { input ->
            val buffer = ByteArray(64 * 1024)
            while (true) {
                val entry = input.nextEntry ?: break
                if (++entries > maxEntries) throw UnsafeArchiveException("Too many entries")
                val name = entry.name.removeSuffix("/")
                if (!ManifestValidation.isSafeRelativePath(name)) throw UnsafeArchiveException("Unsafe entry name")
                val target = File(root, name).canonicalFile
                if (!target.path.startsWith(root.path + File.separator)) throw UnsafeArchiveException("Entry escapes target")
                if (entry.isDirectory) {
                    target.mkdirs()
                    continue
                }
                target.parentFile?.mkdirs()
                FileOutputStream(target).use { out ->
                    while (true) {
                        val read = input.read(buffer)
                        if (read < 0) break
                        total += read
                        if (total > maxTotalBytes) throw UnsafeArchiveException("Archive too large")
                        out.write(buffer, 0, read)
                    }
                }
            }
        }
        if (entries == 0) throw UnsafeArchiveException("Empty archive")
        return entries
    }
}
