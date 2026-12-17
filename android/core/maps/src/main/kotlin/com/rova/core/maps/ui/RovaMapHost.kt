package com.rova.core.maps.ui

import android.content.Context
import android.view.View
import com.rova.core.maps.MapCamera
import com.rova.core.maps.style.MapStyleSpec
import com.rova.core.model.EntityId

/**
 * The native map behind RovaMap. Production uses [MapLibreMapHost]; Compose tests use a fake,
 * because MapLibre's native renderer does not run under Robolectric.
 */
interface RovaMapHost {
    val view: View

    fun onCreate()
    fun onStart()
    fun onResume()
    fun onPause()
    fun onStop()

    /** Idempotent; stops the map first when it is still started. */
    fun onDestroy()
    fun onLowMemory()

    fun setStyle(spec: MapStyleSpec, listener: StyleListener)

    /** Replaces pins, heat cells, outline and location dot. Applied when the style is loaded. */
    fun render(layers: MapLayerData)

    fun moveCamera(camera: MapCamera, animate: Boolean)

    fun setOnPinClickListener(listener: ((EntityId) -> Unit)?)

    interface StyleListener {
        /** [attribution] is the plain-text attribution of the style's sources ("" when none). */
        fun onStyleLoaded(attribution: String)

        fun onStyleFailed()
    }
}

fun interface MapHostFactory {
    fun create(context: Context): RovaMapHost
}
