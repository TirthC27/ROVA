package com.rova.feature.creator.art

import android.graphics.Path
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

/** A weathered boulder. Its outline, facets, cracks and lichen all vary with [seed]. */
internal fun Painter.rock(cx: Float, base: Float, width: Float, height: Float, seed: Int, mossy: Float = .35f, shadow: Boolean = true) {
    val d = Dice(seed)
    val n = 13
    val p = FloatArray(n * 2)
    val lean = d.r(-.12f, .12f)
    for (i in 0 until n) {
        val t = i / (n - 1f)
        val a = (PI * (1 + t)).toFloat()
        val jut = d.r(.90f, 1.07f)
        val flat = abs(sin(a)).pow(if (width > height * 2.4f) 1.25f else .72f)
        p[i * 2] = cx + cos(a) * width / 2 * jut + lean * width * flat
        p[i * 2 + 1] = base - flat * height * d.r(.90f, 1.04f)
    }
    p[1] = base; p[n * 2 - 1] = base
    val outline = Path().apply {
        through(p)
        quadTo(cx + width * .3f, base + height * .10f, cx, base + height * .06f)
        quadTo(cx - width * .3f, base + height * .10f, p[0], p[1])
        close()
    }
    if (shadow) contact(cx - width * .03f, base + height * .03f, width * .54f, height * .10f, .62f)
    val m = mood
    val f = 4.6f / max(width, height)
    val stoneLit = blend(m.rock, m.rockWarm, d.r(.1f, .6f))
    val s = height
    relief(outline, min(width, height) * .46f, Stuff(
        albedo = { x, y ->
            val u = x * f; val v = y * f
            val tone = fbm(u * 2.2f, v * 2.2f, 5, seed)
            val speck = noise(x * 1.25f, y * 1.25f, seed + 2)
            var c = blend(m.rock.shade(.62f), stoneLit, tone * 1.25f)
            c = c.shade(.86f + speck * .28f)
            val crack = ridged(u * 1.1f, v * 1.5f, 4, seed + 4)
            c = c.shade(1 - .42f * smooth(.70f, .92f, crack))
            // Lichen gathers on the upper faces.
            val high = smooth(base - height * .25f, base - height * .95f, y)
            val lichen = smooth(.52f, .70f, fbm(u * 3.1f + 5, v * 3.1f, 4, seed + 6)) * high * mossy
            c = blend(c, m.moss, lichen)
            c.shade(mix(.50f, 1f, smooth(base + height * .05f, base - height * .42f, y)))
        },
        bump = { x, y ->
            val u = x * f; val v = y * f
            val facet = cells(u * .85f + 3, v * 1.05f, seed + 9)
            (facet * .15f + fbm(u * 2f, v * 2.6f, 5, seed) * .13f - ridged(u * 1.1f, v * 1.5f, 4, seed + 4).pow(4) * .055f +
                noise(x * .55f, y * .55f, seed) * .006f) * s
        },
        wrap = .12f,
    ), depth = 1.05f)
}

/** A path in plan: its centre line and half-width both vary down the slope. */
internal class Trail(private val centre: Curve, private val half: Curve) {
    /** Signed distance from the nearer edge at a given height: positive inside. */
    fun inside(x: Float, y: Float): Float = half.yAt(y) - abs(x - centreAt(y))
    fun centreAt(y: Float) = centre.yAt(y)
    fun halfAt(y: Float) = half.yAt(y)
}

/**
 * A lookup of a [Trail] per painted row. The curve is stored transposed (y first), so each row has
 * exactly one centre; bends are drawn by widening where the path runs across the slope.
 */
internal class TrailRows(trail: Trail, private val top: Float, bottom: Float) {
    private val n = ((bottom - top)).toInt() + 2
    private val c = FloatArray(n) { trail.centreAt(top + it) }
    private val h = FloatArray(n) { i ->
        val run = abs(trail.centreAt(top + i + 3) - trail.centreAt(top + i - 3)) / 6f
        trail.halfAt(top + i) * sqrt(1 + min(run, 7f).pow(2) * .42f)
    }
    private fun read(a: FloatArray, y: Float): Float {
        val s = (y - top).coerceIn(0f, n - 1.01f)
        val i = s.toInt()
        return mix(a[i], a[i + 1], s - i)
    }
    fun centre(y: Float) = read(c, y)
    fun half(y: Float) = read(h, y)
    fun inside(x: Float, y: Float) = half(y) - abs(x - centre(y))
}

