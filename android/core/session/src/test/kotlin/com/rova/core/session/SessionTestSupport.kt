package com.rova.core.session
import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.PushProviderKind
import com.rova.core.network.RovaJson
import com.rova.core.network.di.NetworkModule
import com.rova.core.network.http.RequestIdTracker
import com.rova.core.network.http.RovaHttpClients
import com.rova.core.network.service.NotificationsService
import com.rova.core.security.AuthTokens
import com.rova.core.security.SessionAccount
import com.rova.core.security.StoredSession
import com.rova.core.security.TokenStore
import dagger.Lazy
import mockwebserver3.MockResponse
import okhttp3.OkHttpClient
import java.time.Duration
import java.time.Instant
import java.util.Collections
import java.util.concurrent.TimeUnit
/** In-memory [TokenStore]. [saveSucceeds] = false simulates an unusable Android Keystore. */
internal class FakeTokenStore(initial: StoredSession? = null) : TokenStore {
    @Volatile
    var tokens: AuthTokens? = initial?.tokens
    @Volatile
    var account: SessionAccount? = initial?.account
    @Volatile
    var saveSucceeds = true
    @Volatile
    var clearCount = 0
    override suspend fun save(tokens: AuthTokens): Boolean {
        if (!saveSucceeds) return false
        this.tokens = tokens
        return true
    }
    override suspend fun read(): AuthTokens? = tokens
    override suspend fun saveSession(session: StoredSession): Boolean {
        if (!saveSucceeds) return false
        tokens = session.tokens
        account = session.account
        return true
    }
    override suspend fun readSession(): StoredSession? {
        val t = tokens ?: return null
        val a = account ?: return null
        return StoredSession(t, a)
    }
    override suspend fun clear() {
        clearCount++
        tokens = null
        account = null
    }
}
internal class RecordingCleanup(private val fail: Boolean = false) : SessionCleanup {
    val reasons: MutableList<SessionEndReason> = Collections.synchronizedList(mutableListOf())
    override suspend fun onSessionEnded(reason: SessionEndReason) {
        reasons += reason
        if (fail) throw IllegalStateException("cleanup failed")
    }
}
internal class TestClock(var instant: Instant = Instant.parse("2026-12-17T10:00:00Z")) {
    fun now(): Instant = instant
    fun advance(duration: Duration) {
        instant = instant.plus(duration)
    }
}
/**
 * The production `:core:network` stack (base, API and auth clients, Retrofit holders and
 * services from [NetworkModule]) wired to a [DefaultSessionRepository], exactly as Hilt wires it.
 */
internal class SessionHarness(
    baseUrl: String,
    val store: FakeTokenStore = FakeTokenStore(),
    val clock: TestClock = TestClock(),
    cleanups: List<SessionCleanup>? = null,
) {
    val cleanup = RecordingCleanup()
    private val cleanupSet: Set<SessionCleanup> = (cleanups ?: listOf(cleanup)).toSet()
    val logLines: MutableList<String> = Collections.synchronizedList(mutableListOf())
    private val config = AppConfig(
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
    )
    private val base: OkHttpClient = RovaHttpClients.base(
        config = config,
        osRelease = "16",
        requestIdTracker = RequestIdTracker(),
        environmentInterceptors = emptyList(),
        logSink = { logLines += it },
    )
    lateinit var repository: DefaultSessionRepository
        private set
    private val apiClient: OkHttpClient by lazy { RovaHttpClients.api(base, repository, emptyList()) }
    private val apiRetrofit = NetworkModule.provideApiRetrofit(config, Lazy { apiClient }, RovaJson.instance)
    private val authRetrofit = NetworkModule.provideAuthRetrofit(config, Lazy { RovaHttpClients.auth(base) }, RovaJson.instance)
    /** An authenticated endpoint for exercising the 401 → refresh → retry path. */
    val notifications: NotificationsService = NetworkModule.provideNotificationsService(apiRetrofit)
    init {
        val sessionService = NetworkModule.provideSessionService(apiRetrofit)
        repository = DefaultSessionRepository(
            tokenStore = store,
            authService = NetworkModule.provideAuthService(authRetrofit),
            sessionService = { sessionService },
            cleanups = { cleanupSet },
            now = clock::now,
            logoutTimeoutMillis = 5_000,
        )
    }
}
internal object Fixtures {
    const val USER_ID = "7d4b2c1e-0000-4000-8000-000000000001"
    const val ACCESS_1 = "access-SECRET-1"
    const val REFRESH_1 = "refresh-SECRET-1"
    const val ACCESS_2 = "access-SECRET-2"
    const val REFRESH_2 = "refresh-SECRET-2"
    val ACCOUNT = SessionAccount(USER_ID, "Asha Naik", "asha@example.invalid")
    fun stored(access: String = ACCESS_1, refresh: String = REFRESH_1, expiresAt: Instant?) =
        StoredSession(AuthTokens(access, refresh, expiresAt), ACCOUNT)
    fun me(id: String = USER_ID, name: String? = "Asha Naik", email: String? = "asha@example.invalid"): String =
        """{"id":"$id","display_name":${name.q()},"email":${email.q()},"setup_required":false,
            |"onboarding_completed_at":null,"created_at":"2026-12-01T09:00:00Z","roles":[],"is_creator":false,
            |"preferences":{"travel_theme":"beach","appearance":"system","locale":null,"distance_unit":"km","updated_at":"2026-12-01T09:00:00Z"},
            |"consents":[],"location_authorization":{"required_disclosure_version":null,"purposes":[],"updated_at":null,"disclosure_version":null,"status":"not_granted","crowd_contribution_active":false}}""".trimMargin()
    fun signIn(access: String, refresh: String, accessExpiresAt: Instant, user: String = me()): String =
        """{"token_type":"Bearer","access_token":"$access","access_expires_at":"$accessExpiresAt",
            |"refresh_token":"$refresh","refresh_expires_at":"${accessExpiresAt.plus(Duration.ofDays(60))}",
            |"is_new_user":false,"user":$user}""".trimMargin()
    fun tokenPair(access: String, refresh: String, accessExpiresAt: Instant): String =
        """{"token_type":"Bearer","access_token":"$access","access_expires_at":"$accessExpiresAt",
            |"refresh_token":"$refresh","refresh_expires_at":"${accessExpiresAt.plus(Duration.ofDays(60))}"}""".trimMargin()
    fun error(code: String): String = """{"code":"$code","message":"m","request_id":"req-12345678","field_errors":null}"""
    fun json(code: Int, body: String, delayMillis: Long = 0): MockResponse = MockResponse.Builder()
        .code(code)
        .setHeader("Content-Type", "application/json")
        .body(body)
        .apply { if (delayMillis > 0) headersDelay(delayMillis, TimeUnit.MILLISECONDS) }
        .build()
    fun noContent(): MockResponse = MockResponse.Builder().code(204).build()
    private fun String?.q(): String = if (this == null) "null" else "\"$this\""
}
