package com.rova.feature.creator.art

import android.graphics.LinearGradient
import android.graphics.Path
import android.graphics.Shader
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

internal enum class Cover { Snow, Forest }

/**
 * A mountain massif (or wooded headland) as a real height field: ridged noise under a crest
 * profile, viewed from the front, with cast shadows, snow, strata, tree line and valley haze.
 *
 * [crest] gives the skyline, 0..1 of [height], across the width.
 */
internal fun Painter.range(
    x: Float, y: Float, width: Float, height: Float, seed: Int, crest: Curve, cover: Cover,
    haze: Float = .25f, detail: Float = 4.2f, valley: Float = .55f, snowline: Float = .42f,
    keep: Bump? = null,
) {
    val rw = (width * px).toInt(); val rh = (height * px).toInt()
    if (rw < 4 || rh < 4) return
    val nx = rw * 2; val ny = rh * 2; val nz = 230
    val aspect = width / height
    val field = FloatArray(nx * nz)
    for (i in 0 until nx) {
        val u = i / (nx - 1f)
        val p = crest.y(u)
        for (k in 0 until nz) {
            val z = k / (nz - 1f)
            val f = if (z < .62f) z / .62f else 1 - (z - .62f) / .6f
            val warp = (fbm(u * 5 * aspect * .5f, z * 5, 3, seed + 5) - .5f) * .5f
            val r = ridged(u * detail * aspect * .5f + warp, z * detail * .62f + warp * .7f, 6, seed)
            val fine = fbm(u * 38 * aspect * .5f, z * 30, 3, seed + 9) - .5f
            field[k * nx + i] = max(0f, p * (f.pow(1.25f) * .60f + f.pow(.62f) * .52f * r) + fine * .035f * f)
        }
    }
    // Sun or moon grazing in from the right, so ridges throw real shadows across the gullies.
    val shade = FloatArray(nx * nz)
    val fall = .62f / nx * aspect
    for (k in 0 until nz) {
        var horizon = 0f
        for (i in nx - 1 downTo 0) {
            horizon -= fall
            val v = field[k * nx + i]
            shade[k * nx + i] = clamp01((horizon - v) * 34f)
            if (v > horizon) horizon = v
        }
    }
    val m = mood
    val sunX = .74f; val sunY = .50f; val sunZ = .44f
    val snowSun = if (m.night) hex(0xFFC3D3E6) else hex(0xFFFFEFD0)
    val snowShade = if (m.night) hex(0xFF3C5570) else hex(0xFFA9B9D2)
    val rockSun = if (m.night) hex(0xFF75818C) else hex(0xFFDDA765)
    val rockShade = if (m.night) hex(0xFF16232D) else hex(0xFF6F6A70)
    val woodSun = if (m.night) blend(m.leaf, m.leafLit, .25f) else blend(m.leaf, hex(0xFFB3AC52), .55f)
    val woodShade = if (m.night) m.leafDeep else blend(m.leafDark, hex(0xFF3B5A4A), .35f)
    val air = if (m.night) blend(m.mist, m.paper, .35f) else blend(m.mist, m.sky, .22f)

    val big = IntArray(nx * ny)
    val tilt = .16f
    val rise = 1f - tilt * .62f
    for (i in 0 until nx) {
        val u = i / (nx - 1f)
        var top = ny
        for (k in 0 until nz) {
            val c = k * nx + i
            val v = field[c]
            val z = k / (nz - 1f)
            val sy = ny - 1 - ((v * rise + z * tilt) * ny).toInt()
            if (sy >= top) continue
            val l = field[k * nx + max(0, i - 1)]; val r = field[k * nx + min(nx - 1, i + 1)]
            val n = field[max(0, k - 1) * nx + i]; val f = field[min(nz - 1, k + 1) * nx + i]
            val dx = (r - l) * nx / 2 / aspect
            val dz = (f - n) * nz / 2 * .62f
            val len = 1f / sqrt(dx * dx + dz * dz + 1f)
            val steep = 1f - len
            val dir = max(0f, (-dx * sunX * .9f + sunY + dz * sunZ * .5f) * len)
            val lightness = clamp01(dir * 1.25f * (1 - .78f * shade[c]))
            val grit = noise(u * nx * .34f, z * nz * .9f, seed + 40)
            val patch = fbm(u * 24 * aspect * .5f, v * 26, 3, seed + 21)
            var color: Int
            if (cover == Cover.Snow) {
                val strata = sin((v * 70 + patch * 9) ) * .5f + .5f
                val rock = blend(rockShade, rockSun, lightness * (.75f + .25f * strata) + (grit - .5f) * .22f)
                val snow = blend(snowShade, snowSun, lightness * 1.35f)
                val hold = smooth(snowline - .05f, snowline + .10f, v + (patch - .5f) * .34f) * (1 - smooth(.60f, .86f, steep + (grit - .5f) * .3f))
                color = blend(rock, snow, hold)
                val wood = blend(woodShade, woodSun, lightness * .85f + (grit - .5f) * .7f)
                color = blend(color, wood, 1 - smooth(snowline - .22f, snowline - .06f, v + (patch - .5f) * .22f))
            } else {
                // Rounded crowns packed over the slope, with bare cliffs where it is too steep to hold soil.
                val crown = cells(u * 62 * aspect * .5f, z * 40 + v * 30, seed + 3)
                val clump = clamp01(1.15f - crown * 1.5f)
                color = blend(woodShade, woodSun, lightness * .75f * (.45f + .8f * clump) + (grit - .5f) * .3f)
                val bare = smooth(.60f, .80f, steep + (patch - .5f) * .7f) * (1 - smooth(.10f, .42f, v))
                val rock = blend(rockShade, rockSun, lightness * .95f + (grit - .5f) * .35f)
                color = blend(color, rock, bare)
            }
            // Aerial perspective: more air between us and the far, low ground.
            val a = clamp01(haze * (.35f + .65f * z) + (1 - smooth(0f, valley, v + z * .25f)) * haze * 1.7f)
            color = blend(color, air, a)
            for (s in max(0, sy) until top) big[s * nx + i] = color
            top = max(0, sy)
        }
    }
    val out = IntArray(rw * rh)
    for (j in 0 until rh) for (i in 0 until rw) {
        var a = 0; var r = 0; var g = 0; var b = 0
        for (q in 0..1) for (p in 0..1) {
            val c = big[(j * 2 + q) * nx + i * 2 + p]
            if (c != 0) { a++; r += c shr 16 and 255; g += c shr 8 and 255; b += c and 255 }
        }
        if (a == 0) continue
        var alpha = a * 255 / 4
        if (keep != null) alpha = (alpha * clamp01(keep.at(i / px / width, j / px / height))).toInt()
        out[j * rw + i] = (alpha shl 24) or (r / a shl 16) or (g / a shl 8) or (b / a)
    }
    stamp(out, rw, rh, ((x - left) * px).toInt(), ((y - top) * px).toInt())
}