/** Packed earth with drifts of gravel, embedded stones, ruts and crumbling edges. */
internal fun Painter.trail(rows: TrailRows, top: Float, bottom: Float, size: Span, keep: Bump) {
    val m = mood
    val lit = lit(m.dirtLit, .98f, 1f); val body = lit(m.dirt, .90f, 1f); val dark = lit(m.dirtDark, .66f, .8f)
    val id = FloatArray(1)
    pixels(left, top, w, bottom - top) { x, y ->
        val half = rows.half(y)
        val inside = half - abs(x - rows.centre(y))
        val k = size(y)
        val ragged = (fbm(x * .05f / k, y * .11f / k, 4, 5) - .5f) * min(26f * k, half * 1.1f)
        val d = inside + ragged
        if (d < -1f) 0 else {
            val u = x / k; val v = y * 2.1f / k          // the ground is foreshortened
            val broad = fbm(u * .024f, v * .024f, 4, 8)
            val grit = noise(u * .62f, v * .62f, 3)
            var c = blend(body, lit, smooth(.36f, .70f, broad))
            c = blend(c, dark, smooth(.60f, .34f, broad) * .34f)
            // Worn paler down the middle, damp and shadowed under the verge.
            c = blend(c, lit, smooth(0f, 1f, clamp01(d / (half + .1f))) * .30f)
            c = blend(c, dark, smooth(15f * k, 0f, d) * .62f)
            c = c.shade(.88f + grit * .23f)
            // Gravel: each cell is a small stone, lit on its upper right and shaded below.
            val g = cells(u * .115f, v * .125f, 21, id)
            if (id[0] > .74f) {
                val r = .12f + (id[0] - .74f) * .80f
                val up = cells(u * .115f + .07f, v * .125f - .10f, 21)
                if (g < r) c = blend(c, blend(m.rock, body, .55f).shade(if (m.night) .78f else .98f), .60f).shade(1f + (g - up) * 1.1f)
                else if (g < r + .09f) c = c.shade(.82f)
            }
            val sm = cells(u * .34f, v * .36f, 23, id)
            if (id[0] > .66f && sm < .30f) c = c.shade(.84f + .34f * id[0] * (1 - sm))
            c.alpha(smooth(-1f, 1.2f, d) * keep.at(x, y))
        }
    }
}

/** One tuft of blades fanning from a shared root. */
internal fun Painter.tuft(x: Float, y: Float, size: Float, d: Dice, blades: Int = 7, light: Float = .5f, lean: Float = 0f) {
    val m = mood
    repeat(blades) { i ->
        val t = i / (blades - 1f).coerceAtLeast(1f)
        val a = -PI_F / 2 + (t - .5f) * 1.5f + d.bell() * .25f + lean
        val len = size * d.r(.55f, 1.08f) * (1 - abs(t - .5f) * .5f)
        val k = clamp01(light + d.bell() * .42f + (t - .5f) * .35f)
        val c = when {
            k < .33f -> blend(m.leafDeep, m.leafDark, k / .33f)
            k < .66f -> blend(m.leafDark, m.leaf, (k - .33f) / .33f)
            else -> blend(m.leaf, m.leafLit, (k - .66f) / .34f)
        }
        val bend = (t - .5f) * len * .9f + d.bell() * len * .16f
        val width = max(1.05f, size * .088f)
        blade(x + (t - .5f) * size * .34f, y, a, len, bend, width, c)
        if (k > .55f && size > 13f) blade(x + (t - .5f) * size * .34f + width * .18f, y - len * .2f, a, len * .78f, bend * .8f, width * .36f, blend(c, m.leafTip, .65f).alpha(.75f))
    }
}

/**
 * Turf over a slope: dark soil and thatch first, then rows of tufts from back to front, each
 * sized by [size] and thinned by [density].
 */
internal fun Painter.meadow(
    top: Float, bottom: Float, seed: Int, size: Span, density: Bump, glow: Bump, spacing: Float = 1f,
) {
    val m = mood
    pixels(left, top, w, bottom - top) { x, y ->
        val k = density.at(x, y)
        if (k <= .01f) 0 else {
            val s = size(y)
            val n = fbm(x * .055f / s, y * .11f / s, 4, seed)
            val g = glow.at(x, y)
            val c = blend(blend(m.leafDeep, m.leafDark, n * 1.1f), m.leaf, clamp01(g * .75f + (n - .5f) * .6f))
            c.alpha(smooth(.05f, .62f, k + (n - .5f) * .55f))
        }
    }
    val d = Dice(seed)
    var y = top
    while (y < bottom + 12) {
        val s = size(y)
        val step = 8.4f * s * spacing
        var x = left + d.r(-step, 0f)
        while (x < left + w + step) {
            val px0 = x + d.bell() * step * .8f; val py = y + d.bell() * 4f * s
            if (density.at(px0, py) > d.r(.12f, .85f)) {
                val clump = noise(px0 * .018f / s, py * .03f / s, seed + 5)
                val g = glow.at(px0, py)
                tuft(px0, py, (9f + 13f * clump) * s, d, 5, .12f + g * .55f + clump * .28f)
            }
            x += step
        }
        y += 4.6f * s * spacing
    }
}
