package com.rova.feature.creator.art

import android.graphics.LinearGradient
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.Shader
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

// ---- conifers ----------------------------------------------------------------------------------

/**
 * A spruce: tapering trunk, a shadowed interior, then individual boughs, each a drooping stem
 * carrying its own needles. [thin] below 1 opens gaps; [air] fades it into the distance.
 */
internal fun Painter.pine(x: Float, base: Float, height: Float, seed: Int, thin: Float = 1f, air: Float = 0f, girth: Float = 1f) {
    val m = mood
    val d = Dice(seed)
    val fine = height * px
    val tiers = (fine / 8.5f).toInt().coerceIn(10, 40)
    val needles = (fine / 11f).toInt().coerceIn(6, 30)
    val lean = d.bell() * height * .015f
    val reach = height * .235f * girth
    fun tone(k: Float): Int {
        val c = if (k < .5f) blend(m.pineDeep, m.pine, k * 2) else blend(m.pine, m.pineLit, k * 2 - 1)
        return blend(c, m.mist, air)
    }
    fun axis(t: Float) = x + lean * (1 - t)

    val trunk = Path().apply {
        val r = height * .017f
        moveTo(axis(0f), base - height)
        lineTo(x + r, base); lineTo(x - r, base); close()
    }
    fill(trunk, blend(lit(hex(0xFF4F3A28), .5f), m.mist, air))
    line(x + height * .007f, base, axis(.4f) + height * .002f, base - height * .6f, blend(lit(hex(0xFF8B6A48), .9f), m.mist, air).alpha(.8f), height * .006f)

    // The unlit heart of the tree, broken up so sky still shows between the tiers.
    for (i in 0 until tiers * 2) {
        val t = (i + .5f) / (tiers * 2)
        val ly = base - height * (1 - t * .91f)
        val half = reach * t.pow(.86f) * .74f
        blade(axis(t), ly, PI_F * .10f, half, half * .12f, height * .034f, tone(.03f).alpha(.92f))
        blade(axis(t), ly, PI_F * .90f, half, -half * .12f, height * .034f, tone(.0f).alpha(.92f))
    }

    fun bough(t: Float, side: Float, k: Float, len: Float) {
        // side: -1 left .. 1 right; near zero means the bough points at us and hangs.
        val sx = axis(t); val sy = base - height * (1 - t * .92f)
        val spread = abs(side)
        val droop = len * (.24f + .36f * (1 - spread)) + len * .22f * t
        val ex = sx + side * len; val ey = sy + droop
        val mx = sx + side * len * .55f; val my = sy + droop * .28f
        val lift = len * .07f
        line(Path().apply { moveTo(sx, sy); quadTo(mx, my, ex, ey - lift) }, tone(k * .3f), max(.5f, height * .0036f))
        val nl = height * .034f * (.75f + .5f * t)
        for (j in 0 until needles) {
            val s = (j + d.f()) / needles
            val o = 1 - s
            val px0 = o * o * sx + 2 * o * s * mx + s * s * ex
            val py0 = o * o * sy + 2 * o * s * my + s * s * (ey - lift)
            val dirX = if (side >= 0) 1f else -1f
            val taper = 1.15f - .55f * s
            for (q in 0..2) {
                val down = when (q) { 0 -> .95f; 1 -> .55f; else -> -.10f } + d.bell() * .28f
                val a = atan2(down, dirX * (.55f + .6f * spread))
                val light = clamp01(k + (if (q == 2) .28f else if (q == 0) -.16f else .05f) + d.bell() * .16f + s * .20f)
                blade(px0, py0, a, nl * taper * d.r(.7f, 1.15f), nl * .16f * dirX, max(.62f, height * .0070f), tone(light))
            }
        }
    }
    for (i in tiers downTo 1) {
        val t = (i - d.r(0f, .6f)) / tiers
        val len = reach * t.pow(.86f)
        val sunny = .24f + .24f * (1 - t)
        val boughs = intArrayOf(-1, 1, -2, 2, 0)
        for (b in boughs) {
            if (d.f() > thin && b != 0) continue
            val side = when (b) { -1 -> -1f; 1 -> 1f; -2 -> -.58f; 2 -> .60f; else -> d.bell() * .4f }
            val k = sunny + side * .33f + (if (b == 0) .06f else 0f) + d.bell() * .10f
            bough(clamp01(t + d.bell() * .015f), side, k, len * d.r(.62f, 1.18f))
        }
    }
    // Leader shoot.
    for (q in -2..2) blade(axis(0f), base - height * .965f, -PI_F / 2 + q * .42f, height * (.052f - abs(q) * .010f), 0f, max(.7f, height * .006f), tone(.5f + q * .12f))
}

