package com.rova.core.maps.ui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.setValue
import com.rova.core.model.Coordinates
import org.maplibre.android.camera.CameraUpdateFactory
import org.maplibre.android.geometry.LatLng
import org.maplibre.android.maps.MapLibreMap

/** Remember alongside a single RovaMap. Commands never replace its style or view. */
class MapControls {
    internal var map: MapLibreMap? = null
    var styleGeneration by androidx.compose.runtime.mutableIntStateOf(0)
        internal set
    var bearing by mutableFloatStateOf(0f)
        internal set

    fun frame(path: List<Coordinates>, side: Int, top: Int, bottom: Int) {
        if (path.distinct().size < 2) return
        val bounds = org.maplibre.android.geometry.LatLngBounds.Builder()
            .includes(path.map { LatLng(it.latitude, it.longitude) }).build()
        map?.easeCamera(CameraUpdateFactory.newLatLngBounds(bounds, side, top, side, bottom), 450)
    }

    fun north() = map?.resetNorth()
    fun zoom(delta: Double) = map?.easeCamera(CameraUpdateFactory.zoomBy(delta), 300)
    fun center(point: Coordinates, zoom: Double) =
        map?.easeCamera(CameraUpdateFactory.newLatLngZoom(LatLng(point.latitude, point.longitude), zoom), 450)
}
