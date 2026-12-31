package com.rova.feature.creator.art

import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin

/** Brush history in stage units. A new sample inherits the momentum of the last one. */
internal class LeafBrush {
    private class Point(var x: Float = 0f, var y: Float = 0f, var bend: Float = 0f, var velocity: Float = 0f)
    private val points = Array(6) { Point() }
    private var current = 0
    private var anchorX = 0f
    private var anchorY = 0f
    private var held = false
    var active = false
        private set

    fun contact(x: Float, y: Float) {
        val previous = points[current]
        val dx = x - anchorX
        val dy = y - anchorY
        if (!held || dx*dx + dy*dy > 24f*24f) {
            anchorX = x
            anchorY = y
            current = (current + 1) % points.size
            points[current].apply {
                bend = if (held) previous.bend * .64f else 0f
                velocity = if (held) previous.velocity * .64f else 7f
            }
            if (held) {
                previous.bend *= .36f
                previous.velocity *= .36f
            }
        }
        points[current].x = x
        points[current].y = y
        active = true
        held = true
    }

    fun release() { held = false }

    fun step(seconds: Float) {
        if (!active) return
        var left = seconds.coerceIn(0f, .3f)
        while (left > 0f) {
            val dt = minOf(left, 1f/120)
            left -= dt
            active = held
            for (i in points.indices) {
                val p = points[i]
                val target = if (held && i == current) 1f else 0f
                p.velocity += ((target - p.bend) * 388f - p.velocity * 25f) * dt
                p.bend += p.velocity * dt
                if (abs(target - p.bend) < .001f && abs(p.velocity) < .02f) {
                    p.velocity = 0f
                    p.bend = target
                } else active = true
            }
        }
    }

    fun displacement(x: Float, y: Float, horizontal: Boolean): Float {
        if (!active) return 0f
        var sum = 0f
        for (p in points) {
            if (p.bend == 0f) continue
            val dx = x - p.x
            val dy = y - p.y
            val taper = 1f - (dx*dx + dy*dy) / (115f * 115f)
            if (taper > 0f) sum += (if (horizontal) dx else dy) * taper * taper * p.bend
        }
        return (sum * (3.49f / 115f)).coerceIn(-1f, 1f)
    }
}

internal enum class Movement { Leaves, Branch, Mist, Cloth, Sea, Chest }

internal data class WindZone(
    val x: Float, val y: Float, val rx: Float, val ry: Float,
    val reach: Float, val kind: Movement = Movement.Leaves,
) {
    fun weight(px: Float, py: Float): Float {
        val u = (px - x) / rx
        val v = (py - y) / ry
        val t = ((1f - u*u - v*v) * 1.55f).coerceIn(0f, 1f)
        val root = when (kind) {
            Movement.Leaves -> .69f - .7f * v
            Movement.Cloth, Movement.Branch -> .62f + .68f * u
            else -> 1f
        }.coerceIn(0f, 1f)
        return t*t*(3f - 2f*t) * root*root*(3f - 2f*root)
    }
}

/** Each zone belongs to one transparent piece. Adjacent layers cannot be displaced by it. */
internal fun windZones(id: String, alpine: Boolean, form: Boolean, w: Float, h: Float): List<WindZone> {
    if (form) return when (id) {
        "mist" -> listOf(WindZone(w*.5f, h*.5f, w*.5f, h*.5f, 1.1f, Movement.Mist))
        "leaves", "leaves-right", "bloom-left", "bloom-right", "bough", "flowers", "fronds" ->
            listOf(WindZone(w*.48f, h*.48f, w*.5f, h*.5f, .95f))
        else -> emptyList()
    }
    fun plant(x: Int, y: Int, rx: Int, ry: Int, reach: Float) =
        WindZone(x.toFloat(), y.toFloat(), rx.toFloat(), ry.toFloat(), reach)
    return when (id) {
        "corner-left" -> if (alpine) listOf(plant(108, 1468, 102, 110, 4f), plant(201, 1475, 65, 91, 3f),
            plant(78, 1623, 69, 80, 2.4f)) else listOf(plant(85, 1479, 81, 107, 4f),
            plant(177, 1514, 65, 85, 3.3f), plant(73, 1683, 67, 72, 2.8f))
        "corner-right" -> listOf(plant(735, 1561, 99, 79, 3f), plant(846, 1557, 43, 80, 2.3f))
        "meadow-left" -> listOf(plant(75, 1097, 71, 83, 3.5f), plant(157, 1130, 52, 61, 2.5f))
        // These bands share pixels with the trail. Keep each footprint clear of its bends.
        "ground0" -> listOf(plant(382, 900, 82, 47, 1.6f))
        "ground1" -> listOf(plant(477, 1146, 54, 36, 1.6f), plant(421, 1335, 49, 42, 1.3f))
        "ground2" -> listOf(plant(255, 1454, 47, 34, 1.9f))
        "sprig" -> listOf(WindZone(38f, 210f, 36f, 45f, 1.6f, Movement.Branch))
        "canopy" -> listOf(WindZone(126f, 351f, 108f, 72f, 3.8f, Movement.Branch),
            WindZone(115f, 471f, 99f, 74f, 3.15f, Movement.Branch))
        "jungle" -> listOf(plant(79, 536, 73, 101, 2.4f), plant(297, 608, 96, 81, 2.1f))
        "palm-right" -> listOf(plant(810, 778, 60, 68, 2.5f), plant(853, 942, 34, 66, 1.8f))
        "pines-near" -> listOf(plant(84, 427, 27, 74, 1.45f), plant(120, 550, 22, 75, 1.5f))
        "pine-right" -> listOf(plant(813, 749, 26, 92, 1.65f), plant(869, 800, 20, 91, 1.5f))
        "mist-far" -> listOf(WindZone(305f, 550f, 294f, 89f, 4f, Movement.Mist))
        "mist-near" -> listOf(WindZone(361f, 686f, 350f, 96f, 3f, Movement.Mist))
        "flag" -> listOf(WindZone(775f, 768f, 26f, 23f, 2.25f, Movement.Cloth))
        "sea" -> listOf(WindZone(635f, 716f, 246f, 176f, 1.6f, Movement.Sea))
        "dog", "dog-lit" -> listOf(WindZone(706f, 1320f, 61f, 58f, .7f, Movement.Chest))
        else -> emptyList()
    }
}

