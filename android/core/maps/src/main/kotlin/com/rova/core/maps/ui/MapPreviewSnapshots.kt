package com.rova.core.maps.ui

import android.content.Context
import android.graphics.Bitmap
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.res.pluralStringResource
import coil3.compose.AsyncImage
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.maps.MapCamera
import com.rova.core.maps.MapSource
import com.rova.core.maps.R
import com.rova.core.maps.RovaMapContent
import com.rova.core.maps.maplibre.MapLibreSetup
import com.rova.core.maps.offline.PackageFiles
import com.rova.core.maps.style.MapStyleSpec
import com.rova.core.maps.style.ResolvedMapStyle
import com.rova.core.maps.style.themed
import com.rova.core.model.EntityId
import com.rova.core.model.GeoBounds
import dagger.hilt.EntryPoint
import dagger.hilt.InstallIn
import dagger.hilt.android.EntryPointAccessors
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import org.maplibre.android.geometry.LatLngBounds
import org.maplibre.android.maps.Style
import org.maplibre.android.snapshotter.MapSnapshotter
import java.io.File
import kotlin.coroutines.resume

@EntryPoint
@InstallIn(SingletonComponent::class)
internal interface MapPreviewEntryPoint {
    fun packageFiles(): PackageFiles
}

/**
 * Non-interactive thumbnail of an installed offline package. Shows the saved WebP when there is
 * one (no `MapView`, no GL context). Otherwise shows the live [RovaMap] for this visit and renders
 * the WebP for the next one. [attribution] is printed by the caller next to the thumbnail.
 */
@Composable
fun OfflineMapPreview(
    regionId: EntityId,
    version: String,
    bounds: GeoBounds,
    attribution: String,
    onOpen: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val content = RovaMapContent(source = MapSource.OfflinePackageSource(regionId))
    @Composable
    fun Live(liveModifier: Modifier) {
        RovaMap(
            content = content,
            camera = MapCamera.Fit(bounds, paddingDp = 0),
            adjacentAttribution = attribution,
            modifier = liveModifier,
        )
        Box(Modifier.fillMaxSize().clickable(onClick = onOpen))
    }
    if (LocalInspectionMode.current) {
        Live(modifier)
        return
    }
    val context = LocalContext.current
    val theme = RovaTheme.visualTheme
    val files = remember(context) {
        EntryPointAccessors.fromApplication(context.applicationContext, MapPreviewEntryPoint::class.java).packageFiles()
    }
    val file = remember(files, regionId, version, theme) { files.previewFile(regionId, version, theme.name) }
    // Read once per file, off the main thread: a snapshot finishing during this visit does not swap the live map out.
    var saved by remember(file) { mutableStateOf<Boolean?>(null) }
    LaunchedEffect(file) { saved = withContext(Dispatchers.IO) { file.isFile } }
    if (saved == null) {
        // Neither a MapView nor an image until the file check answers.
        Box(modifier)
        return
    }
    if (saved == true) {
        val description = pluralStringResource(R.plurals.rova_maps_a11y_map, 0, 0)
        AsyncImage(
            model = file,
            contentDescription = description,
            modifier = modifier.clickable(onClick = onOpen),
            contentScale = ContentScale.Crop,
            onError = { saved = false },
        )
        return
    }
    BoxWithConstraints(modifier) {
        val widthDp = maxWidth.value.toInt()
        val heightDp = maxHeight.value.toInt()
        val map = remember(context) {
            EntryPointAccessors.fromApplication(context.applicationContext, RovaMapEntryPoint::class.java)
        }
        LaunchedEffect(file, bounds, widthDp, heightDp) {
            val style = map.mapStyleResolver().resolve(content.source).themed(context, theme, content.quietLabels)
            val ready = style as? ResolvedMapStyle.Ready ?: return@LaunchedEffect
            val json = (ready.spec as? MapStyleSpec.Json)?.json ?: return@LaunchedEffect
            // The live preview draws its own credit when it differs; keep it live in that case.
            if (!ready.attribution.isNullOrBlank() && ready.attribution != attribution) return@LaunchedEffect
            MapPreviewSnapshots.create(context, map.mapLibreSetup(), json, bounds, widthDp, heightDp, file)
        }
        Live(Modifier.fillMaxSize())
    }
}

internal object MapPreviewSnapshots {
    /** Targets whose render failed in this process; not retried. Main thread only. */
    private val failed = HashSet<String>()

    /**
     * Renders [styleJson] fitted to [bounds] into [target] without logo or attribution overlay.
     * `MapSnapshotter` must be built and started on the main thread; rendering itself is async.
     */
    suspend fun create(
        context: Context,
        setup: MapLibreSetup,
        styleJson: String,
        bounds: GeoBounds,
        widthDp: Int,
        heightDp: Int,
        target: File,
    ) {
        if (widthDp <= 0 || heightDp <= 0 || target.path in failed) return
        val bitmap = try {
            withContext(Dispatchers.Main.immediate) {
                setup.ensureInitialized()
                render(context.applicationContext, styleJson, bounds, widthDp, heightDp)
            }
        } catch (cancellation: CancellationException) {
            throw cancellation
        } catch (_: Exception) {
            null
        }
        val written = bitmap != null && withContext(Dispatchers.IO) { write(bitmap, target) }
        if (!written) failed += target.path
    }

    private suspend fun render(context: Context, styleJson: String, bounds: GeoBounds, widthDp: Int, heightDp: Int): Bitmap? =
        suspendCancellableCoroutine { continuation ->
            val options = MapSnapshotter.Options(widthDp, heightDp)
                .withPixelRatio(context.resources.displayMetrics.density)
                .withStyleBuilder(Style.Builder().fromJson(styleJson))
                .withRegion(LatLngBounds.from(bounds.north, bounds.east, bounds.south, bounds.west))
                .withLogo(false)
                .withAttribution(false)
            val snapshotter = MapSnapshotter(context, options)
            // Coroutine cancellation arrives on the main dispatcher that runs this effect.
            continuation.invokeOnCancellation { snapshotter.cancel() }
            snapshotter.start(
                { snapshot -> if (continuation.isActive) continuation.resume(snapshot.bitmap) },
                { _ -> if (continuation.isActive) continuation.resume(null) },
            )
        }

    /** Temp file and rename, then drops thumbnails of older versions of the same region. */
    private fun write(bitmap: Bitmap, target: File): Boolean = try {
        val dir = requireNotNull(target.parentFile)
        dir.mkdirs()
        val temp = File(dir, target.name + ".tmp")
        val encoded = temp.outputStream().use { bitmap.compress(Bitmap.CompressFormat.WEBP_LOSSLESS, 100, it) }
        val renamed = encoded && temp.renameTo(target)
        if (!renamed) temp.delete()
        val prefix = target.name.substringBeforeLast('-') + "-"
        if (renamed) dir.listFiles()?.filter { !it.name.startsWith(prefix) }?.forEach { it.delete() }
        renamed
    } catch (_: Exception) {
        false
    }
}
