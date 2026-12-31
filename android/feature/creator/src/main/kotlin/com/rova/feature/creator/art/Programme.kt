package com.rova.feature.creator.art

import android.graphics.Path
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

// The Creator Program landing, composed from the library. 891 units wide.

internal const val STAGE = 891f
internal const val PROGRAMME_HEIGHT = 1782f

/** Geometry shared by the painted boards and the native lettering and touch targets above them. */
internal class SignSpec(val x: Float, val y: Float, val w: Float, val h: Float, val coin: Float, val coinR: Float, val post: Float, val foot: Float, val slope: Float)

/** Small lanterns hooked beneath the boards on Beach nights. */
internal class Hanging(val x: Float, val y: Float, val size: Float)
internal val hangingLamps = listOf(Hanging(292f, 1036f, 42f), Hanging(600f, 1176f, 42f), Hanging(410f, 1406f, 52f))

internal val signSpecs = listOf(
    SignSpec(34f, 878f, 352f, 104f, 127f, 28f, 206f, 1056f, .070f),
    SignSpec(322f, 1024f, 396f, 104f, 402f, 28f, 512f, 1182f, .080f),
    SignSpec(92f, 1206f, 452f, 136f, 204f, 38f, 312f, 1420f, .070f),
)

private val slope = Curve(-20f, 630f, 120f, 700f, 300f, 778f, 460f, 806f, 560f, 852f, 660f, 890f, 780f, 884f, 911f, 862f)
private fun size(y: Float) = mix(.52f, 1.5f, clamp01((y - 860f) / 780f))
private val path = Trail(
    Curve(918f, 668f, 940f, 590f, 975f, 430f, 1020f, 268f, 1080f, 206f, 1145f, 276f, 1210f, 420f, 1275f, 540f, 1340f, 566f, 1410f, 500f, 1490f, 398f, 1580f, 330f, 1700f, 300f, 1790f, 290f),
    Curve(918f, 7f, 975f, 17f, 1080f, 33f, 1210f, 42f, 1340f, 58f, 1490f, 80f, 1640f, 104f, 1790f, 118f),
)

/** Terrain thins into the page around the action area and holds on in the two lower corners. */
private fun hold(x: Float, y: Float): Float {
    val dx = (x - 430f) / 325f; val dy = (y - 1770f) / 262f
    val clear = smooth(.62f, 1.08f, dx * dx + dy * dy)
    return clear * smooth(1790f, 1650f, y - abs(x - 440f) * .16f)
}

private fun ground(x: Float, y: Float): Float {
    val top = slope.yAt(x.coerceIn(-20f, 910f))
    return smooth(top - 6, top + 34, y + (noise(x * .03f, y * .02f, 6) - .5f) * 30f) * hold(x, y)
}

/** Precomputed on a coarse grid: the density is read for every pixel and every tuft. */
private class Field(private val x0: Float, private val y0: Float, w: Float, h: Float, source: Bump) {
    private val step = 5f
    private val nx = (w / step).toInt() + 3; private val ny = (h / step).toInt() + 3
    private val v = FloatArray(nx * ny) { source.at(x0 + (it % nx) * step, y0 + (it / nx) * step) }
    fun at(x: Float, y: Float): Float {
        val fx = ((x - x0) / step).coerceIn(0f, nx - 1.01f); val fy = ((y - y0) / step).coerceIn(0f, ny - 1.01f)
        val i = fx.toInt(); val j = fy.toInt(); val k = j * nx + i
        return mix(mix(v[k], v[k + 1], fx - i), mix(v[k + nx], v[k + nx + 1], fx - i), fy - j)
    }
}

