package com.rova.feature.creator.art

import android.graphics.LinearGradient
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.RectF
import android.graphics.Shader
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.sin
import kotlin.math.sqrt

/** Plank figure: long fibres, growth bands and a few knots that push the grain aside. */
internal class Grain(private val seed: Int, private val unit: Float, private val knots: FloatArray = floatArrayOf()) {
    fun line(x: Float, y: Float): Float {
        var v = y / unit
        for (i in knots.indices step 2) {
            val dx = (x - knots[i]) / unit; val dy = (y - knots[i + 1]) / unit
            v += dy * 2.2f / (1f + dx * dx * .9f + dy * dy * 5f)
        }
        return v
    }
    fun tone(x: Float, y: Float): Float {
        val v = line(x, y)
        val drift = fbm(x / unit * .10f, v * .55f, 3, seed) * 3.2f
        val band = .5f + .5f * sin((v * 1.7f + drift) * 5.2f)
        val fibre = noise(x / unit * .42f, v * 9f, seed + 2)
        val pore = smooth(.70f, .86f, noise(x / unit * .75f, v * 17f, seed + 4))
        var t = .50f + (band - .5f) * .34f + (fibre - .5f) * .46f - pore * .26f
        for (i in knots.indices step 2) {
            val dx = (x - knots[i]) / unit; val dy = (y - knots[i + 1]) / unit
            t -= smooth(.55f, .10f, sqrt(dx * dx * .45f + dy * dy)) * .62f
        }
        return t
    }
}

private fun wood(light: Int, dark: Int, g: Grain, relief: Float, gloss: Float = .10f) = Stuff(
    { x, y -> blend(dark, light, g.tone(x, y)) }, { x, y -> g.tone(x, y) * relief }, gloss = gloss, tight = 12f, wrap = .30f,
)

/** A weathered post: rounded, checked with splits, sawn off at the top and settled in turf. */
internal fun Painter.post(cx: Float, top: Float, base: Float, width: Float, seed: Int) {
    val body = Path().apply {
        moveTo(cx - width / 2, top + width * .16f)
        lineTo(cx - width * .52f, base); quadTo(cx, base + width * .16f, cx + width * .54f, base)
        lineTo(cx + width / 2, top + width * .16f); close()
    }
    contact(cx - width * .2f, base, width * 1.1f, width * .16f, .55f)
    val pale = hex(0xFFC08A52); val deep = hex(0xFF5F3A1C)
    relief(body, width * .55f, Stuff(
        { x, y ->
            val f = noise(x * .42f, y * .020f, seed); val split = smooth(.72f, .82f, noise(x * .24f, y * .012f, seed + 5))
            blend(deep, pale, f * 1.05f).shade((1 - split * .60f) * mix(1f, .55f, smooth(base - width * 1.1f, base, y)))
        },
        { x, y -> noise(x * .42f, y * .020f, seed) * width * .07f }, wrap = .2f,
    ))
    val cap = Path().apply { addOval(RectF(cx - width / 2, top, cx + width / 2, top + width * .34f), Path.Direction.CW) }
    relief(cap, width * .08f, Stuff({ x, y ->
        val dx = (x - cx) / width; val dy = (y - top - width * .17f) / width * 2.9f
        blend(hex(0xFF8A5C30), hex(0xFFE6B87C), .55f + .45f * sin(sqrt(dx * dx + dy * dy) * 46f + noise(dx * 6, dy * 6) * 2f))
    }))
}

