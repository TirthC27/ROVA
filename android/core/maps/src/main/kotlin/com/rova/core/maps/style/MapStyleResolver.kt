package com.rova.core.maps.style

import android.content.Context
import com.rova.core.common.config.AppConfig
import com.rova.core.common.dispatchers.Dispatcher
import com.rova.core.common.dispatchers.RovaDispatchers
import com.rova.core.maps.MapSource
import com.rova.core.maps.OfflineRegionManager
import com.rova.core.maps.manifest.ManifestValidation
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.withContext
import java.io.File
import javax.inject.Inject

/** What RovaMap should show for a [MapSource]. */
sealed interface ResolvedMapStyle {
    /** [attribution] is known up front for offline packages; online styles report it after loading. */
    data class Ready(val spec: MapStyleSpec, val attribution: String?) : ResolvedMapStyle

    /** LIVE without `rova.maps.styleUrl`: an honest "map not configured" state, no fallback style. */
    data object NotConfigured : ResolvedMapStyle

    data class Unavailable(val reason: UnavailableReason) : ResolvedMapStyle
}

enum class UnavailableReason { OFFLINE_PACKAGE_MISSING, STYLE_INVALID }

sealed interface MapStyleSpec {
    data class Url(val url: String) : MapStyleSpec

    data class Json(val json: String) : MapStyleSpec
}

fun interface MapStyleResolver {
    suspend fun resolve(source: MapSource): ResolvedMapStyle
}

/**
 * - [MapSource.ConfiguredOnline]: `AppConfig.mapStyleUrl` only (DEMO: the demo host; LIVE: the
 *   configured URL). There is no implicit development style (ADR-A306).
 * - [MapSource.OfflinePackageSource]: the installed package, rewritten by [OfflineStyleWriter].
 */
class DefaultMapStyleResolver @Inject constructor(
    private val config: AppConfig,
    private val manager: OfflineRegionManager,
    private val assets: BundledMapAssets,
    @Dispatcher(RovaDispatchers.IO) private val io: CoroutineDispatcher,
) : MapStyleResolver {

    override suspend fun resolve(source: MapSource): ResolvedMapStyle = when (source) {
        MapSource.ConfiguredOnline -> config.mapStyleUrl?.takeIf { it.isNotBlank() }
            ?.let { ResolvedMapStyle.Ready(MapStyleSpec.Url(it), attribution = null) }
            ?: ResolvedMapStyle.NotConfigured
        is MapSource.OfflinePackageSource -> offline(source.regionId)
    }

    private suspend fun offline(regionId: String): ResolvedMapStyle {
        val installed = manager.installedPackage(regionId)
            ?: return ResolvedMapStyle.Unavailable(UnavailableReason.OFFLINE_PACKAGE_MISSING)
        return withContext(io) {
            val dir = File(installed.directory)
            val packageStyle = File(dir, ManifestValidation.STYLE_FILE)
            val template = if (packageStyle.isFile) packageStyle.readText() else assets.styleTemplate()
            val json = runCatching {
                OfflineStyleWriter.write(
                    style = template,
                    tilesPath = File(dir, ManifestValidation.TILES_FILE).absolutePath,
                    glyphsUrl = packageGlyphsUrl(dir) ?: assets.glyphsUrl(),
                    spriteUrl = packageSpriteUrl(dir) ?: assets.spriteUrl(),
                    attribution = installed.attribution,
                )
            }.getOrNull() ?: return@withContext ResolvedMapStyle.Unavailable(UnavailableReason.STYLE_INVALID)
            ResolvedMapStyle.Ready(MapStyleSpec.Json(json), AttributionText.plain(installed.attribution))
        }
    }

    private fun packageGlyphsUrl(dir: File): String? {
        val glyphs = File(dir, ManifestValidation.GLYPHS_DIR)
        val hasAny = glyphs.listFiles()?.any { stack -> stack.isDirectory && stack.list()?.any { it.endsWith(".pbf") } == true } == true
        return if (hasAny) "file://${glyphs.absolutePath}/{fontstack}/{range}.pbf" else null
    }

    private fun packageSpriteUrl(dir: File): String? {
        val sprite = File(dir, ManifestValidation.SPRITE_DIR)
        val json = sprite.listFiles()?.firstOrNull { it.name.endsWith(".json") && !it.name.contains("@2x") } ?: return null
        return "file://${sprite.absolutePath}/${json.name.removeSuffix(".json")}"
    }
}

/**
 * Style template, glyphs and sprite shipped in the APK. The template is committed; the glyph
 * subset and sprite are produced by `devtools/maps/setup.ps1` and bundled into debug builds only
 * (A-MAP-03). Missing glyphs mean offline maps render without labels.
 */
class BundledMapAssets @Inject constructor(
    @ApplicationContext private val context: Context,
) {
    fun styleTemplate(): String = context.assets.open(TEMPLATE).bufferedReader().use { it.readText() }

    fun glyphsUrl(): String? =
        if (context.assets.list(FONTS)?.isNotEmpty() == true) "asset://$FONTS/{fontstack}/{range}.pbf" else null

    fun spriteUrl(): String? =
        if (context.assets.list(SPRITES)?.contains("light.json") == true) "asset://$SPRITES/light" else null

    companion object {
        const val TEMPLATE = "rova-map/style-light.template.json"
        const val FONTS = "rova-map/fonts"
        const val SPRITES = "rova-map/sprites"
    }
}
