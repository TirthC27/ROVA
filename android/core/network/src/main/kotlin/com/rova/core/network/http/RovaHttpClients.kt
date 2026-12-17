package com.rova.core.network.http

import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.network.auth.AuthInterceptor
import com.rova.core.network.auth.AuthTokenSource
import com.rova.core.network.auth.TokenRefreshAuthenticator
import okhttp3.Dispatcher
import okhttp3.OkHttpClient
import java.time.Duration

/**
 * Builds the two OkHttp clients. Kept free of Hilt so tests build exactly what the app uses.
 *
 * Interceptor order (application level): User-Agent, Idempotency-Key, request-ID capture, then
 * auth (API client only). Network level: the redacting logger, DEBUG builds only, so it sees
 * each attempt including the authenticator's retry.
 */
object RovaHttpClients {
    val CONNECT_TIMEOUT: Duration = Duration.ofSeconds(15)
    val READ_TIMEOUT: Duration = Duration.ofSeconds(30)
    val WRITE_TIMEOUT: Duration = Duration.ofSeconds(30)
    val CALL_TIMEOUT: Duration = Duration.ofSeconds(60)

    /** Base settings shared by both clients. */
    fun base(
        config: AppConfig,
        osRelease: String?,
        requestIdTracker: RequestIdTracker,
        logSink: ((String) -> Unit)?,
    ): OkHttpClient.Builder = OkHttpClient.Builder()
        .connectTimeout(CONNECT_TIMEOUT)
        .readTimeout(READ_TIMEOUT)
        .writeTimeout(WRITE_TIMEOUT)
        .callTimeout(CALL_TIMEOUT)
        .retryOnConnectionFailure(true)
        .followRedirects(false)
        .followSslRedirects(false)
        .addInterceptor(UserAgentInterceptor(config.versionName, osRelease))
        .addInterceptor(IdempotencyKeyInterceptor())
        .addInterceptor(RequestIdInterceptor(requestIdTracker))
        .apply {
            if (logSink != null && config.environment == BuildEnvironment.DEBUG) {
                addNetworkInterceptor(RedactingHttpLogger(logSink))
            }
        }

    /** Client for all API services: bearer token plus single-flight refresh on 401. */
    fun apiClient(base: OkHttpClient.Builder, tokenSource: AuthTokenSource): OkHttpClient = base
        .addInterceptor(AuthInterceptor(tokenSource))
        .authenticator(TokenRefreshAuthenticator(tokenSource))
        .build()

    /**
     * Client for `/auth/...`: no token injection, no authenticator and its own dispatcher, so a
     * refresh can run while API calls are blocked waiting for it.
     */
    fun authClient(base: OkHttpClient.Builder): OkHttpClient = base
        .dispatcher(Dispatcher())
        .build()
}
