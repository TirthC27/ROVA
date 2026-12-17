package com.rova.core.maps.maplibre

import android.content.Context
import android.os.Looper
import com.rova.core.maps.network.MapsHttpClient
import dagger.hilt.android.qualifiers.ApplicationContext
import okhttp3.OkHttpClient
import org.maplibre.android.MapLibre
import org.maplibre.android.module.http.HttpRequestUtil
import java.util.concurrent.atomic.AtomicBoolean
import javax.inject.Inject
import javax.inject.Singleton

/**
 * One-time MapLibre initialisation. Routes all MapLibre HTTP through the maps OkHttpClient with
 * `HttpRequestUtil.setOkHttpClient(Call.Factory)` (verified in the MapLibre Android 13.8.0 AAR),
 * so DEMO requests reach the in-app demo backend through the environment interceptors.
 *
 * RovaMap calls [ensureInitialized] before it creates a MapView; Lane A may also call it from
 * `Application.onCreate`. Idempotent; main thread only.
 */
@Singleton
class MapLibreSetup @Inject constructor(
    @ApplicationContext private val context: Context,
    @MapsHttpClient private val client: OkHttpClient,
) {
    private val initialized = AtomicBoolean(false)

    fun ensureInitialized() {
        check(Looper.myLooper() == Looper.getMainLooper()) { "MapLibre must be initialised on the main thread" }
        if (!initialized.compareAndSet(false, true)) return
        MapLibre.getInstance(context)
        HttpRequestUtil.setOkHttpClient(client)
        HttpRequestUtil.setLogEnabled(false) // request URLs can contain signed tokens
    }
}
