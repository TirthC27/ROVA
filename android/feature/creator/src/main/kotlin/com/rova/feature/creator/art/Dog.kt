package com.rova.feature.creator.art

import android.graphics.LinearGradient
import android.graphics.Matrix
import android.graphics.Path
import android.graphics.PathMeasure
import android.graphics.RadialGradient
import android.graphics.RectF
import android.graphics.Region
import android.graphics.Shader
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.pow
import kotlin.math.sin

/** Which way the hair lies: x, y, degrees (0 right, 90 down), blended by distance. */
internal class Coat(private vararg val c: Float) {
    fun at(x: Float, y: Float): Float {
        var sx = 0f; var sy = 0f
        for (i in c.indices step 3) {
            val dx = x - c[i]; val dy = y - c[i + 1]
            val w = 1f / (dx * dx + dy * dy + 60f).pow(1.35f)
            val a = c[i + 2] * PI_F / 180
            sx += cos(a) * w; sy += sin(a) * w
        }
        return atan2(sy, sx)
    }
}

/**
 * Lays hair over a shaped volume. The volume is lit first; each hair then takes the light of the
 * skin at its root, varies it, and lies along [flow], so form and texture stay consistent.
 */
internal fun Painter.fur(
    part: Path, round: Float, albedo: Tex, flow: Coat, length: Bump, seed: Int,
    density: Float = 1f, thick: Float = 3.4f, contrast: Float = 1f, spill: Float = .55f,
) {
    val sheen = Bump { x, y -> fbm(x * .022f, y * .013f, 3, seed) * 15f }
    relief(part, round, Stuff(albedo, sheen, wrap = .62f), depth = .82f, occlude = .42f)

    val m = Matrix().also { @Suppress("DEPRECATION") canvas.getMatrix(it) }
    val scale = m.mapRadius(1f)
    val box = RectF().also { part.computeBounds(it, true) }
    val dev = RectF(box).also { m.mapRect(it) }
    val x0 = max(0, dev.left.toInt()); val y0 = max(0, dev.top.toInt())
    val rw = (dev.right.toInt() + 1).coerceAtMost(bw) - x0; val rh = (dev.bottom.toInt() + 1).coerceAtMost(bh) - y0
    if (rw < 2 || rh < 2) return
    val skin = IntArray(rw * rh).also { bitmap.getPixels(it, 0, rw, x0, y0, rw, rh) }
    val big = 4f
    val area = Region().apply {
        val scaled = Path(part).apply { transform(Matrix().apply { setScale(big, big) }) }
        setPath(scaled, Region((box.left * big).toInt() - 4, (box.top * big).toInt() - 4, (box.right * big).toInt() + 4, (box.bottom * big).toInt() + 4))
    }
    val d = Dice(seed)
    val at = FloatArray(2)
    fun skinAt(x: Float, y: Float): Int {
        at[0] = x; at[1] = y; m.mapPoints(at)
        val i = (at[0].toInt() - x0).coerceIn(0, rw - 1); val j = (at[1].toInt() - y0).coerceIn(0, rh - 1)
        return skin[j * rw + i]
    }
    fun hair(x: Float, y: Float, k: Float, loose: Float) {
        val base = skinAt(x, y)
        if (base ushr 24 < 90) return
        val len = length.at(x, y) * d.r(.6f, 1.2f)
        val clump = noise(x * .055f, y * .055f, seed + 3) - .5f
        val tone = 1.02f + (d.bell() * .17f + clump * .24f) * contrast + k
        val warm = d.bell() * .05f
        val c = rgb(base.rf * tone + warm * .3f, base.gf * tone, base.bf * tone - warm)
        blade(x, y, flow.at(x, y) + d.bell() * loose + clump * .55f, len, d.bell() * len * .24f, max(.72f / scale, thick * .62f * d.r(.5f, 1.1f)), c.alpha(.88f))
    }
    // Rows from the far end of the coat to the root, so each lock covers the next one down.
    val rows = 46
    val total = (box.width() * box.height() / 62f * 1.9f * density * scale.pow(.55f).coerceIn(.45f, 1.2f)).toInt()
    for (r in rows downTo 0) repeat(total / rows + 1) {
        val x = d.r(box.left, box.right); val y = box.top + box.height() * (r + d.f()) / rows
        if (area.contains((x * big).toInt(), (y * big).toInt())) hair(x, y, .02f, .22f)
    }
    // Wisps breaking the outline.
    val pm = PathMeasure(part, true)
    val pos = FloatArray(2)
    val steps = (pm.length / 3.4f * density).toInt()
    for (i in 0 until steps) {
        pm.getPosTan(pm.length * (i + d.f()) / steps, pos, null)
        val ix = mix(pos[0], box.centerX(), .035f); val iy = mix(pos[1], box.centerY(), .035f)
        if (d.chance(spill)) hair(ix, iy, .10f, .34f)
    }
}

