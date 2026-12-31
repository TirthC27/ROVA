package com.rova.feature.creator.art

import android.graphics.Path
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

internal const val PI_F = 3.1415927f

/** Deterministic, so every device and every launch paints the same scene. */
internal class Dice(seed: Int) {
    private var s = seed * 2654435761L + 1013904223L
    fun f(): Float {
        s = s * 6364136223846793005L + 1442695040888963407L
        return ((s ushr 40).toInt() and 0xFFFFFF) / 16777216f
    }
    fun r(a: Float, b: Float) = a + (b - a) * f()
    /** Bell-shaped around zero, within -1..1. */
    fun bell() = (f() + f() + f()) / 1.5f - 1f
    fun chance(p: Float) = f() < p
    fun pick(colors: IntArray) = colors[(f() * colors.size).toInt().coerceAtMost(colors.size - 1)]
}

/** Primitive-only functional types: these run per pixel, so nothing may box. */
internal fun interface Tex { fun at(x: Float, y: Float): Int }
internal fun interface Bump { fun at(x: Float, y: Float): Float }
internal fun interface Span { operator fun invoke(y: Float): Float }

internal inline fun clamp01(v: Float) = if (v < 0f) 0f else if (v > 1f) 1f else v
internal inline fun mix(a: Float, b: Float, t: Float) = a + (b - a) * t
internal inline fun smooth(a: Float, b: Float, v: Float): Float {
    val t = clamp01((v - a) / (b - a))
    return t * t * (3 - 2 * t)
}

internal inline fun hash(x: Int, y: Int, seed: Int): Float {
    var h = x * 374761393 + y * 668265263 + seed * 1274126177
    h = (h xor (h ushr 13)) * 1274126177
    return ((h xor (h ushr 16)) and 0xFFFFFF) / 16777216f
}

/** Smooth value noise, 0..1. Called tens of millions of times per scene, hence written out flat. */
internal fun noise(x: Float, y: Float, seed: Int = 0): Float {
    var xi = x.toInt(); if (x < xi) xi--
    var yi = y.toInt(); if (y < yi) yi--
    val tx = x - xi; val ty = y - yi
    val u = tx * tx * tx * (tx * (tx * 6 - 15) + 10)
    val v = ty * ty * ty * (ty * (ty * 6 - 15) + 10)
    val a = hash(xi, yi, seed); val b = hash(xi + 1, yi, seed)
    val c = hash(xi, yi + 1, seed); val d = hash(xi + 1, yi + 1, seed)
    val top = a + (b - a) * u
    return top + (c + (d - c) * u - top) * v
}

internal fun fbm(x: Float, y: Float, octaves: Int = 4, seed: Int = 0): Float {
    var sum = 0f; var amp = .5f; var px = x; var py = y; var norm = 0f
    for (i in 0 until octaves) {
        sum += amp * noise(px, py, seed + i * 17)
        norm += amp
        amp *= .5f
        // Rotate between octaves so the lattice never lines up.
        val nx = px * 1.62f + py * 1.18f
        py = py * 1.62f - px * 1.18f
        px = nx
    }
    return sum / norm
}

/** Sharp crests and smooth valleys: rock, bark, cracks. 0..1. */
internal fun ridged(x: Float, y: Float, octaves: Int = 5, seed: Int = 0): Float {
    var sum = 0f; var amp = .5f; var px = x; var py = y; var prev = 1f; var norm = 0f
    for (i in 0 until octaves) {
        val n = 1f - abs(noise(px, py, seed + i * 31) * 2 - 1)
        val v = n * n
        sum += amp * v * prev
        norm += amp
        prev = clamp01(v * 1.6f)
        amp *= .52f
        val nx = px * 1.68f + py * 1.1f
        py = py * 1.68f - px * 1.1f
        px = nx
    }
    return sum / norm
}

/** Distance to the nearest scattered cell point, about 0..1. [cellId] receives the cell hash. */
internal fun cells(x: Float, y: Float, seed: Int, cellId: FloatArray? = null): Float {
    var xi = x.toInt(); if (x < xi) xi--
    var yi = y.toInt(); if (y < yi) yi--
    var best = 9f
    for (j in -1..1) for (i in -1..1) {
        val cx = xi + i; val cy = yi + j
        val dx = cx + .15f + .7f * hash(cx, cy, seed) - x
        val dy = cy + .15f + .7f * hash(cx, cy, seed + 7) - y
        val d = dx * dx + dy * dy
        if (d < best) {
            best = d
            if (cellId != null) cellId[0] = hash(cx, cy, seed + 13)
        }
    }
    return sqrt(best)
}

