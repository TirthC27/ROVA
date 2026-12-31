package com.rova.core.maps.ui

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.view.View
import androidx.core.view.doOnLayout
import com.rova.core.maps.MapCamera
import com.rova.core.maps.maplibre.MapLibreSetup
import com.rova.core.maps.style.AttributionText
import com.rova.core.maps.style.MapStyleSpec
import com.rova.core.model.EntityId
import org.maplibre.android.camera.CameraUpdate
import org.maplibre.android.camera.CameraUpdateFactory
import org.maplibre.android.geometry.LatLng
import org.maplibre.android.geometry.LatLngBounds
import org.maplibre.android.maps.MapLibreMap
import org.maplibre.android.maps.MapLibreMapOptions
import org.maplibre.android.maps.MapView
import org.maplibre.android.maps.Style
import org.maplibre.android.style.expressions.Expression.exponential
import org.maplibre.android.style.expressions.Expression
import org.maplibre.android.style.expressions.Expression.get
import org.maplibre.android.style.expressions.Expression.heatmapDensity
import org.maplibre.android.style.expressions.Expression.interpolate
import org.maplibre.android.style.expressions.Expression.linear
import org.maplibre.android.style.expressions.Expression.rgba
import org.maplibre.android.style.expressions.Expression.stop
import org.maplibre.android.style.expressions.Expression.zoom
import org.maplibre.android.style.layers.CircleLayer
import org.maplibre.android.style.layers.FillLayer
import org.maplibre.android.style.layers.HeatmapLayer
import org.maplibre.android.style.layers.LineLayer
import org.maplibre.android.style.layers.PropertyFactory
import org.maplibre.android.style.layers.SymbolLayer
import org.maplibre.android.style.sources.GeoJsonSource
import org.maplibre.geojson.FeatureCollection

/**
 * MapLibre-backed [RovaMapHost] (ADR-A305).
 *
 * - TextureView mode, so Compose clipping (RovaMap's organic clip) and overlays apply to the map.
 * - The built-in attribution button and logo are off; RovaMap shows the attribution as permanent
 *   text instead (required by ODbL/OSM, see docs/android/research/MAPS_DATA_EVALUATION.md).
 * - ROVA layers (outline, heat, pins, location dot) are re-added after every style load.
 */
class MapLibreMapHost(context: Context, setup: MapLibreSetup) : RovaMapHost {

    init {
        setup.ensureInitialized()
    }

    private val density = context.resources.displayMetrics.density
    private val mapView = MapView(
        context,
        MapLibreMapOptions.createFromAttributes(context)
            .textureMode(true)
            .attributionEnabled(false)
            .logoEnabled(false),
    )
    override val view: View get() = mapView

    private var map: MapLibreMap? = null
    private var style: Style? = null
    private var styleSpec: MapStyleSpec? = null
    private var styleListener: RovaMapHost.StyleListener? = null
    private var loadedSpec: MapStyleSpec? = null
    private var layers: MapLayerData? = null
    private var imageColors: MapLayerColors? = null
    private var pendingCamera: Pair<MapCamera, Boolean>? = null
    private var pinListener: ((EntityId) -> Unit)? = null
    private var started = false
    private var resumed = false
    private var destroyed = false

    private val failListener = MapView.OnDidFailLoadingMapListener { styleListener?.onStyleFailed() }

    // Allow partial coverage. Fall back only after repeated errors without a successful tile.
    private var errors = 0
    private val failedTiles = Runnable {
        if (!destroyed && errors >= 3) styleListener?.onStyleFailed()
    }
    private val tileListener = MapView.OnTileActionListener { operation, _, _, _, _, _, _ ->
        if (styleSpec is MapStyleSpec.Url && layers?.colors?.destinationPins == true) {
            when (operation) {
                org.maplibre.android.tile.TileOperation.Error -> {
                    if (++errors == 3) mapView.postDelayed(failedTiles, 1800L)
                }
                org.maplibre.android.tile.TileOperation.LoadFromNetwork,
                org.maplibre.android.tile.TileOperation.LoadFromCache -> {
                    errors = 0
                    mapView.removeCallbacks(failedTiles)
                }
                else -> Unit
            }
        }
    }

    private var controls: MapControls? = null

    internal fun attach(controller: MapControls?) {
        controls = controller
        map?.let { connectControls(it) }
    }