/** A stand of spruces following a slope, spaced and sized irregularly, back to front. */
internal fun Painter.stand(line: Curve, x0: Float, x1: Float, count: Int, h0: Float, h1: Float, seed: Int, air: Float) {
    val d = Dice(seed)
    val xs = FloatArray(count) { mix(x0, x1, (it + d.f()) / count) }
    val drop = FloatArray(count) { d.f() }
    for (i in xs.indices.sortedBy { drop[it] }) {
        val t = (xs[i] - x0) / (x1 - x0)
        val hh = mix(h0, h1, t) * d.r(.62f, 1.15f)
        pine(xs[i], line.yAt(xs[i]) + drop[i] * hh * .22f, hh, seed * 31 + i, .95f, clamp01(air - drop[i] * .10f), d.r(.85f, 1.12f))
    }
}

// ---- leaves ------------------------------------------------------------------------------------

/**
 * A single broad leaf: two halves catching different light, a pale midrib and pinnate veins.
 * Grows from (0, 0) along [angle].
 */
internal fun Painter.leaf(x: Float, y: Float, angle: Float, length: Float, width: Float, bend: Float, light: Float, d: Dice, veins: Boolean = true) {
    val m = mood
    val n = 12
    val sx = FloatArray(n + 1); val sy = FloatArray(n + 1); val ox = FloatArray(n + 1); val oy = FloatArray(n + 1)
    var a = angle; var cx = x; var cy = y
    for (i in 0..n) {
        val t = i / n.toFloat()
        val half = width / 2 * max(0f, sin(PI_F * t.pow(.72f))).pow(.85f) * (1 - .18f * t)
        sx[i] = cx; sy[i] = cy; ox[i] = -sin(a) * half; oy[i] = cos(a) * half
        a += bend / n
        cx += cos(a) * length / n; cy += sin(a) * length / n
    }
    fun half(sign: Float) = Path().apply {
        moveTo(sx[0], sy[0])
        for (i in 1..n) lineTo(sx[i] + ox[i] * sign, sy[i] + oy[i] * sign)
        for (i in n downTo 0) lineTo(sx[i], sy[i])
        close()
    }
    fun tone(k: Float) = when {
        k < .33f -> blend(m.leafDeep, m.leafDark, clamp01(k / .33f))
        k < .66f -> blend(m.leafDark, m.leaf, (k - .33f) / .33f)
        else -> blend(m.leaf, m.leafLit, clamp01((k - .66f) / .34f))
    }
    // The half facing the light is the one whose normal points up and right.
    val up = -sin(angle + bend / 2) * m.lx + cos(angle + bend / 2) * m.ly
    val k1 = light + up * .24f; val k2 = light - up * .24f
    val tipX = sx[n]; val tipY = sy[n]
    fill(half(1f), LinearGradient(x, y, tipX, tipY, tone(k1 - .22f), tone(k1 + .16f), Shader.TileMode.CLAMP))
    fill(half(-1f), LinearGradient(x, y, tipX, tipY, tone(k2 - .22f), tone(k2 + .16f), Shader.TileMode.CLAMP))
    if (veins && length * px > 34) {
        val w = max(.35f, length * .008f)
        for (i in 2..n - 2) for (s in intArrayOf(-1, 1)) {
            val j = min(n, i + 1)
            line(
                Path().apply {
                    moveTo(sx[i], sy[i])
                    quadTo(mix(sx[i], sx[j], .5f) + ox[i] * s * .5f, mix(sy[i], sy[j], .5f) + oy[i] * s * .5f, sx[j] + ox[j] * s * .86f, sy[j] + oy[j] * s * .86f)
                },
                tone(light + .34f).alpha(.36f), w,
            )
        }
    }
    val rib = Path().apply { moveTo(sx[0], sy[0]); for (i in 1..n) lineTo(sx[i], sy[i]) }
    line(rib, blend(tone(light + .4f), m.leafTip, .4f).alpha(.85f), max(.45f, width * .035f))
    // A lit rim where the blade curls toward the sky.
    val s = if (up > 0) 1f else -1f
    val rim = Path().apply { for (i in 2..n) { val px0 = sx[i] + ox[i] * s * .96f; val py0 = sy[i] + oy[i] * s * .96f; if (i == 2) moveTo(px0, py0) else lineTo(px0, py0) } }
    line(rim, m.leafTip.alpha(.14f + .40f * light), max(.4f, width * .028f))
}

