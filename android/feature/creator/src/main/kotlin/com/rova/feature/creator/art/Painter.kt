package com.rova.feature.creator.art

import android.graphics.*
import kotlin.math.ceil
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

/** How a surface takes light. */
internal class Stuff(
    val albedo: Tex,
    /** Fine relief, in units of the element. */
    val bump: Bump? = null,
    val gloss: Float = 0f,
    val tight: Float = 22f,
    /** 0 is hard-edged, 1 lets the light creep round like fur or cloth. */
    val wrap: Float = .25f,
) {
    constructor(color: Int, bump: Bump? = null, gloss: Float = 0f, tight: Float = 22f, wrap: Float = .25f) :
        this(Tex { _, _ -> color }, bump, gloss, tight, wrap)
}

/**
 * Paints one element into its own transparent surface. Coordinates are element units; [px] is the
 * number of device pixels per unit, so the same design stays crisp at any size.
 */
internal class Painter(
    val w: Float, val h: Float, val px: Float, val mood: Mood, private val symbol: Bitmap? = null,
    /** Where this surface sits in its scene: painting uses scene coordinates throughout. */
    val left: Float = 0f, val top: Float = 0f,
) {
    /** Warm local lights, in root units. Surfaces shaded after these are set catch them. */
    var lamps: List<Lamp> = emptyList()
    val bw = max(1, ceil(w * px).toInt())
    val bh = max(1, ceil(h * px).toInt())
    val bitmap: Bitmap = Bitmap.createBitmap(bw, bh, Bitmap.Config.ARGB_8888)
    val canvas = Canvas(bitmap).apply { scale(px, px); translate(-left, -top) }
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val reused = Path()

    // ---- flat marks ---------------------------------------------------------------------------

    fun fill(path: Path, color: Int) {
        paint.reset(); paint.isAntiAlias = true
        paint.color = color
        canvas.drawPath(path, paint)
    }

    fun fill(path: Path, shader: Shader, alpha: Float = 1f) {
        paint.reset(); paint.isAntiAlias = true
        paint.shader = shader
        paint.alpha = (alpha * 255).toInt()
        canvas.drawPath(path, paint)
    }

    fun line(path: Path, color: Int, width: Float, cap: Paint.Cap = Paint.Cap.ROUND, dash: FloatArray? = null) {
        paint.reset(); paint.isAntiAlias = true
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = width
        paint.strokeCap = cap
        paint.strokeJoin = Paint.Join.ROUND
        paint.color = color
        if (dash != null) paint.pathEffect = DashPathEffect(dash, 0f)
        canvas.drawPath(path, paint)
    }

    fun line(x0: Float, y0: Float, x1: Float, y1: Float, color: Int, width: Float) {
        reused.rewind(); reused.moveTo(x0, y0); reused.lineTo(x1, y1)
        line(reused, color, width)
    }

    fun dot(x: Float, y: Float, r: Float, color: Int) {
        paint.reset(); paint.isAntiAlias = true
        paint.color = color
        canvas.drawCircle(x, y, r, paint)
    }

    fun glow(x: Float, y: Float, r: Float, color: Int, strength: Float, squash: Float = 1f, add: Boolean = false) {
        paint.reset()
        paint.shader = RadialGradient(
            x, y, r,
            intArrayOf(color.alpha(strength), color.alpha(strength * .42f), color.alpha(strength * .11f), color.alpha(0f)),
            floatArrayOf(0f, .33f, .66f, 1f), Shader.TileMode.CLAMP,
        )
        if (add) paint.xfermode = PorterDuffXfermode(PorterDuff.Mode.ADD)
        canvas.save()
        canvas.scale(1f, squash, x, y)
        canvas.drawCircle(x, y, r, paint)
        canvas.restore()
    }

    /** A soft patch of darkness or haze in the silhouette of [path]. */
    fun soft(path: Path, color: Int, blur: Float) {
        paint.reset(); paint.isAntiAlias = true
        paint.color = color
        paint.maskFilter = BlurMaskFilter(max(.5f, blur), BlurMaskFilter.Blur.NORMAL)
        canvas.drawPath(path, paint)
    }

    /** Where an object meets the ground: tight and dark, then wide and faint. */
    fun contact(cx: Float, cy: Float, rx: Float, ry: Float, strength: Float = .5f) {
        val oval = Path().apply { addOval(RectF(cx - rx, cy - ry, cx + rx, cy + ry), Path.Direction.CW) }
        soft(oval, mood.shadow.alpha(strength * .55f), ry * 1.3f)
        val inner = Path().apply { addOval(RectF(cx - rx * .88f, cy - ry * .5f, cx + rx * .88f, cy + ry * .5f), Path.Direction.CW) }
        soft(inner, mood.shadow.alpha(strength), ry * .45f)
    }

    /** A tapered stroke that starts broad and curves to a point: grass, needles, fur. */
    fun blade(x: Float, y: Float, angle: Float, length: Float, bend: Float, width: Float, color: Int) {
        val dx = cos(angle); val dy = sin(angle)
        val tx = x + dx * length - dy * bend; val ty = y + dy * length + dx * bend
        val mx = x + dx * length * .52f - dy * bend * .12f; val my = y + dy * length * .52f + dx * bend * .12f
        val ox = -dy * width / 2; val oy = dx * width / 2
        reused.rewind()
        reused.moveTo(x - ox, y - oy)
        reused.quadTo(mx - ox * 1.15f, my - oy * 1.15f, tx, ty)
        reused.quadTo(mx + ox * 1.15f, my + oy * 1.15f, x + ox, y + oy)
        reused.close()
        paint.reset(); paint.isAntiAlias = true
        paint.color = color
        canvas.drawPath(reused, paint)
    }

    /** Stamps the official ROVA symbol, tinted. The artwork itself is never redrawn. */
    fun brand(cx: Float, cy: Float, height: Float, color: Int, rotate: Float = 0f) {
        val s = symbol ?: return
        val width = height * s.width / s.height
        paint.reset(); paint.isAntiAlias = true; paint.isFilterBitmap = true
        paint.colorFilter = PorterDuffColorFilter(color, PorterDuff.Mode.SRC_IN)
        canvas.save()
        canvas.rotate(rotate, cx, cy)
        canvas.drawBitmap(s, null, RectF(cx - width / 2, cy - height / 2, cx + width / 2, cy + height / 2), paint)
        canvas.restore()
    }

    fun clip(path: Path, block: Painter.() -> Unit) {
        // Intersect through a layer so the edge stays antialiased.
        val save = canvas.saveLayer(null, null)
        block()
        paint.reset(); paint.isAntiAlias = true
        paint.xfermode = PorterDuffXfermode(PorterDuff.Mode.DST_IN)
        val mask = canvas.saveLayer(null, paint)
        fill(path, Color.BLACK)
        canvas.restoreToCount(mask)
        canvas.restoreToCount(save)
    }

    inline fun at(x: Float, y: Float, rotate: Float = 0f, scale: Float = 1f, flip: Boolean = false, block: Painter.() -> Unit) {
        canvas.save()
        canvas.translate(x, y)
        canvas.rotate(rotate)
        canvas.scale(if (flip) -scale else scale, scale)
        block()
        canvas.restore()
    }

    // ---- lit surfaces -------------------------------------------------------------------------

    /**
     * Inflates a silhouette into a rounded, textured volume and lights it with the mood's key, sky
     * and bounce. [round] is how far the curvature reaches in from the edge.
     * Shading happens in device space, so rotated objects still catch the same light.
     */
    fun relief(path: Path, round: Float, stuff: Stuff, depth: Float = 1f, occlude: Float = .35f) {
        val m = Matrix().also { @Suppress("DEPRECATION") canvas.getMatrix(it) }
        val device = Path(path).apply { transform(m) }
        val box = RectF().also { device.computeBounds(it, true) }
        val scale = m.mapRadius(1f)
        val pad = 2
        val radius = max(1.2f, round * scale)
        // Look past the surface's own edge, so a cropped object is not bevelled along the crop.
        val over = radius.toInt() + pad
        val x0 = max(-over, box.left.toInt() - pad); val y0 = max(-over, box.top.toInt() - pad)
        val x1 = min(bw + over, ceil(box.right).toInt() + pad); val y1 = min(bh + over, ceil(box.bottom).toInt() + pad)
        val rw = x1 - x0; val rh = y1 - y0
        if (rw < 2 || rh < 2) return

        val mask = Bitmap.createBitmap(rw, rh, Bitmap.Config.ARGB_8888)
        val mp = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.BLACK }
        Canvas(mask).apply { translate(-x0.toFloat(), -y0.toFloat()); drawPath(device, mp) }
        val pixels = IntArray(rw * rh)
        mask.getPixels(pixels, 0, rw, 0, 0, rw, rh)

        val height = FloatArray(rw * rh) { if (pixels[it] ushr 24 > 127) 1e6f else 0f }
        distance(height, rw, rh)
        for (i in height.indices) {
            val t = clamp01(height[i] / radius)
            height[i] = radius * sqrt(max(0f, 1 - (1 - t) * (1 - t)))
        }
        // Round over the ridge where opposite edges meet.
        if (radius > 3f) blur(height, rw, rh, max(1, (radius * .16f).toInt()))

        val inv = Matrix().also { m.invert(it) }
        val v = FloatArray(9).also { inv.getValues(it) }
        val rough = stuff.bump?.let { bump ->
            FloatArray(rw * rh).also { out ->
                for (y in 0 until rh) for (x in 0 until rw) {
                    val i = y * rw + x
                    if (pixels[i] ushr 24 == 0) continue
                    val fx = x + x0 + .5f; val fy = y + y0 + .5f
                    out[i] = bump.at(v[0] * fx + v[1] * fy + v[2], v[3] * fx + v[4] * fy + v[5]) * scale
                }
            }
        }
        val light = mood
        val hx = light.lx; val hy = light.ly; val hz = light.lz + 1f
        val hl = 1f / sqrt(hx * hx + hy * hy + hz * hz)
        for (y in 0 until rh) for (x in 0 until rw) {
            val i = y * rw + x
            val a = pixels[i] ushr 24
            if (a == 0) continue
            val xa = if (x > 0) i - 1 else i; val xb = if (x < rw - 1) i + 1 else i
            val ya = if (y > 0) i - rw else i; val yb = if (y < rh - 1) i + rw else i
            var gx = (height[xb] - height[xa]) * .5f * depth
            var gy = (height[yb] - height[ya]) * .5f * depth
            if (rough != null) {
                // Neighbours outside the silhouette have no relief: use a one-sided slope there.
                val c = rough[i]
                gx += ((if (pixels[xb] ushr 24 == 0) c else rough[xb]) - (if (pixels[xa] ushr 24 == 0) c else rough[xa])) * .5f
                gy += ((if (pixels[yb] ushr 24 == 0) c else rough[yb]) - (if (pixels[ya] ushr 24 == 0) c else rough[ya])) * .5f
            }
            val nl = 1f / sqrt(gx * gx + gy * gy + 1f)
            val nx = -gx * nl; val ny = -gy * nl
            val lit = max(0f, (nx * light.lx + ny * light.ly + nl * light.lz + stuff.wrap) / (1 + stuff.wrap)) * light.keyPower
            val up = .5f - ny * .5f
            val rim = clamp01(height[i] / radius)
            val open = 1f - occlude * (1 - rim) * (1 - rim)
            val s = light.skyPower * (.45f + .55f * up) * open
            val b = light.bouncePower * (1 - up) * open
            val fx = x + x0 + .5f; val fy = y + y0 + .5f
            val base = stuff.albedo.at(v[0] * fx + v[1] * fy + v[2], v[3] * fx + v[4] * fy + v[5])
            var spec = 0f
            if (stuff.gloss > 0f) {
                spec = max(0f, (nx * hx + ny * hy + nl * hz) * hl).pow(stuff.tight) * stuff.gloss * light.keyPower
            }
            var lr = lit * light.key.rf + s * light.sky.rf + b * light.bounce.rf
            var lg = lit * light.key.gf + s * light.sky.gf + b * light.bounce.gf
            var lb = lit * light.key.bf + s * light.sky.bf + b * light.bounce.bf
            for (lamp in lamps) {
                val dx = lamp.x - left - fx / px; val dy = lamp.y - top - fy / px
                val d2 = dx * dx + dy * dy + lamp.z * lamp.z
                val face = max(0f, (nx * dx + ny * dy + nl * lamp.z) / sqrt(d2) + .25f) / 1.25f
                val p = lamp.power * face / (1f + d2 / (lamp.reach * lamp.reach))
                lr += p; lg += p * .70f; lb += p * .36f
            }
            pixels[i] = rgb(
                base.rf * lr + spec * light.key.rf, base.gf * lg + spec * light.key.gf, base.bf * lb + spec * light.key.bf,
            ).alpha(a / 255f * base.af)
        }
        stamp(pixels, rw, rh, x0, y0)
    }

    /** Runs a per-pixel painter over a unit rectangle and composites the result. */
    fun pixels(x: Float, y: Float, width: Float, height: Float, tex: Tex) {
        val x0 = max(0, ((x - left) * px).toInt()); val y0 = max(0, ((y - top) * px).toInt())
        val x1 = min(bw, ceil((x + width - left) * px).toInt()); val y1 = min(bh, ceil((y + height - top) * px).toInt())
        val rw = x1 - x0; val rh = y1 - y0
        if (rw < 1 || rh < 1) return
        val out = IntArray(rw * rh)
        for (j in 0 until rh) for (i in 0 until rw) out[j * rw + i] = tex.at((i + x0 + .5f) / px + left, (j + y0 + .5f) / px + top)
        stamp(out, rw, rh, x0, y0)
    }

    fun stamp(out: IntArray, rw: Int, rh: Int, x0: Int, y0: Int) {
        val image = Bitmap.createBitmap(rw, rh, Bitmap.Config.ARGB_8888)
        image.setPixels(out, 0, rw, 0, 0, rw, rh)
        canvas.save()
        canvas.setMatrix(null)
        canvas.drawBitmap(image, x0.toFloat(), y0.toFloat(), null)
        canvas.restore()
        image.recycle()
    }

    /** Like [pixels], but in the current transform and at [step] units per sample. For faint stains. */
    fun pixelsAt(x0: Float, y0: Float, x1: Float, y1: Float, step: Float, tex: Tex) {
        val nx = ((x1 - x0) / step).toInt(); val ny = ((y1 - y0) / step).toInt()
        val image = Bitmap.createBitmap(nx, ny, Bitmap.Config.ARGB_8888)
        for (j in 0 until ny) for (i in 0 until nx) image.setPixel(i, j, tex.at(x0 + (i + .5f) * step, y0 + (j + .5f) * step))
        paint.reset(); paint.isFilterBitmap = true
        canvas.drawBitmap(image, null, RectF(x0, y0, x1, y1), paint)
        image.recycle()
    }

    /** Fades what is already painted. The result of [keep] multiplies the alpha. */
    fun dissolve(keep: Bump) {
        val all = IntArray(bw * bh)
        bitmap.getPixels(all, 0, bw, 0, 0, bw, bh)
        for (j in 0 until bh) for (i in 0 until bw) {
            val k = j * bw + i
            if (all[k] ushr 24 == 0) continue
            all[k] = all[k].alpha(all[k].af * clamp01(keep.at((i + .5f) / px + left, (j + .5f) / px + top)))
        }
        bitmap.setPixels(all, 0, bw, 0, 0, bw, bh)
    }

    /** The colour an unlit-by-shape surface of this albedo shows in the mood, facing up by [up] and lit by [lit]. */
    fun lit(color: Int, lit: Float, up: Float = .7f): Int {
        val k = lit * mood.keyPower; val s = mood.skyPower * (.45f + .55f * up); val b = mood.bouncePower * (1 - up)
        return rgb(
            color.rf * (k * mood.key.rf + s * mood.sky.rf + b * mood.bounce.rf),
            color.gf * (k * mood.key.gf + s * mood.sky.gf + b * mood.bounce.gf),
            color.bf * (k * mood.key.bf + s * mood.sky.bf + b * mood.bounce.bf),
        ).alpha(color.af)
    }
}

