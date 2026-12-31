package com.rova.feature.creator.art

import kotlin.math.abs

// The three application stages. Each has a small header vignette in the upper right and a cluster
// for the lower corners; the page itself stays native behind and between them.

internal enum class FormArt { Details, Social, Review }

internal const val FORM_HEADER = 330f

internal fun formHeader(mood: Mood, stage: FormArt): Scenery {
    val p = ArrayList<Piece>()
    val k = stage.ordinal
    val night = mood.night
    p += Piece("sky", 300f, 0f, 591f, FORM_HEADER) {
        if (night) stars(54, 9 + k) { x, y -> smooth(300f, 620f, x) * smooth(300f, 120f, y) }
        val cx = floatArrayOf(664f, 700f, 728f)[k]; val cy = floatArrayOf(128f, 118f, 122f)[k]
        if (night) moon(cx, cy, 16f, if (mood.alpine) .5f else 1f) else sun(cx, cy, 16f)
        if (!mood.alpine) cloud(cx + 90f, cy + 46f, 130f, 5 + k, .75f)
    }
    if (mood.alpine) {
        val crest = arrayOf(
            Curve(0f, .12f, .2f, .42f, .42f, .66f, .60f, 1f, .78f, .74f, 1f, .86f),
            Curve(0f, .08f, .26f, .34f, .44f, .62f, .62f, .98f, .78f, .66f, .92f, .88f, 1f, .72f),
            Curve(0f, .16f, .25f, .40f, .50f, .62f, .72f, .94f, .88f, .78f, 1f, .60f),
        )[k]
        p += Piece("ridge", 380f, 122f, 560f, 190f) {
            range(380f, 122f, 560f, 190f, 11 + k * 6, crest, Cover.Snow, haze = if (night) .22f else .30f, snowline = .46f) { u, v -> smooth(.14f, .58f, u) * smooth(1f, .60f, v) }
        }
        p += Piece("mist", 360f, 190f, 700f, 130f) { mist(360f, 190f, 700f, 130f, if (night) .6f else .9f, 5 + k) }
        p += Piece("pines", 560f, 120f, 331f, FORM_HEADER - 120f) {
            stand(Curve(560f, 300f, 720f, 286f, 900f, 268f), 640f, 880f, 9 - k * 2, 44f, 78f, 41 + k, .34f)
            if (stage != FormArt.Review) { pine(866f, 306f, 150f, 5 + k); pine(818f, 304f, 96f, 9 + k) } else { pine(872f, 300f, 104f, 8) }
            if (stage == FormArt.Social) { lupine(800f, 312f, 44f, 3); lupine(778f, 314f, 34f, 4) }
            dissolve { x, y -> smooth(FORM_HEADER - 6f, 262f, y) * smooth(570f, 690f, x) }
        }
        if (stage == FormArt.Social) p += Piece("bough", 700f, 30f, 191f, 200f) {
            val d = Dice(6)
            for (i in 0..3) needleBough(900f, 84f + i * 15f, 2.72f + i * .12f, 150f - i * 18f, d)
        }
        if (stage == FormArt.Details) p += Piece("flowers", 700f, 220f, 191f, 110f) {
            daisy(868f, 262f, 13f, 3, 866f, 312f); daisy(842f, 280f, 9f, 4, 846f, 316f); buttercups(812f, 316f, 24f, 5, 7)
            val d = Dice(3); repeat(30) { val x = d.r(760f, 891f); tuft(x, 318f + d.bell() * 4, d.r(12f, 24f) * smooth(740f, 860f, x), d, 6, d.r(.3f, .8f)) }
        }
    } else {
        p += Piece("sea", 380f, 214f, 511f, 100f) {
            ocean(380f, 214f, 511f, 330f, { _, _ -> 300f }, 5 + k, if (night) floatArrayOf(664f, 700f, 728f)[k] else Float.NaN) { x, y -> smooth(420f, 700f, x + (noise(x * .02f, y * .06f, 3) - .5f) * 90f) * smooth(312f, 246f, y) }
        }
        p += Piece("headland", 470f, 128f, 440f, 94f) {
            val crest = arrayOf(
                Curve(0f, .02f, .2f, .30f, .45f, .62f, .7f, .96f, 1f, .86f), Curve(0f, .03f, .3f, .40f, .5f, .84f, .75f, .60f, 1f, .92f), Curve(0f, .02f, .35f, .24f, .6f, .54f, .85f, .84f, 1f, .74f),
            )[k]
            range(470f, 128f, 440f, 94f, 17 + k * 5, crest, Cover.Forest, haze = if (night) .24f else .34f, detail = 3f) { u, v -> smooth(0f, .30f, u) * smooth(1f, .97f, v) }
        }
        if (stage == FormArt.Review) p += Piece("palm", 700f, 60f, 191f, 260f) { palm(852f, 306f, 170f, .05f, 5); broadleaf(872f, 312f, 70f, 6, 9, .5f); dissolve { _, y -> smooth(FORM_HEADER, 285f, y) } }
        else p += Piece("fronds", 620f, 0f, 271f, 250f) {
            val d = Dice(8 + k)
            frond(910f, 98f, PI_F - .10f, 200f, 1.05f, .5f, d); frond(912f, 110f, PI_F - .55f + k * .1f, 176f, 1.2f, .40f, d)
            if (stage == FormArt.Details) frond(910f, 126f, PI_F + .42f, 170f, .8f, .55f, d)
        }
        if (stage != FormArt.Review) p += Piece("beach", 640f, 240f, 251f, 90f) {
            if (stage == FormArt.Details) { broadleaf(880f, 322f, 80f, 6, 11, .5f); scallop(792f, 298f, 9f, -14f); rock(824f, 310f, 34f, 17f, 6, .1f) }
            else { broadleaf(884f, 320f, 58f, 9, 9, .5f); turret(790f, 300f, 26f, -12f); scallop(832f, 304f, 11f, 10f) }
            dissolve { _, y -> smooth(FORM_HEADER, 292f, y) }
        }
    }
    return Scenery("form-header-$stage", STAGE, FORM_HEADER, p.map { it })
}

