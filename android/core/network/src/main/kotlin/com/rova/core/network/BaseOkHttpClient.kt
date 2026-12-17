package com.rova.core.network

import javax.inject.Qualifier

/**
 * The shared base [okhttp3.OkHttpClient] of the app (ADR-A013, ADR-A205).
 *
 * Application interceptors, in order: User-Agent, `X-Request-ID`, `Idempotency-Key`, then the
 * `@EnvironmentInterceptors` set LAST (empty in LIVE; the in-app demo backend in DEMO). DEBUG
 * builds add the redacting logger as a network interceptor. It carries NO bearer token.
 *
 * Every other client derives from it with `newBuilder()`, so DEMO traffic is answered
 * consistently and the connection pool and dispatcher are shared:
 * - the API client inserts the auth interceptor before the environment interceptors and adds the
 *   single-flight refresh authenticator,
 * - the map package downloader and MapLibre tile client (Lane D) and image loading use it as is,
 *   or add their own settings (timeouts, Range handling), and never add auth.
 *
 * When adding application interceptors to a derived client, insert them before the environment
 * interceptors (`with(RovaHttpClients) { builder.insertBeforeEnvironment(it, envInterceptors) }`) if
 * the demo backend must see their effect; `addInterceptor` alone puts them after it.
 */
@Qualifier
@Retention(AnnotationRetention.RUNTIME)
annotation class BaseOkHttpClient
