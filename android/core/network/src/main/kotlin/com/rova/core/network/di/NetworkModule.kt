package com.rova.core.network.di

import android.os.Build
import android.util.Log
import com.rova.core.common.config.AppConfig
import com.rova.core.network.ApiBaseUrl
import com.rova.core.network.RovaJson
import com.rova.core.network.auth.AuthTokenSource
import com.rova.core.network.call.RovaRetrofit
import com.rova.core.network.http.RequestIdTracker
import com.rova.core.network.http.RovaHttpClients
import com.rova.core.network.service.AuthService
import com.rova.core.network.service.BillingService
import com.rova.core.network.service.CreatorService
import com.rova.core.network.service.CrowdObservationService
import com.rova.core.network.service.CrowdService
import com.rova.core.network.service.DiscoveryService
import com.rova.core.network.service.FootprintsService
import com.rova.core.network.service.HiddenGemsService
import com.rova.core.network.service.LocalAwarenessService
import com.rova.core.network.service.MapsService
import com.rova.core.network.service.MeService
import com.rova.core.network.service.NotificationsService
import com.rova.core.network.service.SupportService
import com.rova.core.network.service.WishlistService
import dagger.Lazy
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import javax.inject.Qualifier
import javax.inject.Singleton

/** OkHttp client for API services (bearer token, single-flight refresh). */
@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class ApiHttpClient

/** OkHttp client for `/auth/...` only (no token injection, no authenticator, own dispatcher). */
@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class AuthHttpClient

@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class ApiRetrofit

@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class AuthRetrofit

/**
 * Network graph (ADR-A008, ADR-A202).
 *
 * [AuthTokenSource] is bound by `:core:session` (another lane). Until that binding exists,
 * anything that injects an API service fails Hilt validation at app level; that is expected.
 * There is deliberately no unqualified OkHttpClient: image loading and map downloads must not
 * receive bearer tokens, so they build their own clients.
 */
@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {

    private const val LOG_TAG = "RovaHttp"

    @Provides
    @Singleton
    fun provideJson(): Json = RovaJson.instance

    @Provides
    @Singleton
    @ApiHttpClient
    fun provideApiHttpClient(
        config: AppConfig,
        tokenSource: AuthTokenSource,
        requestIdTracker: RequestIdTracker,
    ): OkHttpClient = RovaHttpClients.apiClient(baseBuilder(config, requestIdTracker), tokenSource)

    @Provides
    @Singleton
    @AuthHttpClient
    fun provideAuthHttpClient(
        config: AppConfig,
        requestIdTracker: RequestIdTracker,
    ): OkHttpClient = RovaHttpClients.authClient(baseBuilder(config, requestIdTracker))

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
    fun provideMeService(@ApiRetrofit retrofit: RovaRetrofit): MeService = retrofit.create()

    @Provides
    @Singleton
    fun provideDiscoveryService(@ApiRetrofit retrofit: RovaRetrofit): DiscoveryService = retrofit.create()

    @Provides
    @Singleton
    fun provideHiddenGemsService(@ApiRetrofit retrofit: RovaRetrofit): HiddenGemsService = retrofit.create()

    @Provides
    @Singleton
    fun provideLocalAwarenessService(@ApiRetrofit retrofit: RovaRetrofit): LocalAwarenessService = retrofit.create()

    @Provides
    @Singleton
    fun provideFootprintsService(@ApiRetrofit retrofit: RovaRetrofit): FootprintsService = retrofit.create()

    @Provides
    @Singleton
    fun provideCrowdService(@ApiRetrofit retrofit: RovaRetrofit): CrowdService = retrofit.create()

    @Provides
    @Singleton
    fun provideCrowdObservationService(@ApiRetrofit retrofit: RovaRetrofit): CrowdObservationService =
        retrofit.create()

    @Provides
    @Singleton
    fun provideMapsService(@ApiRetrofit retrofit: RovaRetrofit): MapsService = retrofit.create()

    @Provides
    @Singleton
    fun provideWishlistService(@ApiRetrofit retrofit: RovaRetrofit): WishlistService = retrofit.create()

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

    private val JSON_MEDIA_TYPE = "application/json; charset=utf-8".toMediaType()

    private fun baseBuilder(config: AppConfig, requestIdTracker: RequestIdTracker): OkHttpClient.Builder =
        RovaHttpClients.base(
            config = config,
            osRelease = Build.VERSION.RELEASE,
            requestIdTracker = requestIdTracker,
            logSink = { line -> Log.d(LOG_TAG, line) },
        )
}
