package com.rova.core.maps.offline

import com.rova.core.model.Coordinates
import com.rova.core.model.GeoBounds
import java.io.File
import java.util.PriorityQueue
import kotlin.math.*
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

data class RoutePlan(val shape: List<Coordinates>, val meters: Double, val seconds: Double)

private fun Coordinates.distance(other: Coordinates): Double {
    val a = Math.toRadians(latitude)
    val b = Math.toRadians(other.latitude)
    val y = sin((b-a)/2)
    val x = sin(Math.toRadians(other.longitude-longitude)/2)
    return 12_742_000 * asin(sqrt((y*y + x*x*cos(a)*cos(b)).coerceIn(0.0,1.0)))
}

/** Directed shortest-time paths over the optional street extract. No straight-line fallback. */
class StreetGraph private constructor(private val bounds: GeoBounds, private val nodes: Map<Long, Node>) {
    private class Node(val point: Coordinates) {
        val edges = mutableListOf<Edge>()
    }
    private data class Edge(val to: Node, val meters: Double, val speed: Int, val walk: Boolean)
    private data class Visit(val node: Node, val time: Double)

    companion object {
        suspend fun read(file: File): StreetGraph = file.bufferedReader().use { reader ->
            val head = reader.readLine().split('\t')
            require(head.first() == "ROVA1")
            val bounds = GeoBounds(head[1].toDouble(),head[2].toDouble(),head[3].toDouble(),head[4].toDouble())
            val nodes = mutableMapOf<Long, Node>()
            var count = 0
            while (true) {
                val row = reader.readLine()?.split('\t') ?: break
                if (++count % 512 == 0) currentCoroutineContext().ensureActive()
                require(count < 800_000)
                when (row.first()) {
                    "N" -> {
                        val point = Coordinates(row[2].toDouble(), row[3].toDouble())
                        require(point.latitude in bounds.south..bounds.north && point.longitude in bounds.west..bounds.east)
                        nodes[row[1].toLong()] = Node(point)
                    }
                    "E" -> {
                        val from = nodes.getValue(row[1].toLong())
                        val to = nodes.getValue(row[2].toLong())
                        val speed = row[3].toInt()
                        require(speed in 0..150)
                        from.edges.add(Edge(to, from.point.distance(to.point), speed, row[4] == "1"))
                    }
                    else -> error("Bad routing file")
                }
            }
            require(nodes.isNotEmpty())
            StreetGraph(bounds, nodes)
        }
    }

    suspend fun plan(from: Coordinates, to: Coordinates, walking: Boolean): RoutePlan? {
        fun nearest(p: Coordinates): Node? {
            if (p.latitude !in bounds.south..bounds.north || p.longitude !in bounds.west..bounds.east) return null
            return nodes.values.asSequence().filter { n -> n.edges.any { if (walking) it.walk else it.speed > 0 } }
                .minByOrNull { p.distance(it.point) }?.takeIf { it.point.distance(p) <= 120 }
        }
        val start = nearest(from) ?: return null
        val end = nearest(to) ?: return null
        if (start == end) return null
        val prior = mutableMapOf<Node, Node>()
        val best = mutableMapOf(start to 0.0)
        val queue = PriorityQueue(compareBy(Visit::time))
        queue.add(Visit(start, 0.0))
        val context = currentCoroutineContext()
        while (queue.isNotEmpty()) {
            context.ensureActive()
            val (here, time) = queue.remove()
            if (time > best.getValue(here)) continue
            if (here == end) {
                val points = generateSequence(end) { prior[it] }.map { it.point }.toList().asReversed()
                return RoutePlan(points, points.zipWithNext { a, b -> a.distance(b) }.sum(), time)
            }
            for (edge in here.edges) {
                val speed = if (walking) { if (edge.walk) 4.8 else 0.0 } else edge.speed.toDouble()
                if (speed <= 0) continue
                val next = time + edge.meters * 3.6 / speed
                if (next >= (best[edge.to] ?: Double.POSITIVE_INFINITY)) continue
                prior[edge.to] = here
                best[edge.to] = next
                queue.add(Visit(edge.to, next))
            }
        }
        return null
    }
}
