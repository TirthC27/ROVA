package com.rova.core.designsystem.theme

import android.content.Context
import android.util.Log
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.remember
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import com.rova.core.model.VisualTheme
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.intOrNull

/** The four palettes: Beach/Mountain x light/dark. */
enum class RovaPaletteId(val key: String, val visualTheme: VisualTheme, val dark: Boolean) {
    BEACH_LIGHT("beach_light", VisualTheme.BEACH, false),
    BEACH_DARK("beach_dark", VisualTheme.BEACH, true),
    MOUNTAIN_LIGHT("mountain_light", VisualTheme.MOUNTAIN, false),
    MOUNTAIN_DARK("mountain_dark", VisualTheme.MOUNTAIN, true),
    ;

    companion object {
        fun of(theme: VisualTheme, dark: Boolean): RovaPaletteId = entries.first { it.visualTheme == theme && it.dark == dark }
        fun fromKey(key: String): RovaPaletteId? = entries.firstOrNull { it.key == key }
    }
}

/** Where a palette's values came from. */
enum class TokenOrigin { BUILT_IN, TOKEN_FILE }

@Immutable
data class RovaPalette(
    val id: RovaPaletteId,
    val colors: RovaColors,
    val approval: TokenApproval,
    /** Human-readable provenance, shown in the debug component catalog. */
    val source: String,
    val origin: TokenOrigin,
)

/**
 * Resolved colour tokens for all four palettes. Beach light is always the compiled-in
 * APPROVED palette; the other three are PROPOSED and come from the token file when it is
 * valid, otherwise from [RovaPalettes] (ADR-A100).
 */
@Immutable
data class RovaThemeTokens(val palettes: Map<RovaPaletteId, RovaPalette>) {
    init {
        require(palettes.keys.containsAll(RovaPaletteId.entries)) { "All four palettes are required" }
    }

    fun palette(theme: VisualTheme, dark: Boolean): RovaPalette = palettes.getValue(RovaPaletteId.of(theme, dark))
    fun colors(theme: VisualTheme, dark: Boolean): RovaColors = palette(theme, dark).colors
    fun approval(theme: VisualTheme, dark: Boolean): TokenApproval = palette(theme, dark).approval

    companion object {
        val BuiltIn: RovaThemeTokens = RovaThemeTokens(
            RovaPaletteId.entries.associateWith { id ->
                RovaPalette(
                    id = id,
                    colors = RovaPalettes.colors(id.visualTheme, id.dark),
                    approval = RovaPalettes.approval(id.visualTheme, id.dark),
                    source = if (id == RovaPaletteId.BEACH_LIGHT) BEACH_LIGHT_SOURCE else BUILT_IN_PROPOSED_SOURCE,
                    origin = TokenOrigin.BUILT_IN,
                )
            },
        )

        const val BEACH_LIGHT_SOURCE = "Approved Beach palette (brand rules), compiled in"
        const val BUILT_IN_PROPOSED_SOURCE = "Built-in proposed fallback (RovaPalettes)"
    }
}

data class TokenParseResult(val tokens: RovaThemeTokens, val warnings: List<String>)

/**
 * Parses the token file (schema version 1):
 *
 * ```json
 * { "schemaVersion": 1,
 *   "palettes": {
 *     "mountain_light": {
 *       "approval": "PROPOSED_PENDING_APPROVAL",
 *       "source": "...",
 *       "colors": { "background": "#EEF1ED", "scrim": "#99000000", ... } } } }
 * ```
 *
 * Colours are `#RRGGBB` or `#AARRGGBB`. Every role in [REQUIRED_ROLES] is required;
 * [OPTIONAL_ROLES] default as in [RovaColors]. `"APPROVED"` additionally requires
 * non-blank `approvedBy` and `approvedOn`. A palette that is malformed or fails
 * [RovaContrastRules] is ignored with a warning and the fallback palette is kept.
 * `beach_light` is ignored: the approved palette cannot be changed by configuration.
 */
object RovaTokenParser {
    const val SCHEMA_VERSION = 1

    val REQUIRED_ROLES: List<String> = listOf(
        "background", "surface", "surfaceSecondary", "surfaceCard", "primary", "onPrimary",
        "primaryStrong", "textPrimary", "textSecondary", "accentMuted", "outline",
        "illustrationFoliage", "illustrationWater", "scrim",
    )
    val OPTIONAL_ROLES: List<String> = listOf("textAccent", "onScrim")

    private val COLOR_PATTERN = Regex("^#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$")
    private val json = Json { isLenient = false }

    fun parse(text: String, fallback: RovaThemeTokens = RovaThemeTokens.BuiltIn): TokenParseResult {
        val warnings = mutableListOf<String>()
        val root = try {
            json.parseToJsonElement(text) as? JsonObject
        } catch (e: SerializationException) {
            null
        }
        if (root == null) {
            return TokenParseResult(fallback, listOf("Token file is not a JSON object; using fallback tokens."))
        }
        val version = (root["schemaVersion"] as? JsonPrimitive)?.intOrNull
        if (version != SCHEMA_VERSION) {
            return TokenParseResult(fallback, listOf("Unsupported token schemaVersion $version (expected $SCHEMA_VERSION); using fallback tokens."))
        }
        val palettes = root["palettes"] as? JsonObject
            ?: return TokenParseResult(fallback, listOf("Token file has no \"palettes\" object; using fallback tokens."))

        val parsed = mutableMapOf<RovaPaletteId, RovaPalette>()
        for ((key, value) in palettes) {
            val id = RovaPaletteId.fromKey(key)
            when {
                id == null -> warnings += "Unknown palette \"$key\" ignored."
                id == RovaPaletteId.BEACH_LIGHT ->
                    warnings += "Palette \"beach_light\" is approved and compiled in; the token file cannot change it."
                value !is JsonObject -> warnings += "Palette \"$key\" is not an object; fallback kept."
                else -> parsePalette(id, value, warnings)?.let { parsed[id] = it }
            }
        }
        return TokenParseResult(RovaThemeTokens(fallback.palettes + parsed), warnings)
    }

