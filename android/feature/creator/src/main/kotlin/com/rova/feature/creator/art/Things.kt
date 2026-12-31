package com.rova.feature.creator.art

import android.graphics.LinearGradient
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.RectF
import android.graphics.Shader
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.sin
import kotlin.math.sqrt

// Travel accessories. Each is drawn on its own board, placed by the point it rests on, and sized
// by [size], its overall width in the caller's units.

private fun oval(cx: Float, cy: Float, rx: Float, ry: Float) = Path().apply { addOval(RectF(cx - rx, cy - ry, cx + rx, cy + ry), Path.Direction.CW) }

private fun leather(color: Int = hex(0xFF9A5A2C)) = Stuff(
    albedo = { x, y -> color.shade(.78f + .40f * fbm(x * .05f, y * .05f, 4, 6)) },
    bump = { x, y -> fbm(x * .22f, y * .22f, 3, 2) * 1.8f }, gloss = .30f, tight = 14f, wrap = .25f,
)
private fun brass(color: Int = hex(0xFFD9A441)) = Stuff(
    albedo = { x, y -> color.shade(.82f + .30f * fbm(x * .04f, y * .04f, 3, 8)) },
    bump = { x, y -> noise(x * .5f, y * .5f) * .25f }, gloss = .95f, tight = 18f, wrap = .1f,
)

/** A strap: a constant-width band along a curve, with stitched edges. */
private fun Painter.strap(c: Curve, width: Float, color: Int = hex(0xFF9A5A2C), t0: Float = 0f, t1: Float = 1f) {
    val n = 18
    val a = FloatArray(n * 2 + 2); val b = FloatArray(n * 2 + 2)
    val s1 = Path(); val s2 = Path()
    for (i in 0..n) {
        val t = mix(t0, t1, i / n.toFloat())
        val dx = c.x(clamp01(t + .01f)) - c.x(clamp01(t - .01f)); val dy = c.y(clamp01(t + .01f)) - c.y(clamp01(t - .01f))
        val l = max(1e-3f, sqrt(dx * dx + dy * dy))
        val ox = -dy / l * width / 2; val oy = dx / l * width / 2
        a[i * 2] = c.x(t) + ox; a[i * 2 + 1] = c.y(t) + oy
        b[(n - i) * 2] = c.x(t) - ox; b[(n - i) * 2 + 1] = c.y(t) - oy
        if (i == 0) { s1.moveTo(c.x(t) + ox * .66f, c.y(t) + oy * .66f); s2.moveTo(c.x(t) - ox * .66f, c.y(t) - oy * .66f) }
        else { s1.lineTo(c.x(t) + ox * .66f, c.y(t) + oy * .66f); s2.lineTo(c.x(t) - ox * .66f, c.y(t) - oy * .66f) }
    }
    val band = Path().apply { through(a); through(b, join = true); close() }
    soft(Path(band).apply { offset(-2.5f, 4f) }, mood.shadow.alpha(.50f), 4f)
    relief(band, width * .34f, leather(color))
    val thread = lit(hex(0xFFE9C48C), .8f).alpha(.75f)
    line(s1, thread, width * .055f, dash = floatArrayOf(width * .22f, width * .16f))
    line(s2, thread, width * .055f, dash = floatArrayOf(width * .22f, width * .16f))
}

private fun Painter.buckle(x: Float, y: Float, w: Float, h: Float, angle: Float) = at(x, y, angle) {
    val ring = Path().apply {
        addRoundRect(RectF(-w / 2, -h / 2, w / 2, h / 2), 5f, 5f, Path.Direction.CW)
        addRoundRect(RectF(-w / 2 + 5, -h / 2 + 5, w / 2 - 5, h / 2 - 5), 3f, 3f, Path.Direction.CCW)
    }
    soft(Path(ring).apply { offset(-1.5f, 3f) }, mood.shadow.alpha(.6f), 2f)
    relief(ring, 3f, brass(hex(0xFFC9A05A)))
    line(0f, -h * .40f, 0f, h * .30f, lit(hex(0xFFE8C987), 1f), 3f)
}