internal fun programme(mood: Mood): Scenery {
    val p = ArrayList<Piece>()
    fun piece(id: String, x: Float, y: Float, w: Float, h: Float, lamps: List<Lamp> = emptyList(), light: String? = null, adds: Boolean = false, paint: Painter.() -> Unit) {
        p += Piece(id, x, y, w, h, light, adds, lamps, paint)
    }
    val night = mood.night
    if (mood.alpine) alpineBackdrop(mood, ::piece) else coastBackdrop(mood, ::piece)

    // The slope is painted in three bands so no surface is larger than it needs to be.
    for (band in 0..2) {
        val y0 = floatArrayOf(630f, 1040f, 1380f)[band]; val y1 = floatArrayOf(1072f, 1410f, 1782f)[band]
        piece("ground$band", 0f, y0, STAGE, y1 - y0) {
            val rows = TrailRows(path, 915f, 1790f)
            fun way(x: Float, y: Float) = if (y < 918f) -99f else rows.inside(x, y)
            val field = Field(-20f, y0 - 30, STAGE + 40, y1 - y0 + 70) { x, y ->
                ground(x, y) * (1 - smooth(-10f, 5f, way(x, y) + (noise(x * .06f, y * .08f, 9) - .5f) * 22f * size(y)))
            }
            val shine = Field(-20f, y0 - 30, STAGE + 40, y1 - y0 + 70) { x, y ->
                val sun = fbm(x * .0052f + 3, y * .0095f, 3, 14)
                clamp01(smooth(.40f, .68f, sun) * .75f + smooth(300f, 880f, x) * .24f * (1 - smooth(1000f, 1500f, y)) + smooth(980f, 860f, y) * .34f + .10f)
            }
            // Each band owns its rows; tufts from the band above hang over the join.
            val from = if (band == 0) y0 else y0 + 30
            trail(rows, max(from, 918f), y1, ::size) { x, y -> smooth(918f, 934f, y) * smooth(1665f, 1455f, y + abs(x - 350f) * .25f) }
            meadow(from, y1, 30 + band, ::size, field::at, shine::at)
            verge(rows, max(from, 926f), min(y1, 1590f), 70 + band)
        }
    }

    // Dwelling, set back on the slope.
    val home = if (mood.alpine) "cabin" else "hut"
    piece(home, 556f, 740f, 260f, 200f) {
        flagpole(748f, 850f, 104f)
        if (mood.alpine) cabin(664f, 928f, 214f) else hut(664f, 928f, 214f)
        val d = Dice(8)
        repeat(34) { val x = d.r(562f, 782f); tuft(x, 930f + d.bell() * 5, d.r(9f, 17f), d, 5, d.r(.2f, .7f)) }
    }
    piece("home-light", 540f, 760f, 270f, 190f, light = "home") { if (mood.alpine) cabin(664f, 928f, 214f, Lamps.Only) else hut(664f, 928f, 214f, Lamps.Only) }

    if (mood.alpine) alpineMiddle(mood, ::piece) else coastMiddle(mood, ::piece)
    piece("flag", 746f, 744f, 62f, 50f) { flag(749f, 750f, 50f, 32f) }
    if (mood.alpine) alpineLeft(::piece) else coastLeft(::piece)

    // Direction boards. At night each has its own lamp, so it is painted once by moon and once lit.
    signSpecs.forEachIndexed { i, s ->
        val lampY = s.y - 34f
        val body: Painter.() -> Unit = {
            val width = 46f + i * 5f
            post(s.post, s.y - 26f, s.foot, width, 3 + i)
            board(s.x, s.y + s.w * s.slope * .5f, s.w, s.h, s.slope, 4 + i * 5, s.coin, s.coinR)
            val d = Dice(50 + i)
            repeat(16) { tuft(s.post + d.bell() * 62f, s.foot + d.r(-2f, 9f), d.r(22f, 40f) * (.8f + i * .12f), d, 6, d.r(.2f, .75f)) }
        }
        val h = s.foot - s.y + 80
        piece("sign$i", s.x - 14, s.y - 50, s.w + 28, h, paint = body)
        if (night) {
            piece("sign$i-lit", s.x - 14, s.y - 50, s.w + 28, h, listOf(Lamp(s.coin + 6, lampY + 34f, 70f, 150f, 1.25f)), "sign$i", paint = body)
            piece("bracket$i", s.coin - 40, s.y - 40, 90f, 70f) { bracket(s.coin, s.y + 14f) }
            piece("bracket$i-light", s.coin - 110, s.y - 100, 240f, 230f, light = "sign$i", adds = true) { bracketGlow(s.coin, s.y + 14f) }
        }
    }

    if (night && !mood.alpine) hangingLamps.forEachIndexed { i, l ->
        val size = l.size
        piece("hanging$i", l.x - size, l.y - size * 1.6f, size * 2, size * 2.8f) {
            line(l.x, l.y - size * 1.55f, l.x, l.y - size * .8f, hex(0xFF2A211B), 3.4f)
            line(l.x - .6f, l.y - size * 1.55f, l.x - .6f, l.y - size * .8f, hex(0xFFA98458), 1.3f)
            lantern(l.x, l.y + size * .86f, size, grounded = false)
        }
        piece("hanging$i-light", l.x - size, l.y - size * 1.6f, size * 2, size * 2.8f, light = "hanging$i") { lanternLight(l.x, l.y + size * .86f, size) }
        piece("hanging$i-glow", l.x - size * 2.6f, l.y - size * 2.6f, size * 5.2f, size * 5.2f, light = "hanging$i", adds = true) { glow(l.x, l.y + size * .3f, size * 2.5f, hex(0xFFFF9A34), .40f) }
    }

    if (mood.alpine) alpineFront(mood, ::piece) else coastFront(mood, ::piece)

    // A sprig reaching in from the left edge beside the introduction.
    piece("sprig", 0f, 160f, 90f, 110f) {
        val d = Dice(12)
        if (mood.alpine) for (i in 0..2) fern(-12f, 214f, -.75f + i * .55f, 74f - i * 6f, if (i == 0) -.5f else .4f, .62f, d)
        else { frond(-22f, 206f, -.25f, 84f, 1.1f, .5f, d); frond(-22f, 214f, .35f, 74f, .9f, .45f, d) }
    }
    piece("stamp", 670f, 96f, 221f, 180f) { stamp(745f, 184f, 108f, -14f) }
    piece("crown", 500f, 398f, 90f, 72f, light = "benefits") { crown(542f, 434f, 62f) }
    piece("aircraft", 486f, 478f, 112f, 96f, light = "benefits") { aircraft(540f, 526f, 78f) }
    return Scenery("programme", STAGE, PROGRAMME_HEIGHT, p)
}