    private fun connectControls(ready: MapLibreMap) {
        val controller = controls ?: return
        ready.uiSettings.setCompassEnabled(false)
        controller.map = ready
        ready.addOnCameraMoveListener {
            controller.bearing = ready.cameraPosition.bearing.toFloat()
        }
    }

    override fun onCreate() {
        mapView.addOnTileActionListener(tileListener)
        mapView.onCreate(null)
        mapView.addOnDidFailLoadingMapListener(failListener)
        mapView.getMapAsync { ready ->
            if (destroyed) return@getMapAsync
            map = ready
            ready.uiSettings.apply {
                isAttributionEnabled = false
                isLogoEnabled = false
                setCompassEnabled(true)
            }
            connectControls(ready)
            ready.addOnMapClickListener { point -> handleClick(ready, point) }
            loadStyleIfNeeded()
            pendingCamera?.let { (camera, animate) -> moveCamera(camera, animate) }
        }
    }

    override fun onStart() {
        if (destroyed || started) return
        started = true
        mapView.onStart()
    }

    override fun onResume() {
        if (destroyed || resumed) return
        if (!started) onStart()
        resumed = true
        mapView.onResume()
    }

    override fun onPause() {
        if (destroyed || !resumed) return
        resumed = false
        mapView.onPause()
    }

    override fun onStop() {
        if (destroyed || !started) return
        onPause()
        started = false
        mapView.onStop()
    }

    override fun onDestroy() {
        if (destroyed) return
        onStop()
        destroyed = true
        mapView.removeCallbacks(failedTiles)
        mapView.removeOnTileActionListener(tileListener)
        mapView.removeOnDidFailLoadingMapListener(failListener)
        map = null
        style = null
        mapView.onDestroy()
    }

    override fun onLowMemory() {
        if (!destroyed) mapView.onLowMemory()
    }

    override fun setStyle(spec: MapStyleSpec, listener: RovaMapHost.StyleListener) {
        styleSpec = spec
        styleListener = listener
        loadStyleIfNeeded()
    }

    override fun render(layers: MapLayerData) {
        this.layers = layers
        style?.takeIf { it.isFullyLoaded }?.let { apply(it, layers) }
    }

    override fun moveCamera(camera: MapCamera, animate: Boolean) {
        val ready = map
        if (ready == null || mapView.width == 0 || mapView.height == 0) {
            pendingCamera = camera to animate
            if (ready != null) mapView.doOnLayout { moveCamera(camera, animate) }
            return
        }
        pendingCamera = null
        val update: CameraUpdate = when (camera) {
            is MapCamera.Center -> CameraUpdateFactory.newLatLngZoom(LatLng(camera.target.latitude, camera.target.longitude), camera.zoom)
            is MapCamera.Fit -> CameraUpdateFactory.newLatLngBounds(
                LatLngBounds.from(camera.bounds.north, camera.bounds.east, camera.bounds.south, camera.bounds.west),
                (camera.paddingDp * density).toInt(),
            )
        }
        if (animate) ready.easeCamera(update, CAMERA_ANIMATION_MILLIS) else ready.moveCamera(update)
    }

    override fun setOnPinClickListener(listener: ((EntityId) -> Unit)?) {
        pinListener = listener
    }

    private fun loadStyleIfNeeded() {
        val ready = map ?: return
        val spec = styleSpec ?: return
        if (spec == loadedSpec) return
        loadedSpec = spec
        style = null
        imageColors = null
        val builder = when (spec) {
            is MapStyleSpec.Url -> Style.Builder().fromUri(spec.url)
            is MapStyleSpec.Json -> Style.Builder().fromJson(spec.json)
        }
        ready.setStyle(builder) { loaded ->
            if (destroyed || loadedSpec != spec) return@setStyle
            style = loaded
            addRovaLayers(loaded)
            layers?.let { apply(loaded, it) }
            val attribution = AttributionText.combine(loaded.sources.mapNotNull { it.attribution })
            controls?.let { it.styleGeneration++ }
            styleListener?.onStyleLoaded(attribution)
        }
    }

    /** Last GeoJSON string handed to each source of the current style, so unchanged data is not re-sent. */
    private val sentGeoJson = HashMap<String, String>()

