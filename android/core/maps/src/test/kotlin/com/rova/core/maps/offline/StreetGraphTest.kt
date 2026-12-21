package com.rova.core.maps.offline

import com.rova.core.model.Coordinates
import java.io.File
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Assume.assumeTrue
import org.junit.Test

class StreetGraphTest {
    @Test fun realMargaoStreets() = runBlocking {
        val file = File("../../devtools/maps/data/Goa.tsv")
        assumeTrue(file.isFile)
        val graph = StreetGraph.read(file)
        val bus = Coordinates(15.2741821, 73.9572573)
        val market = Coordinates(15.2854284, 73.9580290)
        val car = requireNotNull(graph.plan(bus, market, false))
        val walk = requireNotNull(graph.plan(bus, market, true))
        assertTrue(car.shape.size > 5 && walk.shape.size > 5)
        assertTrue(car.meters > 1200 && walk.meters > 1200)
        assertTrue(car.seconds < walk.seconds)
        assertNull(graph.plan(bus, bus, true))
        assertNull(graph.plan(bus, Coordinates(18.93, 72.83), false))
    }
}