private typealias Add = (String, Float, Float, Float, Float, List<Lamp>, String?, Boolean, Painter.() -> Unit) -> Unit

/** Ragged turf leaning over both edges of the trail, with stones that have rolled to the side. */
private fun Painter.verge(rows: TrailRows, y0: Float, y1: Float, seed: Int) {
    val d = Dice(seed)
    var y = y0
    while (y < y1) {
        val s = size(y)
        for (side in intArrayOf(-1, 1)) {
            if (d.chance(.88f)) {
                val x = rows.centre(y) + side * (rows.half(y) + d.r(-5f, 11f) * s)
                if (hold(x, y) > .3f) tuft(x, y + 3 * s, d.r(13f, 27f) * s, d, 6, d.r(.25f, .80f), -side * .22f)
            }
            if (d.chance(.085f)) {
                val x = rows.centre(y) + side * (rows.half(y) - d.r(-2f, 14f) * s)
                if (hold(x, y) > .4f) rock(x, y + 4, d.r(15f, 34f) * s, d.r(9f, 19f) * s, d.r(1f, 900f).toInt(), .2f)
            }
        }
        y += 4.6f * s
    }
}

private fun Painter.bracket(x: Float, y: Float) {
    val iron = hex(0xFF2A211B)
    line(Path().apply { moveTo(x - 32, y + 12); cubicTo(x - 36, y - 32, x - 10, y - 42, x + 2, y - 28) }, iron, 5f)
    line(Path().apply { moveTo(x - 31, y + 10); cubicTo(x - 34, y - 31, x - 10, y - 40, x + 1, y - 28) }, lit(hex(0xFFB08A60), 1f).alpha(.7f), 1.4f)
    dot(x + 4, y - 9, 6.5f, hex(0xFFFFE9A6))
    relief(Path().apply { moveTo(x - 14, y - 10); cubicTo(x - 12, y - 24, x - 4, y - 29, x + 3, y - 30); cubicTo(x + 12, y - 29, x + 20, y - 24, x + 22, y - 10); close() }, 7f, Stuff(hex(0xFF8A6238), gloss = .5f))
}