// ---- colour -----------------------------------------------------------------------------------

internal inline fun rgb(r: Float, g: Float, b: Float): Int =
    (0xFF shl 24) or ((clamp01(r) * 255 + .5f).toInt() shl 16) or
        ((clamp01(g) * 255 + .5f).toInt() shl 8) or (clamp01(b) * 255 + .5f).toInt()

internal inline val Int.rf get() = (this shr 16 and 255) / 255f
internal inline val Int.gf get() = (this shr 8 and 255) / 255f
internal inline val Int.bf get() = (this and 255) / 255f
internal inline val Int.af get() = (this ushr 24) / 255f

internal inline fun hex(v: Long) = v.toInt()
internal inline fun Int.alpha(a: Float) = (this and 0xFFFFFF) or ((clamp01(a) * 255 + .5f).toInt() shl 24)
internal fun blend(a: Int, b: Int, t: Float): Int {
    val k = (clamp01(t) * 256 + .5f).toInt(); val q = 256 - k
    return ((((a ushr 24) * q + (b ushr 24) * k + 128) shr 8) shl 24) or
        ((((a shr 16 and 255) * q + (b shr 16 and 255) * k + 128) shr 8) shl 16) or
        ((((a shr 8 and 255) * q + (b shr 8 and 255) * k + 128) shr 8) shl 8) or
        (((a and 255) * q + (b and 255) * k + 128) shr 8)
}
internal fun Int.shade(k: Float) = rgb(rf * k, gf * k, bf * k).alpha(af)

// ---- curves -----------------------------------------------------------------------------------

/** A Catmull-Rom curve through x, y pairs. */
internal fun spline(vararg p: Float, closed: Boolean = false): Path = Path().apply { through(p, closed) }

internal fun Path.through(p: FloatArray, closed: Boolean = false, join: Boolean = false) {
    val n = p.size / 2
    fun i(k: Int) = if (closed) (k + n) % n else k.coerceIn(0, n - 1)
    if (join) lineTo(p[0], p[1]) else moveTo(p[0], p[1])
    for (k in 0 until if (closed) n else n - 1) {
        val a = i(k - 1); val b = i(k); val c = i(k + 1); val d = i(k + 2)
        cubicTo(
            p[b * 2] + (p[c * 2] - p[a * 2]) / 6, p[b * 2 + 1] + (p[c * 2 + 1] - p[a * 2 + 1]) / 6,
            p[c * 2] - (p[d * 2] - p[b * 2]) / 6, p[c * 2 + 1] - (p[d * 2 + 1] - p[b * 2 + 1]) / 6,
            p[c * 2], p[c * 2 + 1],
        )
    }
    if (closed) close()
}

internal fun poly(vararg p: Float): Path = Path().apply {
    moveTo(p[0], p[1])
    for (i in 2 until p.size step 2) lineTo(p[i], p[i + 1])
    close()
}

/** Samples of a Catmull-Rom curve with evenly spaced knots: evaluate anywhere in 0..1. */
internal class Curve(private vararg val p: Float) {
    private val n = p.size / 2
    private fun axis(t: Float, o: Int): Float {
        val s = clamp01(t) * (n - 1)
        val k = min(s.toInt(), n - 2)
        val u = s - k
        val a = p[max(0, k - 1) * 2 + o]; val b = p[k * 2 + o]
        val c = p[(k + 1) * 2 + o]; val d = p[min(n - 1, k + 2) * 2 + o]
        return .5f * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u * u * u)
    }
    fun x(t: Float) = axis(t, 0)
    fun y(t: Float) = axis(t, 1)
    /** The y at a given x, for curves that advance left to right. */
    fun yAt(x: Float): Float {
        var lo = 0f; var hi = 1f
        repeat(18) { val m = (lo + hi) / 2; if (x(m) < x) lo = m else hi = m }
        return y((lo + hi) / 2)
    }
}
