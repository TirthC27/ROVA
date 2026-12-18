package com.rova.app

import android.app.Application
import coil3.ImageLoader
import coil3.PlatformContext
import coil3.SingletonImageLoader
import coil3.network.okhttp.OkHttpNetworkFetcherFactory
import coil3.request.crossfade
import com.rova.core.maps.maplibre.MapLibreSetup
import com.rova.core.network.BaseOkHttpClient
import dagger.Lazy
import dagger.hilt.android.HiltAndroidApp
import okhttp3.OkHttpClient
import javax.inject.Inject

/**
 * OfflineDownloadWorker is built by WorkManager's default factory and reads its dependencies
 * from a Hilt entry point, so no HiltWorkerFactory / Configuration.Provider is needed here.
 *
 * Images: Coil 3 cannot load http(s) URLs without a network fetcher. Destination photos
 * (licensed Wikimedia Commons files and moderated uploads) load through `@BaseOkHttpClient`,
 * which sends the ROVA User-Agent and request IDs but never the bearer token.
 */
@HiltAndroidApp
class RovaApplication : Application(), SingletonImageLoader.Factory {

    @Inject
    lateinit var mapLibreSetup: MapLibreSetup

    @Inject
    @BaseOkHttpClient
    lateinit var httpClient: Lazy<OkHttpClient>

    override fun onCreate() {
        super.onCreate()
        mapLibreSetup.ensureInitialized()
    }

    override fun newImageLoader(context: PlatformContext): ImageLoader =
        ImageLoader.Builder(context)
            .components { add(OkHttpNetworkFetcherFactory(callFactory = { httpClient.get() })) }
            .crossfade(true)
            .build()
}
