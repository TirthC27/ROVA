package com.rova.core.maps.style

import com.rova.core.common.attribution.OpenDataAttribution
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject

/**
 * Rewrites a MapLibre style so it renders an installed offline package with no network
 * (ADR-A300, ADR-A301):
 *
 * - every vector/raster/raster-dem source reads the package archive through
 *   `pmtiles://file://<absolute path>` (supported since MapLibre Android 11.7; verified in 13.8.0)
 *   and carries the package attribution;
 * - `glyphs` and `sprite` point at package files or at the glyphs/sprite bundled in the APK
 *   (`asset://...`). Without any glyph source, text symbol layers are removed instead of failing;
 * - sources that would fetch remote data (GeoJSON `data` URLs, `tiles` templates) are dropped
 *   together with their layers.
 *
 * Works for the bundled ROVA template (placeholders) and for a server-provided package style.
 */
object OfflineStyleWriter {
    private val json = Json { prettyPrint = false }
    private val TILE_SOURCES = setOf("vector", "raster", "raster-dem")

    fun write(
        style: String,
        tilesPath: String,
        glyphsUrl: String?,
        spriteUrl: String?,
        attribution: String,
    ): String {
        val root = json.parseToJsonElement(style).jsonObject
        val sources = root["sources"]?.let { it as? JsonObject } ?: JsonObject(emptyMap())
        val dropped = mutableSetOf<String>()
        val newSources = buildMap<String, JsonElement> {
            for ((name, element) in sources) {
                val source = element as? JsonObject ?: continue
                when (source.string("type")) {
                    in TILE_SOURCES -> put(
                        name,
                        JsonObject(
                            source.filterKeys { it != "tiles" && it != "url" } + mapOf(
                                "url" to JsonPrimitive(pmtilesUrl(tilesPath)),
                                "attribution" to JsonPrimitive(attribution),
                            ),
                        ),
                    )
                    "geojson" -> if (source.string("data")?.let(::isRemote) == true) dropped += name else put(name, source)
                    else -> if (source.string("url")?.let(::isRemote) == true) dropped += name else put(name, source)
                }
            }
        }
        val layers = (root["layers"] as? JsonArray).orEmpty()
            .mapNotNull { it as? JsonObject }
            .filter { layer -> layer.string("source") !in dropped }
            .filter { layer -> glyphsUrl != null || !layer.isTextSymbol() }
        val out = root.toMutableMap()
        (root["metadata"] as? JsonObject)?.let { metadata ->
            out["metadata"] = JsonObject(metadata.filterKeys { it != "rova:template" }) // template notes only
        }
        out["sources"] = JsonObject(newSources)
        out["layers"] = JsonArray(layers)
        if (glyphsUrl != null) out["glyphs"] = JsonPrimitive(glyphsUrl) else out.remove("glyphs")
        if (spriteUrl != null) out["sprite"] = JsonPrimitive(spriteUrl) else out.remove("sprite")
        return json.encodeToString(JsonObject.serializer(), JsonObject(out))
    }

    fun pmtilesUrl(absolutePath: String): String = "pmtiles://file://$absolutePath"

    const val TILES_PLACEHOLDER = "{ROVA_TILES}"
    const val GLYPHS_PLACEHOLDER = "{ROVA_GLYPHS}"
    const val SPRITE_PLACEHOLDER = "{ROVA_SPRITE}"

    /**
     * Contract 0.3.0 shared styles (`style-light.json`, `style-dark.json`) carry placeholders
     * (docs/backend/MAPS_PIPELINE.md §Android integration):
     * `{ROVA_TILES}` → `pmtiles://file://<dir>/<tiles>`, `{ROVA_GLYPHS}` →
     * `file://<dir>/glyphs/{fontstack}/{range}.pbf`, `{ROVA_SPRITE}` → `file://<dir>/sprites/<flavor>`.
     * Replacement happens on JSON string values only, then [write] removes anything remote.
     */
    fun fillPlaceholders(style: String, tilesPath: String, glyphsUrl: String?, spriteUrl: String?, attribution: String): String {
        val root = json.parseToJsonElement(style)
        fun replace(element: JsonElement): JsonElement = when (element) {
            is JsonObject -> JsonObject(element.mapValues { replace(it.value) })
            is JsonArray -> JsonArray(element.map(::replace))
            is JsonPrimitive -> if (element.isString) {
                val value = element.content
                when {
                    value.contains(TILES_PLACEHOLDER) -> JsonPrimitive(value.replace(TILES_PLACEHOLDER, pmtilesUrl(tilesPath)))
                    value.contains(GLYPHS_PLACEHOLDER) && glyphsUrl != null -> JsonPrimitive(value.replace(GLYPHS_PLACEHOLDER, glyphsUrl))
                    value.contains(SPRITE_PLACEHOLDER) && spriteUrl != null -> JsonPrimitive(value.replace(SPRITE_PLACEHOLDER, spriteUrl))
                    else -> element
                }
            } else {
                element
            }
        }
        val filled = json.encodeToString(JsonElement.serializer(), replace(root))
        return write(filled, tilesPath, glyphsUrl, spriteUrl, attribution)
    }

    private fun isRemote(url: String): Boolean {
        val lower = url.lowercase()
        return lower.startsWith("http://") || lower.startsWith("https://") || lower.startsWith("pmtiles://http")
    }

    private fun JsonObject.string(key: String): String? = (this[key] as? JsonPrimitive)?.contentOrNull

    private fun JsonObject.isTextSymbol(): Boolean =
        string("type") == "symbol" && (this["layout"] as? JsonObject)?.containsKey("text-field") == true
}

/** Plain-text attribution for the always-visible overlay (MapLibre attributions are HTML). */
object AttributionText {
    private val TAG = Regex("<[^>]*>")
    private val SPACES = Regex("\\s+")
    private val ENTITIES = mapOf(
        "&copy;" to "\u00A9",
        "&amp;" to "&",
        "&lt;" to "<",
        "&gt;" to ">",
        "&quot;" to "\"",
        "&#39;" to "'",
        "&nbsp;" to " ",
    )

    fun plain(html: String): String {
        var text = TAG.replace(html, "")
        ENTITIES.forEach { (entity, value) -> text = text.replace(entity, value, ignoreCase = true) }
        return SPACES.replace(text, " ").trim()
    }

    /** Joins distinct source attributions in order. */
    fun combine(attributions: List<String>): String =
        attributions.map(::plain).filter { it.isNotEmpty() }.distinct().joinToString(" · ")

    /**
     * The credit shown on every RovaMap (B-31). ROVA basemaps, pins and outlines are OpenStreetMap
     * derived, so [osmCredit] is used when the style reports nothing and appended when the style's
     * own attribution does not name OpenStreetMap.
     */
    fun withOpenStreetMap(styleAttribution: String?, osmCredit: String): String {
        val text = styleAttribution?.let(::plain).orEmpty()
        return when {
            text.isEmpty() -> osmCredit
            OpenDataAttribution.mentionsOpenStreetMap(text) -> text
            else -> "$text · $osmCredit"
        }
    }
}