    private fun Style.setGeoJsonIfChanged(sourceId: String, json: String) {
        if (sentGeoJson[sourceId] == json) return
        val source = getSourceAs<GeoJsonSource>(sourceId) ?: return
        source.setGeoJson(FeatureCollection.fromJson(json))
        sentGeoJson[sourceId] = json
    }

    private fun addRovaLayers(style: Style) {
        sentGeoJson.clear()
        style.addSource(GeoJsonSource(SRC_OUTLINE, FeatureCollection.fromJson(MapGeoJson.EMPTY)))
        style.addSource(GeoJsonSource(SRC_HEAT, FeatureCollection.fromJson(MapGeoJson.EMPTY)))
        style.addSource(GeoJsonSource(SRC_PINS, FeatureCollection.fromJson(MapGeoJson.EMPTY)))
        style.addSource(GeoJsonSource("rova-route", FeatureCollection.fromJson(MapGeoJson.EMPTY)))
        style.addSource(GeoJsonSource(SRC_USER, FeatureCollection.fromJson(MapGeoJson.EMPTY)))

        style.addLayer(FillLayer(LYR_OUTLINE_FILL, SRC_OUTLINE).withProperties(PropertyFactory.fillOpacity(0.08f)))
        style.addLayer(LineLayer(LYR_OUTLINE_LINE, SRC_OUTLINE).withProperties(PropertyFactory.lineWidth(2f)))
        style.addLayer(
            HeatmapLayer(LYR_HEAT, SRC_HEAT).withProperties(
                PropertyFactory.heatmapWeight(get("weight")),
                PropertyFactory.heatmapRadius(interpolate(exponential(2), zoom(), stop(8, 6f), stop(16, 48f))),
                PropertyFactory.heatmapOpacity(0.55f),
            ),
        )
        style.addLayer(
            SymbolLayer(LYR_PINS, SRC_PINS).withProperties(
                PropertyFactory.iconImage(get("icon")),
                PropertyFactory.iconAllowOverlap(true),
                PropertyFactory.iconIgnorePlacement(true),
                PropertyFactory.iconAnchor("center"),
                PropertyFactory.symbolSortKey(get("sort")),
            ),
        )
        style.addLayer(
            CircleLayer(LYR_USER_ACCURACY, SRC_USER).withProperties(
                PropertyFactory.circleRadius(interpolate(exponential(2), zoom(), stop(0, 0f), stop(22, get("r22")))),
                PropertyFactory.circleOpacity(0.15f),
                PropertyFactory.circlePitchAlignment("map"),
            ),
        )
        style.addLayer(
            CircleLayer(LYR_USER_DOT, SRC_USER).withProperties(
                PropertyFactory.circleRadius(7f),
                PropertyFactory.circleStrokeWidth(2.5f),
                PropertyFactory.circleStrokeColor(android.graphics.Color.WHITE),
            ),
        )
    }

    private fun apply(style: Style, data: MapLayerData) {
        if (imageColors != data.colors) {
            imageColors = data.colors
            if (data.colors.destinationPins) installDestinationLayers(style, data.colors)
            PinShape.entries.forEach { shape ->
                style.addImage(MapGeoJson.iconName(shape, false), pinBitmap(shape, data.colors, selected = false))
                style.addImage(MapGeoJson.iconName(shape, true), pinBitmap(shape, data.colors, selected = true))
            }
            style.getLayer(LYR_OUTLINE_FILL)?.setProperties(PropertyFactory.fillColor(data.colors.outline))
            style.getLayer(LYR_OUTLINE_LINE)?.setProperties(PropertyFactory.lineColor(data.colors.outline))
            style.getLayer(LYR_USER_ACCURACY)?.setProperties(PropertyFactory.circleColor(data.colors.userDot))
            style.getLayer(LYR_USER_DOT)?.setProperties(PropertyFactory.circleColor(data.colors.userDot))
            style.getLayer(LYR_HEAT)?.setProperties(
                PropertyFactory.heatmapColor(
                    interpolate(
                        linear(),
                        heatmapDensity(),
                        stop(0, rgba(0, 0, 0, 0)),
                        stop(0.3, colorExpression(data.colors.crowdLow)),
                        stop(0.6, colorExpression(data.colors.crowdModerate)),
                        stop(1.0, colorExpression(data.colors.crowdHigh)),
                    ),
                ),
            )
        }
        if (data.route.size >= 2 && style.getLayer("rova-route-line") == null) {
            listOf("rova-route-casing" to 10f, "rova-route-line" to 6f).forEach { (id, width) ->
                style.addLayerBelow(LineLayer(id, "rova-route").withProperties(
                    PropertyFactory.lineCap("round"), PropertyFactory.lineJoin("round"),
                    PropertyFactory.lineWidth(width), PropertyFactory.lineColor(
                        if (width == 10f) 0xfffaf3e7.toInt() else data.routeColor)
                ), LYR_PINS)
            }
        }
        if (style.getLayer("rova-route-line") != null) {
            val line = if (data.route.size < 2) MapGeoJson.EMPTY else {
                val coords = data.route.joinToString(",") { "[" + it.longitude + "," + it.latitude + "]" }
                """{"type":"FeatureCollection","features":[{"type":"Feature","properties":{},"geometry":{"type":"LineString","coordinates":[$coords]}}]}"""
            }
            style.setGeoJsonIfChanged("rova-route", line)
        }
        style.setGeoJsonIfChanged(SRC_OUTLINE, data.outline)
        style.setGeoJsonIfChanged(SRC_HEAT, data.heat)
        style.setGeoJsonIfChanged(SRC_PINS, data.pins)
        style.setGeoJsonIfChanged(SRC_USER, data.userLocation ?: MapGeoJson.EMPTY)
    }