/** Broad tropical leaves in a rosette, back leaves first. */
internal fun Painter.broadleaf(x: Float, y: Float, size: Float, seed: Int, leaves: Int = 11, light: Float = .5f, from: Float = -2.9f, to: Float = -.25f) {
    val d = Dice(seed)
    for (layer in 0..2) for (i in 0 until leaves) {
        if (i % 3 != layer) continue
        val t = (i + d.f() * .7f) / leaves
        val a = mix(from, to, t)
        val side = if (cos(a) >= 0) 1f else -1f
        val len = size * d.r(.72f, 1.05f) * (1f - layer * .10f)
        leaf(x + d.bell() * size * .06f, y, a, len, len * d.r(.24f, .33f), side * d.r(.35f, .95f), light - .20f + layer * .17f + d.bell() * .14f, d)
    }
}

/** A split-leaf monstera. */
internal fun Painter.monstera(x: Float, y: Float, angle: Float, size: Float, light: Float) = at(x, y, angle * 180 / PI_F + 90) {
    val m = mood
    fun tone(k: Float) = if (k < .5f) blend(m.leafDark, m.leaf, clamp01(k * 2)) else blend(m.leaf, m.leafLit, clamp01(k * 2 - 1))
    line(0f, 0f, 0f, size * .22f, tone(light), size * .035f)
    for (side in intArrayOf(-1, 1)) {
        val lobes = 6
        val p = Path().apply {
            moveTo(0f, 0f)
            for (i in 0 until lobes) {
                val t0 = i / lobes.toFloat(); val t1 = (i + .80f) / lobes
                fun out(t: Float) = size * .54f * max(0f, sin(PI_F * (t * .80f + .13f))).pow(.75f)
                fun up(t: Float) = size * (.20f - 1.16f * t)
                val inner = size * .13f * (1 - t0)
                val rx = out(t0); val ry = up(t0); val qx = out(t1); val qy = up(t1)
                if (i == 0) cubicTo(side * rx * .5f, size * .22f, side * rx, size * .20f, side * rx * 1.02f, ry - size * .02f)
                else quadTo(side * (inner + rx) * .52f, up(t0) + size * .045f, side * rx, ry + size * .02f)
                quadTo(side * (qx + size * .075f), mix(ry, qy, .55f), side * qx, qy)
                if (i < lobes - 1) quadTo(side * (inner + qx) * .5f, qy + size * .075f, side * inner, qy + size * .045f)
            }
            lineTo(0f, -size * .96f)
            close()
        }
        val k = light + side * .17f
        fill(p, LinearGradient(0f, size * .2f, side * size * .5f, -size * .5f, tone(k - .22f), tone(k + .20f), Shader.TileMode.CLAMP))
        for (i in 0 until lobes) {
            val t = i / lobes.toFloat()
            val yy = size * (.09f - .98f * t)
            line(Path().apply { moveTo(0f, yy); quadTo(side * size * .2f, yy - size * .06f, side * size * .46f * sin(PI_F * (t * .86f + .2f)), yy - size * .13f) }, m.leafTip.alpha(.30f), size * .009f)
        }
    }
    line(0f, size * .1f, 0f, -size * .94f, m.leafTip.alpha(.65f), size * .016f)
}