/** A waxed-canvas rucksack. Board 420 x 420, resting at (240, 412). */
internal fun Painter.backpack(x: Float, base: Float, size: Float, blanket: Boolean = true) = at(x, base, scale = size / 420f) { at(-262f, -414f) {
    val m = mood
    val canvasColor = if (m.night) hex(0xFF7F8155) else hex(0xFF7C8048)
    fun cloth(dark: Float = 1f) = Stuff(
        albedo = { x, y ->
            val weave = noise(x * 1.1f, y * .35f, 1) * .5f + noise(x * .35f, y * 1.1f, 2) * .5f
            canvasColor.shade((.76f + .30f * fbm(x * .012f, y * .012f, 4, 5) + (weave - .5f) * .26f) * dark)
        },
        bump = { x, y -> fbm(x * .020f + y * .006f, y * .011f, 4, 9) * 22f + noise(x * .8f, y * .8f, 3) * .7f }, wrap = .35f,
    )
    contact(250f, 412f, 205f, 15f, .62f)
    strap(Curve(140f, 78f, 88f, 108f, 60f, 180f, 62f, 262f, 92f, 330f), 26f)
    strap(Curve(92f, 318f, 48f, 342f, 34f, 366f, 60f, 392f, 104f, 424f), 21f, hex(0xFF7D4522))
    val body = Path().apply {
        moveTo(128f, 96f)
        cubicTo(106f, 170f, 94f, 280f, 98f, 356f)
        cubicTo(102f, 398f, 128f, 412f, 180f, 414f)
        lineTo(410f, 412f)
        cubicTo(452f, 408f, 470f, 380f, 468f, 320f)
        cubicTo(466f, 240f, 456f, 160f, 432f, 100f)
        cubicTo(360f, 56f, 200f, 56f, 128f, 96f)
        close()
    }
    relief(body, 74f, cloth())
    // Side gusset and seams.
    line(Path().apply { moveTo(176f, 140f); cubicTo(158f, 220f, 156f, 320f, 170f, 406f) }, m.shadow.alpha(.42f), 5f)
    line(Path().apply { moveTo(181f, 140f); cubicTo(164f, 220f, 162f, 320f, 176f, 406f) }, lit(hex(0xFFB9B47A), 1f).alpha(.45f), 1.8f, dash = floatArrayOf(6f, 5f))
    val side = spline(108f, 262f, 134f, 254f, 166f, 266f, 166f, 306f, 140f, 316f, 106f, 306f, closed = true)
    soft(Path(side).apply { offset(-2f, 6f) }, m.shadow.alpha(.5f), 6f)
    relief(side, 12f, leather(hex(0xFF84492A)))
    buckle(124f, 294f, 14f, 24f, 4f)
    // Front pocket.
    val pocket = Path().apply { moveTo(236f, 236f); lineTo(420f, 228f); cubicTo(438f, 290f, 440f, 350f, 432f, 402f); lineTo(244f, 408f); cubicTo(232f, 350f, 230f, 290f, 236f, 236f); close() }
    soft(Path(pocket).apply { offset(-4f, 5f) }, m.shadow.alpha(.50f), 8f)
    relief(pocket, 34f, cloth(1.04f))
    // Rolled lid.
    val flap = Path().apply {
        moveTo(122f, 74f)
        cubicTo(134f, 42f, 200f, 32f, 256f, 48f)
        cubicTo(296f, 30f, 366f, 34f, 402f, 70f)
        cubicTo(430f, 98f, 446f, 134f, 440f, 162f)
        cubicTo(420f, 170f, 396f, 158f, 372f, 166f)
        cubicTo(330f, 186f, 262f, 188f, 226f, 176f)
        cubicTo(186f, 158f, 160f, 112f, 122f, 74f)
        close()
    }
    soft(Path(flap).apply { offset(-4f, 13f) }, m.shadow.alpha(.60f), 11f)
    relief(flap, 46f, cloth(1.08f))
    line(Path().apply { moveTo(136f, 82f); cubicTo(170f, 120f, 194f, 154f, 230f, 166f); cubicTo(266f, 178f, 328f, 176f, 370f, 157f); cubicTo(396f, 149f, 416f, 160f, 432f, 154f) }, lit(hex(0xFFA66A3A), .9f), 4.5f)
    line(Path().apply { moveTo(140f, 80f); cubicTo(174f, 114f, 198f, 146f, 234f, 158f); cubicTo(268f, 169f, 326f, 167f, 368f, 149f); cubicTo(394f, 142f, 414f, 151f, 430f, 146f) }, lit(hex(0xFFD8C78A), .9f).alpha(.7f), 1.7f, dash = floatArrayOf(6f, 5f))
    strap(Curve(222f, 48f, 250f, 22f, 284f, 24f, 300f, 44f), 12f, hex(0xFF7D4522))
    strap(Curve(278f, 118f, 292f, 170f, 306f, 228f, 316f, 282f), 27f)
    strap(Curve(396f, 108f, 408f, 150f, 424f, 200f, 438f, 252f), 25f)
    buckle(302f, 206f, 38f, 32f, -13f); buckle(424f, 194f, 35f, 30f, -16f)
    for (p in arrayOf(floatArrayOf(281f, 130f), floatArrayOf(312f, 262f), floatArrayOf(399f, 118f), floatArrayOf(434f, 236f))) relief(oval(p[0], p[1], 4.4f, 4.4f), 4f, brass())
    brand(346f, 118f, 38f, lit(hex(0xFFC98A4A), .95f), -4f)
    if (blanket) bedroll()
} }

private fun Painter.bedroll() {
    val m = mood
    val roll = Path().apply {
        moveTo(206f, 298f)
        cubicTo(290f, 282f, 400f, 268f, 474f, 264f)
        cubicTo(512f, 262f, 530f, 290f, 528f, 322f)
        cubicTo(526f, 352f, 510f, 366f, 488f, 372f)
        cubicTo(410f, 398f, 310f, 428f, 232f, 444f)
        close()
    }
    soft(Path(roll).apply { offset(-4f, -8f) }, m.shadow.alpha(.55f), 10f)
    contact(350f, 414f, 170f, 15f, .5f)
    val wool = Tex { x, y ->
        // Woven geometric bands that follow the cylinder.
        val along = x + (y - 340f) * .16f
        val v = (y - (300f - (x - 206f) * .13f)) / 128f
        val knit = .86f + .22f * noise(x * .55f, y * .55f, 2)
        var c = hex(0xFFE9D6AC)
        val band = ((along - 190f) / 48f)
        val cell = band - kotlin.math.floor(band)
        val zig = abs(((v * 6f) % 1f + 1f) % 1f - .5f) * .5f
        c = when {
            abs(cell - .30f - zig * .35f) < .055f -> hex(0xFFB9552E)
            abs(cell - .55f + zig * .35f) < .05f -> hex(0xFF68763A)
            abs(cell - .84f) < .035f -> hex(0xFFD49A4A)
            else -> c
        }
        c.shade(knit)
    }
    relief(roll, 66f, Stuff(wool, { x, y -> (sin(x * .85f) * .5f + sin(y * .95f) * .5f) * 1.0f + fbm(x * .06f, y * .06f, 3, 3) * 6f }, wrap = .4f))
    // The spiral end.
    val end = oval(215f, 371f, 51f, 74f)
    relief(end, 14f, Stuff({ x, y ->
        val dx = (x - 215f) / 51f; val dy = (y - 371f) / 74f
        val r = sqrt(dx * dx + dy * dy); val a = atan2(dy, dx) / (2 * PI_F)
        val s = r * 4.6f - a; val f = s - kotlin.math.floor(s)
        hex(0xFFE3CD9E).shade((if (f < .30f) .40f + f else .84f + .20f * noise(x * .6f, y * .6f)))
    }, { x, y ->
        val dx = (x - 215f) / 51f; val dy = (y - 371f) / 74f
        val s = sqrt(dx * dx + dy * dy) * 4.6f - atan2(dy, dx) / (2 * PI_F)
        abs(sin(s * PI_F)) * 5.5f + noise(x * .6f, y * .6f) * 1.4f
    }, wrap = .35f))
    val fringe = Dice(4)
    repeat(26) { val a = fringe.r(.2f, PI_F * 1.1f); blade(215f + cos(a) * 50, 371f + sin(a) * 73, a + fringe.bell() * .4f, 9f, 2f, 2.2f, lit(hex(0xFFE9D6AC), .8f)) }
    strap(Curve(316f, 281f, 344f, 292f, 358f, 330f, 358f, 368f, 348f, 412f), 27f)
    strap(Curve(446f, 266f, 474f, 276f, 488f, 306f, 490f, 338f, 482f, 374f), 25f)
}