    // Point estimates stay local to each destination at every zoom. Separate layers keep
    // the visible halo outside the hit target and preserve the map's label collision rules.
    private fun installDestinationLayers(style: Style, colors: MapLayerColors) {
        if (style.getLayer("rova-glow") == null) {
            style.addLayerBelow(CircleLayer("rova-glow", SRC_PINS), LYR_PINS)
            val font = style.layers.filterIsInstance<SymbolLayer>().firstNotNullOfOrNull { it.textFont.value }
            val labels = SymbolLayer("rova-names", SRC_PINS).withProperties(
                PropertyFactory.textField(get("title")),
                PropertyFactory.textSize(12f),
                PropertyFactory.textMaxWidth(7f),
                PropertyFactory.textAnchor("left"),
                PropertyFactory.textIgnorePlacement(false),
                PropertyFactory.textOffset(arrayOf(1.2f, 0f)),
                PropertyFactory.textHaloWidth(1.6f),
                PropertyFactory.textOptional(true),
            )
            if (font != null) labels.setProperties(PropertyFactory.textFont(font))
            style.addLayer(labels)
        }
        style.getLayer("rova-names")?.setProperties(
            PropertyFactory.textColor(colors.selectedRing),
            PropertyFactory.textHaloColor(colors.onCrowd),
        )
        style.getLayer("rova-glow")?.setProperties(
            PropertyFactory.circleRadius(interpolate(linear(), zoom(), stop(7, 12f), stop(12, 34f), stop(16, 42f))),
            PropertyFactory.circleBlur(.72f),
            PropertyFactory.circleOpacity(if (colors.endpointColor != null) .1f else .48f),
            PropertyFactory.circleColor(Expression.match(get("crowd"), colorExpression(colors.crowdUnknown),
                stop("low", colorExpression(colors.crowdLow)),
                stop("moderate", colorExpression(colors.crowdModerate)),
                stop("high", colorExpression(colors.crowdHigh)))),
        )
    }

    private fun handleClick(map: MapLibreMap, point: LatLng): Boolean {
        val listener = pinListener ?: return false
        val screen = map.projection.toScreenLocation(point)
        val slop = TAP_SLOP_DP * density
        val hits = map.queryRenderedFeatures(RectF(screen.x - slop, screen.y - slop, screen.x + slop, screen.y + slop), LYR_PINS)
        val ordered = if (layers?.colors?.destinationPins == true) {
            hits.sortedBy { feature ->
                val geo = feature.geometry() as? org.maplibre.geojson.Point ?: return@sortedBy Float.MAX_VALUE
                val pixel = map.projection.toScreenLocation(LatLng(geo.latitude(), geo.longitude()))
                val dx = pixel.x - screen.x
                val dy = pixel.y - screen.y
                dx * dx + dy * dy
            }
        } else hits
        val hit = ordered.firstNotNullOfOrNull { runCatching { it.getStringProperty("id") }.getOrNull() }
            ?: return false
        listener(hit)
        return true
    }