/** An arching fern frond: paired leaflets shrinking to the tip. */
internal fun Painter.fern(x: Float, y: Float, angle: Float, size: Float, bend: Float, light: Float, d: Dice) {
    val m = mood
    val n = 22
    var a = angle; var cx = x; var cy = y
    val stem = Path().apply { moveTo(x, y) }
    for (i in 0 until n) {
        val t = i / n.toFloat()
        a += bend / n; cx += cos(a) * size / n; cy += sin(a) * size / n
        stem.lineTo(cx, cy)
        val len = size * .25f * sin(PI_F * (t * .88f + .10f)).pow(.8f)
        for (s in intArrayOf(-1, 1)) {
            val k = clamp01(light + (if (s * bend > 0) -.16f else .12f) + d.bell() * .12f)
            val c = if (k < .5f) blend(m.leafDark, m.leaf, k * 2) else blend(m.leaf, m.leafLit, k * 2 - 1)
            blade(cx, cy, a + s * 1.12f, len, -s * len * .22f, size * .036f, c)
        }
    }
    line(stem, m.leafLit.alpha(.8f), size * .010f)
}

/** Long arching blades of dune grass. */
internal fun Painter.reeds(x: Float, y: Float, size: Float, seed: Int, blades: Int = 22, light: Float = .5f, lean: Float = 0f) {
    val m = mood
    val d = Dice(seed)
    repeat(blades) {
        val t = d.bell()
        val len = size * d.r(.5f, 1f)
        val k = clamp01(light + t * .28f + it / blades.toFloat() * .28f - .14f)
        val c = if (k < .5f) blend(m.leafDark, m.leaf, k * 2) else blend(m.leaf, m.leafLit, k * 2 - 1)
        val a = -PI_F / 2 + t * .75f + lean
        val bend = t * len * .85f + lean * len * .4f
        blade(x + t * size * .10f, y, a, len, bend, size * .040f, c)
        blade(x + t * size * .10f + .4f, y, a, len * .92f, bend * .92f, size * .010f, m.leafTip.alpha(.45f))
    }
}

// ---- palms -------------------------------------------------------------------------------------

/** One frond: an arched rachis with leaflets hanging from both sides, each lit individually. */
internal fun Painter.frond(x: Float, y: Float, angle: Float, length: Float, sag: Float, light: Float, d: Dice, width: Float = .30f) {
    val m = mood
    val n = (length * px / 5.2f).toInt().coerceIn(12, 64)
    val dir = if (cos(angle) >= 0) 1f else -1f
    var a = angle; var cx = x; var cy = y
    val rib = Path().apply { moveTo(x, y) }
    fun tone(k: Float) = when {
        k < .33f -> blend(m.leafDeep, m.leafDark, clamp01(k / .33f))
        k < .66f -> blend(m.leafDark, m.leaf, (k - .33f) / .33f)
        else -> blend(m.leaf, m.leafLit, clamp01((k - .66f) / .34f))
    }
    for (i in 0 until n) {
        val t = i / n.toFloat()
        a += dir * sag / n * (.5f + t)
        cx += cos(a) * length / n; cy += sin(a) * length / n
        rib.lineTo(cx, cy)
        if (t < .06f) continue
        val len = length * width * sin(PI_F * (t * .80f + .16f)).pow(.7f)
        for (s in intArrayOf(-1, 1)) {
            // Leaflets hang: gravity pulls the upper row over the rib.
            val spread = 1.02f - .42f * t
            var la = a + s * spread
            la = atan2(sin(la) + .38f, cos(la))
            val above = -sin(a + s * PI_F / 2)
            val k = light + above * .22f + d.bell() * .16f + t * .12f
            blade(cx, cy, la, len * d.r(.82f, 1.08f), dir * s * len * .10f + dir * len * .10f, max(.9f, length * .0165f), tone(k))
            if (above > 0 && i % 2 == 0) blade(cx, cy, la, len * .85f, dir * s * len * .08f + dir * len * .08f, max(.4f, length * .0042f), m.leafTip.alpha(.6f))
        }
    }
    line(rib, blend(m.leafLit, m.leafTip, .4f).alpha(.95f), max(.6f, length * .011f))
}