/** An enamel camp mug. Board 170 x 150, resting at (70, 146). */
internal fun Painter.mug(x: Float, base: Float, size: Float, steam: Boolean = false) = at(x, base, scale = size / 170f) { at(-74f, -146f) {
    val m = mood
    contact(76f, 142f, 66f, 10f, .6f)
    val handle = Path().apply {
        moveTo(128f, 38f); cubicTo(172f, 24f, 172f, 116f, 122f, 112f); lineTo(122f, 98f); cubicTo(152f, 100f, 152f, 46f, 127f, 54f); close()
    }
    relief(handle, 6f, Stuff(hex(0xFFF0E6CF), gloss = .5f))
    val body = Path().apply {
        moveTo(8f, 18f); cubicTo(10f, 60f, 13f, 100f, 18f, 132f); cubicTo(28f, 150f, 116f, 150f, 126f, 132f); cubicTo(131f, 100f, 135f, 60f, 136f, 18f); close()
    }
    relief(body, 44f, Stuff({ x, y ->
        val chip = smooth(.74f, .80f, fbm(x * .06f, y * .06f, 4, 12))
        blend(hex(0xFFF4EBD6).shade(.94f + noise(x * .7f, y * .7f) * .10f), hex(0xFF8C8474), chip * .45f)
    }, { x, y -> fbm(x * .05f, y * .05f, 2) * 1.5f }, gloss = .55f, tight = 26f))
    fill(oval(72f, 18f, 64f, 14f), LinearGradient(0f, 6f, 0f, 32f, lit(hex(0xFF6E675C), .4f), lit(hex(0xFFE9DFC8), .9f), Shader.TileMode.CLAMP))
    fill(oval(72f, 22f, 55f, 9.5f), LinearGradient(20f, 0f, 124f, 0f, hex(0xFF26150C), hex(0xFF5C3A20), Shader.TileMode.CLAMP))
    line(oval(72f, 18f, 64f, 14f), hex(0xFF23292A), 5f)
    line(Path().apply { addArc(RectF(8f, 4f, 136f, 32f), 300f, 80f) }, lit(hex(0xFFB4BFBF), 1f).alpha(.8f), 1.6f)
    // Printed ridge.
    val green = lit(hex(0xFF43683A), .85f)
    fill(poly(34f, 104f, 52f, 78f, 60f, 86f, 74f, 60f, 90f, 84f, 96f, 78f, 112f, 104f), green)
    fill(poly(74f, 60f, 83f, 74f, 77f, 78f, 73f, 72f, 67f, 77f, 66f, 74f), lit(hex(0xFFF7F1E2), .9f))
    if (steam) for (i in 0..2) {
        val sx = 46f + i * 26
        soft(spline(sx, 8f, sx + 13, -22f, sx - 9, -50f, sx + 9, -86f, sx + 14, -84f, sx - 1, -50f, sx + 21, -22f, sx + 8, 8f, closed = true), hex(0xFFE8F0F2).alpha(if (m.night) .30f else .5f), 6f)
    }
} }

/** A brass pocket compass with its lid up. Board 200 x 200, resting at (112, 188). */
internal fun Painter.compass(x: Float, base: Float, size: Float) = at(x, base, scale = size / 190f) { at(-112f, -190f) {
    contact(112f, 182f, 82f, 12f, .62f)
    contact(56f, 116f, 40f, 10f, .3f)
    // Lid, spun metal inside.
    at(62f, 66f, -12f) {
        relief(oval(0f, 0f, 58f, 58f), 9f, brass(hex(0xFFC08A34)))
        relief(oval(1f, 1f, 47f, 47f), 4f, Stuff({ x, y ->
            val a = atan2(y - 1, x - 1)
            val spun = .5f + .5f * sin(a * 2 + 1.1f) * .75f + (noise(a * 14f, 0f, 3) - .5f) * .35f
            blend(hex(0xFF9A6A1E), hex(0xFFFFE39A), spun)
        }, gloss = .35f))
        line(oval(1f, 1f, 47f, 47f), hex(0xFF6E4712).alpha(.7f), 2f)
    }
    relief(Path().apply { addRoundRect(RectF(76f, 100f, 100f, 120f), 5f, 5f, Path.Direction.CW) }, 6f, brass(hex(0xFFB07E30)))
    // Case: a short drum in perspective.
    val drum = Path().apply { moveTo(36f, 146f); cubicTo(36f, 98f, 188f, 98f, 188f, 146f); lineTo(188f, 162f); cubicTo(186f, 204f, 38f, 204f, 36f, 162f); close() }
    relief(drum, 16f, brass())
    line(Path().apply { moveTo(38f, 158f); cubicTo(44f, 196f, 180f, 196f, 186f, 158f) }, hex(0xFF6E4712).alpha(.55f), 2.4f)
    relief(oval(112f, 144f, 73f, 36f), 5f, brass(hex(0xFFE8BC5E)))
    val face = oval(112f, 144f, 61f, 28.5f)
    fill(face, RadialGradient(126f, 134f, 72f, lit(hex(0xFFFFFBEB), .95f), lit(hex(0xFFC9C4AC), .75f), Shader.TileMode.CLAMP))
    at(112f, 144f) {
        canvas.scale(1f, .467f)
        for (i in 0 until 36) {
            val a = i * PI_F / 18; val r0 = if (i % 9 == 0) 44f else if (i % 3 == 0) 49f else 53f
            line(cos(a) * r0, sin(a) * r0, cos(a) * 57f, sin(a) * 57f, hex(0xFF3B4A52).alpha(.85f), 1.5f)
        }
        for (i in 0..7) at(0f, 0f, i * 45f + 14) {
            val l = if (i % 2 == 0) 38f else 24f
            fill(poly(0f, -l, 6f, -6f, 0f, 0f), hex(0xFF52707C)); fill(poly(0f, -l, -6f, -6f, 0f, 0f), hex(0xFFA9BDC2))
        }
        at(0f, 0f, 32f) {
            soft(poly(3f, -46f, 10f, 4f, 3f, 48f, -4f, 4f), hex(0xFF000000).alpha(.35f), 3f)
            fill(poly(0f, -48f, 6f, 0f, -6f, 0f), hex(0xFFC8321E)); fill(poly(0f, 48f, 6f, 0f, -6f, 0f), hex(0xFF2B3338))
            dot(0f, 0f, 5f, hex(0xFFE6B955))
        }
    }
    // Glass.
    fill(spline(62f, 136f, 86f, 122f, 122f, 118f, 92f, 132f, closed = true), hex(0xFFFFFFFF).alpha(if (mood.night) .16f else .42f))
    val ring = Path().apply { addCircle(190f, 172f, 12f, Path.Direction.CW); addCircle(190f, 172f, 7f, Path.Direction.CCW) }
    relief(ring, 3f, brass())
} }

