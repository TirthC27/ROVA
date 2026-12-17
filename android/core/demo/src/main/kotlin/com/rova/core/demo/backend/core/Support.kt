package com.rova.core.demo.backend.core

import com.rova.core.demo.backend.wire.Freshness
import java.security.MessageDigest
import java.time.Instant
import java.time.ZoneId
import java.time.temporal.ChronoUnit
import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

/** All Goa destinations use India Standard Time. */
val IST: ZoneId = ZoneId.of("Asia/Kolkata")

/** UTC ISO 8601 with second precision, e.g. `2026-12-17T10:24:00Z`. */
fun Long.iso(): String = Instant.ofEpochMilli(this).truncatedTo(ChronoUnit.SECONDS).toString()

fun Instant.iso(): String = truncatedTo(ChronoUnit.SECONDS).toString()

fun freshness(now: Long, asOf: Long?, maxAgeSeconds: Int): Freshness = Freshness(
    generatedAt = now.iso(),
    asOf = asOf?.iso(),
    staleAfter = (now + maxAgeSeconds * 1000L).iso(),
    maxAgeSeconds = maxAgeSeconds,
)

fun sha256Hex(value: String): String = sha256Hex(value.toByteArray(Charsets.UTF_8))

fun sha256Hex(bytes: ByteArray): String =
    MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }

/**
 * HMAC-SHA256 (RFC 2104) on top of MessageDigest. Avoids `javax.crypto` so the same code runs on
 * device and in Robolectric host tests on JDKs that enforce JCE provider signing.
 */
fun hmacSha256(key: ByteArray, message: ByteArray): ByteArray {
    val block = 64
    val k = (if (key.size > block) MessageDigest.getInstance("SHA-256").digest(key) else key).copyOf(block)
    val inner = MessageDigest.getInstance("SHA-256").apply {
        update(ByteArray(block) { (k[it].toInt() xor 0x36).toByte() })
        update(message)
    }.digest()
    return MessageDigest.getInstance("SHA-256").apply {
        update(ByteArray(block) { (k[it].toInt() xor 0x5c).toByte() })
        update(inner)
    }.digest()
}

/** Deterministic value in [0, 1) derived from [key]; used by the crowd simulation. */
fun unitHash(key: String): Double {
    val d = MessageDigest.getInstance("SHA-256").digest(key.toByteArray(Charsets.UTF_8))
    val v = ((d[0].toLong() and 0xff) shl 24) or ((d[1].toLong() and 0xff) shl 16) or ((d[2].toLong() and 0xff) shl 8) or (d[3].toLong() and 0xff)
    return v.toDouble() / 4_294_967_296.0
}

/** Great-circle distance in metres (WGS84 mean radius), like PostGIS geography distance. */
fun distanceM(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
    val r = 6_371_008.8
    val p1 = Math.toRadians(lat1)
    val p2 = Math.toRadians(lat2)
    val dp = Math.toRadians(lat2 - lat1)
    val dl = Math.toRadians(lon2 - lon1)
    val a = sin(dp / 2).pow(2) + cos(p1) * cos(p2) * sin(dl / 2).pow(2)
    return 2 * r * asin(sqrt(a.coerceIn(0.0, 1.0)))
}

fun round1(v: Double): Double = Math.round(v * 10.0) / 10.0

fun round4(v: Double): Double = Math.round(v * 10_000.0) / 10_000.0

/** Parses `min_lon,min_lat,max_lon,max_lat`; null when malformed. */
fun parseBbox(raw: String): DoubleArray? {
    val parts = raw.split(',').map { it.trim().toDoubleOrNull() }
    if (parts.size != 4 || parts.any { it == null }) return null
    val b = parts.map { it!! }.toDoubleArray()
    if (b[0] < -180 || b[2] > 180 || b[1] < -90 || b[3] > 90 || b[0] >= b[2] || b[1] >= b[3]) return null
    return b
}

fun DoubleArray.contains(lat: Double, lon: Double): Boolean = lon >= this[0] && lon <= this[2] && lat >= this[1] && lat <= this[3]

fun DoubleArray.intersects(other: DoubleArray): Boolean =
    this[0] <= other[2] && this[2] >= other[0] && this[1] <= other[3] && this[3] >= other[1]
