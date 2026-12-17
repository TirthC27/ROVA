package com.rova.core.demo.maps

import android.content.res.AssetManager
import java.io.IOException
import java.io.InputStream
import java.util.concurrent.ConcurrentHashMap

/** Read access to the bundled demo assets (seed files, map packages, fonts, style). */
interface DemoAssetSource {
    fun exists(path: String): Boolean
    fun length(path: String): Long

    /** A stream positioned at [offset]. */
    fun open(path: String, offset: Long = 0): InputStream
    fun readText(path: String): String = open(path).use { it.readBytes().toString(Charsets.UTF_8) }
}

/**
 * AssetManager-backed source. PMTiles are stored uncompressed (`noCompress`), so `openFd` gives
 * their exact length and skipping is a seek. Other assets fall back to counting bytes once.
 */
class AndroidDemoAssetSource(private val assets: AssetManager) : DemoAssetSource {
    private val lengths = ConcurrentHashMap<String, Long>()

    override fun exists(path: String): Boolean = try {
        assets.open(path).close()
        true
    } catch (e: IOException) {
        false
    }

    override fun length(path: String): Long = lengths.getOrPut(path) {
        try {
            // Throws FileNotFoundException for compressed assets; then count the bytes once.
            assets.openFd(path).use { it.length }
        } catch (e: Exception) {
            assets.open(path).use { input ->
                var total = 0L
                val buffer = ByteArray(1 shl 16)
                while (true) {
                    val n = input.read(buffer)
                    if (n < 0) break
                    total += n
                }
                total
            }
        }.takeIf { it >= 0 } ?: throw IOException("Unknown length for $path")
    }

    override fun open(path: String, offset: Long): InputStream {
        val input = assets.open(path, AssetManager.ACCESS_RANDOM)
        var remaining = offset
        while (remaining > 0) {
            val skipped = input.skip(remaining)
            if (skipped <= 0) {
                if (input.read() < 0) break
                remaining -= 1
            } else {
                remaining -= skipped
            }
        }
        return input
    }
}
