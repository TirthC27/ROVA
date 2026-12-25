package com.rova.core.maps.ui

import android.Manifest
import android.content.ComponentCallbacks2
import android.content.Context
import android.content.pm.PackageManager
import android.content.res.Configuration
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.rova.core.common.attribution.OpenDataAttribution
import com.rova.core.designsystem.component.RovaCreditLink
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.maps.style.AttributionText
import com.rova.core.maps.style.themed
import com.rova.core.maps.MapCamera
import com.rova.core.maps.R
import com.rova.core.maps.RovaMapContent
import com.rova.core.maps.maplibre.MapLibreSetup
import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.AppMode
import com.rova.core.maps.style.MapStyleSpec
import com.rova.core.maps.style.MapStyleResolver
import com.rova.core.maps.style.ResolvedMapStyle
import com.rova.core.maps.style.UnavailableReason
import com.rova.core.model.EntityId
import dagger.hilt.EntryPoint
import dagger.hilt.InstallIn
import dagger.hilt.android.EntryPointAccessors
import dagger.hilt.components.SingletonComponent

/**
 * ROVA's map (ADR-A305): MapLibre `MapView` inside `AndroidView`.
 *
 * - The native map is created once and never remounted: style changes (online ↔ offline), clip
 *   shape changes and content updates are applied to the same view. States (not configured,
 *   unavailable, style error) are drawn on top of it.
 * - [clipShape] gives the organic outline from the designs; it is a graphics-layer clip, so
 *   changing it does not recreate the map (TextureView mode makes the clip apply to the map).
 * - Pins show the crowd level by shape and colour; selection is reported through [onPinSelected].
 * - The attribution of the style's sources is always visible as text, always names OpenStreetMap
 *   ("© OpenStreetMap contributors" is added when the style omits it) and opens the OSM copyright
 *   page when tapped (B-31). MapLibre's own attribution button stays off; this label replaces it.
 * - The location dot appears only when [RovaMapContent.showUserLocation] is set, a position is
 *   given and the app holds a location permission.
 *
 * Native map content is not reachable by TalkBack; screens that show pins must also offer them
 * in an accessible list. [contentDescription] defaults to a summary of the pins.
 */
@Composable
fun RovaMap(
    content: RovaMapContent,
    modifier: Modifier = Modifier,
    camera: MapCamera? = null,
    clipShape: Shape = RectangleShape,
    onPinSelected: (EntityId) -> Unit = {},
    contentDescription: String? = null,
    // A small preview can display the same source credit alongside the map.
    adjacentAttribution: String? = null,
    destinationPins: Boolean = false,
    controls: MapControls? = null,
    creditInset: androidx.compose.ui.unit.Dp = 0.dp,
    onMapFailure: (() -> Unit)? = null,
    onPreviewTap: (() -> Unit)? = null,
) {
    if (LocalInspectionMode.current) {
        Box(modifier.graphicsLayer { shape = clipShape; clip = true }.background(RovaTheme.colors.surfaceSecondary))
        return
    }
    val context = LocalContext.current
    val entryPoint = remember(context) {
        EntryPointAccessors.fromApplication(context.applicationContext, RovaMapEntryPoint::class.java)
    }
    val hostFactory = remember(entryPoint) { MapHostFactory { ctx -> MapLibreMapHost(ctx, entryPoint.mapLibreSetup()) } }
    RovaMapLayout(
        content = content,
        modifier = modifier,
        camera = camera,
        clipShape = clipShape,
        onPinSelected = onPinSelected,
        contentDescription = contentDescription,
        styleResolver = entryPoint.mapStyleResolver(),
        hostFactory = hostFactory,
        hasLocationPermission = ::hasLocationPermission,
        destinationPins = destinationPins,
        controls = controls,
        creditInset = creditInset,
        onMapFailure = onMapFailure,
        onPreviewTap = onPreviewTap,
        demoOverlay = !destinationPins && entryPoint.config().mode == AppMode.DEMO,
        adjacentAttribution = adjacentAttribution,
    )
}