/** A hanging spruce bough for the corner of the page. */
internal fun Painter.needleBough(x: Float, y: Float, angle: Float, length: Float, d: Dice) {
    val m = mood
    var a = angle; var cx = x; var cy = y
    val n = 40
    for (i in 0 until n) {
        a -= .012f; cx += kotlin.math.cos(a) * length / n; cy += kotlin.math.sin(a) * length / n
        val t = i / n.toFloat()
        for (s in intArrayOf(-1, 1)) for (q in 0..1) {
            val k = clamp01(.35f + s * .20f + t * .2f + d.bell() * .25f)
            blade(cx, cy, a + s * d.r(.5f, .95f), length * .13f * (1.1f - .6f * t), 1f, 1.5f, if (k < .5f) blend(m.pineDeep, m.pine, k * 2) else blend(m.pine, m.pineLit, k * 2 - 1))
        }
    }
}

/** Heights the lower clusters are designed at; the layout may crop from the top, never scale. */
internal fun formFooterHeight(stage: FormArt) = when (stage) { FormArt.Details -> 640f; FormArt.Social -> 400f; FormArt.Review -> 250f }

internal fun formFooter(mood: Mood, stage: FormArt): Scenery {
    val h = formFooterHeight(stage)
    val p = ArrayList<Piece>()
    // Land only where things stand: two corners, thinning to nothing between them and at the top.
    fun floor(x: Float, y: Float, rise: Float): Float {
        val left = smooth(rise * 1.25f, rise * .35f, x) ; val right = smooth(STAGE - rise * .95f, STAGE - rise * .2f, x)
        val crest = h - rise * (.20f + .34f * maxOf(left, right) * .7f) + (noise(x * .02f, 3f, 5) - .5f) * 24f
        return smooth(crest, crest + 40f, y) * maxOf(left, right)
    }
    when (stage) {
        FormArt.Details -> details(mood, h, p, ::floor)
        FormArt.Social -> social(mood, h, p, ::floor)
        FormArt.Review -> review(mood, h, p, ::floor)
    }
    // The ground thins into the page along the bottom too, so the cluster never ends in a cut line.
    return Scenery("form-footer-$stage", STAGE, h, p.map { piece ->
        if (piece.adds) piece else Piece(piece.id, piece.x, piece.y, piece.w, piece.h, piece.light, false, piece.lamps) {
            piece.paint(this)
            dissolve { x, y -> if (y < h - 60f) 1f else smooth(h - 1f, h - 34f, y + (noise(x * .035f, 2f, 8) - .5f) * 26f) }
        }
    })
}