/** An unfolded walking map: creased panels with contours, water and a route. Board 330 x 190. */
internal fun Painter.map(x: Float, base: Float, size: Float, seed: Int = 3) = at(x, base, scale = size / 320f) { at(-160f, -180f) {
    val m = mood
    // Four panels: x of the top and bottom edge, with alternating valley and mountain folds.
    val tx = floatArrayOf(6f, 74f, 150f, 214f); val ty = floatArrayOf(52f, 20f, 26f, 6f)
    val bx = floatArrayOf(128f, 188f, 246f, 314f); val by = floatArrayOf(182f, 132f, 146f, 112f)
    contact(190f, 134f, 118f, 16f, .5f)
    soft(poly(tx[0], ty[0] + 8, tx[3], ty[3] + 8, bx[3], by[3] + 10, bx[2], by[2] + 10, bx[0], by[0] + 8), m.shadow.alpha(.42f), 9f)
    for (i in 0..2) {
        val panel = poly(tx[i], ty[i], tx[i + 1], ty[i + 1], bx[i + 1], by[i + 1], bx[i], by[i])
        val tone = if (i % 2 == 0) .90f else 1.06f
        relief(panel, 2f, Stuff({ px0, y ->
            // Contours in the plane of the sheet, so they shear with the folds.
            val v = clamp01((y - mix(ty[i], ty[i + 1], .5f)) / (by[i] - ty[i]))
            val u = px0 - v * 110f
            val e = fbm(u * .013f + 2, v * 1.9f, 4, seed)
            var c = blend(hex(0xFFF3E8C8), hex(0xFFC9D09A), smooth(.46f, .62f, e))
            c = blend(c, hex(0xFFE2C795), smooth(.62f, .74f, e))
            c = blend(c, hex(0xFF8CC3CC), smooth(.40f, .37f, e))
            val iso = e * 26f; val f = abs(iso - kotlin.math.floor(iso) - .5f)
            if (e > .40f && f < .07f) c = c.shade(.80f)
            c.shade(tone * (.95f + noise(px0 * .9f, y * .9f) * .08f))
        }, { px0, y -> fbm(px0 * .03f, y * .03f, 3) * 5f }, wrap = .5f), occlude = .1f)
        line(tx[i + 1], ty[i + 1], bx[i + 1], by[i + 1], if (i % 2 == 0) hex(0xFFFFFFFF).alpha(.5f) else m.shadow.alpha(.34f), 2f)
    }
    val route = Path().apply { moveTo(76f, 60f); cubicTo(110f, 48f, 120f, 86f, 158f, 70f); cubicTo(196f, 54f, 206f, 104f, 262f, 96f) }
    line(route, lit(hex(0xFFC2452C), .9f), 3.2f, dash = floatArrayOf(9f, 7f))
    dot(76f, 60f, 4.5f, lit(hex(0xFFC2452C), .9f))
    relief(oval(262f, 92f, 6.5f, 6.5f), 6f, Stuff(hex(0xFFC2452C), gloss = .5f))
    line(poly(tx[0], ty[0], tx[1], ty[1], tx[2], ty[2], tx[3], ty[3], bx[3], by[3], bx[2], by[2], bx[1], by[1], bx[0], by[0]), lit(hex(0xFFFFFAEA), 1f), 3.4f)
} }