@EntryPoint
@InstallIn(SingletonComponent::class)
interface RovaMapEntryPoint {
    fun config(): AppConfig
    fun mapStyleResolver(): MapStyleResolver
    fun mapLibreSetup(): MapLibreSetup
}

internal const val MAP_HOST_TAG = "rova-map-host"

/** Test seam: RovaMap with an injectable style resolver and native map host. */
@Composable
internal fun RovaMapLayout(
    content: RovaMapContent,
    modifier: Modifier,
    camera: MapCamera?,
    clipShape: Shape,
    onPinSelected: (EntityId) -> Unit,
    contentDescription: String?,
    styleResolver: MapStyleResolver,
    hostFactory: MapHostFactory,
    hasLocationPermission: (Context) -> Boolean,
    demoOverlay: Boolean = false,
    adjacentAttribution: String? = null,
    destinationPins: Boolean = false,
    controls: MapControls? = null,
    creditInset: androidx.compose.ui.unit.Dp = 0.dp,
    onMapFailure: (() -> Unit)? = null,
    onPreviewTap: (() -> Unit)? = null,
) {
    val context = LocalContext.current
    var resolved by remember { mutableStateOf<ResolvedMapStyle?>(null) }
    val theme = RovaTheme.visualTheme
    LaunchedEffect(content.source, styleResolver, theme, content.quietLabels) {
        val base = styleResolver.resolve(content.source)
        resolved = if (content.source is com.rova.core.maps.MapSource.OfflinePackageSource) {
            base.themed(context, theme, content.quietLabels)
        } else base
    }
    var hostCreated by remember { mutableStateOf(false) }
    var loadedAttribution by remember { mutableStateOf<String?>(null) }
    var styleFailed by remember { mutableStateOf(false) }
    // When demo tiles are unavailable, keep the real geographic overlays interactive.
    // No roads, labels, or terrain are inferred from the outline.
    val hasGeometry = content.regionOutlineGeoJson != null || content.pins.isNotEmpty()
    val current = if (demoOverlay && hasGeometry && resolved is ResolvedMapStyle.NotConfigured) {
        val color = "#%06x".format(RovaTheme.colors.surfaceSecondary.toArgb() and 0xffffff)
        ResolvedMapStyle.Ready(
            MapStyleSpec.Json("""{"version":8,"sources":{},"layers":[{"id":"base","type":"background","paint":{"background-color":"$color"}}]}"""),
            stringResource(R.string.rova_overlay_only),
        )
    } else resolved
    val failed = styleFailed || current is ResolvedMapStyle.NotConfigured || current is ResolvedMapStyle.Unavailable
    LaunchedEffect(failed) { if (failed) onMapFailure?.invoke() }
    val showHost = hostCreated || current is ResolvedMapStyle.Ready
    SideEffect { if (current is ResolvedMapStyle.Ready) hostCreated = true }

    val colors = MapLayerColors(
        crowdLow = RovaTheme.semantic.crowdLow.toArgb(),
        crowdModerate = RovaTheme.semantic.crowdModerate.toArgb(),
        crowdHigh = RovaTheme.semantic.crowdHigh.toArgb(),
        crowdUnknown = if (controls != null) RovaTheme.colors.primary.toArgb() else RovaTheme.semantic.crowdUnknown.toArgb(),
        onCrowd = RovaTheme.semantic.onCrowd.toArgb(),
        selectedRing = RovaTheme.colors.textPrimary.toArgb(),
        outline = RovaTheme.colors.primary.toArgb(),
        destinationPins = destinationPins,
        endpointColor = if (content.route.isEmpty()) null else com.rova.core.designsystem.theme.RovaPalettes.BeachLight.primaryStrong.toArgb(),
        userDot = RovaTheme.colors.primaryStrong.toArgb(),
    )
    val showDot = content.showUserLocation && content.userLocation != null && hasLocationPermission(context)
    val layers = remember(content.route, theme, content.pins, content.heatCells, content.regionOutlineGeoJson, showDot, content.userLocation, content.userLocationAccuracyMeters, colors) {
        MapGeoJson.layerData(
            pins = content.pins,
            heatCells = content.heatCells,
            outline = content.regionOutlineGeoJson,
            userLocation = if (showDot) content.userLocation else null,
            accuracyMeters = content.userLocationAccuracyMeters,
            colors = colors,
        ).copy(route = content.route, routeColor = if (theme == com.rova.core.model.VisualTheme.MOUNTAIN) 0xff123d30.toInt() else 0xffa9433e.toInt())
    }
    val description = contentDescription
        ?: pluralStringResource(R.plurals.rova_maps_a11y_map, content.pins.size, content.pins.size)

    Box(
        modifier
            .graphicsLayer {
                shape = clipShape
                clip = true
            }
            .semantics { this.contentDescription = description },
    ) {
        if (showHost) {
            MapHostView(
                style = current as? ResolvedMapStyle.Ready,
                layers = layers,
                camera = camera,
                controls = controls,
                hostFactory = hostFactory,
                onPinSelected = onPinSelected,
                onStyleLoaded = { attribution ->
                    styleFailed = false
                    loadedAttribution = attribution
                },
                onStyleFailed = { styleFailed = true },
            )
        }
        when {
            current == null && !showHost -> RovaStateView(kind = StateViewKind.LOADING, modifier = Modifier.background(RovaTheme.colors.surfaceSecondary))
            current is ResolvedMapStyle.NotConfigured -> RovaStateView(
                kind = StateViewKind.NOT_CONFIGURED,
                modifier = Modifier.background(RovaTheme.colors.surfaceSecondary),
                title = stringResource(R.string.rova_maps_not_configured_title),
                message = stringResource(R.string.rova_maps_not_configured_message),
            )
            current is ResolvedMapStyle.Unavailable -> RovaStateView(
                kind = StateViewKind.ERROR,
                modifier = Modifier.background(RovaTheme.colors.surfaceSecondary),
                title = stringResource(R.string.rova_maps_unavailable_title),
                message = stringResource(
                    when (current.reason) {
                        UnavailableReason.OFFLINE_PACKAGE_MISSING -> R.string.rova_maps_offline_missing_message
                        UnavailableReason.STYLE_INVALID -> R.string.rova_maps_style_invalid_message
                    },
                ),
            )
            styleFailed -> RovaStateView(
                kind = StateViewKind.ERROR,
                modifier = Modifier.background(RovaTheme.colors.surfaceSecondary),
                title = stringResource(R.string.rova_maps_unavailable_title),
                message = stringResource(R.string.rova_maps_load_failed_message),
            )
        }
        // Keep the preview hit area below the interactive attribution links.
        if (onPreviewTap != null) Box(Modifier.matchParentSize().clickable(onClick = onPreviewTap))
        // ROVA basemaps, pins and outlines are OpenStreetMap-derived (ODbL): the credit is never
        // empty and always names OpenStreetMap, even before an online style reports its sources.
        val styleAttribution = (current as? ResolvedMapStyle.Ready)?.let { it.attribution ?: loadedAttribution }
        val attribution = AttributionText.withOpenStreetMap(styleAttribution, stringResource(R.string.rova_maps_osm_credit))
        val shownAlongside = adjacentAttribution != null &&
            (attribution == adjacentAttribution || styleAttribution == adjacentAttribution)
        if (current is ResolvedMapStyle.Ready && !styleFailed && !shownAlongside) {
            val hybrid = (current.spec as? MapStyleSpec.Url)?.url?.startsWith("https://api.maptiler.com/") == true
            Column(Modifier.align(Alignment.BottomStart).padding(bottom = creditInset)) {
                if (hybrid) {
                    val handler = androidx.compose.ui.platform.LocalUriHandler.current
                    Image(androidx.compose.ui.res.painterResource(R.drawable.maptiler_attribution), "MapTiler",
                        Modifier.clickable { handler.openUri("https://www.maptiler.com/") }.padding(horizontal = 8.dp))
                    MapAttribution(attribution, "https://www.maptiler.com/copyright/", true)
                } else {
                    MapAttribution(attribution, OpenDataAttribution.OSM_COPYRIGHT_URL, destinationPins)
                }
            }
        }
    }
}

