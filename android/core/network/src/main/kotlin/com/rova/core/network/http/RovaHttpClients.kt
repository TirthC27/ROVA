package com.rova.core.network.http

import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.network.auth.AuthInterceptor
import com.rova.core.network.auth.AuthTokenSource
import com.rova.core.network.auth.TokenRefreshAuthenticator
import com.rova.core.network.auth.TokenRefreshCoordinator
import okhttp3.Dispatcher
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import java.time.Duration

/**
 * Builds the app's OkHttp clients. Free of Hilt so tests build exactly what the app uses.
 *
 * Application interceptor order:
 * - base (`@BaseOkHttpClient`): User-Agent, X-Request-ID, Idempotency-Key, environment interceptors
 * - API client: User-Agent, X-Request-ID, Idempotency-Key, **Auth**, environment interceptors
 *
 * Environment interceptors are always last, so the DEMO backend sees exactly the headers a live
 * server would. The redacting logger is a network interceptor (DEBUG builds only) and so sees
 * each attempt, including the authenticator's retry. It does not see DEMO traffic, which is
 * answered before the network.
 */
object RovaHttpClients {
    val CONNECT_TIMEOUT: Duration = Duration.ofSeconds(15)
    val READ_TIMEOUT: Duration = Duration.ofSeconds(30)
    val WRITE_TIMEOUT: Duration = Duration.ofSeconds(30)
    val CALL_TIMEOUT: Duration = Duration.ofSeconds(60)

    /** The shared base client (`@BaseOkHttpClient`). */
    fun base(
        config: AppConfig,
        osRelease: String?,
        requestIdTracker: RequestIdTracker,
        environmentInterceptors: Collection<Interceptor>,
        logSink: ((String) -> Unit)?,
    ): OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(CONNECT_TIMEOUT)
        .readTimeout(READ_TIMEOUT)
        .writeTimeout(WRITE_TIMEOUT)
        .callTimeout(CALL_TIMEOUT)
        .retryOnConnectionFailure(true)
        .followRedirects(false)
        .followSslRedirects(false)
        .addInterceptor(UserAgentInterceptor(config.versionName, osRelease))
        .addInterceptor(RequestIdInterceptor(requestIdTracker))
        .addInterceptor(IdempotencyKeyInterceptor())
        .apply { environmentInterceptors.forEach { addInterceptor(it) } }
        .apply {
            if (logSink != null && config.environment == BuildEnvironment.DEBUG) {
                addNetworkInterceptor(RedactingHttpLogger(logSink))
            }
        }
        .build()

    /**
     * Client for all API services except `/auth/google` and `/auth/refresh`: bearer token plus the
     * single-flight refresh on 401. Auth is inserted before [environmentInterceptors].
     */
    fun api(
        base: OkHttpClient,
        tokenSource: AuthTokenSource,
        environmentInterceptors: Collection<Interceptor>,
    ): OkHttpClient {
        val coordinator = TokenRefreshCoordinator(tokenSource)
        return base.newBuilder()
            .insertBeforeEnvironment(AuthInterceptor(tokenSource, coordinator), environmentInterceptors)
            .authenticator(TokenRefreshAuthenticator(coordinator))
            .build()
    }

    /**
     * Client for `/auth/google` and `/auth/refresh`: no token injection, no authenticator and its
     * own dispatcher, so a refresh can run while API calls are blocked waiting for it.
     */
    fun auth(base: OkHttpClient): OkHttpClient = base.newBuilder()
        .dispatcher(Dispatcher())
        .build()

    /**
     * Adds [interceptor] to this builder's application interceptors just before the first of
     * [environmentInterceptors] (or at the end when there are none).
     */
    fun OkHttpClient.Builder.insertBeforeEnvironment(
        interceptor: Interceptor,
        environmentInterceptors: Collection<Interceptor>,
    ): OkHttpClient.Builder = apply {
        val list = interceptors()
        val index = list.indexOfFirst { existing -> environmentInterceptors.any { it === existing } }
        if (index < 0) list.add(interceptor) else list.add(index, interceptor)
    }
}