    private fun parsePalette(id: RovaPaletteId, obj: JsonObject, warnings: MutableList<String>): RovaPalette? {
        val colorsObj = obj["colors"] as? JsonObject
        if (colorsObj == null) {
            warnings += "Palette \"${id.key}\" has no \"colors\" object; fallback kept."
            return null
        }
        val values = mutableMapOf<String, Color>()
        val problems = mutableListOf<String>()
        (REQUIRED_ROLES + OPTIONAL_ROLES).forEach { role ->
            val raw = (colorsObj[role] as? JsonPrimitive)?.takeIf { it.isString }?.content
            when {
                raw == null && role in REQUIRED_ROLES -> problems += "missing \"$role\""
                raw == null -> Unit
                else -> parseColor(raw)?.let { values[role] = it } ?: run { problems += "invalid colour \"$raw\" for \"$role\"" }
            }
        }
        colorsObj.keys.filterNot { it in REQUIRED_ROLES || it in OPTIONAL_ROLES }.forEach {
            warnings += "Palette \"${id.key}\": unknown role \"$it\" ignored."
        }
        if (problems.isNotEmpty()) {
            warnings += "Palette \"${id.key}\" rejected (${problems.joinToString()}); fallback kept."
            return null
        }
        val primaryStrong = values.getValue("primaryStrong")
        val colors = RovaColors(
            background = values.getValue("background"),
            surface = values.getValue("surface"),
            surfaceSecondary = values.getValue("surfaceSecondary"),
            surfaceCard = values.getValue("surfaceCard"),
            primary = values.getValue("primary"),
            onPrimary = values.getValue("onPrimary"),
            primaryStrong = primaryStrong,
            textPrimary = values.getValue("textPrimary"),
            textSecondary = values.getValue("textSecondary"),
            accentMuted = values.getValue("accentMuted"),
            outline = values.getValue("outline"),
            illustrationFoliage = values.getValue("illustrationFoliage"),
            illustrationWater = values.getValue("illustrationWater"),
            scrim = values.getValue("scrim"),
            isDark = id.dark,
            textAccent = values["textAccent"] ?: primaryStrong,
            onScrim = values["onScrim"] ?: Color.White,
        )
        val violations = RovaContrastRules.paletteViolations(colors) +
            RovaContrastRules.semanticViolations(colors, RovaPalettes.semantic(id.dark))
        if (violations.isNotEmpty()) {
            warnings += "Palette \"${id.key}\" rejected, contrast too low: ${violations.joinToString()}; fallback kept."
            return null
        }
        val approval = when (val raw = (obj["approval"] as? JsonPrimitive)?.content) {
            "APPROVED" -> {
                val by = (obj["approvedBy"] as? JsonPrimitive)?.content.orEmpty()
                val on = (obj["approvedOn"] as? JsonPrimitive)?.content.orEmpty()
                if (by.isNotBlank() && on.isNotBlank()) {
                    TokenApproval.APPROVED
                } else {
                    warnings += "Palette \"${id.key}\" says APPROVED without approvedBy/approvedOn; treated as PROPOSED."
                    TokenApproval.PROPOSED_PENDING_APPROVAL
                }
            }
            "PROPOSED_PENDING_APPROVAL", null -> TokenApproval.PROPOSED_PENDING_APPROVAL
            else -> {
                warnings += "Palette \"${id.key}\": unknown approval \"$raw\"; treated as PROPOSED."
                TokenApproval.PROPOSED_PENDING_APPROVAL
            }
        }
        val source = (obj["source"] as? JsonPrimitive)?.content?.takeIf { it.isNotBlank() } ?: "tokens.json"
        return RovaPalette(id, colors, approval, source, TokenOrigin.TOKEN_FILE)
    }

    /** `#RRGGBB` (opaque) or `#AARRGGBB`. */
    fun parseColor(raw: String): Color? {
        if (!COLOR_PATTERN.matches(raw)) return null
        val hex = raw.substring(1)
        val argb = if (hex.length == 6) 0xFF000000L or hex.toLong(16) else hex.toLong(16)
        return Color(argb.toInt())
    }
}

/** Loads the token file from `assets/theme/tokens.json` once per process. */
object RovaTokenSource {
    const val ASSET_PATH: String = "theme/tokens.json"
    private const val TAG = "RovaTokens"

    @Volatile
    private var cached: TokenParseResult? = null

    fun load(context: Context): TokenParseResult {
        cached?.let { return it }
        val result = try {
            val appContext = context.applicationContext ?: context
            val text = appContext.assets.open(ASSET_PATH).bufferedReader(Charsets.UTF_8).use { it.readText() }
            RovaTokenParser.parse(text)
        } catch (e: Exception) {
            // Missing asset (for example in a preview) or I/O failure: keep the built-in tokens.
            TokenParseResult(
                RovaThemeTokens.BuiltIn,
                listOf("Token file $ASSET_PATH not readable (${e.javaClass.simpleName}); using built-in tokens."),
            )
        }
        result.warnings.forEach { Log.w(TAG, it) }
        cached = result
        return result
    }

    internal fun clearCache() {
        cached = null
    }
}

/** Token file contents for the current process, falling back to [RovaThemeTokens.BuiltIn]. */
@Composable
fun rememberRovaThemeTokens(): RovaThemeTokens {
    val context = LocalContext.current
    return remember(context) { RovaTokenSource.load(context).tokens }
}