@Composable
private fun MapHostView(
    style: ResolvedMapStyle.Ready?,
    layers: MapLayerData,
    camera: MapCamera?,
    controls: MapControls?,
    hostFactory: MapHostFactory,
    onPinSelected: (EntityId) -> Unit,
    onStyleLoaded: (String) -> Unit,
    onStyleFailed: () -> Unit,
) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val holder = remember { HostHolder() }
    val latestPinSelected by rememberUpdatedState(onPinSelected)
    val latestLoaded by rememberUpdatedState(onStyleLoaded)
    val latestFailed by rememberUpdatedState(onStyleFailed)

    AndroidView(
        factory = { ctx ->
            hostFactory.create(ctx).also { host ->
                host.onCreate()
                host.setOnPinClickListener { id -> latestPinSelected(id) }
                (host as? MapLibreMapHost)?.attach(controls)
                holder.host = host
            }.view
        },
        modifier = Modifier.fillMaxSize().testTag(MAP_HOST_TAG),
        update = { holder.host?.render(layers) },
        onRelease = {
            controls?.map = null
            holder.host?.onDestroy()
            holder.host = null
        },
    )

    DisposableEffect(lifecycleOwner, holder) {
        val host = holder.host
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_START -> host?.onStart()
                Lifecycle.Event.ON_RESUME -> host?.onResume()
                Lifecycle.Event.ON_PAUSE -> host?.onPause()
                Lifecycle.Event.ON_STOP -> host?.onStop()
                else -> Unit
            }
        }
        val memory = object : ComponentCallbacks2 {
            override fun onConfigurationChanged(newConfig: Configuration) = Unit

            @Deprecated("Deprecated in Java")
            override fun onLowMemory() {
                host?.onLowMemory()
            }

            override fun onTrimMemory(level: Int) {
                @Suppress("DEPRECATION")
                if (level >= ComponentCallbacks2.TRIM_MEMORY_RUNNING_LOW) host?.onLowMemory()
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        context.registerComponentCallbacks(memory)
        onDispose {
            lifecycleOwner.lifecycle.removeObserver(observer)
            context.unregisterComponentCallbacks(memory)
        }
    }

    LaunchedEffect(holder, style?.spec) {
        val host = holder.host ?: return@LaunchedEffect
        val spec = style?.spec ?: return@LaunchedEffect
        host.setStyle(
            spec,
            object : RovaMapHost.StyleListener {
                override fun onStyleLoaded(attribution: String) = latestLoaded(attribution)
                override fun onStyleFailed() = latestFailed()
            },
        )
    }

    var firstCamera by remember { mutableStateOf(true) }
    LaunchedEffect(holder, camera) {
        val host = holder.host ?: return@LaunchedEffect
        camera ?: return@LaunchedEffect
        host.moveCamera(camera, animate = !firstCamera)
        firstCamera = false
    }
}

/** Always-visible map credit; tapping opens the copyright page ([url]). Never truncated. */
@Composable
private fun MapAttribution(text: String, url: String, compact: Boolean) {
    RovaCreditLink(
        text = text,
        url = url,
        linkLabel = stringResource(R.string.rova_maps_credit_link_label),
        style = if (compact) RovaTheme.typography.labelSmall else RovaTheme.typography.label,
        color = RovaTheme.colors.textPrimary,
        maxLines = Int.MAX_VALUE,
        contentPadding = PaddingValues(horizontal = 6.dp, vertical = 2.dp),
        modifier = Modifier
            .padding(6.dp)
            .background(RovaTheme.colors.surface.copy(alpha = 0.85f), RovaTheme.shapes.small),
    )
}

private class HostHolder {
    var host: RovaMapHost? = null
}

internal fun hasLocationPermission(context: Context): Boolean =
    listOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)
        .any { ContextCompat.checkSelfPermission(context, it) == PackageManager.PERMISSION_GRANTED }
