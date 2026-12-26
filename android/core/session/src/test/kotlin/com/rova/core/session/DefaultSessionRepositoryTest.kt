package com.rova.core.session
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.network.call.safeApiCallNoContent
import com.rova.core.session.Fixtures.ACCESS_1
import com.rova.core.session.Fixtures.ACCESS_2
import com.rova.core.session.Fixtures.ACCOUNT
import com.rova.core.session.Fixtures.REFRESH_1
import com.rova.core.session.Fixtures.REFRESH_2
import com.rova.core.session.Fixtures.USER_ID
import com.rova.core.session.Fixtures.error
import com.rova.core.session.Fixtures.json
import com.rova.core.session.Fixtures.noContent
import com.rova.core.session.Fixtures.signIn
import com.rova.core.session.Fixtures.stored
import com.rova.core.session.Fixtures.tokenPair
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.time.Duration
import java.util.Collections
import java.util.concurrent.atomic.AtomicInteger
/**
 * [DefaultSessionRepository] with the production `:core:network` client against MockWebServer.
 * `runBlocking` (not `runTest`): requests use real sockets, and virtual time would fire the
 * logout timeout before the server answers.
 */
class DefaultSessionRepositoryTest {
    private lateinit var server: MockWebServer
    private lateinit var harness: SessionHarness
    private val repository get() = harness.repository
    private val store get() = harness.store
    private val clock get() = harness.clock
    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        harness = SessionHarness(server.url("/").toString())
    }
    @After
    fun tearDown() {
        // Some tests close the server early to simulate being offline.
        runCatching { server.close() }
    }
    private fun signedInHarness(expiresIn: Duration = Duration.ofMinutes(15)): SessionHarness {
        val clock = TestClock()
        harness = SessionHarness(
            server.url("/").toString(),
            FakeTokenStore(stored(expiresAt = clock.now().plus(expiresIn))),
            clock,
        )
        return harness
    }
    @Test
    fun accountTokenPairsTheStoredAccountWithItsToken() = runBlocking {
        signedInHarness()
        val bound = repository.accountToken()!!
        assertEquals(USER_ID, bound.accountId)
        assertEquals(ACCESS_1, bound.accessToken)
        assertEquals(USER_ID, repository.accountId())
        assertNull(SessionHarness(server.url("/").toString()).repository.accountToken())
    }

    // ---- sign-in ----
    @Test
    fun signInStoresTokensSecurelyAndPublishesSignedIn() = runBlocking {
        server.enqueue(json(200, signIn(ACCESS_1, REFRESH_1, clock.now().plusSeconds(900))))
        val result = repository.signInWithGoogle("google-id-token-0123456789")
        val expected = SessionState.SignedIn(USER_ID, "Asha Naik", "asha@example.invalid")
        assertEquals(DataResult.Success(expected), result)
        assertEquals(expected, repository.state.value)
        assertEquals(stored(expiresAt = clock.now().plusSeconds(900)), store.readSession())
        val request = server.takeRequest()
        assertEquals("/api/v1/auth/google", request.url.encodedPath)
        assertEquals("""{"id_token":"google-id-token-0123456789"}""", request.body?.utf8())
        assertNull("the auth client sends no bearer token", request.headers["Authorization"])
        assertEquals(ACCESS_1, repository.accessToken())
    }
    @Test
    fun signInNotConfiguredMapsToNotConfiguredAndStoresNothing() = runBlocking {
        server.enqueue(json(503, error("google_sign_in_not_configured")))
        val result = repository.signInWithGoogle("google-id-token-0123456789")
        assertEquals(DataResult.Failure(RovaError.NotConfigured("google_sign_in")), result)
        assertEquals(SessionState.Restoring, repository.state.value)
        assertNull(store.readSession())
        assertNull(repository.accessToken())
    }
    @Test
    fun rejectedGoogleTokenIsASignInFailureNotAnExpiredSession() = runBlocking {
        server.enqueue(json(401, error("id_token_replayed")))
        val result = repository.signInWithGoogle("google-id-token-0123456789")
        assertEquals("id_token_replayed", ((result as DataResult.Failure).error as RovaError.Forbidden).code)
        assertTrue(harness.cleanup.reasons.isEmpty())
    }
    @Test
    fun unusableSecureStorageKeepsTheSessionInMemory() = runBlocking {
        store.saveSucceeds = false
        server.enqueue(json(200, signIn(ACCESS_1, REFRESH_1, clock.now().plusSeconds(900))))
        assertTrue(repository.signInWithGoogle("google-id-token-0123456789") is DataResult.Success)
        assertTrue(repository.state.value is SessionState.SignedIn)
        assertEquals(ACCESS_1, repository.accessToken())
        assertNull(store.readSession())
    }
    @Test
    fun signingInAsAnotherAccountCleansUpThePreviousOne() = runBlocking {
        signedInHarness()
        repository.restore()
        val other = "7d4b2c1e-0000-4000-8000-000000000002"
        server.enqueue(json(200, signIn(ACCESS_2, REFRESH_2, clock.now().plusSeconds(900), Fixtures.me(id = other))))
        repository.signInWithGoogle("google-id-token-0123456789")
        assertEquals(listOf(SessionEndReason.LOGOUT), harness.cleanup.reasons)
        assertEquals(other, (repository.state.value as SessionState.SignedIn).userId)
    }
    // ---- restore ----
    @Test
    fun restoreWithoutStoredSessionIsSignedOut() = runBlocking {
        assertEquals(SessionState.Restoring, repository.state.value)
        repository.restore()
        assertEquals(SessionState.SignedOut, repository.state.value)
        assertEquals(0, server.requestCount)
    }
    @Test
    fun restoreWithValidTokenIsSignedInWithoutANetworkCall() = runBlocking {
        signedInHarness()
        repository.restore()
        assertEquals(SessionState.SignedIn(USER_ID, ACCOUNT.displayName, ACCOUNT.email), repository.state.value)
        assertEquals(0, server.requestCount)
        assertEquals(ACCESS_1, repository.accessToken())
    }
    @Test
    fun restoreRefreshesAnExpiredAccessToken() = runBlocking {
        signedInHarness(expiresIn = Duration.ofMinutes(-5))
        server.enqueue(json(200, tokenPair(ACCESS_2, REFRESH_2, clock.now().plusSeconds(900))))
        repository.restore()
        assertTrue(repository.state.value is SessionState.SignedIn)
        val request = server.takeRequest()
        assertEquals("/api/v1/auth/refresh", request.url.encodedPath)
        assertEquals("""{"refresh_token":"$REFRESH_1"}""", request.body?.utf8())
        assertEquals(ACCESS_2, store.read()?.accessToken)
        assertEquals(REFRESH_2, store.read()?.refreshToken)
        assertEquals("the account survives rotation", ACCOUNT, store.readSession()?.account)
        assertEquals(ACCESS_2, repository.accessToken())
    }
    @Test
    fun restoreOfflineKeepsTheStoredSession() = runBlocking {
        signedInHarness(expiresIn = Duration.ofMinutes(-5))
        server.close()
        repository.restore()
        assertTrue("offline-first: still signed in", repository.state.value is SessionState.SignedIn)
        assertEquals(ACCESS_1, store.read()?.accessToken)
        assertTrue(harness.cleanup.reasons.isEmpty())
    }
    @Test
    fun restoreWithReusedRefreshTokenExpiresAsRevokedAndClearsTokens() = runBlocking {
        signedInHarness(expiresIn = Duration.ofMinutes(-5))
        server.enqueue(json(401, error("refresh_token_reused")))
        repository.restore()
        assertEquals(SessionState.Expired(ExpiryReason.REVOKED), repository.state.value)
        assertNull(store.read())
        assertNull(repository.accessToken())
        assertEquals(listOf(SessionEndReason.SESSION_EXPIRED), harness.cleanup.reasons)
    }
    @Test
    fun restoreWithInvalidRefreshTokenExpiresAsRefreshFailed() = runBlocking {
        signedInHarness(expiresIn = Duration.ofMinutes(-5))
        server.enqueue(json(401, error("invalid_refresh_token")))
        repository.restore()
        assertEquals(SessionState.Expired(ExpiryReason.REFRESH_FAILED), repository.state.value)
        assertNull(store.read())
    }
    @Test
    fun restoreRunsOnce() = runBlocking {
        signedInHarness()
        repository.restore()
        repository.restore()
        assertTrue(repository.state.value is SessionState.SignedIn)
        assertEquals(0, server.requestCount)
    }
    // ---- refresh through the network layer ----
    @Test
    fun expiredTokenOnAnApiCallIsRefreshedAndTheCallRetried() = runBlocking {
        signedInHarness()
        repository.restore()
        server.enqueue(json(401, error("token_expired")))
        server.enqueue(json(200, tokenPair(ACCESS_2, REFRESH_2, clock.now().plusSeconds(900))))
        server.enqueue(noContent())
        val result = safeApiCallNoContent { harness.notifications.markAllNotificationsRead() }
        assertEquals(DataResult.Success(Unit), result)
        assertEquals("Bearer $ACCESS_1", server.takeRequest().headers["Authorization"])
        assertEquals("/api/v1/auth/refresh", server.takeRequest().url.encodedPath)
        assertEquals("Bearer $ACCESS_2", server.takeRequest().headers["Authorization"])
        assertEquals(ACCESS_2, store.read()?.accessToken)
        assertTrue(repository.state.value is SessionState.SignedIn)
    }
    @Test
    fun concurrent401sCauseExactlyOneRefreshCall() = runBlocking {
        signedInHarness()
        repository.restore()
        val refreshBodies = Collections.synchronizedList(mutableListOf<String?>())
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse = when {
                request.url.encodedPath == "/api/v1/auth/refresh" -> {
                    refreshBodies += request.body?.utf8()
                    json(200, tokenPair(ACCESS_2, REFRESH_2, clock.now().plusSeconds(900)), delayMillis = 300)
                }
                request.headers["Authorization"] == "Bearer $ACCESS_2" -> noContent()
                else -> json(401, error("token_expired"))
            }
        }
        val results = withContext(Dispatchers.IO) {
            (1..8).map { async { safeApiCallNoContent { harness.notifications.markAllNotificationsRead() } } }.awaitAll()
        }
        assertTrue("all calls succeed: $results", results.all { it == DataResult.Success(Unit) })
        assertEquals("exactly one /auth/refresh", listOf("""{"refresh_token":"$REFRESH_1"}"""), refreshBodies.toList())
        assertEquals(ACCESS_2, store.read()?.accessToken)
        assertTrue(repository.state.value is SessionState.SignedIn)
    }
    @Test
    fun concurrentDirectRefreshCallsShareOneRequest() = runBlocking {
        signedInHarness()
        repository.restore()
        val refreshes = AtomicInteger()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                refreshes.incrementAndGet()
                return json(200, tokenPair(ACCESS_2, REFRESH_2, clock.now().plusSeconds(900)), delayMillis = 200)
            }
        }
        val tokens = withContext(Dispatchers.IO) {
            (1..5).map { async { repository.refreshAccessToken(ACCESS_1) } }.awaitAll()
        }
        assertEquals(List(5) { ACCESS_2 }, tokens)
        assertEquals(1, refreshes.get())
    }
    @Test
    fun refreshReuseDuringAnApiCallExpiresTheSession() = runBlocking {
        signedInHarness()
        repository.restore()
        server.enqueue(json(401, error("token_expired")))
        server.enqueue(json(401, error("refresh_token_reused")))
        val result = safeApiCallNoContent { harness.notifications.markAllNotificationsRead() }
        assertEquals(DataResult.Failure(RovaError.SessionExpired), result)
        assertEquals(SessionState.Expired(ExpiryReason.REVOKED), repository.state.value)
        assertNull(store.read())
        assertEquals(listOf(SessionEndReason.SESSION_EXPIRED), harness.cleanup.reasons)
    }
    @Test
    fun revokedSessionOnAnApiCallExpiresWithoutRefreshing() = runBlocking {
        signedInHarness()
        repository.restore()
        server.enqueue(json(401, error("session_revoked")))
        val result = safeApiCallNoContent { harness.notifications.markAllNotificationsRead() }
        assertEquals(DataResult.Failure(RovaError.SessionExpired), result)
        assertEquals(SessionState.Expired(ExpiryReason.REVOKED), repository.state.value)
        assertNull(store.read())
        assertEquals("no /auth/refresh", 1, server.requestCount)
        assertEquals(listOf(SessionEndReason.SESSION_EXPIRED), harness.cleanup.reasons)
    }
    @Test
    fun transientRefreshFailureKeepsTheSession() = runBlocking {
        signedInHarness()
        repository.restore()
        server.enqueue(json(401, error("token_expired")))
        server.enqueue(json(503, error("upstream_unavailable")))
        safeApiCallNoContent { harness.notifications.markAllNotificationsRead() }
        assertTrue("a 503 on /auth/refresh is not a revocation", repository.state.value is SessionState.SignedIn)
        assertEquals(ACCESS_1, store.read()?.accessToken)
        assertTrue(harness.cleanup.reasons.isEmpty())
    }
    @Test
    fun tokenExpiredByTheClockIsRefreshedBeforeTheRequest() = runBlocking {
        signedInHarness()
        repository.restore()
        clock.advance(Duration.ofMinutes(20))
        server.enqueue(json(200, tokenPair(ACCESS_2, REFRESH_2, clock.now().plusSeconds(900))))
        server.enqueue(noContent())
        assertEquals(DataResult.Success(Unit), safeApiCallNoContent { harness.notifications.markAllNotificationsRead() })
        assertEquals("/api/v1/auth/refresh", server.takeRequest().url.encodedPath)
        assertEquals("Bearer $ACCESS_2", server.takeRequest().headers["Authorization"])
        assertEquals(2, server.requestCount)
    }
    // ---- logout and deletion ----
    @Test
    fun logoutRevokesServerSideAndClearsTokens() = runBlocking {
        signedInHarness()
        repository.restore()
        server.enqueue(noContent())
        assertEquals(DataResult.Success(Unit), repository.logout())
        val request = server.takeRequest()
        assertEquals("/api/v1/auth/logout", request.url.encodedPath)
        assertEquals("Bearer $ACCESS_1", request.headers["Authorization"])
        assertEquals(SessionState.SignedOut, repository.state.value)
        assertNull(store.read())
        assertNull(repository.accessToken())
        assertEquals(listOf(SessionEndReason.LOGOUT), harness.cleanup.reasons)
    }
    @Test
    fun logoutOfflineStillClearsLocalCredentials() = runBlocking {
        signedInHarness()
        repository.restore()
        server.close()
        assertEquals(DataResult.Success(Unit), repository.logout())
        assertEquals(SessionState.SignedOut, repository.state.value)
        assertNull(store.read())
        assertNull(repository.accessToken())
        assertEquals(listOf(SessionEndReason.LOGOUT), harness.cleanup.reasons)
    }
    @Test
    fun logoutWithRevokedSessionEndsSignedOutNotExpired() = runBlocking {
        signedInHarness()
        repository.restore()
        server.enqueue(json(401, error("session_revoked")))
        repository.logout()
        assertEquals(SessionState.SignedOut, repository.state.value)
        assertEquals(listOf(SessionEndReason.LOGOUT), harness.cleanup.reasons)
    }
    @Test
    fun accountDeletionWipesTheSession() = runBlocking {
        signedInHarness()
        repository.restore()
        repository.onAccountDeleted()
        assertEquals(SessionState.Expired(ExpiryReason.ACCOUNT_DELETED), repository.state.value)
        assertNull(store.read())
        assertNull(repository.accessToken())
        assertEquals(listOf(SessionEndReason.ACCOUNT_DELETED), harness.cleanup.reasons)
        assertEquals(0, server.requestCount)
    }
    @Test
    fun aFailingCleanupDoesNotStopTheOthers() = runBlocking {
        val clock = TestClock()
        val failing = RecordingCleanup(fail = true)
        val second = RecordingCleanup()
        harness = SessionHarness(
            server.url("/").toString(),
            FakeTokenStore(stored(expiresAt = clock.now().plusSeconds(900))),
            clock,
            cleanups = listOf(failing, second),
        )
        repository.restore()
        repository.onAccountDeleted()
        assertEquals(listOf(SessionEndReason.ACCOUNT_DELETED), failing.reasons)
        assertEquals(listOf(SessionEndReason.ACCOUNT_DELETED), second.reasons)
        assertEquals(SessionState.Expired(ExpiryReason.ACCOUNT_DELETED), repository.state.value)
    }
    @Test
    fun tokensNeverAppearInTheHttpLog() = runBlocking {
        server.enqueue(json(200, signIn(ACCESS_1, REFRESH_1, clock.now().plusSeconds(900))))
        repository.signInWithGoogle("google-id-token-SECRET-0123456789")
        server.enqueue(json(401, error("token_expired")))
        server.enqueue(json(200, tokenPair(ACCESS_2, REFRESH_2, clock.now().plusSeconds(900))))
        server.enqueue(noContent())
        safeApiCallNoContent { harness.notifications.markAllNotificationsRead() }
        server.enqueue(noContent())
        repository.logout()
        val log = harness.logLines.joinToString("\n")
        assertTrue("the redacting logger ran", log.isNotEmpty())
        assertFalse(log.contains("SECRET"))
        assertFalse(repository.state.value.toString().contains("SECRET"))
    }
}