/** A coconut palm: curved ringed trunk, dead thatch, a crown of separate fronds and its fruit. */
internal fun Painter.palm(x: Float, base: Float, height: Float, lean: Float, seed: Int, air: Float = 0f) {
    val d = Dice(seed)
    val m = mood
    val topX = x + lean * height; val topY = base - height
    val c = Curve(x, base, x + lean * height * .12f, base - height * .35f, x + lean * height * .5f, base - height * .72f, topX, topY)
    val r = height * .024f
    val trunk = Path()
    val left = ArrayList<Float>(); val right = ArrayList<Float>()
    for (i in 0..14) {
        val t = i / 14f
        val half = r * (1.05f - .42f * t + .9f * (1 - t).pow(9))
        left += c.x(t) - half; left += c.y(t); right += c.x(t) + half; right += c.y(t)
    }
    trunk.through(left.toFloatArray())
    val back = FloatArray(right.size) { val k = right.size / 2 - 1 - it / 2; right[k * 2 + it % 2] }
    trunk.through(back, join = true); trunk.close()
    val ring = height * .030f
    relief(trunk, r * 1.3f, Stuff(
        albedo = { px0, y ->
            val s = (y + (noise(px0 * .4f, y * .2f, seed) - .5f) * ring * .5f) / ring
            val f = s - kotlin.math.floor(s)
            blend(hex(0xFF9C7C5A), hex(0xFFC9AA80), noise(px0 * 1.1f, y * .5f, 3)).shade(if (f < .16f) .52f else .80f + .25f * f)
        }, wrap = .2f,
    ))
    fun crown(from: Int, light: Float) {
        val n = 13
        for (i in from until n step 2) {
            val t = (i + d.bell() * .4f) / (n - 1f)
            val a = mix(-PI_F - .55f, .55f, t)
            frond(topX, topY, a, height * d.r(.42f, .56f), d.r(.85f, 1.45f), light + (t - .5f) * .28f, d)
        }
    }
    crown(0, .20f)
    for (i in 0..3) {
        val nut = Path().apply { addCircle(topX + (i - 1.4f) * height * .022f, topY + height * (.028f + (i % 2) * .012f), height * .021f, Path.Direction.CW) }
        relief(nut, height * .02f, Stuff(if (i % 2 == 0) hex(0xFF8A6A34) else hex(0xFF77803A), gloss = .15f))
    }
    crown(1, .46f)
    if (air > 0) soft(Path().apply { addOval(topX - height * .5f, topY - height * .4f, topX + height * .5f, topY + height * .4f, Path.Direction.CW) }, m.mist.alpha(air * .4f), height * .2f)
}

// ---- flowers -----------------------------------------------------------------------------------

private fun Painter.stem(x: Float, y: Float, tx: Float, ty: Float, width: Float, d: Dice, leaves: Int) {
    val m = mood
    val mx = mix(x, tx, .35f); val my = mix(y, ty, .6f)
    line(Path().apply { moveTo(x, y); quadTo(mx, my, tx, ty) }, m.leafDark, width)
    line(Path().apply { moveTo(x + width * .2f, y); quadTo(mx + width * .2f, my, tx, ty) }, m.leaf.alpha(.8f), width * .4f)
    repeat(leaves) {
        val t = d.r(.15f, .7f); val o = 1 - t
        val lx = o * o * x + 2 * o * t * mx + t * t * tx; val ly = o * o * y + 2 * o * t * my + t * t * ty
        val s = if (it % 2 == 0) 1f else -1f
        leaf(lx, ly, -PI_F / 2 + s * d.r(.7f, 1.1f), width * d.r(6f, 9f), width * 2.2f, s * .5f, d.r(.4f, .7f), d, veins = false)
    }
}

