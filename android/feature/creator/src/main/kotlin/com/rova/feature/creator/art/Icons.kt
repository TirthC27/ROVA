package com.rova.feature.creator.art

import android.graphics.Path
import kotlin.math.sin

private fun enamel(mood: Mood) = if (mood.alpine) (if (mood.night) hex(0xFFA9D98C) else hex(0xFF768E3C)) else if (mood.night) hex(0xFFFF8A68) else hex(0xFFD0623A)

/** The Plus crown: five struck points with set stones over a banded rim. Centred on (x, y). */
internal fun Painter.crown(x: Float, y: Float, width: Float) = at(x, y, scale = width / 100f) {
    val gold = hex(0xFFE2AC48)
    val metal = Stuff({ px0, py0 -> gold.shade(.90f + .16f * noise(px0 * .10f, py0 * .3f)) }, gloss = .9f, tight = 14f, wrap = .25f)
    soft(Path().apply { addOval(-42f, 30f, 42f, 44f, Path.Direction.CW) }, mood.shadow.alpha(.30f), 6f)
    val body = Path().apply {
        moveTo(-38f, 26f); lineTo(-48f, -18f); quadTo(-34f, -2f, -25f, -4f); lineTo(-22f, -28f); quadTo(-13f, -8f, -8f, -10f)
        lineTo(0f, -40f); lineTo(8f, -10f); quadTo(13f, -8f, 22f, -28f); lineTo(25f, -4f); quadTo(34f, -2f, 48f, -18f); lineTo(38f, 26f)
        quadTo(0f, 36f, -38f, 26f); close()
    }
    relief(body, 11f, metal)
    val band = Path().apply { moveTo(-40f, 16f); quadTo(0f, 27f, 40f, 16f); lineTo(38f, 31f); quadTo(0f, 42f, -38f, 31f); close() }
    relief(band, 6f, Stuff(enamel(mood), gloss = .5f))
    fun stone(cx: Float, cy: Float, r: Float, c: Int) = relief(Path().apply { addCircle(cx, cy, r, Path.Direction.CW) }, r, Stuff(c, gloss = 1f, tight = 12f))
    stone(-48f, -20f, 5f, gold); stone(-22f, -31f, 5f, gold); stone(0f, -43f, 6f, gold); stone(22f, -31f, 5f, gold); stone(48f, -20f, 5f, gold)
    stone(-20f, 28f, 3.6f, hex(0xFFFFF2CF)); stone(0f, 30f, 4.4f, hex(0xFFFFF2CF)); stone(20f, 28f, 3.6f, hex(0xFFFFF2CF))
}

/** An airliner climbing to the upper right, with a painted tail and a dotted wake. */
internal fun Painter.aircraft(x: Float, y: Float, width: Float) = at(x, y, -24f, width / 110f) {
    val white = if (mood.night) hex(0xFFE9EDEC) else hex(0xFFF7F3EA)
    val skin = Stuff({ _, py0 -> if (py0 > 4f) white.shade(.86f) else white }, gloss = .7f, tight = 16f)
    val paint = Stuff(enamel(mood), gloss = .5f)
    val wake = Path().apply { moveTo(-104f, 24f); for (i in 1..12) lineTo(-104f + i * 4.4f, 24f - sin(i / 12f * 2.4f) * 14f) }
    line(wake, enamel(mood).alpha(.8f), 3f, dash = floatArrayOf(6f, 7f))
    fun shaded(p: Path, r: Float, s: Stuff) { soft(Path(p).apply { offset(-1f, 3f) }, mood.shadow.alpha(.34f), 3f); relief(p, r, s) }
    shaded(poly(4f, -6f, -18f, -44f, -8f, -45f, 26f, -7f), 3f, Stuff(white.shade(.82f), gloss = .3f))
    shaded(poly(-44f, -5f, -62f, -34f, -50f, -35f, -28f, -7f), 3f, paint)
    val hull = Path().apply { moveTo(-54f, -4f); cubicTo(-30f, -11f, 20f, -12f, 40f, -10f); cubicTo(54f, -8f, 62f, -2f, 62f, 2f); cubicTo(60f, 9f, 40f, 11f, 20f, 11f); cubicTo(-10f, 11f, -36f, 6f, -54f, -4f); close() }
    shaded(hull, 10f, skin)
    line(Path().apply { moveTo(-46f, -1f); cubicTo(-20f, 5f, 20f, 6f, 58f, 5f) }, enamel(mood), 3f)
    for (i in 0..8) dot(-22f + i * 7.6f, -3.6f, 1.7f, hex(0xFF33444E))
    fill(poly(47f, -7f, 55f, -4f, 53f, -1f, 46f, -2.6f), hex(0xFF2A3A44))
    shaded(poly(10f, 5f, 30f, 6f, -12f, 46f, -24f, 46f), 4f, skin)
    line(-20f, 44f, -13f, 44f, enamel(mood), 3f)
    shaded(poly(-40f, 0f, -30f, 1f, -48f, 18f, -56f, 18f), 2.5f, paint)
    val engine = Path().apply { addRoundRect(2f, 17f, 20f, 26f, 4.5f, 4.5f, Path.Direction.CW) }
    shaded(engine, 4.5f, Stuff(white.shade(.92f), gloss = .8f)); dot(19f, 21.5f, 3.6f, hex(0xFF2A343A))
}
