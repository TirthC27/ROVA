package com.rova.core.network.testing

import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.AppMode
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.PushProviderKind
import com.rova.core.network.ApiBaseUrl
import com.rova.core.network.RovaJson
import com.rova.core.network.auth.AuthTokenSource
import com.rova.core.network.call.RovaRetrofit
import com.rova.core.network.http.RequestIdTracker
import com.rova.core.network.http.RovaHttpClients
import kotlinx.coroutines.delay
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.Headers.Companion.headersOf
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.atomic.AtomicInteger

/** Builds the production client stack against a [MockWebServer] (or any base URL). */
class TestApi(
    baseUrl: String?,
    val tokenSource: AuthTokenSource = FakeTokenSource(initialToken = null),
    val environmentInterceptors: List<Interceptor> = emptyList(),
    mode: AppMode = AppMode.LIVE,
    val logLines: MutableList<String>? = null,
) {
    val config: AppConfig = testConfig(baseUrl, mode)
    val requestIdTracker = RequestIdTracker()
    val base: OkHttpClient = RovaHttpClients.base(
        config = config,
        osRelease = "16",
        requestIdTracker = requestIdTracker,
        environmentInterceptors = environmentInterceptors,
        logSink = logLines?.let { lines -> { line: String -> synchronized(lines) { lines += line } } },
    )
    val api: OkHttpClient = RovaHttpClients.api(base, tokenSource, environmentInterceptors)
    val retrofit = RovaRetrofit(ApiBaseUrl.resolve(config), { api }, RovaJson.instance.asConverterFactory(JSON))

    inline fun <reified T : Any> service(): T = retrofit.create()

    companion object {
        val JSON = "application/json; charset=utf-8".toMediaType()

        fun testConfig(baseUrl: String?, mode: AppMode = AppMode.LIVE): AppConfig = AppConfig(
            environment = BuildEnvironment.DEBUG,
            apiBaseUrl = baseUrl,
            googleWebClientId = null,
            mapStyleUrl = null,
            terrainSourceUrl = null,
            billingChannel = BillingChannelKind.NONE,
            pushProvider = PushProviderKind.NONE,
            supportEmail = null,
            agencyContactEmail = null,
            versionName = "0.1.0-test",
            mode = mode,
        )

        fun MockWebServer.api(
            tokenSource: AuthTokenSource = FakeTokenSource(initialToken = null),
            environmentInterceptors: List<Interceptor> = emptyList(),
            logLines: MutableList<String>? = null,
        ): TestApi = TestApi(url("/").toString(), tokenSource, environmentInterceptors, logLines = logLines)
    }
}

/** JSON response helper. */
fun json(code: Int, body: String, vararg headers: Pair<String, String>): MockResponse =
    MockResponse(
        code = code,
        headers = headersOf("Content-Type", "application/json", *headers.flatMap { listOf(it.first, it.second) }.toTypedArray()),
        body = body,
    )

fun errorBody(code: String, message: String = "msg", requestId: String = "req-12345678", fieldErrors: String = "null"): String =
    """{"code":"$code","message":"$message","request_id":"$requestId","field_errors":$fieldErrors}"""

/**
 * In-memory [AuthTokenSource]. [refreshTo] is the token a refresh produces (null = refresh fails).
 * Counts refreshes and revocations; [refreshDelayMillis] widens the race window for concurrency tests.
 */
class FakeTokenSource(
    initialToken: String?,
    private val refreshTo: String? = "new-access-token",
    private val refreshDelayMillis: Long = 0,
) : AuthTokenSource {
    @Volatile
    var token: String? = initialToken
    val refreshCount = AtomicInteger()
    val revokeCount = AtomicInteger()

    override suspend fun accessToken(): String? = token

    override suspend fun refreshAccessToken(staleToken: String?): String? {
        refreshCount.incrementAndGet()
        if (refreshDelayMillis > 0) delay(refreshDelayMillis)
        token = refreshTo
        return refreshTo
    }

    override suspend fun onSessionRevoked() {
        revokeCount.incrementAndGet()
        token = null
    }
}