/** Everything about the lantern except its light, which is a separate element. Board 170 x 300. */
internal fun Painter.lantern(x: Float, base: Float, size: Float, lightOn: Boolean = false, grounded: Boolean = true) = at(x, base, scale = size / 170f) { at(-85f, -292f) {
    val iron = Stuff({ x, y -> blend(hex(0xFF50443A), hex(0xFF8A6B4A), smooth(.45f, .75f, fbm(x * .05f, y * .05f, 4, 3))) }, { x, y -> noise(x * .4f, y * .4f) * .8f }, gloss = .55f, tight = 16f)
    if (grounded) contact(85f, 288f, 74f, 11f, .65f)
    line(Path().apply { moveTo(38f, 74f); cubicTo(20f, -14f, 150f, -14f, 132f, 74f) }, hex(0xFF2A211C), 5f)
    line(Path().apply { moveTo(40f, 70f); cubicTo(26f, -8f, 144f, -10f, 130f, 66f) }, lit(hex(0xFFA08664), 1f).alpha(.55f), 1.6f)
    val glass = Path().apply { moveTo(58f, 122f); cubicTo(30f, 150f, 30f, 204f, 54f, 232f); lineTo(116f, 232f); cubicTo(140f, 204f, 140f, 150f, 112f, 122f); close() }
    fill(glass, LinearGradient(34f, 0f, 136f, 0f, intArrayOf(hex(0x66C8D4CE), hex(0x33E8EFE6), hex(0x77FFFFFF), hex(0x44B9C7C2)), null, Shader.TileMode.CLAMP))
    if (lightOn) flame()
    line(85f, 232f, 85f, 206f, hex(0xFF3A2C20), 7f)
    line(Path().apply { moveTo(48f, 142f); cubicTo(44f, 170f, 46f, 200f, 56f, 222f) }, hex(0xFFFFFFFF).alpha(.55f), 4f)
    line(glass, hex(0xFFDDE6E0).alpha(.45f), 2f)
    // Guard wires.
    for (w in arrayOf(floatArrayOf(40f, 160f, 128f, 206f), floatArrayOf(130f, 160f, 42f, 206f))) {
        line(Path().apply { moveTo(w[0], w[1]); quadTo(85f, 196f, w[2], w[3]) }, hex(0xFF3A2E25), 2.6f)
    }
    // Side tubes.
    for (s in intArrayOf(-1, 1)) {
        val tube = Path().apply {
            moveTo(85f + s * 44, 92f); cubicTo(85f + s * 72, 96f, 85f + s * 74, 130f, 85f + s * 72, 176f)
            cubicTo(85f + s * 72, 214f, 85f + s * 68, 240f, 85f + s * 52, 250f)
        }
        line(tube, hex(0xFF1F1713), 13f); line(tube, lit(hex(0xFF7D654C), .7f), 9f)
        canvas.save(); canvas.translate(1.8f, -1f); line(tube, lit(hex(0xFFD3B386), 1f).alpha(.65f), 2.2f); canvas.restore()
    }
    fun ring(cx0: Float, cx1: Float, y0: Float, y1: Float, r: Float) =
        relief(Path().apply { addRoundRect(RectF(cx0, y0, cx1, y1), r, r, Path.Direction.CW) }, r * 1.4f, iron)
    ring(52f, 118f, 110f, 126f, 6f)
    relief(poly(58f, 112f, 64f, 78f, 106f, 78f, 112f, 112f), 16f, iron)
    ring(50f, 120f, 68f, 82f, 6f)
    relief(poly(66f, 70f, 72f, 40f, 98f, 40f, 104f, 70f), 12f, iron)
    relief(spline(44f, 42f, 60f, 26f, 85f, 20f, 110f, 26f, 126f, 42f, 85f, 48f, closed = true), 9f, iron)
    ring(46f, 124f, 228f, 244f, 7f)
    relief(Path().apply { moveTo(40f, 242f); lineTo(130f, 242f); cubicTo(142f, 256f, 150f, 270f, 152f, 284f); cubicTo(130f, 298f, 40f, 298f, 18f, 284f); cubicTo(20f, 270f, 28f, 256f, 40f, 242f); close() }, 20f, iron)
    line(Path().apply { moveTo(26f, 270f); cubicTo(60f, 282f, 110f, 282f, 144f, 270f) }, hex(0xFF1B1410).alpha(.7f), 3f)
} }

/** The light alone, on the lantern's own board, so it can fade in and out over the unlit body. */
internal fun Painter.lanternLight(x: Float, base: Float, size: Float) = at(x, base, scale = size / 170f) { at(-85f, -292f) { flame() } }

private fun Painter.flame() {
    val glass = Path().apply { moveTo(58f, 122f); cubicTo(30f, 150f, 30f, 204f, 54f, 232f); lineTo(116f, 232f); cubicTo(140f, 204f, 140f, 150f, 112f, 122f); close() }
    fill(glass, RadialGradient(85f, 192f, 74f, intArrayOf(hex(0xFFFFF3B8), hex(0xF2FFBE4A), hex(0xB3E07A18), hex(0x66A84A0C)), floatArrayOf(0f, .34f, .72f, 1f), Shader.TileMode.CLAMP))
    val f = Path().apply { moveTo(85f, 148f); cubicTo(102f, 172f, 106f, 192f, 98f, 206f); cubicTo(92f, 216f, 78f, 216f, 72f, 206f); cubicTo(64f, 192f, 72f, 172f, 85f, 148f); close() }
    soft(f, hex(0xFFFFE27A), 5f)
    fill(f, LinearGradient(0f, 148f, 0f, 214f, hex(0xFFFFD35A), hex(0xFFFFFDF0), Shader.TileMode.CLAMP))
}

private fun straw(cx: Float, cy: Float, squash: Float, pitch: Float, turn: Float) = Stuff({ x, y ->
    val dx = x - cx; val dy = (y - cy) / squash
    val r = sqrt(dx * dx + dy * dy) / pitch; val a = atan2(dy, dx)
    val f = r - kotlin.math.floor(r)
    val plait = noise(a * turn, kotlin.math.floor(r) * 3.7f, 4)
    blend(hex(0xFFC49352), hex(0xFFF6DDA6), clamp01(.18f + plait * .75f + f * .28f)).shade(if (f < .14f) .66f else 1f)
}, { x, y ->
    val dx = x - cx; val dy = (y - cy) / squash
    val r = sqrt(dx * dx + dy * dy) / pitch
    abs(sin(r * PI_F)) * pitch * .22f + noise(atan2(dy, dx) * turn, kotlin.math.floor(r) * 3.7f, 4) * pitch * .10f
}, wrap = .3f)

/** A plaited straw sunhat. Board 380 x 230, resting at (190, 222). */
internal fun Painter.sunhat(x: Float, base: Float, size: Float, tilt: Float = 7f) = at(x, base, tilt, size / 370f) { at(-190f, -216f) {
    val m = mood
    contact(190f, 206f, 172f, 14f, .6f)
    val brim = spline(6f, 124f, 28f, 74f, 100f, 58f, 200f, 64f, 300f, 88f, 366f, 140f, 374f, 186f, 330f, 214f, 236f, 222f, 130f, 206f, 46f, 172f, closed = true)
    soft(Path(brim).apply { offset(0f, 9f) }, m.shadow.alpha(.45f), 9f)
    relief(brim, 20f, straw(186f, 124f, .46f, 13f, 26f))
    val crown = Path().apply {
        moveTo(78f, 132f); cubicTo(82f, 66f, 104f, 14f, 156f, 6f); cubicTo(214f, 0f, 276f, 20f, 296f, 54f)
        cubicTo(308f, 90f, 304f, 128f, 296f, 160f); cubicTo(230f, 178f, 140f, 164f, 78f, 132f); close()
    }
    soft(Path(crown).apply { offset(-8f, 12f) }, m.shadow.alpha(.55f), 12f)
    relief(crown, 62f, straw(190f, 34f, .62f, 11f, 24f))
    val band = Path().apply {
        moveTo(77f, 134f); cubicTo(79f, 116f, 84f, 96f, 89f, 84f); cubicTo(150f, 116f, 236f, 130f, 305f, 116f)
        cubicTo(304f, 132f, 301f, 148f, 297f, 162f); cubicTo(230f, 180f, 138f, 166f, 77f, 134f); close()
    }
    relief(band, 13f, Stuff({ x, y -> (if (m.night) hex(0xFFC4532F) else hex(0xFFCB512C)).shade(.88f + .2f * noise(x * .06f, y * .9f, 2)) }, { x, y -> fbm(x * .012f, y * .07f, 3, 5) * 12f }, gloss = .12f, wrap = .4f))
} }