/** Drifting vapour with torn edges. [keep] shapes it, in 0..1 of the rectangle. */
internal fun Painter.mist(x: Float, y: Float, width: Float, height: Float, strength: Float, seed: Int, color: Int = mood.mist) =
    pixels(x, y, width, height) { fx, fy ->
        val u = (fx - x) / width; val v = (fy - y) / height
        val n = fbm(fx / width * 3.2f, fy / height * 1.9f + fx / width * .8f, 5, seed)
        val body = smooth(0f, .42f, v) * (1 - smooth(.5f, 1f, v)) * smooth(0f, .46f, u) * (1 - smooth(.52f, 1f, u))
        color.alpha(strength * body * smooth(.22f, .72f, n + .12f * body))
    }

/** A cumulus bank built from lit puffs. */
internal fun Painter.cloud(cx: Float, base: Float, width: Float, seed: Int, strength: Float = 1f) {
    val m = mood
    val top = if (m.night) hex(0xFF6D7D9E) else hex(0xFFFFFFFF)
    val low = if (m.night) hex(0xFF232B45) else hex(0xFFEBD5CF)
    val height = width * .34f
    pixels(cx - width / 2, base - height * 1.25f, width, height * 1.5f) { x, y ->
        val u = (x - cx) / (width / 2)
        val v = (base - y) / height
        fun density(uu: Float, vv: Float): Float {
            val dome = (1 - uu * uu).coerceAtLeast(0f) * (.35f + .65f * noise(uu * 2.2f + 3, 0f, seed))
            val puff = fbm(uu * 2.6f + 9, vv * 1.6f, 5, seed)
            return smooth(-.02f, .30f, dome - max(vv, -vv * 5f) + (puff - .5f) * .95f)
        }
        val d = density(u, v)
        if (d <= 0f) 0 else {
            val thick = density(u + .12f, v + .22f)
            blend(low, top, clamp01((1 - thick) * .75f + v * .55f)).alpha(d * strength * .92f)
        }
    }
}