/** An ox-eye daisy seen at a tilt. Petals are individual, notched and slightly irregular. */
internal fun Painter.daisy(x: Float, y: Float, r: Float, seed: Int, rootX: Float = x, rootY: Float = y, tilt: Float = .62f, spin: Float = -8f) {
    val d = Dice(seed)
    val m = mood
    if (rootY != y) stem(rootX, rootY, x, y, r * .11f, d, 3)
    val white = if (m.night) hex(0xFFE3E9EA) else hex(0xFFFFFFFF)
    val shade = if (m.night) hex(0xFF7E95A6) else hex(0xFFB9C1CE)
    at(x, y, spin) {
        canvas.scale(1f, tilt)
        soft(Path().apply { addCircle(0f, r * .28f, r * .88f, Path.Direction.CW) }, m.shadow.alpha(.34f), r * .22f)
        val n = 17
        for (pass in 0..1) for (i in 0 until n) {
            if (i % 2 != pass) continue
            val a = (i + d.bell() * .22f) / n * 2 * PI_F
            val len = r * d.r(.88f, 1.06f)
            at(0f, 0f, a * 180 / PI_F) {
                val hw = r * d.r(.125f, .165f)
                val petal = Path().apply {
                    moveTo(r * .16f, 0f)
                    cubicTo(len * .42f, -hw * 1.05f, len * .80f, -hw * 1.25f, len * .97f, -hw * .42f)
                    quadTo(len * .93f, 0f, len, hw * .30f)
                    cubicTo(len * .82f, hw * 1.25f, len * .42f, hw * 1.05f, r * .16f, 0f)
                    close()
                }
                val face = clamp01(.62f + .38f * (cos(a) * m.lx + sin(a) * m.ly) + pass * .10f)
                fill(petal, LinearGradient(r * .15f, 0f, len, 0f, blend(shade, white, face * .45f), blend(shade, white, .25f + face * .80f), Shader.TileMode.CLAMP))
                line(Path().apply { moveTo(r * .28f, -hw * .25f); lineTo(len * .84f, -hw * .36f) }, shade.alpha(.55f), r * .020f)
                line(Path().apply { moveTo(r * .28f, hw * .30f); lineTo(len * .80f, hw * .34f) }, shade.alpha(.40f), r * .018f)
            }
        }
        val eye = Path().apply { addCircle(0f, -r * .02f, r * .27f, Path.Direction.CW) }
        fill(eye, RadialGradient(r * .08f, -r * .12f, r * .36f, hex(0xFFFFD84A), hex(0xFFC77A10), Shader.TileMode.CLAMP))
        repeat(46) {
            val a = d.f() * 2 * PI_F; val q = r * .25f * sqrt(d.f())
            dot(cos(a) * q, sin(a) * q - r * .02f, r * .021f, d.pick(intArrayOf(hex(0xFFFFE98C), hex(0xFFE9A21C), hex(0xFF9C5A0C))).alpha(.9f))
        }
    }
}

/** A lupine spire: whorls of pea-shaped florets that shrink and darken toward the bud tip. */
internal fun Painter.lupine(x: Float, y: Float, height: Float, seed: Int, lean: Float = 0f, pink: Float = 0f) {
    val d = Dice(seed)
    val m = mood
    val deep = blend(if (m.night) hex(0xFF2E2560) else hex(0xFF4A2F86), hex(0xFF8A2F6E), pink)
    val body = blend(if (m.night) hex(0xFF5B4CA0) else hex(0xFF7B5DBE), hex(0xFFC467A0), pink)
    val pale = blend(if (m.night) hex(0xFF9D92DA) else hex(0xFFC1AAEE), hex(0xFFF3B9D6), pink)
    val tx = x + lean * height; val ty = y - height
    line(Path().apply { moveTo(x, y); quadTo(x, y - height * .5f, tx, ty) }, blend(m.leafDark, m.leaf, .5f), height * .022f)
    // Palmate leaves at the foot.
    repeat(5) { k ->
        val ly = y - height * (.04f + .075f * k); val s = if (k % 2 == 0) 1f else -1f
        val bx = x + s * height * d.r(.10f, .17f); val by = ly - height * .05f
        line(x, ly, bx, by, m.leaf, height * .008f)
        for (q in 0 until 7) leaf(bx, by, -PI_F / 2 + s * .5f + (q - 3) * .62f, height * .125f, height * .036f, .1f, d.r(.3f, .75f), d, veins = false)
    }
    val rows = 24
    for (i in 0 until rows) {
        val t = i / (rows - 1f)
        val at = .30f + .70f * t
        val o = 1 - at
        val cx = o * o * x + 2 * o * at * x + at * at * tx
        val cy = y - height * at
        val r = height * .082f * (1 - t).pow(.55f) + height * .008f
        val f = height * (.033f - .018f * t)
        for (q in intArrayOf(-3, 3, -2, 2, -1, 1, 0)) {
            val u = q / 3f
            val fx = cx + (u + (if (i % 2 == 0) .16f else -.16f)) * r * d.r(.86f, 1.12f); val fy = cy + abs(u) * f * .9f + d.bell() * f * .75f
            val k = clamp01(.42f + u * .34f + (1 - abs(u)) * .16f + d.bell() * .34f)
            val c = if (k < .5f) blend(deep, body, k * 2) else blend(body, pale, (k * 2 - 1) * .85f)
            val petal = Path().apply {
                moveTo(fx - f * .15f, fy - f * .75f)
                cubicTo(fx + f * .85f, fy - f * .85f, fx + f * .95f, fy + f * .55f, fx + u * f * .5f, fy + f * .72f)
                cubicTo(fx - f * .95f, fy + f * .55f, fx - f * .85f, fy - f * .75f, fx - f * .15f, fy - f * .75f)
                close()
            }
            fill(petal, LinearGradient(fx, fy - f, fx, fy + f, blend(c, pale, .35f), blend(c, deep, .55f), Shader.TileMode.CLAMP))
            if (height * px > 90 && t < .8f) dot(fx + f * .12f, fy - f * .32f, f * .17f, blend(pale, hex(0xFFFFFFFF), .5f).alpha(.75f))
        }
    }
}