/** A palm-leaf tote. Board 390 x 480, resting at (200, 472). Flowers are the caller's to add. */
internal fun Painter.tote(x: Float, base: Float, size: Float, flowers: Boolean = true) = at(x, base, scale = size / 390f) { at(-196f, -474f) {
    val m = mood
    contact(196f, 468f, 158f, 15f, .62f)
    val rope = hex(0xFFB07843)
    fun handle(c: Curve, w: Float) {
        val p = Path(); for (i in 0..40) { val t = i / 40f; if (i == 0) p.moveTo(c.x(t), c.y(t)) else p.lineTo(c.x(t), c.y(t)) }
        canvas.save(); canvas.translate(-3f, 5f); line(p, m.shadow.alpha(.32f), w); canvas.restore()
        line(p, lit(rope, .22f, .3f), w); line(p, lit(rope, .62f), w * .76f)
        canvas.save(); canvas.translate(w * .14f, -w * .12f); line(p, lit(hex(0xFFE0AC70), 1f), w * .34f); line(p, lit(hex(0xFFFFE0AE), 1f).alpha(.7f), w * .10f, dash = floatArrayOf(w * .5f, w * .4f)); canvas.restore()
    }
    handle(Curve(108f, 196f, 122f, 96f, 164f, 34f, 206f, 24f, 236f, 70f, 238f, 190f), 21f)
    val inside = spline(12f, 262f, 90f, 214f, 220f, 184f, 330f, 166f, 382f, 180f, 330f, 214f, 180f, 252f, 60f, 288f, closed = true)
    fill(inside, LinearGradient(0f, 180f, 0f, 280f, lit(hex(0xFF6A4420), .35f), lit(hex(0xFF2E1B0B), .3f), Shader.TileMode.CLAMP))
    if (flowers) {
        val d = Dice(5)
        for (i in 0..6) leaf(70f + i * 34f, 262f - i * 7, -2.5f + i * .28f, 88f, 34f, .4f, .45f + d.bell() * .2f, d)
        hibiscus(214f, 190f, 54f, 4, 22f); hibiscus(112f, 206f, 72f, 2, -8f)
    }
    val body = Path().apply {
        moveTo(6f, 262f); cubicTo(18f, 292f, 40f, 296f, 62f, 288f)
        cubicTo(160f, 252f, 290f, 226f, 384f, 186f)
        cubicTo(376f, 290f, 356f, 390f, 334f, 442f)
        cubicTo(322f, 466f, 300f, 470f, 262f, 472f)
        lineTo(116f, 474f); cubicTo(84f, 472f, 66f, 456f, 56f, 428f)
        cubicTo(34f, 372f, 18f, 316f, 6f, 262f); close()
    }
    // Basket weave: offset pads, each one a small lit cushion.
    fun cell(x: Float, y: Float): Float { val v = (y + x * .22f) / 13f; val row = kotlin.math.floor(v); return (x + (y - 300) * (x - 196) * -.0006f) / 19f + (if (row.toInt() % 2 == 0) .5f else 0f) }
    relief(body, 78f, Stuff({ x, y ->
        val u = cell(x, y); val v = (y + x * .22f) / 13f
        val fu = u - kotlin.math.floor(u); val fv = v - kotlin.math.floor(v)
        val id = hash(kotlin.math.floor(u).toInt(), kotlin.math.floor(v).toInt(), 3)
        val gap = smooth(0f, .16f, fu) * smooth(1f, .84f, fu) * smooth(0f, .18f, fv) * smooth(1f, .82f, fv)
        blend(hex(0xFFD2A561), hex(0xFFF7DCA2), id).shade(.52f + .48f * gap)
    }, { x, y ->
        val u = cell(x, y); val v = (y + x * .22f) / 13f
        sin((u - kotlin.math.floor(u)) * PI_F) * sin((v - kotlin.math.floor(v)) * PI_F) * 5.2f + noise(x * .5f, y * .5f) * 1.0f
    }, wrap = .3f))
    val rim = Path().apply { moveTo(4f, 258f); cubicTo(18f, 286f, 40f, 290f, 60f, 282f); cubicTo(160f, 246f, 290f, 220f, 386f, 180f); lineTo(384f, 200f); cubicTo(290f, 242f, 160f, 266f, 64f, 302f); cubicTo(36f, 308f, 16f, 298f, 4f, 258f); close() }
    relief(rim, 8f, Stuff({ x, y -> hex(0xFFE6BF7E).shade(.72f + .34f * abs(sin((x - y * .8f) * .20f))) }, { x, y -> abs(sin((x - y * .8f) * .20f)) * 3.2f }, wrap = .3f))
    handle(Curve(214f, 300f, 198f, 190f, 196f, 100f, 232f, 44f, 274f, 60f, 306f, 130f, 326f, 262f), 23f)
    for (p in arrayOf(floatArrayOf(214f, 292f), floatArrayOf(326f, 256f))) {
        val tab = Path().apply { addRoundRect(RectF(p[0] - 16, p[1] - 26, p[0] + 16, p[1] + 28), 14f, 14f, Path.Direction.CW) }
        soft(Path(tab).apply { offset(-3f, 5f) }, m.shadow.alpha(.5f), 5f)
        relief(tab, 9f, leather()); relief(oval(p[0], p[1] + 14, 4.5f, 4.5f), 4f, brass())
    }
    brand(270f, 356f, 58f, hex(0xFF2A1A10).alpha(.92f), -9f)
} }