// ---- sky -------------------------------------------------------------------------------------

internal fun Painter.sun(cx: Float, cy: Float, r: Float) {
    val warm = if (mood.alpine) hex(0xFFFFDC93) else hex(0xFFFFC98F)
    glow(cx, cy, r * 4.6f, warm, .50f)
    glow(cx, cy, r * 2.1f, hex(0xFFFFF0C4), .75f)
    val disc = Path().apply { addCircle(cx, cy, r, Path.Direction.CW) }
    fill(disc, LinearGradient(cx, cy - r, cx, cy + r, hex(0xFFFFFBEA), warm, Shader.TileMode.CLAMP))
}

/** [phase] 1 is full; smaller values leave a crescent lit from the lower right. */
internal fun Painter.moon(cx: Float, cy: Float, r: Float, phase: Float) {
    glow(cx, cy, r * 4.4f, hex(0xFFDDE6F2), if (phase >= 1f) .38f else .26f)
    pixels(cx - r - 1, cy - r - 1, r * 2 + 2, r * 2 + 2) { x, y ->
        val dx = (x - cx) / r; val dy = (y - cy) / r
        val d = sqrt(dx * dx + dy * dy)
        val edge = clamp01((1 - d) * r * px)
        if (edge <= 0f) 0 else {
            var lit = 1f
            if (phase < 1f) {
                val ox = dx + .46f; val oy = dy + .16f
                lit = clamp01((sqrt(ox * ox + oy * oy) - .93f) * r * px * .8f)
            }
            val seas = smooth(.47f, .68f, fbm(dx * 1.7f + 4, dy * 1.7f + 2, 4, 11))
            val pits = smooth(.30f, .10f, cells(dx * 4.2f + 9, dy * 4.2f, 5)) * .10f
            blend(hex(0xFFFFF7DF), hex(0xFFC2BBA6), seas * .75f + pits + d * d * .16f).alpha(edge * lit)
        }
    }
}

internal fun Painter.stars(count: Int, seed: Int, keep: Bump) {
    val d = Dice(seed)
    repeat(count) {
        val x = left + d.r(0f, w); val y = top + d.r(0f, h)
        val size = d.f().pow(5)
        val k = keep.at(x, y) * d.r(.35f, 1f)
        if (k < .04f) return@repeat
        val tint = d.pick(intArrayOf(hex(0xFFFFFFFF), hex(0xFFDCE8FF), hex(0xFFFFEFD2)))
        dot(x, y, .8f + size * 1.5f, tint.alpha(k))
        if (size > .45f) glow(x, y, 10f * size + 3, tint, .55f * k)
    }
}

// ---- sea -------------------------------------------------------------------------------------

/**
 * Open water from [horizon] to the bottom of the rectangle. [shore] is the waterline's x (the land
 * lies to the left of it), and colour, swell and foam all follow its distance.
 */