private fun Painter.bracketGlow(x: Float, y: Float) {
    glow(x + 4, y - 4, 96f, hex(0xFFFFA43C), .34f, .85f)
    glow(x + 4, y - 8, 26f, hex(0xFFFFE6A0), .95f)
}

// ---- Mountain ----------------------------------------------------------------------------------

private fun alpineBackdrop(mood: Mood, add: Add) {
    val night = mood.night
    add("sky", 0f, 0f, STAGE, 620f, emptyList(), null, false) {
        if (night) {
            stars(190, 5) { x, y -> smooth(600f, 250f, y) * (1 - smooth(380f, 520f, x) * smooth(250f, 320f, y) * .8f) }
            moon(508f, 78f, 22f, .5f)
        } else sun(418f, 304f, 21f)
    }
    add("summit", -30f, 268f, 640f, 330f, emptyList(), null, false) {
        range(
            -30f, 268f, 640f, 330f, 7, Curve(0f, .50f, .10f, .60f, .22f, .66f, .36f, .84f, .47f, 1f, .57f, .84f, .68f, .68f, .80f, .50f, .90f, .34f, 1f, .20f), Cover.Snow,
            haze = if (night) .16f else .20f,
        ) { u, v -> smooth(1f, .62f, u + v * .10f) * smooth(1f, .70f, v) }
    }
    add("foothills", -30f, 418f, 620f, 230f, emptyList(), null, false) {
        range(
            -30f, 418f, 620f, 230f, 23, Curve(0f, .92f, .18f, .86f, .34f, .72f, .50f, .62f, .66f, .44f, .82f, .28f, 1f, .10f), Cover.Forest,
            haze = if (night) .28f else .36f, detail = 3.4f,
        ) { u, v -> smooth(.98f, .55f, u + v * .12f) * smooth(1f, .62f, v) }
    }
    add("mist-far", -60f, 452f, 720f, 190f, emptyList(), null, false) { mist(-60f, 452f, 720f, 190f, .85f, 4) }
    add("pines-far", 0f, 470f, 720f, 300f, emptyList(), null, false) {
        stand(Curve(0f, 560f, 200f, 590f, 420f, 660f, 700f, 760f), 90f, 640f, 38, 62f, 34f, 11, .58f)
    }
    add("mist-near", -40f, 580f, 820f, 210f, emptyList(), null, false) { mist(-40f, 580f, 820f, 210f, .80f, 9) }
    add("pines-mid", 60f, 520f, 640f, 380f, emptyList(), null, false) {
        stand(Curve(60f, 660f, 260f, 720f, 420f, 806f, 700f, 900f), 150f, 610f, 22, 128f, 66f, 17, .22f)
    }
    add("pines-near", -70f, 236f, 290f, 480f, emptyList(), null, false) {
        pine(8f, 660f, 330f, 5, .95f); pine(54f, 690f, 372f, 1); pine(146f, 700f, 236f, 9, .96f)
    }
}