/** A warm point light at ([x], [y]), [z] in front of the picture plane. */
internal class Lamp(val x: Float, val y: Float, val z: Float, val reach: Float, val power: Float)

/** Chamfer distance to the nearest zero, in pixels. The border counts as outside. */
internal fun distance(d: FloatArray, w: Int, h: Int) {
    val a = .9550f; val b = 1.3693f
    for (y in 0 until h) for (x in 0 until w) {
        val i = y * w + x
        if (d[i] == 0f) continue
        if (x == 0 || y == 0 || x == w - 1) { d[i] = a; continue }
        d[i] = min(min(d[i], d[i - 1] + a), min(d[i - w] + a, min(d[i - w - 1], d[i - w + 1]) + b))
    }
    for (y in h - 1 downTo 0) for (x in w - 1 downTo 0) {
        val i = y * w + x
        if (d[i] == 0f || x == 0 || x == w - 1) continue
        if (y == h - 1) { d[i] = min(d[i], a); continue }
        d[i] = min(min(d[i], d[i + 1] + a), min(d[i + w] + a, min(d[i + w - 1], d[i + w + 1]) + b))
    }
}

/** Three box passes: a close, linear-time stand-in for a Gaussian. */
internal fun blur(data: FloatArray, w: Int, h: Int, r: Int) {
    val line = FloatArray(max(w, h))
    fun pass(start: Int, step: Int, n: Int) {
        val span = 2 * r + 1
        var sum = 0f
        for (i in -r..r) if (i in 0 until n) sum += data[start + i * step]
        for (i in 0 until n) {
            line[i] = sum / span
            val out = i - r; val inn = i + r + 1
            if (out in 0 until n) sum -= data[start + out * step]
            if (inn in 0 until n) sum += data[start + inn * step]
        }
        for (i in 0 until n) data[start + i * step] = line[i]
    }
    repeat(3) {
        for (y in 0 until h) pass(y * w, 1, w)
        for (x in 0 until w) pass(x, w, h)
    }
}