private fun turf(p: MutableList<Piece>, h: Float, top: Float, rise: Float, seed: Int, floor: (Float, Float, Float) -> Float) {
    p += Piece("turf", 0f, top, STAGE, h - top) {
        meadow(top, h, seed, { y -> mix(1f, 1.35f, clamp01((y - top) / (h - top))) }, { x, y -> floor(x, y, rise) }, { x, y -> clamp01(fbm(x * .008f, y * .014f, 3, 4) * 1.3f - .15f) })
    }
}

private fun MutableList<Piece>.lamp(x: Float, base: Float, size: Float) {
    this += Piece("lantern", x - size, base - size * 1.9f, size * 2, size * 2) { lantern(x, base, size) }
    this += Piece("lantern-light", x - size, base - size * 1.9f, size * 2, size * 2, "camp") { lanternLight(x, base, size) }
    this += Piece("lantern-glow", x - size * 2.4f, base - size * 3f, size * 4.8f, size * 4.8f, "camp", adds = true) {
        glow(x, base - size * .55f, size * 2.3f, hex(0xFFFF9A34), .34f); glow(x, base - size * .58f, size * .6f, hex(0xFFFFD98A), .5f)
    }
}

/** Adds [paint] once by moonlight and again by lantern, so the light can be switched. */
private fun MutableList<Piece>.lamplit(id: String, x: Float, y: Float, w: Float, h: Float, night: Boolean, lamp: Lamp, paint: Painter.() -> Unit) {
    this += Piece(id, x, y, w, h, paint = paint)
    if (night) this += Piece("$id-lit", x, y, w, h, "camp", lamps = listOf(lamp), paint = paint)
}

private fun details(mood: Mood, h: Float, p: MutableList<Piece>, floor: (Float, Float, Float) -> Float) {
    val night = mood.night
    if (mood.alpine) {
        p += Piece("haze", 0f, 120f, 560f, 360f) { mist(-120f, 150f, 640f, 330f, if (night) .55f else 0f, 6) }
        p += Piece("trees", 0f, 40f, 330f, 420f) { pine(20f, 440f, 330f, 3); pine(92f, 440f, 210f, 4); pine(268f, 440f, 130f, 6, air = .25f); dissolve { x, _ -> smooth(330f, 240f, x) } }
        p += Piece("lane", 300f, 360f, 420f, 280f) {
            val rows = TrailRows(Trail(Curve(380f, 560f, 430f, 470f, 480f, 470f, 540f, 540f, 640f, 600f), Curve(380f, 6f, 480f, 24f, 640f, 58f)), 378f, 642f)
            trail(rows, 380f, 640f, { 1.1f }) { _, y -> smooth(385f, 470f, y) * smooth(610f, 530f, y) * .9f }
        }
        turf(p, h, 330f, 460f, 5, floor)
        p.lamplit("pack", 0f, 150f, 560f, 490f, night, Lamp(396f, 470f, 70f, 140f, 1.4f)) {
            rock(212f, 640f, 440f, 178f, 5, .5f)
            backpack(176f, 500f, 300f); compass(370f, 556f, 116f)
        }
        if (night) p.lamp(388f, 512f, 78f)
        p += Piece("bloom-left", 0f, 380f, 420f, 260f) {
            daisy(52f, 484f, 34f, 1, 60f, 612f); daisy(112f, 540f, 27f, 2, 112f, 630f); daisy(18f, 560f, 22f, 3, 26f, 630f)
            val d = Dice(3); repeat(70) { val x = d.r(0f, 420f); tuft(x, h - 26f + d.r(-34f, 26f) + x * .02f, d.r(24f, 50f) * smooth(470f, 260f, x), d, 6, d.r(.2f, .85f)) }
        }
        p += Piece("bloom-right", 580f, 260f, 311f, 380f) {
            rock(832f, 600f, 170f, 92f, 12, .5f)
            lupine(776f, 596f, 176f, 2); lupine(824f, 580f, 136f, 3, .05f); lupine(732f, 606f, 112f, 4, -.05f, .4f); lupine(872f, 590f, 160f, 5)
            journal(716f, 616f, 136f)
            daisy(800f, 560f, 25f, 6, 806f, 630f); daisy(866f, 540f, 21f, 7, 862f, 630f)
            val d = Dice(4); repeat(56) { val x = d.r(600f, 891f); tuft(x, h - 14f + d.r(-28f, 18f), d.r(24f, 48f) * smooth(590f, 760f, x), d, 6, d.r(.25f, .85f)) }
        }
    } else {
        p += Piece("water", 380f, 300f, 511f, 340f) {
            ocean(380f, 330f, 511f, 700f, { _, y -> 700f - (y - 330f) * .62f }, 4, if (night) 800f else Float.NaN) { x, y -> smooth(420f, 520f, y) * smooth(640f, 570f, y) * smooth(440f, 690f, x + (y - 420f) * .9f) * .95f }
            sand(380f, 420f, 511f, 220f, { _, y -> 700f - (y - 330f) * .62f }, { _, y -> 520f - (y - 330f) * .55f }) { x, y -> smooth(430f, 500f, y) * smooth(640f, 560f, y) * smooth(400f, 480f, x) }
        }
        p += Piece("leaves", 0f, 60f, 520f, 440f) {
            broadleaf(40f, 440f, 300f, 3, 14, .34f); broadleaf(330f, 470f, 190f, 5, 12, .46f)
            val d = Dice(5); frond(-30f, 250f, -.5f, 260f, 1.2f, .45f, d); frond(-30f, 270f, -.05f, 240f, 1f, .55f, d)
        }
        p.lamplit("tote", 0f, 150f, 600f, 490f, night, Lamp(60f, 500f, 80f, 170f, 1.4f)) {
            rock(250f, 646f, 500f, 166f, 8, .3f)
            tote(170f, 532f, 262f); sunhat(402f, 530f, 250f); compass(324f, 582f, 104f)
        }
        if (night) p.lamp(58f, 566f, 94f)
        p += Piece("bloom-left", 0f, 440f, 330f, 200f) {
            monstera(60f, 640f, -1.1f, 130f, .5f); hibiscus(150f, 606f, 42f, 3, -10f); hibiscus(214f, 628f, 24f, 4, 18f)
            val d = Dice(3); for (i in 0..4) fern(10f, 640f, -1.9f + i * .32f, 150f, .5f, .45f + i * .06f, d)
        }
        p += Piece("bloom-right", 580f, 330f, 311f, 310f) {
            broadleaf(872f, 640f, 200f, 9, 13, .46f, -2.9f, -1.2f); reeds(800f, 636f, 150f, 5, 22, .5f)
            hibiscus(836f, 520f, 44f, 6, 14f); scallop(690f, 604f, 24f, -14f); turret(730f, 628f, 50f, -10f); scallop(640f, 626f, 14f, 12f, hex(0xFFE9A98C))
        }
    }
}