    /** Distinct shapes per crowd level (circle, diamond, triangle, ring), white outline, larger when selected. */
    private fun pinBitmap(shape: PinShape, colors: MapLayerColors, selected: Boolean): Bitmap {
        if (colors.destinationPins) {
            val side = ((if (selected) 30 else 18) * density).toInt()
            val bitmap = Bitmap.createBitmap(side, side, Bitmap.Config.ARGB_8888)
            val canvas = Canvas(bitmap)
            val p = Paint(Paint.ANTI_ALIAS_FLAG)
            val r = side / 2f
            val y = if (selected) r * .85f else r
            val radius = if (selected) r * .78f else r * .71f
            p.color = colors.onCrowd
            if (selected) {
                canvas.drawPath(Path().apply {
                    moveTo(r - radius * .84f, r)
                    lineTo(r, side.toFloat())
                    lineTo(r + radius * .84f, r)
                    close()
                }, p)
            }
            canvas.drawCircle(r, y, radius, p)
            p.color = if (selected) colors.endpointColor ?: colors.forShape(shape) else colors.forShape(shape)
            canvas.drawCircle(r, y, radius * .77f, p)
            p.color = colors.onCrowd
            canvas.drawCircle(r, y, radius * .32f, p)
            return bitmap
        }
        val sizeDp = if (selected) 34f else 24f
        val size = (sizeDp * density).toInt().coerceAtLeast(8)
        val bitmap = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bitmap)
        val stroke = 2.5f * density
        val inset = stroke + (if (selected) 3f * density else 0f)
        val bounds = RectF(inset, inset, size - inset, size - inset)
        val path = shapePath(shape, bounds)
        val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = colors.forShape(shape); style = Paint.Style.FILL }
        val outline = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = colors.onCrowd; style = Paint.Style.STROKE; strokeWidth = stroke }
        if (selected) {
            val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = colors.selectedRing; style = Paint.Style.STROKE; strokeWidth = 3f * density }
            canvas.drawPath(shapePath(shape, RectF(1.5f * density, 1.5f * density, size - 1.5f * density, size - 1.5f * density)), ring)
        }
        if (shape == PinShape.RING) {
            // Unknown: a hollow ring, never a filled "quiet" marker.
            canvas.drawPath(path, outline.apply { strokeWidth = stroke * 1.6f; color = colors.onCrowd })
            canvas.drawPath(path, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = colors.crowdUnknown; style = Paint.Style.STROKE; strokeWidth = stroke })
        } else {
            canvas.drawPath(path, fill)
            canvas.drawPath(path, outline)
        }
        return bitmap
    }

    private fun shapePath(shape: PinShape, r: RectF): Path = Path().apply {
        when (shape) {
            PinShape.CIRCLE, PinShape.RING -> addOval(r, Path.Direction.CW)
            PinShape.DIAMOND -> {
                moveTo(r.centerX(), r.top)
                lineTo(r.right, r.centerY())
                lineTo(r.centerX(), r.bottom)
                lineTo(r.left, r.centerY())
                close()
            }
            PinShape.TRIANGLE -> {
                moveTo(r.centerX(), r.top)
                lineTo(r.right, r.bottom)
                lineTo(r.left, r.bottom)
                close()
            }
        }
    }

    private fun colorExpression(argb: Int) = rgba(
        android.graphics.Color.red(argb),
        android.graphics.Color.green(argb),
        android.graphics.Color.blue(argb),
        android.graphics.Color.alpha(argb) / 255f,
    )

    private companion object {
        const val SRC_OUTLINE = "rova-outline"
        const val SRC_HEAT = "rova-heat"
        const val SRC_PINS = "rova-pins"
        const val SRC_USER = "rova-user-location"
        const val LYR_OUTLINE_FILL = "rova-outline-fill"
        const val LYR_OUTLINE_LINE = "rova-outline-line"
        const val LYR_HEAT = "rova-heat"
        const val LYR_PINS = "rova-pins"
        const val LYR_USER_ACCURACY = "rova-user-accuracy"
        const val LYR_USER_DOT = "rova-user-dot"
        const val CAMERA_ANIMATION_MILLIS = 300
        const val TAP_SLOP_DP = 20f
    }
}
