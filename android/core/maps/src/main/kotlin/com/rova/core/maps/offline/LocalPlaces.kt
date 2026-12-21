package com.rova.core.maps.offline

import com.rova.core.maps.InstalledPackage
import com.rova.core.model.Coordinates
import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.zip.GZIPInputStream
import kotlin.math.PI
import kotlin.math.atan
import kotlin.math.sinh
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext

data class LocalPlace(val name: String, val point: Coordinates, val kind: String)

/** Reads the point layers of the installed Protomaps PMTiles v3 archive, including leaf directories. */
suspend fun InstalledPackage.localPlaces(): List<LocalPlace> = withContext(Dispatchers.IO) {
    val places = linkedSetOf<LocalPlace>()
    RandomAccessFile(File(directory, "tiles.pmtiles"), "r").use { file ->
        fun block(offset: Long, size: Int, compression: Int): ByteBuffer {
            require(size in 1..8_388_608 && offset in 0..file.length() - size)
            file.seek(offset)
            val bytes = ByteArray(size).also(file::readFully)
            return when (compression) {
                1 -> ByteBuffer.wrap(bytes)
                2 -> GZIPInputStream(bytes.inputStream()).use { stream ->
                    val out = java.io.ByteArrayOutputStream()
                    val buffer = ByteArray(8192)
                    while (true) {
                        val count = stream.read(buffer)
                        if (count < 0) break
                        require(out.size() + count <= 16_777_216)
                        out.write(buffer, 0, count)
                    }
                    ByteBuffer.wrap(out.toByteArray())
                }
                else -> error("Unsupported PMTiles compression")
            }
        }
        val header = block(0, 127, 1).order(ByteOrder.LITTLE_ENDIAN)
        require(header.getLong(0) == 0x0373656c69544d50L && header[99].toInt() == 1)
        val max = header[101].toInt()
        require(max in 0..26)
        val first = ((1L shl (2 * max)) - 1) / 3
        fun readDirectory(offset: Long, length: Int, depth: Int) {
            ensureActive()
            require(depth <= 3)
            val dir = block(offset, length, header[97].toInt())
            val count = dir.number().also { require(it in 1..500_000) }
            var id = 0L
            val ids = LongArray(count) { id += dir.varint(); id }
            val runs = IntArray(count) { dir.number() }
            val sizes = IntArray(count) { dir.number() }
            var end = 0L
            for (i in ids.indices) {
                ensureActive()
                val relative = dir.varint().let { if (it == 0L) end else it - 1 }
                end = relative + sizes[i]
                if (runs[i] == 0) {
                    if (i == ids.lastIndex || ids[i + 1] > first) {
                        readDirectory(header.getLong(40) + relative, sizes[i], depth + 1)
                    }
                    continue
                }
                if (ids[i] + runs[i] <= first) continue
                val tile = block(header.getLong(56) + relative, sizes[i], header[98].toInt())
                // Repeated empty tiles can cover millions of Hilbert positions.
                val points = tile.points()
                if (points.isEmpty()) continue
                require(runs[i] <= 4096)
                for (index in maxOf(0L, ids[i] - first) until ids[i] + runs[i] - first) {
                    val (x, y) = tileXY(index, max)
                    for (p in points) {
                        val n = (1 shl max).toDouble()
                        val lon = (x + p.x) / n * 360 - 180
                        val lat = Math.toDegrees(atan(sinh(PI * (1 - 2 * (y + p.y) / n))))
                        if (bounds == null || lat in bounds.south..bounds.north && lon in bounds.west..bounds.east) {
                            places.add(LocalPlace(p.name, Coordinates(lat, lon), p.kind))
                        }
                    }
                }
            }
        }
        readDirectory(header.getLong(8), header.getLong(16).toInt(), 0)
    }
    places.toList()
}

private fun tileXY(index: Long, zoom: Int): Pair<Int, Int> {
    var x = 0
    var y = 0
    var t = index
    repeat(zoom) { level ->
        val side = 1 shl level
        val rx = (t.toInt() shr 1) and 1
        val ry = (t.toInt() xor rx) and 1
        if (ry == 0) {
            val oldX = x
            x = if (rx == 1) side - 1 - y else y
            y = if (rx == 1) side - 1 - oldX else oldX
        }
        x += side * rx
        y += side * ry
        t = t ushr 2
    }
    return x to y
}

private fun ByteBuffer.varint(): Long {
    var value = 0L
    for (shift in 0..63 step 7) {
        val b = get().toInt()
        value = value or ((b and 127).toLong() shl shift)
        if (b >= 0) return value
    }
    error("Invalid varint")
}

private fun ByteBuffer.number() = varint().also { require(it in 0..Int.MAX_VALUE.toLong()) }.toInt()

// Only length-delimited fields contain the MVT strings, features and packed arrays used here.
private inline fun ByteBuffer.fields(crossinline scalar: (Int, Long) -> Unit = { _, _ -> }, read: (Int, ByteBuffer) -> Unit) {
    while (hasRemaining()) {
        val tag = number()
        when (tag and 7) {
            0 -> scalar(tag ushr 3, varint())
            1 -> position(position() + 8)
            2 -> {
                val size = number()
                val value = slice()
                value.limit(size)
                position(position() + size)
                read(tag ushr 3, value)
            }
            5 -> position(position() + 4)
            else -> error("Invalid vector tile")
        }
    }
}

private fun ByteBuffer.string() = String(array(), arrayOffset(), remaining(), Charsets.UTF_8)
private data class Point(val name: String, val kind: String, val x: Double, val y: Double)

private fun ByteBuffer.points(): List<Point> = buildList {
    fields { field, layer ->
        if (field != 3) return@fields
        var name = ""
        var extent = 4096.0
        layer.duplicate().fields({ tag, value -> if (tag == 5) extent = value.toDouble() }) { tag, data ->
            if (tag == 1) name = data.string()
        }
        if (name !in pointLayers || extent <= 0) return@fields
        val keys = mutableListOf<String>()
        val values = mutableListOf<String>()
        val features = mutableListOf<ByteBuffer>()
        layer.fields { tag, data ->
            when (tag) {
                2 -> features.add(data)
                3 -> keys.add(data.string())
                4 -> {
                    var text = ""
                    data.fields { type, bytes -> if (type == 1) text = bytes.string() }
                    values.add(text)
                }
            }
        }
        for (feature in features) {
            var title = ""
            var street = ""
            var house = ""
            var kind = name
            var geometry: ByteBuffer? = null
            feature.fields { tag, data ->
                if (tag == 2) while (data.hasRemaining()) {
                    val key = keys[data.number()]
                    val value = values[data.number()]
                    when (key) {
                        "name" -> title = value
                        "name:en" -> if (title.isEmpty()) title = value
                        "kind", "class" -> kind = value
                        "addr:street", "street" -> street = value
                        "addr:housenumber", "housenumber" -> house = value
                    }
                }
                if (tag == 4) geometry = data
            }
            val label = title.ifBlank { "$house $street".trim() }
            val g = geometry ?: continue
            if (label.isBlank() || g.number() != 9) continue
            fun coordinate() = g.number().let { ((it ushr 1) xor -(it and 1)) / extent }
            val x = coordinate()
            val y = coordinate()
            if (!g.hasRemaining() && x in 0.0..1.0 && y in 0.0..1.0) add(Point(label, kind, x, y))
        }
    }
}

private val pointLayers = setOf("places", "pois", "addresses", "poi", "place", "housenumber")
