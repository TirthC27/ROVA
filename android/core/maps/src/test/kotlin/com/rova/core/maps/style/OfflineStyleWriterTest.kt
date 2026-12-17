package com.rova.core.maps.style

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

class OfflineStyleWriterTest {

    /** The committed ROVA template (core/maps/src/main/assets). */
    private val template = File("src/main/assets/rova-map/style-light.template.json").readText()

    private val tilesPath = "/data/user/0/com.rova.app.demo.debug/files/offline_maps/r1/3/tiles.pmtiles"

    @Test
    fun `template is rewritten to the installed package and bundled glyphs`() {
        val out = OfflineStyleWriter.write(
            style = template,
            tilesPath = tilesPath,
            glyphsUrl = "asset://rova-map/fonts/{fontstack}/{range}.pbf",
            spriteUrl = "asset://rova-map/sprites/light",
            attribution = "Protomaps © OpenStreetMap contributors",
        )
        assertFalse("no placeholder may survive", out.contains("{{"))
        assertFalse("offline style makes no network request", out.contains("http://") || out.contains("https://"))
        val root = Json.parseToJsonElement(out).jsonObject
        val basemap = root["sources"]!!.jsonObject["basemap"]!!.jsonObject
        assertEquals("pmtiles://file://$tilesPath", basemap["url"]!!.jsonPrimitive.content)
        assertEquals("Protomaps © OpenStreetMap contributors", basemap["attribution"]!!.jsonPrimitive.content)
        assertEquals("asset://rova-map/fonts/{fontstack}/{range}.pbf", root["glyphs"]!!.jsonPrimitive.content)
        assertEquals("asset://rova-map/sprites/light", root["sprite"]!!.jsonPrimitive.content)
        assertTrue(root["layers"]!!.jsonArray.any { it.jsonObject["type"]!!.jsonPrimitive.content == "symbol" })
    }

    @Test
    fun `without any glyphs text layers are removed instead of failing`() {
        val out = OfflineStyleWriter.write(template, tilesPath, glyphsUrl = null, spriteUrl = null, attribution = "OSM")
        val root = Json.parseToJsonElement(out).jsonObject
        assertFalse(root.containsKey("glyphs"))
        assertFalse(root.containsKey("sprite"))
        val types = root["layers"]!!.jsonArray.map { it.jsonObject["type"]!!.jsonPrimitive.content }
        assertFalse(types.contains("symbol"))
        assertTrue(types.contains("fill"))
    }

    @Test
    fun `server styles lose remote sources and tile templates`() {
        val server = """
            {"version":8,"glyphs":"https://cdn.example/{fontstack}/{range}.pbf",
             "sources":{
               "osm":{"type":"vector","tiles":["https://tiles.example/{z}/{x}/{y}.mvt"]},
               "remote":{"type":"geojson","data":"https://example/data.geojson"},
               "inline":{"type":"geojson","data":{"type":"FeatureCollection","features":[]}}},
             "layers":[
               {"id":"a","type":"fill","source":"osm","source-layer":"water"},
               {"id":"b","type":"circle","source":"remote"},
               {"id":"c","type":"circle","source":"inline"}]}
        """.trimIndent()
        val out = OfflineStyleWriter.write(server, tilesPath, glyphsUrl = "file:///x/glyphs/{fontstack}/{range}.pbf", spriteUrl = null, attribution = "OSM")
        val root = Json.parseToJsonElement(out).jsonObject
        val sources = root["sources"]!!.jsonObject
        assertEquals(setOf("osm", "inline"), sources.keys)
        assertFalse(sources["osm"]!!.jsonObject.containsKey("tiles"))
        assertEquals(listOf("a", "c"), root["layers"]!!.jsonArray.map { it.jsonObject["id"]!!.jsonPrimitive.content })
        assertFalse(out.contains("https://"))
    }

    @Test
    fun `attribution HTML becomes plain text`() {
        val html = "<a href=\"https://protomaps.com\">Protomaps</a> &copy; <a href=\"https://www.openstreetmap.org/copyright\">OpenStreetMap</a> contributors"
        assertEquals("Protomaps \u00A9 OpenStreetMap contributors", AttributionText.plain(html))
        assertEquals("A · B", AttributionText.combine(listOf("A", "<b>B</b>", "A", "")))
    }
}
