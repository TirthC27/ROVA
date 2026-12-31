package com.rova.core.data.testing

import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.AppMode
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.PushProviderKind
import com.rova.core.common.network.ConnectivityMonitor
import com.rova.core.data.cache.CachedReads
import com.rova.core.data.cache.DataClock
import com.rova.core.data.session.AccountState
import com.rova.core.data.sync.IdempotencyKeys
import com.rova.core.data.sync.SyncScheduler
import com.rova.core.data.sync.SyncTriggers
import com.rova.core.database.RovaCacheDatabase
import com.rova.core.database.cache.RoomCacheStore
import com.rova.core.network.RovaJson
import com.rova.core.network.auth.AccountToken
import com.rova.core.network.auth.AuthTokenSource
import com.rova.core.network.call.RovaRetrofit
import com.rova.core.network.di.NetworkModule
import com.rova.core.network.http.RequestIdTracker
import com.rova.core.network.http.RovaHttpClients
import dagger.Lazy
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import okhttp3.Headers.Companion.headersOf
import okhttp3.Interceptor
import java.io.IOException
import java.time.Instant
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

/**
 * The production network stack (`RovaHttpClients`, `NetworkModule.provideApiRetrofit`, the real
 * services and `safeApiCall`) against a [MockWebServer], plus an in-memory `rova-cache.db`.
 * [offline] makes every call fail with an `IOException` before it leaves the client, which
 * `safeApiCall` maps to `RovaError.Offline`, so one test can go offline and come back.
 */
internal class DataTestHarness(val server: MockWebServer, scope: CoroutineScope) {
    val clock = TestClock()
    val tokenSource = FakeTokenSource("access-token")
    private val offlineSwitch = OfflineSwitch()
    var offline: Boolean
        get() = offlineSwitch.offline
        set(value) {
            offlineSwitch.offline = value
        }

    val config = AppConfig(
        environment = BuildEnvironment.DEBUG,
        apiBaseUrl = server.url("/").toString(),
        googleWebClientId = null,
        mapStyleUrl = null,
        terrainSourceUrl = null,
        billingChannel = BillingChannelKind.NONE,
        pushProvider = PushProviderKind.NONE,
        supportEmail = null,
        agencyContactEmail = null,
        versionName = "0.1.0-test",
        mode = AppMode.LIVE,
    )
    private val base = RovaHttpClients.base(config, "16", RequestIdTracker(), listOf(offlineSwitch), logSink = null)
    private val api = RovaHttpClients.api(base, tokenSource, listOf(offlineSwitch))
    val retrofit: RovaRetrofit = NetworkModule.provideApiRetrofit(config, Lazy { api }, RovaJson.instance)

    inline fun <reified T : Any> service(): T = retrofit.create()

    val database: RovaCacheDatabase =
        Room.inMemoryDatabaseBuilder(ApplicationProvider.getApplicationContext(), RovaCacheDatabase::class.java)
            .allowMainThreadQueries()
            .build()
    val cacheStore = RoomCacheStore(database.cachedDocumentDao()) { clock.now }
    val dataClock = DataClock { clock.now }
    val cache = CachedReads(cacheStore, dataClock, Dispatchers.Default)
    val account = AccountState(tokenSource)
    val scheduler = FakeSyncScheduler()
    val connectivity = FakeConnectivity()
    val triggers = SyncTriggers(scheduler, account, connectivity, scope, cacheStore)
    val keys = SequentialKeys()

    fun close() {
        database.close()
    }

    /** The next request, failing the test instead of hanging when none was sent. */
    fun takeRequest(): RecordedRequest = checkNotNull(server.takeRequest(5, TimeUnit.SECONDS)) { "No request was sent" }
}

/** Mutable test clock with millisecond precision (Room stores epoch millis). */
class TestClock(var now: Instant = Instant.parse("2026-12-17T10:00:00Z")) {
    fun advanceSeconds(seconds: Long) {
        now = now.plusSeconds(seconds)
    }
}

class OfflineSwitch : Interceptor {
    @Volatile
    var offline: Boolean = false

    override fun intercept(chain: Interceptor.Chain): okhttp3.Response {
        if (offline) throw IOException("test: no connectivity")
        return chain.proceed(chain.request())
    }
}

class FakeTokenSource(@Volatile var token: String?) : AuthTokenSource {
    @Volatile
    var account: String = "user-1"

    override suspend fun accessToken(): String? = token

    override suspend fun accountId(): String? = account.takeIf { token != null }

    override suspend fun accountToken(): AccountToken? = token?.let { AccountToken(account, it) }

    override suspend fun refreshAccessToken(staleToken: String?): String? = null

    override suspend fun onSessionRevoked() {
        token = null
    }
}

internal class FakeSyncScheduler : SyncScheduler {
    val requests = AtomicInteger()
    val cancels = AtomicInteger()

    override fun requestSync() {
        requests.incrementAndGet()
    }

    override fun cancel() {
        cancels.incrementAndGet()
    }
}

class FakeConnectivity : ConnectivityMonitor {
    val online = MutableStateFlow(true)
    override val isOnline = online
}

internal class SequentialKeys : IdempotencyKeys {
    private val next = AtomicInteger()
    override fun newKey(): String = "idem-key-${next.incrementAndGet()}"
}

fun json(code: Int, body: String): MockResponse =
    MockResponse(code = code, headers = headersOf("Content-Type", "application/json"), body = body)

fun noContent(): MockResponse = MockResponse(code = 204)

fun error(code: Int, errorCode: String): MockResponse =
    json(code, """{"code":"$errorCode","message":"m","request_id":"req-12345678","field_errors":null}""")
