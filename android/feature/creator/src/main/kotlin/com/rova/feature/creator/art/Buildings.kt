package com.rova.feature.creator.art

import android.graphics.LinearGradient
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Shader
import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.sin

/** What to paint of a building: its body, or only the light in its windows. */
internal enum class Lamps { Dark, Only }

private fun timber(color: Int, pitch: Float, slope: Float, seed: Int, upright: Boolean = false) = Stuff({ x, y ->
    val a = if (upright) x else y - x * slope; val b = if (upright) y else x
    val row = floor(a / pitch); val f = a / pitch - row
    val grain = noise(b * .05f + row * 9, a * 1.3f, seed)
    color.shade((.70f + .38f * hash(row.toInt(), 3, seed)) * (.80f + .36f * grain) * (if (f < .14f) .42f else 1f))
}, { x, y ->
    val a = if (upright) x else y - x * slope
    abs(sin(a / pitch * PI_F)) * pitch * .30f
}, wrap = .2f)

private fun quad(x: Float, y: Float, w: Float, h: Float, slope: Float) = poly(x, y, x + w, y + w * slope, x + w, y + h + w * slope, x, y + h)

/** A mullioned window: dark glass that mirrors the sky, or the warm room behind it. */
private fun Painter.window(x: Float, y: Float, w: Float, h: Float, slope: Float, lamps: Lamps) {
    val pane = quad(x, y, w, h, slope)
    if (lamps == Lamps.Only) {
        glow(x + w / 2, y + h / 2, w * 1.5f, hex(0xFFFFB347), .55f)
        fill(pane, LinearGradient(0f, y, 0f, y + h, hex(0xFFFFE9A0), hex(0xFFFF9A2E), Shader.TileMode.CLAMP))
    } else {
        line(pane, lit(hex(0xFFB98652), .9f), 5f)
        fill(pane, LinearGradient(x, y, x + w, y + h, blend(hex(0xFF1D2A30), mood.sky, .40f), hex(0xFF1A2226), Shader.TileMode.CLAMP))
        fill(poly(x + w * .15f, y, x + w * .45f, y, x + w * .20f, y + h, x, y + h * .8f), hex(0xFFFFFFFF).alpha(if (mood.night) .06f else .20f))
    }
    val bar = if (lamps == Lamps.Only) hex(0xFF6B3A12) else lit(hex(0xFF8A5E36), .8f)
    line(x + w / 2, y + w / 2 * slope, x + w / 2, y + h + w / 2 * slope, bar, 2f)
    line(x, y + h * .46f, x + w, y + h * .46f + w * slope, bar, 2f)
}

/**
 * A log cabin with a shingled roof, stone chimney and porch. Board 330 x 240, resting at (160, 226).
 */
