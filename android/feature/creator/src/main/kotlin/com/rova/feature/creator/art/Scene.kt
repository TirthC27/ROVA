package com.rova.feature.creator.art

import android.graphics.Bitmap

/**
 * One independently painted element of a scene: its own bounds, its own surface, its own place in
 * the stack. [light] pieces are drawn over their unlit twin with a changing opacity.
 */
internal class Piece(
    val id: String, val x: Float, val y: Float, val w: Float, val h: Float,
    val light: String? = null,
    /** Adds to what is beneath instead of covering it: beams and spilled light. */
    val adds: Boolean = false,
    val lamps: List<Lamp> = emptyList(),
    val paint: Painter.() -> Unit,
) {
    fun render(px: Float, mood: Mood, symbol: Bitmap?): Bitmap =
        Painter(w, h, px, mood, symbol, x, y).also { it.lamps = lamps }.also(paint).bitmap
}

/** An ordered stack of pieces in a shared unit space of [width] by [height]. */
internal class Scenery(val id: String, val width: Float, val height: Float, val pieces: List<Piece>)

/** The master symbol is brown ink on ivory: its green channel (39..249) is the coverage. */
internal fun symbolMask(source: Bitmap): Bitmap {
    val n = source.width * source.height
    val p = IntArray(n).also { source.getPixels(it, 0, source.width, 0, 0, source.width, source.height) }
    for (i in 0 until n) p[i] = (255 - (((p[i] shr 8 and 255) - 39) * 255 / 210).coerceIn(0, 255)) shl 24
    return Bitmap.createBitmap(source.width, source.height, Bitmap.Config.ARGB_8888).apply { setPixels(p, 0, width, 0, 0, width, height) }
}