private fun alpineMiddle(mood: Mood, add: Add) {
    val night = mood.night
    val lamp = if (night) listOf(Lamp(276f, 640f, 60f, 130f, 1.5f)) else emptyList()
    val ledge: Painter.() -> Unit = {
        rock(262f, 806f, 452f, 164f, 5, .5f)
        backpack(128f, 694f, 214f)
        mug(342f, 688f, 86f)
        compass(258f, 742f, 104f)
        map(396f, 772f, 200f)
    }
    add("ledge", 0f, 468f, 520f, 372f, emptyList(), null, false, ledge)
    if (night) {
        add("ledge-lit", 0f, 468f, 520f, 372f, lamp, "camp", false, ledge)
        add("lantern", 218f, 548f, 100f, 150f, emptyList(), null, false) { lantern(268f, 694f, 78f) }
        add("lantern-light", 118f, 490f, 300f, 300f, emptyList(), "camp", false) { lanternLight(268f, 694f, 78f) }
        add("lantern-glow", 68f, 440f, 400f, 400f, emptyList(), "camp", true) { glow(268f, 644f, 190f, hex(0xFFFF9A34), .42f); glow(268f, 646f, 50f, hex(0xFFFFD98A), .5f) }
    }
    add("ledge-foot", 0f, 740f, 560f, 130f, emptyList(), null, false) {
        val d = Dice(18); repeat(92) { val x = d.r(-10f, 540f); tuft(x, 800f + d.r(-8f, 26f) + abs(x - 250f) * .02f, d.r(20f, 40f), d, 6, d.r(.2f, .85f)) }
        daisy(456f, 792f, 15f, 21, 458f, 822f); daisy(30f, 770f, 20f, 22, 36f, 820f); buttercups(500f, 826f, 34f, 23)
    }
    add("lee", 0f, 770f, 520f, 116f, emptyList(), null, false) { heading() }
    add("pine-right", 740f, 580f, 190f, 440f, emptyList(), null, false) { pine(842f, 1004f, 380f, 14, .97f, girth = 1.12f); pine(764f, 960f, 118f, 15) }
    add("boulders", 640f, 930f, 251f, 190f, emptyList(), null, false) {
        rock(840f, 1052f, 170f, 98f, 31, .5f); rock(716f, 1004f, 96f, 48f, 12, .5f)
        lupine(742f, 1012f, 74f, 3); lupine(768f, 1016f, 56f, 4, .05f); lupine(722f, 1014f, 50f, 6, -.05f)
        val d = Dice(3); repeat(22) { tuft(d.r(650f, 891f), d.r(1040f, 1062f), d.r(20f, 34f), d, 6, d.r(.3f, .8f)) }
    }
}

/** A quiet patch of the page behind "How it works". */
private fun Painter.heading() = pixels(0f, 770f, 520f, 116f) { x, y ->
    val dx = (x - 236f) / 225f; val dy = (y - 832f) / 46f
    val n = fbm(x * .016f, y * .03f, 4, 3) - .5f
    mood.paper.alpha(smooth(1.10f, .20f, dx * dx + dy * dy + n * .8f) * .64f)
}

private fun alpineLeft(add: Add) {
    add("meadow-left", 0f, 990f, 330f, 330f, emptyList(), null, false) {
        rock(60f, 1262f, 210f, 104f, 14, .5f)
        lupine(76f, 1128f, 116f, 1); lupine(38f, 1138f, 90f, 2, -.06f); lupine(122f, 1140f, 84f, 5, .06f); lupine(168f, 1168f, 70f, 7, .05f, .35f)
        daisy(82f, 1168f, 34f, 1, 88f, 1240f); daisy(30f, 1206f, 25f, 2, 40f, 1250f); daisy(140f, 1200f, 21f, 3, 132f, 1250f)
        val d = Dice(5); repeat(34) { tuft(d.r(0f, 210f), d.r(1140f, 1250f), d.r(22f, 40f), d, 6, d.r(.25f, .8f)) }
    }
}