/** A compact film camera. Board 260 x 180, resting at (130, 172). */
internal fun Painter.camera(x: Float, base: Float, size: Float) = at(x, base, scale = size / 260f) { at(-130f, -172f) {
    val m = mood
    contact(130f, 168f, 116f, 11f, .62f)
    val strapPath = Path().apply { moveTo(20f, 62f); cubicTo(-34f, 84f, -30f, 170f, 40f, 172f); cubicTo(70f, 172f, 80f, 176f, 104f, 174f) }
    line(strapPath, lit(hex(0xFF4A2814), .5f), 11f); line(strapPath, lit(hex(0xFFB0703C), .9f), 5f)
    val metal = Stuff({ x, y -> hex(0xFFD9D5CB).shade(.92f + .12f * noise(x * .9f, y * .06f)) }, gloss = .7f, tight = 20f)
    relief(Path().apply { addRoundRect(RectF(94f, 14f, 168f, 54f), 10f, 10f, Path.Direction.CW) }, 10f, metal)
    relief(Path().apply { addRoundRect(RectF(12f, 40f, 248f, 92f), 14f, 14f, Path.Direction.CW) }, 14f, metal)
    relief(Path().apply { addRoundRect(RectF(12f, 66f, 248f, 168f), 16f, 16f, Path.Direction.CW) }, 16f, Stuff({ x, y -> hex(0xFF8A5230).shade(.72f + .5f * noise(x * .5f, y * .5f, 2)) }, { x, y -> cells(x * .22f, y * .22f, 4) * 2.4f }, gloss = .22f, tight = 10f))
    relief(Path().apply { addRoundRect(RectF(12f, 150f, 248f, 170f), 9f, 9f, Path.Direction.CW) }, 7f, metal)
    for (c in arrayOf(floatArrayOf(46f, 34f, 19f), floatArrayOf(208f, 34f, 16f), floatArrayOf(78f, 36f, 9f))) {
        val r = c[2]
        relief(Path().apply { addRoundRect(RectF(c[0] - r, c[1] - 11, c[0] + r, c[1] + 11), 5f, 5f, Path.Direction.CW) }, 6f, metal)
        for (i in -3..3) line(c[0] + i * r * .26f, c[1] - 7, c[0] + i * r * .26f, c[1] + 7, m.shadow.alpha(.35f), 1.2f)
    }
    fill(Path().apply { addRoundRect(RectF(112f, 24f, 150f, 44f), 4f, 4f, Path.Direction.CW) }, LinearGradient(112f, 24f, 150f, 44f, hex(0xFF1A2530), hex(0xFF6E94A8), Shader.TileMode.CLAMP))
    soft(oval(122f, 112f, 56f, 56f), m.shadow.alpha(.6f), 8f)
    relief(oval(130f, 106f, 54f, 54f), 10f, metal)
    relief(oval(130f, 106f, 45f, 45f), 8f, Stuff(hex(0xFF34302E), { x, y -> abs(sin(atan2(y - 106, x - 130) * 34f)) * 1.6f }, gloss = .5f))
    relief(oval(130f, 106f, 35f, 35f), 5f, Stuff(hex(0xFF22201F), gloss = .6f))
    fill(oval(130f, 106f, 29f, 29f), RadialGradient(122f, 114f, 34f, intArrayOf(hex(0xFF5B87A6), hex(0xFF223A5A), hex(0xFF0A0F18)), null, Shader.TileMode.CLAMP))
    fill(oval(130f, 106f, 14f, 14f), RadialGradient(128f, 108f, 15f, hex(0xFF1C1230), hex(0xFF050508), Shader.TileMode.CLAMP))
    fill(spline(112f, 98f, 122f, 84f, 140f, 82f, 126f, 92f, 118f, 104f, closed = true), hex(0xFFFFFFFF).alpha(.72f))
    dot(143f, 120f, 4f, hex(0xFFE6B4FF).alpha(.45f))
    relief(oval(222f, 78f, 6f, 6f), 5f, Stuff(hex(0xFFC83E28), gloss = .6f))
} }

/** A leather travel journal with a cord, page block and pen. Board 260 x 190, resting at (130, 180). */
internal fun Painter.journal(x: Float, base: Float, size: Float) = at(x, base, scale = size / 260f) { at(-130f, -178f) {
    val m = mood
    contact(132f, 170f, 122f, 13f, .6f)
    val cover = if (m.alpine) hex(0xFF7A5230) else hex(0xFFA9502F)
    relief(poly(8f, 96f, 168f, 128f, 172f, 178f, 12f, 142f), 4f, leather(cover.shade(.7f)))
    // Page edges.
    pixels0(poly(14f, 98f, 168f, 128f, 170f, 168f, 16f, 134f)) { px0, y -> lit(hex(0xFFF4E8CB), .8f).shade(.80f + .25f * noise(px0 * .05f, (y - px0 * .2f) * 1.1f, 2)) }
    pixels0(poly(168f, 128f, 246f, 66f, 248f, 104f, 170f, 168f)) { px0, y -> lit(hex(0xFFF4E8CB), 1f).shade(.80f + .25f * noise(px0 * .05f, (y + px0 * .78f) * 1.1f, 2)) }
    val top = Path().apply { moveTo(8f, 88f); lineTo(88f, 28f); quadTo(94f, 24f, 102f, 26f); lineTo(248f, 54f); quadTo(256f, 58f, 250f, 64f); lineTo(174f, 126f); quadTo(168f, 130f, 158f, 128f); lineTo(12f, 98f); quadTo(4f, 94f, 8f, 88f); close() }
    relief(top, 5f, leather(cover))
    line(poly(24f, 90f, 96f, 36f, 236f, 62f, 164f, 118f), lit(hex(0xFFE2B27A), .9f).alpha(.6f), 1.8f, dash = floatArrayOf(6f, 5f))
    at(132f, 76f, 0f) { canvas.skew(-.55f, .18f); canvas.scale(1f, .62f); brand(0f, 0f, 44f, lit(hex(0xFFE7B777), 1f).alpha(.85f)) }
    line(Path().apply { moveTo(190f, 43f); cubicTo(160f, 70f, 140f, 90f, 112f, 120f); lineTo(114f, 160f) }, hex(0xFF2E1A0E), 4f)
    line(Path().apply { moveTo(191f, 42f); cubicTo(161f, 69f, 141f, 89f, 113f, 119f) }, lit(hex(0xFFC08A58), 1f), 1.4f)
    // Pen.
    val pen = poly(56f, 94f, 60f, 87f, 196f, 100f, 206f, 105f, 195f, 108f)
    soft(Path(pen).apply { offset(-2f, 6f) }, m.shadow.alpha(.5f), 4f)
    relief(pen, 5f, Stuff(if (m.alpine) hex(0xFF2F4A3A) else hex(0xFF2B4B5E), gloss = .8f)); line(120f, 96f, 124f, 103f, lit(hex(0xFFE0B75A), 1f), 4f)
} }