private fun social(mood: Mood, h: Float, p: MutableList<Piece>, floor: (Float, Float, Float) -> Float) {
    val night = mood.night
    if (mood.alpine) {
        turf(p, h, 210f, 330f, 8, floor)
        p.lamplit("desk", 520f, 90f, 371f, 310f, night, Lamp(560f, 260f, 80f, 120f, 1.2f)) {
            rock(738f, 408f, 356f, 140f, 21, .5f)
            journal(812f, 312f, 170f); camera(706f, 318f, 170f); compass(610f, 340f, 92f)
        }
        p += Piece("bloom-right", 540f, 200f, 351f, 200f) {
            lupine(868f, 372f, 120f, 5); daisy(842f, 330f, 24f, 6, 846f, 396f); daisy(880f, 352f, 19f, 7, 878f, 398f)
            val d = Dice(4); repeat(54) { val x = d.r(540f, 891f); tuft(x, h - 10f + d.r(-22f, 14f), d.r(22f, 44f) * smooth(520f, 720f, x), d, 6, d.r(.25f, .85f)) }
        }
        p += Piece("bloom-left", 0f, 120f, 300f, 280f) {
            lupine(40f, 372f, 150f, 1); lupine(84f, 380f, 112f, 2, .05f); lupine(12f, 380f, 104f, 3, -.04f)
            daisy(120f, 308f, 29f, 1, 116f, 392f); daisy(172f, 344f, 21f, 2, 164f, 396f); buttercups(214f, 398f, 44f, 3)
            val d = Dice(9); repeat(50) { val x = d.r(0f, 290f); tuft(x, h - 8f + d.r(-26f, 14f), d.r(24f, 48f) * smooth(320f, 160f, x), d, 6, d.r(.25f, .85f)) }
        }
    } else {
        p += Piece("sand", 0f, 230f, STAGE, 170f) { sand(0f, 230f, STAGE, 170f, { _, _ -> 1100f }, { _, _ -> -200f }) { x, y -> floor(x, y - 30f, 360f) * smooth(400f, 372f, y) } }
        p += Piece("leaves-right", 600f, 70f, 291f, 330f) { broadleaf(864f, 330f, 200f, 5, 13, .40f); reeds(792f, 330f, 130f, 7, 18, .5f) }
        p.lamplit("desk", 500f, 110f, 391f, 290f, night, Lamp(560f, 260f, 80f, 120f, 1.2f)) {
            rock(736f, 408f, 350f, 128f, 21, .2f)
            journal(812f, 318f, 170f); camera(700f, 326f, 170f); compass(604f, 350f, 92f)
        }
        p += Piece("bloom-left", 0f, 90f, 330f, 310f) {
            monstera(56f, 370f, -1.0f, 160f, .5f); broadleaf(20f, 396f, 170f, 11, 12, .44f); hibiscus(98f, 286f, 46f, 3, -8f); hibiscus(170f, 340f, 25f, 4, 20f)
            scallop(222f, 372f, 22f, -14f); turret(258f, 386f, 46f, -10f)
        }
        p += Piece("bloom-right", 760f, 260f, 131f, 140f) { hibiscus(868f, 340f, 32f, 9, 10f); broadleaf(884f, 400f, 90f, 12, 9, .5f) }
    }
}