private fun alpineFront(mood: Mood, add: Add) {
    add("dog-rock", 452f, 1370f, 439f, 200f, emptyList(), null, false) { rock(704f, 1548f, 440f, 136f, 41, .55f); val d = Dice(33); repeat(60) { tuft(d.r(476f, 891f), 1540f + d.r(-4f, 24f), d.r(22f, 42f), d, 6, d.r(.2f, .8f)) } }
    add("dog", 430f, 1072f, 410f, 420f, emptyList(), null, false) { retriever(684f, 1446f, 356f) }
    if (mood.night) add("dog-lit", 430f, 1072f, 410f, 420f, listOf(Lamp(360f, 1190f, 150f, 230f, .85f)), "sign2", false) { retriever(684f, 1446f, 356f) }
    add("corner-left", 0f, 1270f, 300f, 512f, emptyList(), null, false) {
        lupine(118f, 1560f, 178f, 11); lupine(66f, 1556f, 128f, 12, -.08f); lupine(172f, 1566f, 116f, 13, .08f)
        daisy(56f, 1412f, 40f, 4, 70f, 1560f); daisy(190f, 1432f, 33f, 5, 168f, 1570f); daisy(232f, 1500f, 23f, 6, 214f, 1590f)
        buttercups(30f, 1360f, 50f, 7)
        shrub(24f, 1700f, 190f, 21, .50f); shrub(140f, 1694f, 104f, 22, .55f, 7)
        rock(60f, 1752f, 170f, 74f, 77, .6f)
        val d = Dice(15); repeat(60) { val x = d.r(0f, 250f); tuft(x, 1560f + d.r(0f, 205f) - x * .3f, d.r(26f, 52f), d, 6, d.r(.2f, .8f)) }
    }
    add("corner-right", 560f, 1470f, 331f, 312f, emptyList(), null, false) {
        rock(800f, 1826f, 290f, 188f, 52, .7f)
        shrub(842f, 1626f, 130f, 24, .55f, 8)
        daisy(690f, 1552f, 33f, 8, 706f, 1650f); daisy(752f, 1580f, 27f, 9, 752f, 1650f); daisy(858f, 1500f, 36f, 10, 850f, 1620f)
        buttercups(780f, 1664f, 66f, 9, 12); lupine(872f, 1700f, 104f, 16, -.04f)
        val d = Dice(16); repeat(54) { val x = d.r(610f, 891f); tuft(x, 1620f + d.r(0f, 150f) + (891f - x) * .10f - 26f, d.r(24f, 48f), d, 6, d.r(.25f, .85f)) }
    }
}

// ---- Beach -------------------------------------------------------------------------------------

private val coast = Curve(500f, 296f, 580f, 330f, 680f, 418f, 760f, 520f, 820f, 640f, 864f, 780f, 900f, 940f, 930f, 1080f)

