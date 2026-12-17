package com.rova.core.maps.ui

import com.rova.core.maps.MapPin
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdHeatCell
import com.rova.core.model.CrowdLevel
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.boolean
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class MapGeoJsonTest {

    private val cola = Coordinates(15.0539, 74.0306)

    private fun features(geoJson: String) = Json.parseToJsonElement(geoJson).jsonObject["features"]!!.jsonArray.map { it.jsonObject }

    @Test
    fun `every crowd level has its own marker shape`() {
        val shapes = listOf(CrowdLevel.LOW, CrowdLevel.MODERATE, CrowdLevel.HIGH, CrowdLevel.UNKNOWN).map(PinShape::forLevel)
        assertEquals(4, shapes.toSet().size)
        assertEquals("missing data is never drawn as low", PinShape.RING, PinShape.forLevel(null))
    }

    @Test
    fun `pins carry id, crowd shape and selection`() {
        val pins = listOf(
            MapPin("a", cola, "Cola Beach", CrowdLevel.LOW, selected = true),
            MapPin("b", cola, "Agonda", CrowdLevel.HIGH),
        )
        val out = features(MapGeoJson.pins(pins))
        val a = out[0]["properties"]!!.jsonObject
        assertEquals("a", a["id"]!!.jsonPrimitive.content)
        assertEquals("low", a["crowd"]!!.jsonPrimitive.content)
        assertEquals("rova-pin-low-selected", a["icon"]!!.jsonPrimitive.content)
        assertTrue(a["selected"]!!.jsonPrimitive.boolean)
        assertEquals("rova-pin-high", out[1]["properties"]!!.jsonObject["icon"]!!.jsonPrimitive.content)
        val coordinates = out[0]["geometry"]!!.jsonObject["coordinates"]!!.jsonArray
        assertEquals("GeoJSON order is longitude, latitude", 74.0306, coordinates[0].jsonPrimitive.double, 0.0)
    }

    @Test
    fun `heat layer skips cells without usable data`() {
        val cells = listOf(
            CrowdHeatCell(cola, 250.0, CrowdLevel.HIGH, CrowdClassification.OBSERVED),
            CrowdHeatCell(cola, 250.0, CrowdLevel.UNKNOWN, CrowdClassification.ESTIMATED),
            CrowdHeatCell(cola, 250.0, CrowdLevel.LOW, CrowdClassification.UNAVAILABLE),
        )
        val out = features(MapGeoJson.heat(cells))
        assertEquals(1, out.size)
        assertEquals(1.0, out.single()["properties"]!!.jsonObject["weight"]!!.jsonPrimitive.double, 0.0)
    }

    @Test
    fun `outline accepts geometries and features and never invents one`() {
        val polygon = """{"type":"Polygon","coordinates":[[[73.9,15.0],[74.1,15.0],[74.1,15.2],[73.9,15.0]]]}"""
        assertEquals(1, features(MapGeoJson.outline(polygon)).size)
        assertEquals(MapGeoJson.EMPTY, MapGeoJson.outline(null))
        assertEquals(MapGeoJson.EMPTY, MapGeoJson.outline("""{"type":"Point","coordinates":[1,2]}"""))
        assertEquals(MapGeoJson.EMPTY, MapGeoJson.outline("not json"))
    }

    @Test
    fun `accuracy circle radius scales with accuracy`() {
        val small = MapGeoJson.accuracyRadiusPxAtZ22(15.0, 10f)
        val large = MapGeoJson.accuracyRadiusPxAtZ22(15.0, 100f)
        assertTrue(small > 0)
        assertEquals(10.0, large / small, 1e-9)
    }
}