/** Loose heads of small meadow flowers. */
internal fun Painter.buttercups(x: Float, y: Float, size: Float, seed: Int, count: Int = 9, color: Int = hex(0xFFF2B417)) {
    val d = Dice(seed)
    val hue = if (mood.night) color.shade(.72f) else color
    repeat(count) {
        val fx = x + d.bell() * size; val fy = y - size * d.r(.35f, 1.1f)
        stem(x + (fx - x) * .35f, y, fx, fy, size * .022f, d, 1)
        val r = size * d.r(.085f, .13f)
        for (i in 0 until 5) {
            val a = i / 5f * 2 * PI_F + d.f()
            val px0 = fx + cos(a) * r * .62f; val py0 = fy + sin(a) * r * .40f
            val k = .74f + .30f * (cos(a) * .5f - sin(a) * .5f + .5f)
            fill(Path().apply { addOval(px0 - r * .55f, py0 - r * .42f, px0 + r * .55f, py0 + r * .42f, Path.Direction.CW) }, hue.shade(k))
        }
        dot(fx, fy, r * .26f, hue.shade(.55f))
    }
}

/** A hibiscus bloom: five ruffled, veined petals round a dark throat, with a pollen-tipped column. */
internal fun Painter.hibiscus(x: Float, y: Float, r: Float, seed: Int, spin: Float = 0f, tilt: Float = .90f) {
    val m = mood
    val d = Dice(seed)
    val k = if (m.night) .80f else 1f
    val lip = hex(0xFFFF8468).shade(k); val body = hex(0xFFE93A2C).shade(k); val deep = hex(0xFF8E0F14).shade(k)
    at(x, y, spin) {
        canvas.scale(1f, tilt)
        soft(Path().apply { addCircle(r * -.05f, r * .16f, r * .84f, Path.Direction.CW) }, m.shadow.alpha(.42f), r * .20f)
        for (i in intArrayOf(0, 2, 4, 1, 3)) at(0f, 0f, i * 72f - 90 + d.bell() * 7) {
            val edge = FloatArray(26)
            for (j in 0..12) {
                val t = j / 12f
                val a = (t - .5f) * 2.05f
                val ruffle = 1 + .045f * sin(t * 25 + seed + i * 2) + d.bell() * .022f
                val reach = r * (.50f + .54f * cos((t - .5f) * 2.5f)) * ruffle
                edge[j * 2] = cos(a * .62f) * reach; edge[j * 2 + 1] = sin(a * .88f) * reach * .93f
            }
            val petal = Path().apply {
                moveTo(0f, 0f)
                quadTo(r * .22f, -r * .30f, edge[0], edge[1])
                through(edge, join = true)
                quadTo(r * .22f, r * .30f, 0f, 0f)
                close()
            }
            soft(petal, hex(0xFF3A0508).alpha(.62f), r * .05f)
            fill(petal, RadialGradient(0f, 0f, r * 1.05f, intArrayOf(deep, blend(deep, body, .75f), body, lip), floatArrayOf(.04f, .27f, .62f, 1f), Shader.TileMode.CLAMP))
            clip(petal) {
                // One flank rolls away from the light.
                val a = (i * 72f - 90 + spin) * PI_F / 180
                val side = if (-sin(a) * m.lx + cos(a) * m.ly > 0) 1f else -1f
                fill(petal, LinearGradient(r * .5f, -side * r * .55f, r * .5f, side * r * .5f, intArrayOf(hex(0xFF6D0A12).alpha(.55f), 0x006D0A12, hex(0xFFFFC2A2).alpha(.34f)), null, Shader.TileMode.CLAMP))
                for (v in -5..5) {
                    val s = v / 5f
                    line(
                        Path().apply { moveTo(r * .10f, 0f); quadTo(r * .48f, s * r * .18f, r * .98f, s * r * .62f) },
                        (if (v % 2 == 0) deep else hex(0xFFFFA58C).shade(k)).alpha(.42f), r * .014f,
                    )
                }
            }
            line(Path().apply { through(edge) }, hex(0xFFFFB79E).shade(k).alpha(.62f), r * .020f)
        }
        glow(0f, 0f, r * .30f, hex(0xFF4C0410), .85f)
        // Staminal column.
        val col = Path().apply { moveTo(0f, 0f); quadTo(r * .22f, -r * .10f, r * .52f, -r * .42f) }
        line(col, hex(0xFFB6202A).shade(k), r * .070f)
        line(col, hex(0xFFFFB0A0).shade(k), r * .026f)
        repeat(30) {
            val t = d.r(.48f, 1f); val o = 1 - t
            val cx = 2 * o * t * r * .22f + t * t * r * .52f; val cy = 2 * o * t * -r * .10f + t * t * -r * .42f
            val a = d.f() * 2 * PI_F; val q = r * d.r(.04f, .095f)
            line(cx, cy, cx + cos(a) * q, cy + sin(a) * q, hex(0xFFFFC98F).shade(k), r * .010f)
            dot(cx + cos(a) * q, cy + sin(a) * q, r * .021f, hex(0xFFFFD75E).shade(k))
        }
        for (q in -2..2) dot(r * .55f + q * r * .025f, -r * .455f + abs(q) * r * .018f - r * .02f, r * .024f, hex(0xFFC81F2A).shade(k))
    }
}