private fun Painter.pixels0(path: Path, tex: Tex) = relief(path, 1f, Stuff(tex, wrap = 1f), depth = 0f, occlude = 0f)

/** A steel water bottle with a cord loop. Board 90 x 250, resting at (45, 244). */
internal fun Painter.bottle(x: Float, base: Float, size: Float) = at(x, base, scale = size / 90f) { at(-45f, -244f) {
    contact(45f, 240f, 42f, 8f, .6f)
    val paint = if (mood.alpine) hex(0xFF4F6B4A) else hex(0xFF3E8C8E)
    line(Path().apply { moveTo(34f, 22f); cubicTo(26f, -6f, 64f, -6f, 56f, 22f) }, lit(hex(0xFF7A4A28), .7f), 6f)
    relief(Path().apply { addRoundRect(RectF(26f, 18f, 64f, 46f), 7f, 7f, Path.Direction.CW) }, 14f, Stuff(hex(0xFFC9A06A), { x, _ -> abs(sin(x * .5f)) * 1.5f }, gloss = .3f))
    val body = Path().apply { moveTo(28f, 46f); lineTo(62f, 46f); cubicTo(64f, 62f, 84f, 66f, 84f, 92f); lineTo(84f, 228f); cubicTo(82f, 246f, 8f, 246f, 6f, 228f); lineTo(6f, 92f); cubicTo(6f, 66f, 26f, 62f, 28f, 46f); close() }
    relief(body, 32f, Stuff({ x, y -> paint.shade(.92f + .14f * fbm(x * .1f, y * .1f)) }, gloss = .7f, tight = 24f))
    line(Path().apply { moveTo(7f, 206f); cubicTo(20f, 214f, 70f, 214f, 83f, 206f) }, lit(hex(0xFFE9DFC8), .9f).alpha(.7f), 3f)
    brand(45f, 142f, 34f, lit(hex(0xFFF8F0DD), .95f))
} }

/** Scallop: fluted fan with growth rings. */
internal fun Painter.scallop(x: Float, y: Float, r: Float, spin: Float, tint: Int = hex(0xFFF2C3A2)) = at(x, y, spin) {
    val fan = Path().apply {
        moveTo(-r * .16f, r * .62f)
        quadTo(-r * .60f, r * .52f, -r * .98f, -r * .06f)
        for (i in 0..8) {
            val a = PI_F * (1.02f + (i + .5f) / 9f * .96f); val b = PI_F * (1.02f + (i + 1f) / 9f * .96f)
            quadTo(cos(a) * r * 1.09f, sin(a) * r * .99f, cos(b) * r, sin(b) * r * .90f)
        }
        quadTo(r * .60f, r * .52f, r * .16f, r * .62f)
        close()
    }
    contact(-r * .1f, r * .50f, r * .85f, r * .22f, .42f)
    val ears = poly(-r * .38f, r * .72f, -r * .32f, r * .42f, r * .32f, r * .42f, r * .38f, r * .72f)
    relief(ears, r * .1f, Stuff(tint.shade(.86f)))
    relief(fan, r * .42f, Stuff({ px0, py0 ->
        val a = atan2(py0 - r * .62f, px0); val q = sqrt(px0 * px0 + (py0 - r * .62f) * (py0 - r * .62f)) / r
        blend(blend(hex(0xFFFFF4E4), tint, .5f + .5f * sin(q * 15f)), tint.shade(.78f), .30f - .30f * cos(a * 27f)).shade(.96f)
    }, { px0, py0 -> (.5f + .5f * cos(atan2(py0 - r * .62f, px0) * 27f)) * r * .075f }, gloss = .25f, wrap = .35f))
}

/** A whorled turret shell. */
internal fun Painter.turret(x: Float, y: Float, length: Float, spin: Float) = at(x, y, spin) {
    contact(length * .45f, length * .16f, length * .5f, length * .08f, .4f)
    val whorls = 7
    for (i in 0 until whorls) {
        val t = i / whorls.toFloat()
        val cx = length * (1 - t) * .82f; val r = length * .21f * (1 - t).coerceAtLeast(.12f)
        val w = length * .16f * (1 - t * .55f)
        if (i == 0) continue
        relief(oval(cx, 0f, w * .80f, r), r * .8f, Stuff({ px0, py0 -> blend(hex(0xFFF6E2C4), hex(0xFFC98C5C), smooth(.4f, .7f, noise(px0 * .09f + i, py0 * .30f / (r * .1f + .2f), 3))) }, gloss = .4f, wrap = .3f))
    }
    relief(spline(length * .60f, -length * .17f, length * .84f, -length * .19f, length, -length * .04f, length * .90f, length * .16f, length * .64f, length * .18f, closed = true), length * .12f, Stuff(hex(0xFFF3DDBE), { px0, py0 -> sin(px0 * 26f / length) * length * .012f + py0 * 0 }, gloss = .4f))
    fill(spline(length * .78f, length * .02f, length * .96f, -length * .02f, length * .88f, length * .13f, length * .74f, length * .13f, closed = true), LinearGradient(length * .74f, 0f, length, 0f, lit(hex(0xFF7E4030), .5f), lit(hex(0xFFF0A98A), .9f), Shader.TileMode.CLAMP))
}