internal fun Painter.cabin(x: Float, base: Float, size: Float, lamps: Lamps = Lamps.Dark) = at(x, base, scale = size / 330f) { at(-165f, -226f) {
    val m = mood
    val sideS = -.10f; val frontS = .10f
    if (lamps == Lamps.Dark) {
        contact(165f, 222f, 160f, 13f, .55f)
        // Chimney.
        val stack = poly(224f, 26f, 254f, 22f, 256f, 96f, 226f, 96f)
        relief(stack, 8f, Stuff({ x, y -> val c = FloatArray(1); val g = cells(x * .10f, y * .13f, 4, c); hex(0xFFA79C8C).shade((.66f + c[0] * .5f) * (if (g > .56f) .55f else 1f)) }, { x, y -> -cells(x * .10f, y * .13f, 4) * 6f }))
        relief(poly(219f, 20f, 258f, 15f, 259f, 28f, 220f, 32f), 4f, Stuff(m.rock))
        // Long wall in shade, gable wall in sun.
        relief(poly(38f, 128f, 178f, 112f, 178f, 214f, 40f, 208f), 3f, timber(hex(0xFFA5703F), 12f, sideS, 5).let { it })
        relief(poly(176f, 112f, 238f, 60f, 300f, 124f, 298f, 206f, 178f, 214f), 3f, timber(hex(0xFFC98C50), 12f, .0f, 7))
        soft(poly(30f, 124f, 180f, 108f, 180f, 130f, 34f, 144f), m.shadow.alpha(.55f), 6f)
        // Door.
        relief(poly(82f, 146f, 112f, 143f, 112f, 211f, 83f, 209f), 2f, timber(hex(0xFF6E4322), 8f, 0f, 3, upright = true))
        line(poly(82f, 146f, 112f, 143f, 112f, 211f, 83f, 209f), lit(hex(0xFFB98652), .8f), 3f)
        dot(106f, 180f, 2f, lit(hex(0xFFE6BE62), 1f))
    }
    window(50f, 149f, 22f, 28f, sideS, lamps); window(124f, 141f, 34f, 32f, sideS, lamps)
    window(196f, 136f, 32f, 38f, 0f, lamps); window(244f, 136f, 32f, 38f, 0f, lamps)
    window(226f, 88f, 24f, 22f, 0f, lamps)
    if (lamps == Lamps.Only) {
        // Light falling on the porch boards.
        soft(poly(120f, 214f, 160f, 212f, 172f, 226f, 110f, 228f), hex(0xFFFFB347).alpha(.40f), 7f)
        soft(poly(192f, 212f, 280f, 208f, 292f, 224f, 190f, 228f), hex(0xFFFFB347).alpha(.36f), 7f)
        return@at
    }
    // Roof: near slope with split shingles, then the gable barge boards.
    val roof = poly(18f, 134f, 82f, 50f, 238f, 34f, 182f, 118f)
    soft(Path(roof).apply { offset(0f, 7f) }, m.shadow.alpha(.5f), 6f)
    val shingle = if (m.night) hex(0xFF6C7079) else hex(0xFF8B7864)
    relief(roof, 3f, Stuff({ x, y ->
        val v = (y + x * .10f) / 8.5f; val row = floor(v); val u = x / 11f + row * .47f - y * .06f
        val fv = v - row; val fu = u - floor(u)
        shingle.shade((.66f + .52f * hash(floor(u).toInt(), row.toInt(), 8)) * (if (fv > .82f) .52f else 1f) * (if (fu < .10f) .66f else 1f))
    }, { x, y -> val v = (y + x * .10f) / 8.5f; (v - floor(v)) * -2.4f }))
    val moss = Dice(3)
    repeat(26) { dot(moss.r(60f, 200f), moss.r(70f, 118f), moss.r(1.5f, 4f), m.moss.shade(.8f).alpha(.32f)) }
    fun beam(x0: Float, y0: Float, x1: Float, y1: Float, w: Float, c: Int = hex(0xFFB67A44)) {
        line(x0, y0, x1, y1, lit(hex(0xFF3A2414), .35f), w + 2); line(x0, y0, x1, y1, lit(c, .78f), w); line(x0, y0 - w * .22f, x1, y1 - w * .22f, lit(hex(0xFFE4B076), 1f).alpha(.7f), w * .25f)
    }
    beam(236f, 34f, 178f, 122f, 8f); beam(238f, 34f, 312f, 128f, 8f); beam(16f, 135f, 180f, 119f, 6f, hex(0xFF9A6636))
    // Porch.
    relief(poly(26f, 206f, 180f, 212f, 306f, 204f, 312f, 218f, 180f, 230f, 20f, 220f), 3f, timber(hex(0xFFAD7A48), 7f, .02f, 9))
    for (p in floatArrayOf(34f, 78f, 118f, 168f)) beam(p, 138f - (p - 34f) * .10f, p, 216f, 5f)
    for (y in floatArrayOf(186f, 196f)) { beam(34f, y, 78f, y, 2.6f); beam(118f, y + 1, 168f, y + 2, 2.6f) }
    // Stone footing and stacked logs.
    val d = Dice(6)
    for (i in 0..15) relief(Path().apply { addOval(RectF(178f + i * 8f, 208f - i * .4f + d.bell() * 2, 190f + i * 8f, 218f - i * .4f), Path.Direction.CW) }, 5f, Stuff(m.rock.shade(d.r(.75f, 1.1f))))
    for (i in 0..5) relief(Path().apply { addCircle(286f + (i % 3) * 9f, 202f - (i / 3) * 8f, 5f, Path.Direction.CW) }, 4f, Stuff({ x, y -> hex(0xFFD8A868).shade(.7f + .4f * noise(x * .8f, y * .8f)) }))
} }