/** The arrow board. Its outline is hand-cut: no edge is quite straight. Lettering is native text. */
internal fun Painter.board(x: Float, y: Float, w: Float, h: Float, slope: Float, seed: Int, coin: Float, coinR: Float) {
    val m = mood
    val d = Dice(seed)
    fun e(px0: Float, py0: Float): FloatArray = floatArrayOf(x + px0 * w, y + py0 * h - px0 * w * slope)
    val pts = ArrayList<Float>()
    fun edge(x0: Float, y0: Float, x1: Float, y1: Float, n: Int, rough: Float) {
        for (i in 0 until n) {
            val t = i / n.toFloat()
            val q = e(mix(x0, x1, t), mix(y0, y1, t) + (if (i == 0) 0f else d.bell() * rough))
            pts += q[0]; pts += q[1]
        }
    }
    val tip = h / w * .46f
    edge(tip * .9f, .02f, 1 - tip, .0f, 13, .014f); edge(1 - tip, .0f, 1f, .5f, 3, .01f)
    edge(1f, .5f, 1 - tip, 1f, 3, .01f); edge(1 - tip, 1f, tip * .9f, .98f, 13, .014f)
    edge(tip * .9f, .98f, 0f, .5f, 3, .01f); edge(0f, .5f, tip * .9f, .02f, 3, .01f)
    val face = poly(*pts.toFloatArray())
    val thick = h * .085f
    soft(Path(face).apply { offset(-h * .05f, h * .16f) }, m.shadow.alpha(.52f), h * .10f)
    // Sawn underside, then the lit face over it.
    val under = Path(face).apply { offset(-thick * .22f, thick) }
    relief(under, h * .03f, Stuff({ px0, y0 -> hex(0xFF6B4220).shade(.65f + .4f * noise(px0 * .3f, y0 * .1f, seed)) }))
    val g = Grain(seed, h * .155f, floatArrayOf(x + w * d.r(.66f, .86f), y + h * d.r(.62f, .78f) - w * .76f * slope))
    // Rotate grain with the board by shearing its coordinates.
    relief(face, h * .055f, Stuff(
        { px0, py0 ->
            val v = py0 + (px0 - x) * slope
            val worn = fbm(px0 * .012f, v * .02f, 3, seed + 7)
            blend(hex(0xFFA9662C), hex(0xFFF3BE78), g.tone(px0, v) * .92f + (worn - .5f) * .35f + .08f)
        },
        { px0, py0 -> g.tone(px0, py0 + (px0 - x) * slope) * h * .020f }, gloss = .10f, tight = 12f, wrap = .35f,
    ))
    // Drying cracks from the ends.
    for (s in 0..3) {
        val left = s % 2 == 0
        val p = e(if (left) tip * (.62f + .3f * (s / 2)) else 1 - tip * (.62f + .3f * (s / 2)), d.r(.30f, .70f))
        val len = w * d.r(.05f, .12f) * (if (left) 1 else -1)
        line(Path().apply { moveTo(p[0], p[1]); quadTo(p[0] + len * .5f, p[1] - len * .5f * slope + d.bell() * 2, p[0] + len, p[1] - len * slope) }, hex(0xFF4A2A10).alpha(.55f), h * .012f)
    }
    // Nails, sunk above and below the post.
    for (py0 in floatArrayOf(.13f, .87f)) {
        val p = e(.50f, py0)
        dot(p[0] - .6f, p[1] + 1f, h * .034f, hex(0xFF3A2210).alpha(.7f))
        relief(Path().apply { addCircle(p[0], p[1], h * .027f, Path.Direction.CW) }, h * .03f, Stuff(hex(0xFFA9A59B), gloss = .9f, tight = 10f))
        line(p[0] - h * .014f, p[1] - h * .008f, p[0] + h * .014f, p[1] + h * .008f, hex(0xFF2A241E).alpha(.8f), h * .008f)
    }
    // The painted roundel that carries the number.
    val c = e((coin - x) / w, .5f)
    val disc = Path().apply { addCircle(c[0], c[1], coinR, Path.Direction.CW) }
    soft(Path(disc).apply { offset(-1f, 2f) }, hex(0xFF4A2508).alpha(.55f), coinR * .12f)
    relief(disc, coinR * .16f, Stuff({ px0, py0 -> hex(0xFFE9A02B).shade(.88f + .20f * g.tone(px0, py0 + (px0 - x) * slope)) }, { px0, py0 -> g.tone(px0, py0 + (px0 - x) * slope) * h * .008f }, gloss = .18f))
    line(disc, hex(0xFF8E520E).alpha(.75f), coinR * .06f)
}

/** The Apply plank, Button 06: a stained arrow with two brass screws. Fills the painter's bounds. */
internal fun Painter.plank(tint: Int, light: Int) {
    val m = mood
    val b = h * .90f
    val tip = b * .46f
    val face = Path().apply {
        moveTo(1.5f, b * .20f); quadTo(2f, b * .06f, b * .16f, 1.5f)
        lineTo(w * .4f, 2.4f); lineTo(w - tip, 1.5f)
        quadTo(w - tip * .84f, 2f, w - tip * .74f, b * .13f)
        lineTo(w - 2.5f, b * .47f); quadTo(w - 1f, b * .5f, w - 2.5f, b * .53f)
        lineTo(w - tip * .74f, b * .87f); quadTo(w - tip * .84f, b - 2f, w - tip, b - 1.5f)
        lineTo(w * .55f, b - 2.6f); lineTo(b * .16f, b - 1.5f)
        quadTo(2f, b * .94f, 1.5f, b * .80f); close()
    }
    soft(Path(face).apply { offset(0f, h * .06f) }, m.shadow.alpha(.55f), h * .035f)
    relief(Path(face).apply { offset(0f, h * .055f) }, h * .02f, Stuff(tint.shade(.42f)))
    val g = Grain(17, b * .13f, floatArrayOf(w * .80f, b * .74f))
    relief(face, b * .07f, wood(light, tint, g, b * .014f, .16f))
    line(Path().apply { moveTo(b * .18f, 3.2f); lineTo(w - tip, 3.2f) }, hex(0xFFFFFFFF).alpha(.30f), 1.4f)
    for (y in floatArrayOf(.25f, .75f)) {
        val s = Path().apply { addCircle(b * .30f, b * y, b * .062f, Path.Direction.CW) }
        dot(b * .30f - .5f, b * y + 1.2f, b * .076f, hex(0xFF1E1206).alpha(.55f))
        relief(s, b * .05f, Stuff(hex(0xFFE4B25A), gloss = .9f, tight = 12f))
        line(b * .30f - b * .034f, b * y - b * .022f, b * .30f + b * .034f, b * y + b * .022f, hex(0xFF5A3A10), b * .016f)
    }
}

