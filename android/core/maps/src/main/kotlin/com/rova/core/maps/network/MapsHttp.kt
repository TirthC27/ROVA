package com.rova.core.maps.network

import okhttp3.Interceptor
import okhttp3.OkHttpClient
import java.util.concurrent.TimeUnit
import javax.inject.Qualifier

/** The OkHttpClient used for every map request in :core:maps (package downloads and MapLibre). */
@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class MapsHttpClient

/**
 * Builds the maps client (ADR-A304). `@EnvironmentInterceptors` are added as the LAST application
 * interceptors, so in DEMO the in-app demo backend answers `https://demo.rova.invalid/...`
 * (styles, PMTiles range reads, glyphs, manifests, package files) and in LIVE the set is empty.
 *
 * TODO(Lane C): build from the shared `@BaseOkHttpClient` once :core:network publishes it, and
 * keep the environment interceptors last.
 */
object MapsHttp {
    fun build(environmentInterceptors: Set<Interceptor>, userAgent: String): OkHttpClient =
        OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(60, TimeUnit.SECONDS)
            .writeTimeout(30, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .addInterceptor(UserAgentInterceptor(userAgent))
            .apply { environmentInterceptors.forEach { addInterceptor(it) } }
            .build()

    fun userAgent(versionName: String): String = "ROVA-Android/$versionName"
}

/** Identifies ROVA to map servers. Carries no device or user identifiers. */
class UserAgentInterceptor(private val userAgent: String) : Interceptor {
    override fun intercept(chain: Interceptor.Chain) =
        chain.proceed(chain.request().newBuilder().header("User-Agent", userAgent).build())
}