/** Vertices and phase offsets are retained. No crops, bitmap copies or per-pixel CPU work. */
internal class PieceMesh(
    zones: List<WindZone>, val width: Float, val height: Float, x: Float, y: Float, unit: Float,
) {
    private val spacing = if (zones.first().kind == Movement.Cloth) 4f else 13f
    val cols = (width / (unit * spacing)).toInt().coerceIn(6, 90)
    val rows = (height / (unit * spacing)).toInt().coerceIn(6, 90)
    val vertices = FloatArray((cols + 1) * (rows + 1) * 2)
    private class Vertex(val i: Int, val x: Float, val y: Float, val stageX: Float, val stageY: Float,
                         val weight: Float, val sine: Float, val cosine: Float)
    private class Group(val zone: WindZone, val vertices: ArrayList<Vertex> = ArrayList())
    private val groups = zones.map { Group(it) }.toTypedArray()

    init {
        for (j in 0..rows) for (k in 0..cols) {
            val i = 2 * (j * (cols+1) + k)
            val px = width * k / cols
            val py = height * j / rows
            vertices[i] = px
            vertices[i+1] = py
            if (j == 0 || k == 0 || j == rows || k == cols) continue
            val sx = (px + x) / unit
            val sy = (py + y) / unit
            for (group in groups) {
                val z = group.zone
                val weight = z.weight(sx, sy)
                if (weight <= 0f) continue
                val phase = when (z.kind) {
                    Movement.Cloth -> -.12f * (sx - z.x)
                    Movement.Sea -> .028f * sx + .124f * sy
                    Movement.Leaves, Movement.Branch -> .012f * (sx - z.x) + .009f * (sy - z.y)
                    else -> 0f
                }
                group.vertices.add(Vertex(i, px, py, sx, sy, weight * z.reach * unit, sin(phase), cos(phase)))
            }
        }
    }

    fun update(t: Float, brush: LeafBrush) {
        for (group in groups) {
            val z = group.zone
            val phase = z.x * .037f + z.y * .006f
            val speed = when (z.kind) {
                Movement.Mist -> .23f
                Movement.Cloth -> 3.65f
                Movement.Chest -> 1.75f
                else -> 1.35f + sin(phase) * .33f
            }
            val a = t * speed + phase
            val s = sin(a)
            val c = cos(a)
            val gust = .77f + sin(a * .43f - phase) * .23f
            for (n in group.vertices.indices) {
                val v = group.vertices[n]
                val wave = s * v.cosine + c * v.sine
                var dx = 0f
                var dy = 0f
                when (z.kind) {
                    Movement.Leaves, Movement.Branch -> {
                        dx = wave * gust
                        dy = c * if (z.kind == Movement.Branch) .66f else .15f
                        if (brush.active) {
                            dx += brush.displacement(v.stageX, v.stageY, true) * 2.8f
                            dy += brush.displacement(v.stageX, v.stageY, false) * 1.8f
                        }
                    }
                    Movement.Mist -> dx = wave
                    else -> dy = wave
                }
                vertices[v.i] = v.x + dx * v.weight
                vertices[v.i+1] = v.y + dy * v.weight
            }
        }
    }
}