internal fun Painter.ocean(x: Float, horizon: Float, width: Float, bottom: Float, shore: Bump, seed: Int, glade: Float = Float.NaN, keep: Bump? = null) {
    val m = mood
    val deep = if (m.night) hex(0xFF0D1E3C) else hex(0xFF2C8DB4)
    val mid = if (m.night) hex(0xFF153A5E) else hex(0xFF43B4C3)
    val shallow = if (m.night) hex(0xFF2B6A7F) else hex(0xFF9BE3D2)
    val far = if (m.night) hex(0xFF1A2A4C) else hex(0xFF6DB4CE)
    val foam = if (m.night) hex(0xFFA9C2D6) else hex(0xFFFFFFFF)
    val span = bottom - horizon
    pixels(x, horizon, width, span) { fx, fy ->
        val v = (fy - horizon) / span                       // 0 at the horizon, 1 at our feet
        val dist = 1f / (v + .055f)                          // perspective: far water compresses
        val off = (fx - shore.at(fx, fy)) / (span * (.10f + .95f * v)) // offshore distance, in local scale
        if (off < -.06f) 0 else {
            val near = 1f / (dist * 1.2f)
            val swell = fbm(fx * .016f / (near + .10f) + 7, fy * .16f / (near + .06f), 4, seed)
            var c = blend(shallow, mid, smooth(.02f, .45f, off))
            c = blend(c, deep, smooth(.35f, 1.35f, off + (1 - v) * .35f))
            c = blend(c, far, smooth(.20f, 0f, v) * .8f)
            c = blend(c, if (m.night) hex(0xFF081428) else hex(0xFF1C739C), smooth(.52f, .74f, swell) * .34f)
            c = blend(c, if (m.night) hex(0xFF5F86A6) else hex(0xFFC9F0EC), smooth(.46f, .28f, swell) * .34f)
            // Breakers: three curling lines that follow the coast, torn by noise.
            val lace = fbm(fx * .055f, fy * .085f, 4, seed + 8)
            for (k in 0..2) {
                val line = .045f + k * .15f + (noise(fy * .021f + k * 5, k * 3.1f, seed + 2) - .5f) * .10f
                val across = off - line
                val body = if (across > 0) smooth(.045f, 0f, across) else smooth(-.075f, 0f, across)
                c = blend(c, foam, body * smooth(.30f + k * .07f, .62f + k * .05f, lace + body * .22f) * (.95f - k * .2f))
                if (across in 0f..(.10f)) c = blend(c, deep, smooth(.10f, .035f, across) * .22f)
            }
            if (!glade.isNaN()) {
                val spread = 9f + 74f * v
                val beam = smooth(spread, 0f, abs(fx - glade))
                val chop = fbm(fx * .034f / (near + .10f), fy * .34f / (near + .06f), 3, seed + 30)
                c = blend(c, if (m.night) hex(0xFFFFE9B8) else hex(0xFFFFF3CF), beam * smooth(.50f, .66f, chop + beam * .10f) * .92f)
            }
            val edge = smooth(-.055f, .012f, off + (lace - .5f) * .05f)
            c.alpha(edge * (keep?.at(fx, fy) ?: 1f) * smooth(0f, .018f, v))
        }
    }
}

/** Dry sand running down through wet sand to the waterline. */
internal fun Painter.sand(x: Float, y: Float, width: Float, height: Float, shore: Bump, inland: Bump, keep: Bump? = null) {
    val m = mood
    val dry = lit(hex(0xFFF3D9BE), .90f); val wet = lit(hex(0xFFB88E6C), .78f)
    val span = height
    pixels(x, y, width, height) { fx, fy ->
        val v = (fy - y) / span
        val local = span * (.10f + .95f * v)
        val s = (shore.at(fx, fy) - fx) / local
        val land = (fx - inland.at(fx, fy)) / local
        if (s < -.12f || land < -.12f) 0 else {
            val grain = noise(fx * 1.4f, fy * 1.4f, 3) - .5f
            val ripple = noise(fx * .05f, fy * .22f, 5) - .5f
            var c = blend(wet, dry, smooth(.02f, .20f, s + ripple * .10f)).shade(1 + grain * .10f + ripple * .12f)
            c = blend(c, m.shadow, smooth(.10f, -.05f, land) * .35f)
            c.alpha(smooth(-.10f, -.05f, s) * smooth(-.10f, .02f, land + ripple * .08f) * (keep?.at(fx, fy) ?: 1f))
        }
    }
}