/**
 * The ROVA golden retriever, seated and looking up. Parts are painted back to front and are
 * separate so that breath, tail, ears and eyelids can move on their own later.
 * Drawn on a 1000 x 900 board; ([x], [base]) is where the paws rest and [height] is ears to paws.
 */
internal fun Painter.retriever(x: Float, base: Float, height: Float) {
    val k = height / 838f
    at(x, base, scale = k) { at(-590f, -868f) { dog() } }
}

private fun Painter.dog() {
    val m = mood
    val rust = hex(0xFFB56A24); val gold = hex(0xFFE3A04C); val honey = hex(0xFFF2C078); val cream = hex(0xFFFFE6B8)
    fun mixCoat(t: Float) = when {
        t < .33f -> blend(rust, gold, t / .33f)
        t < .66f -> blend(gold, honey, (t - .33f) / .33f)
        else -> blend(honey, cream, (t - .66f) / .34f)
    }
    fun coat(tone: Bump) = Tex { x, y -> mixCoat(clamp01(tone.at(x, y) + (fbm(x * .02f, y * .012f, 3, 4) - .5f) * .34f)) }

    contact(480f, 858f, 330f, 24f, .62f)

    // Tail: a full plume, pale at the fringe.
    val tail = spline(345f, 700f, 270f, 690f, 190f, 712f, 125f, 768f, 92f, 838f, 92f, 893f, 140f, 880f, 205f, 852f, 280f, 828f, 350f, 818f, closed = true)
    fur(tail, 52f, coat { _, y -> .46f + (y - 700) / 260f * .40f }, Coat(330f, 740f, 176f, 230f, 735f, 160f, 150f, 790f, 128f, 105f, 860f, 112f, 230f, 830f, 150f), { x, _ -> mix(66f, 34f, clamp01((x - 90) / 260f)) }, 21, 1.25f, 4.2f)

    // Far ear, only its edge shows.
    val farEar = spline(585f, 62f, 545f, 96f, 519f, 145f, 520f, 198f, 541f, 224f, 560f, 190f, 575f, 130f, closed = true)
    fur(farEar, 22f, coat { _, _ -> .12f }, Coat(560f, 80f, 120f, 530f, 170f, 95f, 540f, 220f, 80f), { _, _ -> 26f }, 22, 1.2f, 3f)

    // Trunk of the body, from withers to rump.
    val body = spline(
        560f, 285f, 512f, 352f, 455f, 440f, 398f, 520f, 352f, 600f, 326f, 690f, 322f, 780f, 352f, 828f, 460f, 826f,
        590f, 800f, 690f, 782f, 762f, 700f, 806f, 590f, 832f, 480f, 832f, 390f, 806f, 318f, 700f, 262f, closed = true,
    )
    fur(body, 120f, coat { x, y ->
        val chest = smooth(560f, 700f, x) * smooth(860f, 780f, x) * smooth(420f, 520f, y)
        .36f + chest * .24f - smooth(560f, 420f, x) * .06f - smooth(700f, 820f, y) * .16f
    }, Coat(560f, 330f, 118f, 470f, 450f, 122f, 400f, 560f, 112f, 350f, 700f, 100f, 520f, 560f, 104f, 600f, 700f, 95f, 690f, 480f, 92f, 700f, 640f, 92f, 800f, 420f, 84f, 800f, 560f, 98f), { _, y -> mix(46f, 38f, clamp01((y - 300) / 500f)) }, 23, 1.15f, 4f)

    // Haunch.
    val thigh = spline(356f, 640f, 400f, 588f, 462f, 588f, 508f, 640f, 528f, 716f, 508f, 782f, 450f, 822f, 368f, 830f, 330f, 790f, 330f, 708f, closed = true)
    soft(thigh, m.shadow.alpha(.36f), 16f)
    fur(thigh, 78f, coat { _, y -> .48f - smooth(720f, 830f, y) * .18f }, Coat(420f, 600f, 80f, 370f, 660f, 118f, 480f, 640f, 62f, 500f, 740f, 96f, 420f, 730f, 104f, 350f, 780f, 100f), { _, _ -> 40f }, 24, 1.2f, 3.8f)

    fun paw(o: Path, x0: Float, x1: Float, top: Float, bottom: Float, seed: Int) {
        soft(o, m.shadow.alpha(.42f), 9f)
        fur(o, 26f, coat { _, _ -> .66f }, Coat((x0 + x1) / 2, top, 90f, x0, bottom, 110f, x1, bottom, 70f), { _, _ -> 10f }, seed, .9f, 2.6f, .6f, .3f)
        for (i in 1..3) {
            val tx = mix(x0, x1, i / 4f + .02f)
            line(Path().apply { moveTo(tx, mix(top, bottom, .50f)); quadTo(tx - 5, mix(top, bottom, .75f), tx + 1, bottom - 3) }, hex(0xFF5A3010).alpha(.68f), 3.4f)
        }
        for (i in 0..3) {
            val tx = mix(x0, x1, i / 4f + .10f)
            blade(tx, bottom - 9, PI_F * .55f, 11f, 0f, 6f, hex(0xFF3A2416).alpha(.85f))
        }
    }
    paw(spline(388f, 806f, 420f, 790f, 470f, 792f, 497f, 818f, 490f, 840f, 430f, 845f, 392f, 834f, closed = true), 392f, 495f, 790f, 844f, 25)
    // Tuck of the far hind foot between the forelegs.
    paw(spline(655f, 770f, 680f, 756f, 702f, 772f, 698f, 794f, 664f, 796f, closed = true), 658f, 702f, 758f, 797f, 26)

    // Forelegs with feathering behind.
    val right = spline(716f, 560f, 770f, 520f, 812f, 520f, 804f, 610f, 784f, 700f, 782f, 770f, 790f, 802f, 752f, 806f, 732f, 740f, 716f, 650f, closed = true)
    fur(right, 34f, coat { x, y -> .56f + smooth(740f, 790f, x) * .12f + smooth(700f, 800f, y) * .10f }, Coat(760f, 540f, 92f, 770f, 700f, 92f, 800f, 600f, 98f), { _, y -> mix(34f, 15f, clamp01((y - 540) / 220f)) }, 27, 1.15f, 3.4f)
    paw(spline(744f, 800f, 768f, 786f, 812f, 790f, 840f, 814f, 836f, 838f, 790f, 846f, 750f, 838f, closed = true), 748f, 840f, 788f, 845f, 28)
    val left = spline(528f, 560f, 560f, 500f, 612f, 510f, 640f, 590f, 652f, 690f, 662f, 780f, 672f, 826f, 612f, 832f, 596f, 760f, 566f, 672f, closed = true)
    soft(spline(520f, 640f, 545f, 640f, 600f, 770f, 610f, 826f, 580f, 826f, 550f, 740f, closed = true), m.shadow.alpha(.34f), 14f)
    fur(left, 42f, coat { x, y -> .50f + smooth(580f, 640f, x) * .12f + smooth(700f, 820f, y) * .16f }, Coat(560f, 540f, 100f, 610f, 560f, 90f, 600f, 690f, 86f, 640f, 780f, 88f, 560f, 640f, 104f), { _, y -> mix(42f, 15f, clamp01((y - 540) / 250f)) }, 29, 1.2f, 3.6f)
    paw(spline(602f, 836f, 622f, 818f, 662f, 816f, 692f, 836f, 694f, 858f, 660f, 872f, 616f, 868f, 600f, 854f, closed = true), 602f, 696f, 818f, 870f, 30)

    // Shoulder: long coat falling over the tops of both forelegs, so they grow out of the chest.
    val shoulder = spline(520f, 430f, 600f, 420f, 720f, 440f, 818f, 430f, 822f, 520f, 806f, 566f, 740f, 588f, 690f, 548f, 630f, 580f, 556f, 590f, 516f, 540f, closed = true)
    fur(shoulder, 90f, coat { x, y -> .44f + smooth(600f, 700f, x) * .16f - smooth(760f, 830f, x) * .06f + smooth(500f, 590f, y) * .06f }, Coat(540f, 460f, 112f, 620f, 480f, 96f, 720f, 480f, 90f, 800f, 460f, 84f, 600f, 570f, 94f, 760f, 570f, 92f), { _, _ -> 50f }, 37, 1.25f, 4f, 1f, .95f)

    // Neck ruff, long and pale.
    val ruff = spline(548f, 232f, 540f, 300f, 566f, 370f, 640f, 440f, 720f, 470f, 790f, 420f, 822f, 340f, 806f, 262f, 772f, 200f, 660f, 200f, closed = true)
    fur(ruff, 84f, coat { x, _ -> .46f + smooth(600f, 720f, x) * .20f }, Coat(560f, 260f, 104f, 640f, 300f, 96f, 720f, 300f, 88f, 800f, 270f, 72f, 590f, 380f, 78f, 720f, 430f, 92f), { _, _ -> 54f }, 31, 1.25f, 4.2f)

    bandana()
    head(::coat)
}

