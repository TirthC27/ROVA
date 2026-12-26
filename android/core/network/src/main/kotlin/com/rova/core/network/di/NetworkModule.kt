package com.rova.core.network.di

import android.os.Build
import android.util.Log
import com.rova.core.common.config.AppConfig
import com.rova.core.network.ApiBaseUrl
import com.rova.core.network.BaseOkHttpClient
import com.rova.core.network.RovaJson
import com.rova.core.network.auth.AuthTokenSource
import com.rova.core.network.call.RovaRetrofit
import com.rova.core.network.env.EnvironmentInterceptors
import com.rova.core.network.http.RequestIdTracker
import com.rova.core.network.http.RovaHttpClients
import com.rova.core.network.service.AuthService
import com.rova.core.network.service.BillingService
import com.rova.core.network.service.CreatorService
import com.rova.core.network.service.CrowdService
import com.rova.core.network.service.EnvironmentService
import com.rova.core.network.service.MediaService
import com.rova.core.network.service.ExploreService
import com.rova.core.network.service.FootprintsService
import com.rova.core.network.service.GeofenceService
import com.rova.core.network.service.LocalAwarenessService
import com.rova.core.network.service.MapsService
import com.rova.core.network.service.NotificationsService
import com.rova.core.network.service.ProfileService
import com.rova.core.network.service.SessionService
import com.rova.core.network.service.SupportService
import com.rova.core.network.service.WishlistService
import dagger.Lazy
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import javax.inject.Qualifier
import javax.inject.Singleton

/** API client: `@BaseOkHttpClient` + bearer token + single-flight refresh on 401. */
@Qualifier
@Retention(AnnotationRetention.RUNTIME)
annotation class ApiHttpClient

/** Client for `/auth/google` and `/auth/refresh` only: no token injection, no authenticator, own dispatcher. */
@Qualifier
@Retention(AnnotationRetention.RUNTIME)
annotation class AuthHttpClient

@Qualifier
@Retention(AnnotationRetention.RUNTIME)
annotation class ApiRetrofit

@Qualifier
@Retention(AnnotationRetention.RUNTIME)
annotation class AuthRetrofit

/**
 * Network graph (ADR-A008, ADR-A205). Provides [Json], the three OkHttp clients, the two
 * Retrofit holders and every service.
 *
 * [AuthTokenSource] is bound by `:core:session` (Lane C, Task 11). Until that binding exists,
 * anything that injects an API service fails Hilt validation at app level; that is expected.
 * There is deliberately no unqualified OkHttpClient. Map downloads, MapLibre and image loading
 * inject `@BaseOkHttpClient` (no bearer token) and derive with `newBuilder()`.
 */
@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {
    private const val LOG_TAG = "RovaHttp"
    private val JSON_MEDIA_TYPE = "application/json; charset=utf-8".toMediaType()

    @Provides
    @Singleton
    fun provideJson(): Json = RovaJson.instance

    @Provides
    @Singleton
    @BaseOkHttpClient
    fun provideBaseOkHttpClient(
        config: AppConfig,
        requestIdTracker: RequestIdTracker,
        @EnvironmentInterceptors environmentInterceptors: Set<@JvmSuppressWildcards Interceptor>,
    ): OkHttpClient = RovaHttpClients.base(
        config = config,
        osRelease = Build.VERSION.RELEASE,
        requestIdTracker = requestIdTracker,
        environmentInterceptors = environmentInterceptors,
        logSink = { line -> Log.d(LOG_TAG, line) },
    )

    @Provides
    @Singleton
    @ApiHttpClient
    fun provideApiHttpClient(
        @BaseOkHttpClient base: OkHttpClient,
        tokenSource: AuthTokenSource,
        @EnvironmentInterceptors environmentInterceptors: Set<@JvmSuppressWildcards Interceptor>,
    ): OkHttpClient = RovaHttpClients.api(base, tokenSource, environmentInterceptors)

    @Provides
    @Singleton
    @AuthHttpClient
    fun provideAuthHttpClient(@BaseOkHttpClient base: OkHttpClient): OkHttpClient = RovaHttpClients.auth(base)

    @Provides
    @Singleton
    @ApiRetrofit
    fun provideApiRetrofit(config: AppConfig, @ApiHttpClient client: Lazy<OkHttpClient>, json: Json): RovaRetrofit =
        RovaRetrofit(ApiBaseUrl.resolve(config), { client.get() }, json.asConverterFactory(JSON_MEDIA_TYPE))

    @Provides
    @Singleton
    @AuthRetrofit
    fun provideAuthRetrofit(config: AppConfig, @AuthHttpClient client: Lazy<OkHttpClient>, json: Json): RovaRetrofit =
        RovaRetrofit(ApiBaseUrl.resolve(config), { client.get() }, json.asConverterFactory(JSON_MEDIA_TYPE))

    @Provides
    @Singleton
    fun provideAuthService(@AuthRetrofit retrofit: RovaRetrofit): AuthService = retrofit.create()

    @Provides
    @Singleton
    fun provideEnvironmentService(@AuthRetrofit retrofit: RovaRetrofit): EnvironmentService = retrofit.create()

    @Provides
    @Singleton
    fun provideMediaService(@ApiRetrofit retrofit: RovaRetrofit): MediaService = retrofit.create()

    @Provides
    @Singleton
    fun provideSessionService(@ApiRetrofit retrofit: RovaRetrofit): SessionService = retrofit.create()

    @Provides
    @Singleton
    fun provideProfileService(@ApiRetrofit retrofit: RovaRetrofit): ProfileService = retrofit.create()

    @Provides
    @Singleton
    fun provideExploreService(@ApiRetrofit retrofit: RovaRetrofit): ExploreService = retrofit.create()

    @Provides
    @Singleton
    fun provideLocalAwarenessService(@ApiRetrofit retrofit: RovaRetrofit): LocalAwarenessService = retrofit.create()

    @Provides
    @Singleton
    fun provideCrowdService(@ApiRetrofit retrofit: RovaRetrofit): CrowdService = retrofit.create()

    @Provides
    @Singleton
    fun provideGeofenceService(@AuthRetrofit retrofit: RovaRetrofit): GeofenceService = retrofit.create()

    @Provides
    @Singleton
    fun provideMapsService(@ApiRetrofit retrofit: RovaRetrofit): MapsService = retrofit.create()

    @Provides
    @Singleton
    fun provideWishlistService(@ApiRetrofit retrofit: RovaRetrofit): WishlistService = retrofit.create()

    @Provides
    @Singleton
    fun provideFootprintsService(@ApiRetrofit retrofit: RovaRetrofit): FootprintsService = retrofit.create()

    @Provides
    @Singleton
    fun provideNotificationsService(@ApiRetrofit retrofit: RovaRetrofit): NotificationsService = retrofit.create()

    @Provides
    @Singleton
    fun provideSupportService(@ApiRetrofit retrofit: RovaRetrofit): SupportService = retrofit.create()

    @Provides
    @Singleton
    fun provideBillingService(@ApiRetrofit retrofit: RovaRetrofit): BillingService = retrofit.create()

    @Provides
    @Singleton
    fun provideCreatorService(@ApiRetrofit retrofit: RovaRetrofit): CreatorService = retrofit.create()
}
