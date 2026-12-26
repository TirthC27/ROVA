package com.rova.core.location.geometry

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** SPEC_V2 §24 venue geometry cases. 0.001 degree is about 111 m north-south. */
class VenueShapeTest {
    private fun ring(south: Double, west: Double, north: Double, east: Double) =
        "[[$west,$south],[$east,$south],[$east,$north],[$west,$north],[$west,$south]]"

    private fun shape(type: String, coordinates: String) =
        VenueShape.parse(Json.parseToJsonElement("""{"type":"$type","coordinates":$coordinates}""").jsonObject)

    private fun square(south: Double, west: Double, north: Double, east: Double) =
        shape("Polygon", "[${ring(south, west, north, east)}]")!!

    private val beach = square(15.555, 73.750, 15.560, 73.752)

    private fun select(position: GeoPoint, accuracy: Double = 10.0, vararg venues: Pair<String, VenueShape>) =
        selectVenue(venues.map { VenueCandidate(it.first, it.second) }, position, accuracy)

    private val inBeach = GeoPoint(15.5575, 73.751)

    @Test
    fun insideAMappedVenue() {
        assertEquals(VenueSelection.Inside("beach"), select(inBeach, 10.0, "beach" to beach))
    }

    @Test
    fun outsideTheHotelNextDoorAndTheRoadAreNotCounted() {
        // About 100 m east of the beach (a hotel), and a road just north of it.
        assertEquals(VenueSelection.Outside, select(GeoPoint(15.5575, 73.753), 10.0, "beach" to beach))
        assertEquals(VenueSelection.Outside, select(GeoPoint(15.5601, 73.751), 10.0, "beach" to beach))
    }

    @Test
    fun theBoundaryEdgeAndAnUncertaintyCircleAcrossItAreUncertain() {
        // Exactly on the edge: never counted.
        assertTrue(select(GeoPoint(15.5600, 73.751), 10.0, "beach" to beach) !is VenueSelection.Inside)
        // About 11 m inside the northern edge, with 30 m accuracy.
        assertEquals(VenueSelection.Uncertain, select(GeoPoint(15.5599, 73.751), 30.0, "beach" to beach))
        assertEquals(VenueSelection.Inside("beach"), select(GeoPoint(15.5599, 73.751), 8.0, "beach" to beach))
    }

    @Test
    fun poorAccuracyInTheMiddleOfASmallVenueIsUncertain() {
        assertEquals(VenueSelection.Uncertain, select(inBeach, 150.0, "beach" to beach))
    }

    @Test
    fun holesAreOutside() {
        val courtyard = shape("Polygon", "[${ring(15.0, 73.0, 15.01, 73.01)},${ring(15.004, 73.004, 15.006, 73.006)}]")!!
        assertEquals(VenueSelection.Outside, select(GeoPoint(15.005, 73.005), 10.0, "v" to courtyard))
        assertEquals(VenueSelection.Inside("v"), select(GeoPoint(15.002, 73.002), 10.0, "v" to courtyard))
        // Near the hole's edge.
        assertEquals(VenueSelection.Uncertain, select(GeoPoint(15.0039, 73.005), 20.0, "v" to courtyard))
    }

    @Test
    fun anyPartOfAMultipolygonCounts() {
        val parts = shape("MultiPolygon", "[[${ring(15.0, 73.0, 15.002, 73.002)}],[${ring(15.01, 73.01, 15.012, 73.012)}]]")!!
        assertEquals(VenueSelection.Inside("v"), select(GeoPoint(15.011, 73.011), 10.0, "v" to parts))
        assertEquals(VenueSelection.Outside, select(GeoPoint(15.006, 73.006), 10.0, "v" to parts))
    }

    @Test
    fun overlapPrefersTheClearlySmallerVenueAndSkipsWhenAmbiguous() {
        val park = square(15.0, 73.0, 15.01, 73.01)
        val museum = square(15.004, 73.004, 15.006, 73.006)
        assertEquals(VenueSelection.Inside("museum"), select(GeoPoint(15.005, 73.005), 10.0, "park" to park, "museum" to museum))
        val twin = square(15.004, 73.004, 15.0061, 73.0061)
        assertEquals(VenueSelection.Uncertain, select(GeoPoint(15.005, 73.005), 10.0, "twin" to twin, "museum" to museum))
        // The smallest fails the margin: the larger one is not counted instead.
        assertEquals(VenueSelection.Uncertain, select(GeoPoint(15.00401, 73.005), 20.0, "park" to park, "museum" to museum))
    }

    @Test
    fun pointOnlyAndInvalidGeometryAreRejected() {
        assertNull(shape("Point", "[73.0,15.0]"))
        assertNull(shape("Polygon", "[]"))
        assertNull(shape("MultiPolygon", "[]"))
        assertNull(shape("Polygon", "[[[73,15],[74,15],[73,15]]]"))
        assertNull(shape("Polygon", "[[[73,15],[74,15],[74,16],[73,16]]]"))
        assertNull(shape("Polygon", "[[[73,95],[74,15],[74,16],[73,95]]]"))
    }

    @Test
    fun areaAndDistanceAreInMeters() {
        assertEquals(111.2 * 111.2 * Math.cos(Math.toRadians(15.0)), square(15.0, 73.0, 15.001, 73.001).areaSquareMeters, 100.0)
        assertEquals(111.2, distanceMeters(GeoPoint(15.0, 73.0), GeoPoint(15.001, 73.0)), 0.5)
    }

    @Test
    fun gridCellsUseTheContractFormula() {
        // Baga and Calangute are in g1:1055:2537 (contract §2).
        val baga = GeoPoint(15.55737, 73.75098)
        assertEquals("g1:1055:2537", GridCells.cellId(baga))
        val cells = GridCells.cellsWithin(baga, 7_500.0, 20)
        assertEquals("g1:1055:2537", cells.first())
        assertTrue(cells.containsAll(listOf("g1:1054:2537", "g1:1056:2537", "g1:1055:2538")))
        assertTrue(cells.size in 4..9)
        assertEquals(10, GridCells.cellsWithin(GeoPoint(78.0, 15.0), 7_500.0, 10).size)
    }
}