/** Leafy sprigs that fill the lower corners: many small leaves on arching stems. */
internal fun Painter.shrub(x: Float, y: Float, size: Float, seed: Int, light: Float = .5f, stems: Int = 9) {
    val d = Dice(seed)
    for (s in 0 until stems) {
        val t = (s + d.f()) / stems
        val a0 = mix(-2.75f, -.40f, t)
        val len = size * d.r(.7f, 1.1f)
        val bend = (if (cos(a0) > 0) 1f else -1f) * d.r(.15f, .7f)
        var a = a0; var cx = x + d.bell() * size * .12f; var cy = y
        val n = 9
        val path = Path().apply { moveTo(cx, cy) }
        val k0 = light - .18f + s / stems.toFloat() * .22f
        for (i in 0 until n) {
            a += bend / n; cx += cos(a) * len / n; cy += sin(a) * len / n
            path.lineTo(cx, cy)
        }
        line(path, mood.leafDark, size * .016f)
        a = a0; cx = x; cy = y
        for (i in 0 until n) {
            a += bend / n; cx += cos(a) * len / n; cy += sin(a) * len / n
            val f = i / (n - 1f)
            if (f < .15f) continue
            val l = size * .22f * (1 - f * .45f)
            for (q in intArrayOf(-1, 1)) leaf(cx, cy, a + q * d.r(.65f, 1.0f), l * d.r(.85f, 1.15f), l * .40f, -q * .3f, k0 + f * .34f + d.bell() * .14f, d, veins = l * px > 26)
        }
        leaf(cx, cy, a, size * .17f, size * .06f, 0f, k0 + .4f, d, veins = false)
    }
}