private fun Painter.bandana() {
    val m = mood
    val cloth = if (m.alpine) hex(0xFF477336) else hex(0xFFC04A33)
    val scarf = Path().apply {
        moveTo(553f, 296f)
        cubicTo(600f, 336f, 660f, 352f, 716f, 354f)
        cubicTo(752f, 352f, 786f, 340f, 806f, 316f)
        cubicTo(812f, 344f, 810f, 374f, 802f, 396f)
        cubicTo(786f, 444f, 758f, 492f, 728f, 530f)
        cubicTo(682f, 494f, 622f, 440f, 590f, 384f)
        cubicTo(570f, 352f, 556f, 322f, 553f, 296f)
        close()
    }
    soft(Path(scarf).apply { offset(-6f, 12f) }, m.shadow.alpha(.52f), 12f)
    relief(scarf, 13f, Stuff(
        albedo = { x, y -> cloth.shade(.90f + .16f * noise(x * .9f, y * .9f, 3)) },
        // Folds radiate from the knot at each shoulder.
        bump = { x, y ->
            val a = atan2(y - 230f, x - 540f); val b = atan2(y - 240f, x - 830f)
            (sin(a * 34f) * smooth(330f, 60f, x - 540f) + sin(b * 38f) * smooth(240f, 30f, 830f - x)) * 3.2f + fbm(x * .014f, y * .010f, 3, 7) * 26f
        }, gloss = .10f, tight = 12f, wrap = .35f,
    ))
    line(Path().apply { moveTo(560f, 312f); cubicTo(604f, 346f, 660f, 364f, 716f, 366f); cubicTo(752f, 364f, 786f, 352f, 803f, 330f) }, cloth.shade(.52f), 4f)
    line(Path().apply { moveTo(597f, 384f); cubicTo(634f, 440f, 684f, 486f, 727f, 517f); cubicTo(756f, 482f, 780f, 440f, 794f, 396f) }, blend(cloth, hex(0xFFFFFFFF), .34f).alpha(.6f), 2.2f, dash = floatArrayOf(8f, 6f))
    brand(712f, 418f, 54f, if (m.night) hex(0xFFDDE2D8) else hex(0xFFFFFBF0), 3f)
}