/** A thatched beach hut on stilts. Same board and lamp split as [cabin]. */
internal fun Painter.hut(x: Float, base: Float, size: Float, lamps: Lamps = Lamps.Dark) = at(x, base, scale = size / 330f) { at(-165f, -226f) {
    val m = mood
    if (lamps == Lamps.Dark) {
        contact(165f, 222f, 150f, 12f, .5f)
        for (p in floatArrayOf(52f, 104f, 160f, 216f, 272f)) { line(p, 196f, p, 222f, lit(hex(0xFF3B2716), .4f), 9f); line(p + 1.5f, 196f, p + 1.5f, 222f, lit(hex(0xFFB58454), .9f), 4f) }
        relief(poly(58f, 112f, 176f, 112f, 176f, 196f, 58f, 194f), 2f, timber(hex(0xFFCB9A5E), 9f, 0f, 5, upright = true))
        relief(poly(174f, 112f, 268f, 106f, 266f, 190f, 174f, 196f), 2f, timber(hex(0xFFE0B06E), 9f, 0f, 7, upright = true))
        soft(poly(50f, 104f, 276f, 98f, 272f, 124f, 54f, 130f), m.shadow.alpha(.6f), 7f)
        relief(poly(100f, 130f, 132f, 130f, 132f, 195f, 100f, 195f), 2f, timber(hex(0xFF7F5230), 8f, 0f, 3, upright = true))
        dot(126f, 164f, 2f, lit(hex(0xFFE6BE62), 1f))
    }
    window(68f, 136f, 24f, 28f, 0f, lamps); window(141f, 136f, 26f, 28f, 0f, lamps)
    window(188f, 134f, 28f, 30f, -.05f, lamps); window(228f, 131f, 28f, 30f, -.05f, lamps)
    if (lamps == Lamps.Only) {
        soft(poly(60f, 196f, 270f, 192f, 286f, 210f, 44f, 212f), hex(0xFFFFB347).alpha(.40f), 8f)
        return@at
    }
    // Deck and rail.
    relief(poly(28f, 192f, 176f, 197f, 300f, 188f, 306f, 200f, 176f, 211f, 24f, 204f), 3f, timber(hex(0xFFD2A060), 6f, .02f, 9))
    fun pole(x0: Float, y0: Float, x1: Float, y1: Float, w: Float) { line(x0, y0, x1, y1, lit(hex(0xFF4A2F18), .4f), w + 1.6f); line(x0, y0, x1, y1, lit(hex(0xFFC4925C), .85f), w) }
    for (p in floatArrayOf(34f, 90f, 146f, 298f, 238f)) pole(p, if (p == 34f || p == 298f) 104f else 172f, p, 198f, 4.6f)
    pole(34f, 172f, 90f, 173f, 3f); pole(34f, 184f, 90f, 185f, 2.4f); pole(146f, 174f, 238f, 172f, 3f); pole(238f, 172f, 298f, 168f, 3f); pole(146f, 186f, 238f, 184f, 2.4f); pole(238f, 184f, 298f, 180f, 2.4f)
    // Thatch: hundreds of straws laid in courses over a shaped roof.
    val roof = Path().apply { moveTo(8f, 122f); cubicTo(44f, 92f, 78f, 48f, 100f, 22f); quadTo(164f, 10f, 220f, 20f); cubicTo(252f, 50f, 290f, 90f, 322f, 112f); quadTo(170f, 142f, 8f, 122f); close() }
    soft(Path(roof).apply { offset(0f, 9f) }, m.shadow.alpha(.5f), 7f)
    val straw = if (m.night) hex(0xFFA98F63) else hex(0xFFC79D5C)
    relief(roof, 26f, Stuff({ x, y -> straw.shade(.60f + .5f * noise(x * .32f, y * .06f, 3)) }, { x, y -> noise(x * .5f, y * .05f, 4) * 4f }))
    val d = Dice(12)
    for (row in 9 downTo 0) {
        val v = row / 9f
        for (i in 0 until 62) {
            val u = (i + d.f()) / 62f
            val sx = mix(mix(100f, 220f, u), mix(12f, 318f, u), v.coerceAtMost(.93f)); val sy = mix(20f, 112f, v) + sin(u * PI_F) * 12f * v
            val k = clamp01(.42f + (u - .5f) * .5f + d.bell() * .35f - (if (row % 3 == 0) .18f else 0f))
            blade(sx, sy, PI_F / 2 - (u - .5f) * 1.25f + d.bell() * .16f, d.r(15f, 26f), d.bell() * 3, 2.1f, lit(blend(straw.shade(.55f), hex(0xFFF3D698), k), .85f))
        }
    }
    line(Path().apply { moveTo(98f, 24f); quadTo(162f, 10f, 222f, 22f) }, lit(hex(0xFF7D5A30), .6f), 9f)
    for (i in 0..8) line(100f + i * 15, 17f - sin(i / 8f * PI_F) * 3, 106f + i * 15, 27f - sin(i / 8f * PI_F) * 3, lit(hex(0xFFE3BC78), .95f), 2.4f)
} }