private fun coastBackdrop(mood: Mood, add: Add) {
    val night = mood.night
    add("sky", 0f, 0f, STAGE, 620f, emptyList(), null, false) {
        if (night) {
            stars(170, 5) { x, y -> smooth(560f, 250f, y) * (1 - smooth(380f, 520f, x) * smooth(250f, 320f, y) * .8f) }
            moon(424f, 330f, 24f, 1f)
        } else sun(420f, 330f, 22f)
        cloud(300f, 392f, 210f, 3, if (night) .7f else .95f); cloud(150f, 366f, 150f, 8, if (night) .6f else .8f)
    }
    val line = Bump { _, y -> coast.yAt(y) }
    add("sea", 60f, 505f, 831f, 425f, emptyList(), null, false) {
        ocean(60f, 505f, 831f, 930f, line, 3, if (night) 640f else Float.NaN) { x, y ->
            // Quiet behind the benefits, open again below them.
            max(smooth(530f, 330f, x + (y - 560f) * .55f + (noise(x * .02f, y * .05f, 7) - .5f) * 90f), smooth(640f, 765f, y - (x - 560f) * .05f)) * smooth(930f, 890f, y)
        }
    }
    add("headland", -60f, 372f, 550f, 150f, emptyList(), null, false) {
        range(-60f, 372f, 550f, 150f, 7, Curve(0f, .52f, .16f, .72f, .36f, .98f, .52f, .92f, .68f, .70f, .82f, .46f, .93f, .20f, 1f, .04f), Cover.Forest, haze = if (night) .20f else .26f, detail = 3.2f) { u, v ->
            smooth(.97f, .88f, u) * smooth(1f, .975f, v)
        }
    }
    add("lighthouse", 404f, 424f, 70f, 100f, emptyList(), null, false) { rock(438f, 522f, 62f, 16f, 6, .2f, shadow = false); lighthouse(440f, 512f, 74f) }
    if (night) {
        add("lighthouse-light", 365f, 380f, 150f, 150f, emptyList(), "beam", false) { lighthouse(440f, 512f, 74f, Lamps.Only) }
        add("beam", 180f, 380f, 262f, 110f, emptyList(), "beam", true) { at(438f, 449f, 188f) { beam(0f, 0f, 240f, 24f, 0f) } }
    }
    add("shore", 60f, 505f, 831f, 425f, emptyList(), null, false) {
        sand(60f, 560f, 831f, 370f, line, { _, y -> coast.yAt(y) - (y - 470f) * .46f }) { x, y -> smooth(560f, 620f, y) * smooth(930f, 900f, y) }
        for (i in 0..5) { val y = 690f + i * 36f; val x = coast.yAt(y) - 24 - i * 9; rock(x, y, 14f + i * 3, 8f + i * 1.5f, 60 + i, .1f) }
        scallop(596f, 852f, 9f, -20f)
    }
    add("hillside", -40f, 436f, 520f, 364f, emptyList(), null, false) {
        range(-40f, 436f, 520f, 364f, 31, Curve(0f, .98f, .25f, .92f, .45f, .90f, .62f, .78f, .80f, .46f, 1f, .06f), Cover.Forest, haze = if (night) .12f else .14f, detail = 3f) { u, v -> smooth(1f, .92f, u) * smooth(1f, .9f, v) }
    }
    add("palms-far", 300f, 470f, 360f, 430f, emptyList(), null, false) {
        palm(404f, 742f, 150f, .10f, 4); palm(472f, 800f, 112f, -.12f, 6); palm(540f, 852f, 98f, .10f, 8); palm(604f, 876f, 78f, -.08f, 9)
        for (i in 0..11) { val x = 340f + i * 26f; broadleaf(x, 730f + i * 15f, 56f - i * 1.5f, 70 + i, 9, .42f + (i % 3) * .10f) }
    }
    add("canopy", 0f, 250f, 300f, 300f, emptyList(), null, false) {
        val d = Dice(14)
        frond(-46f, 352f, -.50f, 214f, 1.35f, .34f, d, .32f); frond(-40f, 344f, -.12f, 226f, 1.05f, .55f, d, .32f)
        frond(-50f, 370f, .26f, 214f, .85f, .44f, d, .30f); frond(-40f, 390f, .74f, 166f, .6f, .30f, d, .30f)
    }
    add("jungle", 0f, 420f, 440f, 440f, emptyList(), null, false) {
        broadleaf(66f, 628f, 176f, 36, 13, .22f); broadleaf(150f, 610f, 130f, 37, 11, .26f)
        broadleaf(40f, 640f, 190f, 31, 13, .34f); broadleaf(310f, 690f, 168f, 32, 13, .46f); broadleaf(196f, 640f, 150f, 33, 11, .32f)
        val d = Dice(4); for (i in 0..5) fern(372f, 760f, -2.4f + i * .32f, 120f, if (i < 3) -.6f else .6f, .42f + i * .05f, d)
        broadleaf(20f, 790f, 150f, 35, 11, .40f)
    }
}

