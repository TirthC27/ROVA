package com.rova.core.maps.style

import android.content.Context
import com.rova.core.model.VisualTheme
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

/** Reuse verified archive URLs, glyphs, filters, symbols and provider zoom expressions. */
internal suspend fun ResolvedMapStyle.themed(context: Context, theme: VisualTheme, simple: Boolean): ResolvedMapStyle {
    val ready = this as? ResolvedMapStyle.Ready ?: return this
    val json = (ready.spec as? MapStyleSpec.Json)?.json ?: return this
    if (!json.contains("\"layers\"")) return ready
    return withContext(Dispatchers.Default) {
        val style = JSONObject(json)
        val layers = style.optJSONArray("layers") ?: return@withContext ready
        val name = if (theme == VisualTheme.MOUNTAIN) "alpine" else "coastal"
        val palette = context.assets.open("rova-map/rova-$name-v1.json").bufferedReader().use { JSONObject(it.readText()) }
        fun color(key: String) = palette.getString(key)
        for (i in 0 until layers.length()) {
            val layer = layers.getJSONObject(i)
            val id = layer.getString("id")
            val source = layer.optString("source-layer")
            val paint = layer.optJSONObject("paint") ?: JSONObject().also { layer.put("paint", it) }
            when (layer.getString("type")) {
                "background" -> paint.put("background-color", color("land"))
                "fill" -> when {
                    id == "earth" -> paint.put("fill-color", color("land"))
                    id == "landcover" || id == "landuse" -> {
                        val colors = JSONArray().put("match").put(JSONArray().put("get").put("kind"))
                        for ((kind, key) in mapOf("forest" to "forest", "wood" to "trees", "park" to "trees",
                                "scrub" to "scrub", "grassland" to "grass", "urban_area" to "urban",
                                "residential" to "urban", "beach" to "sand", "farmland" to "grass")) {
                            colors.put(kind).put(color(key))
                        }
                        paint.put("fill-color", colors.put(color("land")))
                        paint.put("fill-opacity", .87)
                    }
                    source == "water" -> paint.put("fill-color", color("water"))
                    source == "buildings" -> paint.put("fill-color", color("building"))
                    id.contains("beach") || id.contains("sand") -> paint.put("fill-color", color("sand"))
                    id.contains("park") || id.contains("green") || id.contains("grass") || id.contains("farm") -> paint.put("fill-color", color("trees"))
                    source == "landuse" -> paint.put("fill-color", color("urban"))
                }
                "line" -> when (source) {
                    "" -> if (id == "rova-contours") paint.put("line-color", color("contour"))
                    "water" -> paint.put("line-color", color("water"))
                    "roads" -> paint.put("line-color", color(when {
                        "casing" in id -> "building"
                        "major" in id || "highway" in id -> "major"
                        else -> "minor"
                    }))
                    "contour", "contours" -> paint.put("line-color", color("contour")).put("line-opacity", .52)
                }
                "symbol" -> {
                    paint.put("text-color", color("label")).put("text-halo-color", color("minor"))
                    if (simple && source in setOf("pois", "buildings", "roads")) {
                        val layout = layer.optJSONObject("layout") ?: JSONObject().also { layer.put("layout", it) }
                        layout.put("visibility", "none")
                    }
                }
            }
        }
        ready.copy(spec = MapStyleSpec.Json(style.toString()))
    }
}

/** Relief is a separately checksummed GeoJSON file from a real DEM. */
internal fun withRelief(json: String, uri: String): String {
    val style = JSONObject(json)
    style.getJSONObject("sources").put("rova-relief", JSONObject().put("type","geojson").put("data",uri))
    val layers = style.getJSONArray("layers")
    val result = JSONArray()
    var added = false
    for (i in 0 until layers.length()) {
        val layer = layers.getJSONObject(i)
        if (!added && layer.optString("source-layer") in setOf("water","buildings","roads")) {
            added = true
            result.put(JSONObject("""{"id":"rova-shading","type":"fill","source":"rova-relief","minzoom":10,
                "filter":["has","shade"],"paint":{"fill-color":["case",["<",["get","shade"],0],"#fff8db","#274936"],
                "fill-opacity":["abs",["get","shade"]],"fill-antialias":false}}"""))
            result.put(JSONObject("""{"id":"rova-contours","type":"line","source":"rova-relief","minzoom":12,
                "filter":["has","elevation"],"paint":{"line-opacity":["interpolate",["linear"],["zoom"],12,0.14,15,0.54],
                "line-width":["case",["get","major"],1.1,0.55]}}"""))
        }
        result.put(layer)
    }
    style.put("layers", result)
    return style.toString()
}