/** A cancelled travel stamp: perforated paper, printed frame and postmark. Lettering is native. */
internal fun Painter.stamp(cx: Float, cy: Float, size: Float, spin: Float) = at(cx, cy, spin, size / 100f) {
    val m = mood
    val outline = m.night && !m.alpine
    val ink = if (m.alpine) (if (m.night) hex(0xFF3B4A30) else hex(0xFF63702C)) else if (m.night) hex(0xFFFF7F5F) else hex(0xFFB9481F)
    val hw = 50f; val hh = 48f; val n = 9
    val edge = Path().apply {
        // Perforations bite inward along each side.
        moveTo(-hw, -hh)
        val sx = 2 * hw / n; val sy = 2 * hh / n
        for (i in 0 until n) { rLineTo(sx * .22f, 0f); rCubicTo(sx * .04f, sx * .46f, sx * .52f, sx * .46f, sx * .56f, 0f); rLineTo(sx * .22f, 0f) }
        for (i in 0 until n) { rLineTo(0f, sy * .22f); rCubicTo(-sy * .46f, sy * .04f, -sy * .46f, sy * .52f, 0f, sy * .56f); rLineTo(0f, sy * .22f) }
        for (i in 0 until n) { rLineTo(-sx * .22f, 0f); rCubicTo(-sx * .04f, -sx * .46f, -sx * .52f, -sx * .46f, -sx * .56f, 0f); rLineTo(-sx * .22f, 0f) }
        for (i in 0 until n) { rLineTo(0f, -sy * .22f); rCubicTo(sy * .46f, -sy * .04f, sy * .46f, -sy * .52f, 0f, -sy * .56f); rLineTo(0f, -sy * .22f) }
        close()
    }
    if (outline) line(edge, ink, 2.4f) else {
        soft(Path(edge).apply { offset(-1f, 3f) }, m.shadow.alpha(.32f), 4f)
        val paper = if (m.night) hex(0xFFE4DABC) else hex(0xFFFBF0D6)
        fill(edge, paper)
        clip(edge) { pixelsAt(-hw, -hh, hw, hh, 1.6f) { x, y -> hex(0xFF7A5A2A).alpha(.16f * smooth(.48f, .8f, fbm(x * .09f, y * .09f, 4, 3))) } }
        line(edge, ink.alpha(.75f), 1.6f)
    }
    val frame = Path().apply { addRect(-hw + 10, -hh + 10, hw - 10, hh - 10, Path.Direction.CW) }
    line(frame, ink.alpha(.9f), 1.7f)
    if (m.alpine) {
        fill(poly(-38f, 37f, -22f, 20f, -14f, 27f, 2f, 9f, 16f, 25f, 22f, 19f, 38f, 37f), ink.alpha(.88f))
        fill(poly(2f, 9f, 9f, 17f, 4f, 21f, 0f, 17f, -5f, 21f, -6f, 18f), hex(0xFFF8EBCB))
    } else if (outline) brand(0f, 0f, 48f, ink) else {
        for (i in 0..2) line(Path().apply { moveTo(-38f, 24f + i * 5); for (q in 0..3) rQuadTo(4.75f, -5f, 9.5f, 0f).also { rQuadTo(4.75f, 5f, 9.5f, 0f) } }, ink.alpha(.8f), 1.6f)
    }
    // Postmark.
    for (i in 0..3) line(Path().apply {
        moveTo(hw - 2, -24f + i * 11)
        cubicTo(hw + 16, -36f + i * 11, hw + 24, -12f + i * 11, hw + 40, -24f + i * 11)
        cubicTo(hw + 52, -32f + i * 11, hw + 58, -18f + i * 11, hw + 70, -26f + i * 11)
    }, (if (m.night && m.alpine) hex(0xFFE9DDBE) else ink).alpha(.78f), 2.1f)
}
