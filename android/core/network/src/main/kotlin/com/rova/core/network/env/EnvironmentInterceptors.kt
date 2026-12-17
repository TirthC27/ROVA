package com.rova.core.network.env

import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.Multibinds
import okhttp3.Interceptor
import javax.inject.Qualifier

/**
 * Environment-specific OkHttp application interceptors (ADR-A013).
 *
 * LIVE builds contribute nothing (empty set). DEMO builds contribute the in-app demo backend
 * from :core:demo, which answers requests to `DemoEnvironment.BASE_URL` with responses that
 * conform to the canonical contract.
 *
 * Every OkHttpClient in the app (API client, map package downloader, MapLibre tile client) is
 * built from the shared base client in :core:network so these interceptors apply uniformly.
 * They must be added AFTER auth/idempotency interceptors and BEFORE the network.
 */
@Qualifier
@Retention(AnnotationRetention.RUNTIME)
annotation class EnvironmentInterceptors

@Module
@InstallIn(SingletonComponent::class)
abstract class EnvironmentInterceptorsModule {
    @Multibinds
    @EnvironmentInterceptors
    abstract fun environmentInterceptors(): Set<Interceptor>
}
