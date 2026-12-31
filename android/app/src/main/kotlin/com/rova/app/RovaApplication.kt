package com.rova.app

import android.app.Application
import coil3.ImageLoader
import coil3.PlatformContext
import coil3.SingletonImageLoader
import coil3.network.okhttp.OkHttpNetworkFetcherFactory
import coil3.request.crossfade
import com.rova.core.network.BaseOkHttpClient
import com.rova.core.network.service.MediaService
import com.rova.core.ui.OwnerMediaFetcherFactory
import com.rova.core.ui.OwnerMediaKeyer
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
    @BaseOkHttpClient
    lateinit var httpClient: Lazy<OkHttpClient>
    @Inject
    lateinit var mediaService: Lazy<MediaService>

    override fun newImageLoader(context: PlatformContext): ImageLoader =
        ImageLoader.Builder(context)
            .components {
                add(OkHttpNetworkFetcherFactory(callFactory = { httpClient.get() }))
                // Owner-only photos: authenticated Retrofit call, per-account memory key, no disk cache.
                add(OwnerMediaFetcherFactory { mediaService.get() })
                add(OwnerMediaKeyer)
            }
            .crossfade(true)
            .build()
}