private fun coastMiddle(mood: Mood, add: Add) {
    val night = mood.night
    val ledge: Painter.() -> Unit = {
        rock(262f, 806f, 452f, 160f, 8, .3f)
        tote(122f, 712f, 200f)
        sunhat(294f, 704f, 190f)
        compass(232f, 750f, 100f)
        map(392f, 774f, 204f, 9)
        if (!night) { scallop(172f, 750f, 17f, -12f); turret(110f, 752f, 40f, -14f) }
    }
    add("ledge", 0f, 440f, 520f, 400f, emptyList(), null, false, ledge)
    if (night) {
        add("ledge-lit", 0f, 440f, 520f, 400f, listOf(Lamp(84f, 690f, 60f, 150f, 1.5f)), "camp", false, ledge)
        add("lantern", 20f, 600f, 120f, 170f, emptyList(), null, false) { lantern(78f, 764f, 88f) }
        add("lantern-light", -40f, 560f, 260f, 260f, emptyList(), "camp", false) { lanternLight(78f, 764f, 88f) }
        add("lantern-glow", -120f, 500f, 400f, 400f, emptyList(), "camp", true) { glow(78f, 710f, 190f, hex(0xFFFF9A34), .42f); glow(78f, 712f, 54f, hex(0xFFFFD98A), .5f) }
    }
    add("ledge-foot", 0f, 740f, 560f, 130f, emptyList(), null, false) {
        val d = Dice(18); repeat(92) { val x = d.r(-10f, 540f); tuft(x, 800f + d.r(-8f, 26f) + abs(x - 250f) * .02f, d.r(20f, 40f), d, 6, d.r(.2f, .85f)) }
        broadleaf(470f, 822f, 74f, 91, 10, .5f); broadleaf(24f, 830f, 90f, 92, 11, .42f); hibiscus(452f, 800f, 15f, 5); hibiscus(486f, 806f, 12f, 8, 20f)
    }
    add("lee", 0f, 770f, 520f, 116f, emptyList(), null, false) { heading() }
    add("palm-right", 740f, 640f, 191f, 420f, emptyList(), null, false) { palm(884f, 1022f, 250f, -.02f, 21); broadleaf(872f, 1010f, 120f, 41, 11, .5f) }
    add("boulders", 640f, 930f, 251f, 200f, emptyList(), null, false) {
        rock(836f, 1066f, 168f, 100f, 31, .3f); rock(718f, 1006f, 88f, 44f, 12, .3f)
        broadleaf(758f, 1024f, 60f, 43, 9, .5f); hibiscus(742f, 998f, 15f, 3); hibiscus(766f, 1006f, 12f, 4)
        reeds(872f, 1086f, 110f, 9, 20, .55f, -.2f)
    }
}

private fun coastLeft(add: Add) {
    add("meadow-left", 0f, 990f, 330f, 330f, emptyList(), null, false) {
        rock(64f, 1262f, 200f, 100f, 14, .3f)
        broadleaf(34f, 1160f, 120f, 51, 12, .42f); broadleaf(116f, 1176f, 84f, 52, 10, .52f)
        hibiscus(70f, 1112f, 50f, 7, 12f); hibiscus(132f, 1150f, 28f, 8, -20f)
    }
}

private fun coastFront(mood: Mood, add: Add) {
    add("dog-rock", 452f, 1370f, 439f, 200f, emptyList(), null, false) { rock(704f, 1548f, 440f, 136f, 41, .3f); val d = Dice(33); repeat(60) { tuft(d.r(476f, 891f), 1540f + d.r(-4f, 24f), d.r(22f, 42f), d, 6, d.r(.2f, .8f)) } }
    add("dog", 430f, 1072f, 410f, 420f, emptyList(), null, false) { retriever(684f, 1446f, 356f) }
    if (mood.night) add("dog-lit", 430f, 1072f, 410f, 420f, listOf(Lamp(360f, 1190f, 150f, 230f, .85f)), "sign2", false) { retriever(684f, 1446f, 356f) }
    add("corner-left", 0f, 1310f, 320f, 472f, emptyList(), null, false) {
        broadleaf(20f, 1600f, 220f, 61, 14, .34f); broadleaf(140f, 1610f, 150f, 62, 12, .46f)
        hibiscus(84f, 1462f, 66f, 2, -6f); hibiscus(176f, 1520f, 34f, 9, 24f)
        val d = Dice(24); for (i in 0..5) fern(40f, 1760f, -2.3f + i * .34f, 190f, if (i < 3) -.6f else .6f, .40f + i * .05f, d)
        broadleaf(60f, 1770f, 150f, 63, 11, .52f)
        rock(196f, 1700f, 66f, 30f, 77, .3f)
    }
    add("corner-right", 560f, 1450f, 331f, 332f, emptyList(), null, false) {
        rock(806f, 1826f, 284f, 182f, 52, .3f)
        broadleaf(846f, 1650f, 170f, 64, 13, .44f); broadleaf(740f, 1664f, 124f, 65, 12, .50f)
        hibiscus(762f, 1592f, 54f, 5, 10f); hibiscus(858f, 1548f, 30f, 6, -18f)
        reeds(872f, 1770f, 150f, 12, 20, .5f, -.15f)
        scallop(690f, 1690f, 18f, -16f); turret(716f, 1712f, 42f, -12f)
    }
}