private fun Painter.head(coat: (Bump) -> Tex) {
    val m = mood
    val skull = spline(
        556f, 104f, 580f, 66f, 622f, 40f, 672f, 32f, 722f, 48f, 758f, 84f, 782f, 140f, 788f, 200f, 770f, 250f,
        716f, 284f, 640f, 288f, 584f, 262f, 562f, 220f, 556f, 160f, closed = true,
    )
    soft(Path(skull).apply { offset(-4f, 20f) }, m.shadow.alpha(.30f), 18f)
    fur(skull, 88f, coat { x, y ->
        val cheek = smooth(230f, 130f, y) * smooth(600f, 690f, x)
        .54f + cheek * .06f + smooth(120f, 40f, y) * .08f - smooth(720f, 780f, x) * .22f - smooth(230f, 280f, y) * .08f
    }, Coat(600f, 60f, -28f, 670f, 40f, 8f, 740f, 80f, 40f, 700f, 120f, 40f, 640f, 110f, 12f, 720f, 200f, 72f, 700f, 250f, 92f, 620f, 260f, 98f, 590f, 100f, 0f, 610f, 150f, 20f),
        { x, y -> if (y < 160 && x < 700) 14f else mix(17f, 34f, clamp01((y - 120) / 140f)) }, 33, 2.1f, 2.7f, 1.15f, .6f)

    // Open mouth: dark interior, lower jaw, teeth, tongue.
    val mouth = Path().apply {
        moveTo(562f, 146f)
        cubicTo(590f, 160f, 640f, 172f, 688f, 172f)
        cubicTo(690f, 196f, 668f, 216f, 632f, 226f)
        cubicTo(604f, 232f, 580f, 238f, 570f, 230f)
        cubicTo(566f, 206f, 560f, 172f, 562f, 146f)
        close()
    }
    val jaw = spline(560f, 214f, 590f, 226f, 640f, 214f, 690f, 180f, 702f, 200f, 674f, 236f, 624f, 254f, 580f, 252f, closed = true)
    fur(jaw, 22f, coat { _, _ -> .66f }, Coat(600f, 230f, 60f, 680f, 210f, 40f), { _, _ -> 15f }, 34, 1.4f, 2.6f, .6f, .4f)
    fill(mouth, LinearGradient(0f, 150f, 0f, 234f, hex(0xFF190D0C), hex(0xFF5A2320), Shader.TileMode.CLAMP))
    line(Path().apply { moveTo(576f, 234f); cubicTo(620f, 236f, 676f, 214f, 689f, 174f) }, hex(0xFF1D1312), 9f)
    line(Path().apply { moveTo(600f, 231f); cubicTo(630f, 226f, 664f, 212f, 680f, 190f) }, hex(0xFF6E5A56).alpha(.7f), 2f)
    for (i in 0..4) blade(622f + i * 10, 216f - i * 5.2f, -PI_F / 2 + .2f, 9f - i, 0f, 7f, hex(0xFFF2E7D2))
    blade(612f, 170f, PI_F * .52f, 19f, 2f, 9f, hex(0xFFFFF6E2))
    for (i in 0..3) blade(630f + i * 11, 173f, PI_F / 2, 7f, 0f, 7f, hex(0xFFEFE2CC))
    val tongue = Path().apply {
        moveTo(642f, 192f)
        cubicTo(612f, 170f, 578f, 172f, 556f, 190f)
        cubicTo(538f, 206f, 538f, 232f, 556f, 238f)
        cubicTo(580f, 244f, 600f, 228f, 616f, 214f)
        cubicTo(626f, 206f, 640f, 204f, 642f, 192f)
        close()
    }
    relief(tongue, 17f, Stuff(hex(0xFFEE8487), { x, y -> noise(x * .5f, y * .5f) * .7f }, gloss = .5f, tight = 16f, wrap = .4f))
    line(Path().apply { moveTo(628f, 192f); cubicTo(600f, 184f, 574f, 196f, 560f, 218f) }, hex(0xFFB24B55).alpha(.75f), 3.2f)

    // Muzzle, in front of the mouth.
    val muzzle = spline(552f, 100f, 578f, 84f, 612f, 88f, 652f, 116f, 688f, 148f, 692f, 172f, 660f, 180f, 616f, 172f, 582f, 156f, 556f, 142f, closed = true)
    fur(muzzle, 40f, coat { x, y -> .84f - smooth(650f, 690f, x) * .22f - smooth(110f, 90f, y) * .10f }, Coat(580f, 100f, 12f, 620f, 110f, 28f, 660f, 140f, 36f, 600f, 150f, 48f, 650f, 170f, 30f), { x, _ -> mix(8f, 18f, clamp01((x - 560) / 120f)) }, 35, 1.6f, 2.3f, .45f, .35f)
    line(Path().apply { moveTo(562f, 146f); cubicTo(592f, 164f, 640f, 178f, 690f, 174f) }, hex(0xFF2A1713), 5f)
    val d = Dice(9)
    repeat(16) { dot(600f + d.bell() * 24 + 12, 138f + d.bell() * 13, 1.5f, hex(0xFF7A4A1E).alpha(.6f)) }

    val nose = Path().apply {
        moveTo(549f, 106f)
        cubicTo(552f, 92f, 574f, 88f, 592f, 92f)
        cubicTo(608f, 96f, 608f, 110f, 600f, 120f)
        cubicTo(592f, 130f, 582f, 136f, 571f, 134f)
        cubicTo(556f, 131f, 547f, 120f, 549f, 106f)
        close()
    }
    relief(nose, 14f, Stuff(hex(0xFF3A3230), { x, y -> cells(x * .28f, y * .28f, 2) * 1.6f }, gloss = .85f, tight = 14f, wrap = .1f))
    blade(560f, 116f, .5f, 14f, -5f, 9f, hex(0xFF060404)); blade(597f, 114f, 2.7f, 13f, 5f, 8f, hex(0xFF060404))
    line(572f, 134f, 574f, 150f, hex(0xFF2A1713), 3.4f)

    fun eye(cx: Float, cy: Float, r: Float, squash: Float) = at(cx, cy, 14f) {
        canvas.scale(squash, 1f)
        glow(0f, 0f, r * 2.5f, hex(0xFF7C4312), .60f)
        val lid = Path().apply {
            moveTo(-r * 1.32f, r * .10f)
            cubicTo(-r * .8f, -r * 1.10f, r * .7f, -r * 1.18f, r * 1.36f, r * .22f)
            cubicTo(r * .7f, r * 1.10f, -r * .7f, r * 1.02f, -r * 1.32f, r * .10f)
            close()
        }
        fill(lid, hex(0xFF1B0F0B))
        clip(lid) {
            val iris = Path().apply { addCircle(-r * .05f, 0f, r * .84f, Path.Direction.CW) }
            fill(iris, RadialGradient(-r * .2f, r * .35f, r, hex(0xFF9A5A22), hex(0xFF2A1207), Shader.TileMode.CLAMP))
            dot(-r * .05f, -r * .02f, r * .50f, hex(0xFF060303))
        }
        dot(r * .20f, -r * .40f, r * .23f, hex(0xFFFFFFFF))
        dot(-r * .34f, r * .34f, r * .11f, hex(0xFFFFFFFF).alpha(.55f))
        line(Path().apply { moveTo(-r * 1.3f, r * .06f); cubicTo(-r * .8f, -r * 1.12f, r * .7f, -r * 1.2f, r * 1.36f, r * .2f) }, hex(0xFF1B0F0B), r * .22f)
    }
    eye(673f, 93f, 14.5f, 1f)
    eye(589f, 78f, 10.5f, .62f)
    // Brow and the soft furrow between the eyes.
    val lift = if (m.night) .30f else .55f
    for (i in 0..9) blade(652f + i * 4.6f, 70f - sin(i / 9f * PI_F) * 6f, -.5f + i * .09f, 15f, 3f, 2.6f, lit(hex(0xFFFFD795), .9f).alpha(lift))
    for (i in 0..6) blade(628f, 60f + i * 7f, .25f + i * .08f, 15f, 2f, 2.4f, lit(hex(0xFFA9662A), .8f).alpha(.45f))

    // Near ear: heavy, darker, folding at the crown.
    val ear = spline(
        738f, 88f, 766f, 78f, 796f, 100f, 824f, 142f, 846f, 190f, 826f, 214f, 806f, 240f, 776f, 256f, 750f, 244f, 736f, 206f, 734f, 150f, closed = true,
    )
    soft(Path(ear).apply { offset(-8f, 7f) }, hex(0xFF3A1A06).alpha(.55f), 11f)
    fur(ear, 40f, coat { x, y -> .13f + smooth(800f, 836f, x) * .20f + smooth(120f, 84f, y) * .26f }, Coat(752f, 96f, 70f, 800f, 120f, 52f, 760f, 180f, 98f, 820f, 190f, 66f, 780f, 240f, 88f), { _, y -> mix(17f, 36f, clamp01((y - 90) / 120f)) }, 36, 1.6f, 3f, .95f, .75f)
}