private fun review(mood: Mood, h: Float, p: MutableList<Piece>, floor: (Float, Float, Float) -> Float) {
    val night = mood.night
    if (mood.alpine) {
        turf(p, h, 120f, 220f, 9, floor)
        p.lamplit("stones", 640f, 40f, 251f, 200f, night, Lamp(770f, 160f, 60f, 100f, 1.2f)) { rock(832f, 236f, 150f, 84f, 14, .5f); rock(724f, 240f, 92f, 42f, 15, .5f) }
        p += Piece("lantern", 700f, 60f, 130f, 180f) { lantern(766f, 226f, 78f) }
        if (night) { p.removeAt(p.lastIndex); p.lamp(766f, 226f, 78f) }
        p += Piece("bloom-right", 640f, 60f, 251f, 190f) {
            daisy(862f, 128f, 23f, 1, 860f, 236f); daisy(832f, 168f, 17f, 2, 836f, 240f); lupine(884f, 236f, 120f, 6)
            val d = Dice(4); repeat(38) { val x = d.r(660f, 891f); tuft(x, h - 6f + d.r(-14f, 10f), d.r(18f, 38f) * smooth(630f, 780f, x), d, 6, d.r(.25f, .85f)) }
        }
        p += Piece("bloom-left", 0f, 60f, 260f, 190f) {
            lupine(34f, 236f, 132f, 1); lupine(72f, 240f, 96f, 2, .06f); daisy(104f, 178f, 23f, 3, 102f, 244f); daisy(14f, 196f, 18f, 4, 18f, 244f); buttercups(146f, 246f, 34f, 5, 8)
            val d = Dice(7); repeat(38) { val x = d.r(0f, 230f); tuft(x, h - 6f + d.r(-16f, 10f), d.r(18f, 40f) * smooth(250f, 110f, x), d, 6, d.r(.25f, .85f)) }
        }
    } else {
        p += Piece("sand", 0f, 130f, STAGE, 120f) { sand(0f, 130f, STAGE, 120f, { _, _ -> 1100f }, { _, _ -> -200f }) { x, y -> floor(x, y - 16f, 240f) * smooth(250f, 232f, y) } }
        p += Piece("leaves", 640f, 20f, 251f, 230f) { broadleaf(872f, 220f, 150f, 5, 12, .42f) }
        p.lamplit("stones", 640f, 40f, 251f, 200f, night, Lamp(766f, 160f, 60f, 100f, 1.2f)) { rock(836f, 236f, 130f, 70f, 14, .2f); rock(712f, 238f, 70f, 30f, 15, .1f) }
        if (night) p.lamp(766f, 226f, 78f) else p += Piece("lantern", 700f, 60f, 130f, 180f) { lantern(766f, 226f, 78f) }
        p += Piece("bloom-right", 640f, 90f, 251f, 160f) { hibiscus(858f, 178f, 32f, 3, 8f); broadleaf(884f, 250f, 80f, 7, 9, .5f); scallop(690f, 226f, 14f, -12f) }
        p += Piece("bloom-left", 0f, 30f, 300f, 220f) {
            val d = Dice(5); frond(-20f, 170f, -.75f, 150f, 1.1f, .4f, d); broadleaf(16f, 240f, 130f, 8, 11, .46f); hibiscus(78f, 176f, 34f, 4, -8f)
            scallop(156f, 220f, 21f, -14f); turret(190f, 232f, 40f, -10f)
        }
    }
}
