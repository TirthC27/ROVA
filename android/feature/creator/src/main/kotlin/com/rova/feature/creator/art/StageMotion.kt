package com.rova.feature.creator.art

import android.graphics.BitmapShader
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RuntimeShader
import android.graphics.Shader
import androidx.compose.animation.core.withInfiniteAnimationFrameNanos
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.currentStateAsState
import com.rova.core.designsystem.theme.RovaTheme
import kotlin.math.sin

/** Passive final-pass observer. The parent scroller and every native control get first refusal. */
internal fun Modifier.brushLeaves(brush: LeafBrush, enabled: Boolean): Modifier {
    if (!enabled) return this
    return pointerInput(brush) {
        awaitEachGesture {
            val down = awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Final)
            if (down.isConsumed || currentEvent.changes.size != 1 || size.width == 0) return@awaitEachGesture
            val width = size.width
            val unit = STAGE / width
            brush.contact(down.position.x * unit, down.position.y * unit)
            try {
                while (true) {
                    val p = awaitPointerEvent(PointerEventPass.Final).changes.singleOrNull() ?: break
                    if (p.isConsumed || !p.pressed || down.id != p.id || size.width != width) break
                    brush.contact(p.position.x * unit, p.position.y * unit)
                }
            } finally { brush.release() }
        }
    }
}

internal class StageMotion(art: StageArt, mood: Mood) {
    val brush = LeafBrush()
    val seconds = mutableFloatStateOf(0f)
    val form = art.name.startsWith("form-")
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)
    private val meshes = Array(art.pieces.size) { i ->
        val p = art.pieces[i]
        val w = p.image.width.toFloat()
        val h = p.image.height.toFloat()
        val zones = windZones(p.id, mood.alpine, form, w / art.unit, h / art.unit)
        if (zones.isEmpty()) null else PieceMesh(zones, w, h, if (form) 0f else p.x,
            if (form) 0f else p.y, art.unit)
    }
    private val effects = Array(art.pieces.size) { i ->
        val p = art.pieces[i]
        if (!form && (p.id == "sea" || p.id == "sky" && mood.night)) {
            runCatching { PixelMotion(p, art.unit, mood.night) }.getOrNull()
        } else null
    }

    fun draw(canvas: Canvas, i: Int, p: Drawn, alpha: Float, t: Float): Boolean {
        val effect = effects[i]
        val mesh = meshes[i]
        if (effect != null && canvas.isHardwareAccelerated) {
            effect.draw(canvas, p, alpha, t)
        } else if (mesh != null) {
            mesh.update(t, brush)
            val count = canvas.save()
            canvas.translate(p.x, p.y)
            paint.alpha = (alpha * 255f + .5f).toInt().coerceIn(0, 255)
            canvas.drawBitmapMesh(p.image.asAndroidBitmap(), mesh.cols, mesh.rows, mesh.vertices, 0, null, 0, paint)
            canvas.restoreToCount(count)
        } else return false
        return true
    }

    fun shimmer(group: String, t: Float): Float {
        if (group == "beam" || group == "benefits") return 1f
        val phase = group.hashCode() % 17
        return .977f + .015f * sin(t * 3.1f + phase) + .008f * sin(t * 5.2f - phase)
    }
}

/** No clock for offscreen, unfocused or motion-disabled scenes. Only Canvas reads the clock. */
@Composable
internal fun rememberStageMotion(art: StageArt, visible: Boolean): StageMotion? {
    val lifecycle by LocalLifecycleOwner.current.lifecycle.currentStateAsState()
    if (RovaTheme.motion.reducedMotion || !visible || lifecycle != Lifecycle.State.RESUMED ||
        !LocalWindowInfo.current.isWindowFocused) return null
    val mood = rememberMood()
    val motion = remember(art, mood) { StageMotion(art, mood) }
    LaunchedEffect(motion) {
        var previous = 0L
        var last = 0L
        var slow = 0
        while (true) {
            withInfiniteAnimationFrameNanos { now ->
                slow = (slow + if (now - previous > 26_000_000L) 2 else -1).coerceIn(0, 60)
                previous = now
                val interval = when {
                    motion.form -> 65_000_000L
                    motion.brush.active -> 15_000_000L
                    slow > 36 -> 47_000_000L
                    else -> 31_000_000L
                }
                if (last == 0L) last = now
                if (now - last >= interval) {
                    val dt = minOf(now - last, 70_000_000L) * 1e-9f
                    motion.brush.step(dt)
                    motion.seconds.floatValue += dt
                    last = now
                }
            }
        }
    }
    return motion
}

/** Sample an existing transparent piece directly. No render-to-texture or generated assets. */
private class PixelMotion(p: Drawn, private val unit: Float, night: Boolean) {
    private val program = RuntimeShader(if (p.id == "sea") WATER else STARS).apply {
        val texture = BitmapShader(p.image.asAndroidBitmap(), Shader.TileMode.CLAMP, Shader.TileMode.CLAMP)
        texture.setFilterMode(BitmapShader.FILTER_MODE_LINEAR)
        setInputShader("source", texture)
        setFloatUniform("unit", unit)
        if (p.id == "sea") setFloatUniform("moon", if (night) 1f else 0f)
    }
    private val paint = Paint().apply { shader = program }

    fun draw(canvas: Canvas, p: Drawn, alpha: Float, time: Float) {
        program.setFloatUniform("t", time)
        paint.alpha = (alpha * 255f + .5f).toInt().coerceIn(0, 255)
        val checkpoint = canvas.save()
        canvas.translate(p.x, p.y)
        canvas.drawRect(0f, 0f, p.image.width.toFloat(), p.image.height.toFloat(), paint)
        canvas.restoreToCount(checkpoint)
    }

    private companion object {
        const val WATER = """
            uniform shader source;
            uniform float unit, t, moon;
            half4 main(float2 pixel) {
                float2 p = pixel / unit;
                float edge = smoothstep(8.0, 42.0, p.y) * (1.0 - smoothstep(335.0,410.0,p.y));
                float surge = sin(p.y * .21 + p.x * .016 - t * 1.64);
                float swell = sin(p.y * .056 + p.x * .032 + t * .83);
                float2 shift = float2(.75*swell, surge + .44*swell);
                half4 original = source.eval(pixel + shift * edge * unit);
                float sheen = (.02 + moon*.038) * swell * edge;
                return half4(min(original.rgb * half(1.0+sheen), half3(original.a)), original.a);
            }
        """
        const val STARS = """
            uniform shader source;
            uniform float t, unit;
            half4 main(float2 pixel) {
                float2 p = pixel / unit;
                half4 original = source.eval(pixel);
                float bright = smoothstep(.56, .91, float(original.b));
                float nearMoon = min(distance(p,float2(508,78)),distance(p,float2(424,330)));
                float blink = .10 + .10*sin(.13*p.x + .11*p.y + t*(1.24 + .32*sin(p.x*.04)));
                float fade = bright * blink * smoothstep(35.,50.,nearMoon);
                return half4(original.rgb * half(1.-fade),original.a);
            }
        """
    }
}