/** A headland lighthouse, without its beam. Board 120 x 300, resting at (60, 292). */
internal fun Painter.lighthouse(x: Float, base: Float, height: Float, lamps: Lamps = Lamps.Dark) = at(x, base, scale = height / 292f) { at(-60f, -292f) {
    if (lamps == Lamps.Only) {
        glow(60f, 44f, 70f, hex(0xFFFFD27A), .95f)
        fill(poly(46f, 32f, 74f, 32f, 73f, 60f, 47f, 60f), hex(0xFFFFF4C4))
        for (y in floatArrayOf(120f, 176f)) fill(poly(56f, y, 64f, y, 64f, y + 13, 56f, y + 13), hex(0xFFFFC866))
        return@at
    }
    rock(60f, 298f, 116f, 34f, 5, shadow = false)
    val tower = Path().apply { moveTo(44f, 76f); lineTo(76f, 76f); cubicTo(78f, 150f, 84f, 230f, 92f, 282f); quadTo(60f, 292f, 28f, 282f); cubicTo(36f, 230f, 42f, 150f, 44f, 76f); close() }
    relief(tower, 26f, Stuff({ x, y ->
        val band = floor((y - 76f) / 42f).toInt()
        (if (band % 2 == 1) hex(0xFFC94F35) else hex(0xFFF3EADB)).shade(.88f + .18f * fbm(x * .08f, y * .05f, 3))
    }, { x, y -> noise(x * .3f, y * .3f) * .9f }))
    for (y in floatArrayOf(120f, 176f)) fill(poly(56f, y, 64f, y, 64f, y + 13, 56f, y + 13), hex(0xFF25313A))
    fill(Path().apply { moveTo(52f, 284f); lineTo(52f, 262f); quadTo(60f, 250f, 68f, 262f); lineTo(68f, 285f); close() }, lit(hex(0xFF5D3A22), .6f))
    val iron = Stuff(hex(0xFF5B5652), gloss = .4f)
    relief(poly(34f, 66f, 86f, 66f, 82f, 78f, 38f, 78f), 5f, iron)
    for (i in 0..6) line(36f + i * 8f, 52f, 36f + i * 8f, 66f, lit(hex(0xFF7A736C), .8f), 1.6f)
    line(35f, 52f, 85f, 52f, lit(hex(0xFF8C857C), .9f), 2f)
    fill(poly(46f, 32f, 74f, 32f, 73f, 64f, 47f, 64f), LinearGradient(46f, 0f, 74f, 0f, blend(hex(0xFF2E3F49), mood.sky, .3f), hex(0xFFB9CBD0), Shader.TileMode.CLAMP))
    for (i in 0..3) line(47f + i * 8.7f, 32f, 47f + i * 8.7f, 64f, hex(0xFF3A3632), 1.8f)
    relief(Path().apply { moveTo(40f, 34f); cubicTo(42f, 18f, 54f, 10f, 60f, 8f); cubicTo(66f, 10f, 78f, 18f, 80f, 34f); close() }, 12f, Stuff(hex(0xFFB9472F), gloss = .4f))
    line(60f, 8f, 60f, 0f, hex(0xFF3A3632), 2.4f)
} }

/** The beam on its own, so it can sweep. Fans right from (x, y) and fades to nothing. */
internal fun Painter.beam(x: Float, y: Float, length: Float, spread: Float, slope: Float = -.02f) =
    pixels(x, y - spread - abs(slope) * length, length, spread * 2 + 2 * abs(slope) * length) { fx, fy ->
        val t = (fx - x) / length
        val half = 1.2f + spread * t
        val off = abs(fy - y - (fx - x) * slope) / half
        hex(0xFFFFE6A8).alpha(max(0f, 1 - off).let { it * it * (3 - 2 * it) } * (1 - t) * (1 - t) * .85f)
    }

/** A pole and its finial; the cloth is a separate element so only the fabric moves. */
internal fun Painter.flagpole(x: Float, base: Float, height: Float) {
    line(x, base, x, base - height, lit(hex(0xFF4A3524), .5f), 3.4f)
    line(x + .7f, base, x + .7f, base - height, lit(hex(0xFFD2A878), 1f), 1.2f)
    dot(x, base - height, 3f, lit(hex(0xFFE8BE62), 1f))
}

/** Rippling cloth hung from its left edge at (x, y). */
internal fun Painter.flag(x: Float, y: Float, width: Float, height: Float, phase: Float = 0f) {
    val wave = { t: Float -> sin(t * 6.2f + phase) * height * .11f * t + height * .10f * t }
    val p = Path(); val n = 14
    for (i in 0..n) { val t = i / n.toFloat(); if (i == 0) p.moveTo(x, y) else p.lineTo(x + width * t, y + wave(t)) }
    for (i in n downTo 0) { val t = i / n.toFloat(); p.lineTo(x + width * t, y + height + wave(t)) }
    p.close()
    relief(p, height * .06f, Stuff(hex(0xFFD23A2A), { px0, _ -> sin((px0 - x) / width * 6.2f + phase + 1.2f) * height * .16f }, wrap = .4f))
    brand(x + width * .52f, y + height * .5f + wave(.52f), height * .52f, hex(0xFFFFF6EA), 7f)
}
