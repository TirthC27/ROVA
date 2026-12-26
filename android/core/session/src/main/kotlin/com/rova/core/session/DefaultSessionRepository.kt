package com.rova.core.session
import com.rova.core.common.result.DataResult
import com.rova.core.network.RovaJson
import com.rova.core.network.auth.AccountToken
import com.rova.core.network.auth.AuthTokenSource
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.Timestamps
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.call.safeApiCallNoContent
import com.rova.core.network.dto.GoogleSignInRequestDto
import com.rova.core.common.result.RovaError
import com.rova.core.network.mapper.demoAccountKeyOrNull
import com.rova.core.network.dto.DemoSignInRequestDto
import com.rova.core.network.dto.RefreshRequestDto
import com.rova.core.network.dto.SignInResponseDto
import com.rova.core.network.dto.TokenPairDto
import com.rova.core.network.service.AuthService
import com.rova.core.network.service.SessionService
import com.rova.core.security.AuthTokens
import com.rova.core.security.SessionAccount
import com.rova.core.security.StoredSession
import com.rova.core.security.TokenStore
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import retrofit2.Response
import java.time.Duration
import java.time.Instant
import java.util.concurrent.atomic.AtomicBoolean
/**
 * The app's [SessionRepository] and [AuthTokenSource] (Task 11, ADR-A250 to ADR-A253). One
 * instance serves both roles, so the network layer and the UI see the same credentials.
 *
 * - Tokens and the account live in [TokenStore] (Tink + Android Keystore) and in memory. If the
 *   secure store is unusable, the session is kept in memory only.
 * - `/auth/google` and `/auth/refresh` go through [authService] (auth client, no bearer). Logout
 *   goes through [sessionService] (API client, bearer), which is resolved lazily because the API
 *   client itself depends on this class as its [AuthTokenSource].
 * - Refresh is single-flight: [mutex] serialises rotations, and a caller whose stale token was
 *   already replaced gets the new token without another request. The rotation runs
 *   non-cancellably, so a rotated refresh token is never lost to a cancelled caller (which would
 *   make the next refresh look like reuse).
 * - A refresh rejected by the server (`refresh_token_reused`, `session_revoked`,
 *   `invalid_refresh_token`) clears the tokens and ends in [SessionState.Expired]. Offline, 5xx and
 *   429 keep the session (offline-first) and are retried later.
 * - Every session end (logout, expiry, account deletion) clears the tokens, runs every
 *   [SessionCleanup], then publishes the end state.
 * - The same code runs in DEMO and LIVE; only the transport differs (ADR-A013).
 *
 * Nothing here logs. Token values, names and emails never reach a log or `toString`.
 */
class DefaultSessionRepository(
    private val tokenStore: TokenStore,
    private val authService: AuthService,
    private val sessionService: () -> SessionService,
    private val cleanups: () -> Set<SessionCleanup>,
    private val now: () -> Instant = Instant::now,
    private val logoutTimeoutMillis: Long = LOGOUT_TIMEOUT_MILLIS,
    /** True only in the demo flavour (AppConfig.isDemo); guards [signInWithDemoAccount]. */
    private val demoSignInAllowed: Boolean = false,
) : SessionRepository, AuthTokenSource {
    private val _state = MutableStateFlow<SessionState>(SessionState.Restoring)
    override val state: StateFlow<SessionState> = _state.asStateFlow()
    /**
     * Guards [credentials], [loaded] and token rotation. It is never held while calling through
     * the API client (whose interceptor calls [accessToken]) or while running cleanups.
     */
    private val mutex = Mutex()
    private val restoreMutex = Mutex()
    @Volatile
    private var credentials: Credentials? = null
    @Volatile
    private var loaded = false
    @Volatile
    private var restored = false
    /** Access token whose last refresh failed for a transient reason (offline, 5xx, 429). */
    @Volatile
    private var transientFailureToken: String? = null
    /** Earliest time for the next proactive refresh after a transient failure. */
    @Volatile
    private var proactiveRetryAt: Instant = Instant.MIN
    private val logoutInProgress = AtomicBoolean(false)
    // ---- SessionRepository ----
    /**
     * Reads the stored session. An access token that is expired (device clock, 60 s margin) is
     * refreshed first. Ends in SignedIn, SignedOut, or Expired when the server rejects the
     * refresh. Offline, a stored session stays SignedIn. Runs once; later calls return at once.
     */
    override suspend fun restore() {
        restoreMutex.withLock {
            if (restored) return
            val current = mutex.withLock { loadLocked() }
            if (current != null && current.isAccessExpired(now())) {
                if (refresh(current.tokens.accessToken) is RefreshOutcome.Rejected) {
                    restored = true
                    return
                }
            }
            val latest = credentials
            _state.compareAndSet(SessionState.Restoring, latest?.account?.toSignedIn() ?: SessionState.SignedOut)
            restored = true
        }
    }
    /**
     * `POST /auth/google`. On success the tokens and account are stored and the state becomes
     * SignedIn. Failures leave the state unchanged and are returned as mapped by `safeApiCall`:
     * `503 google_sign_in_not_configured` → `NotConfigured("google_sign_in")`, rejected ID tokens
     * → `Forbidden(code)`, no connectivity → `Offline`.
     */
    override suspend fun signInWithGoogle(idToken: String): DataResult<SessionState.SignedIn> =
        establish { authService.signInWithGoogle(GoogleSignInRequestDto(idToken = idToken)) }

    override suspend fun signInWithDemoAccount(accountKey: String): DataResult<SessionState.SignedIn> {
        if (!demoSignInAllowed) return DataResult.Failure(RovaError.NotConfigured("demo_sign_in"))
        val key = demoAccountKeyOrNull(accountKey)
            ?: return DataResult.Failure(RovaError.Validation("Unknown demo account.", mapOf("account" to "Unknown demo account.")))
        return establish { authService.signInDemo(DemoSignInRequestDto(account = key)) }
    }

    /** Stores the session from a contract `SignInResponse` and publishes SignedIn. */
    private suspend fun establish(call: suspend () -> retrofit2.Response<SignInResponseDto>): DataResult<SessionState.SignedIn> {
        val result = safeApiCall({ call() }) { it.toStoredSession() }
        val session = when (result) {
            is DataResult.Failure -> return result
            is DataResult.Success -> result.data
        }
        val previous = withContext(NonCancellable) {
            mutex.withLock {
                val previous = loadLocked()
                credentials = Credentials.received(session.tokens, session.account, now())
                transientFailureToken = null
                proactiveRetryAt = Instant.MIN
                // false: the Keystore is unusable; the session lives in memory until the process ends.
                tokenStore.saveSession(session)
                previous
            }
        }
        if (previous != null && previous.account.userId != session.account.userId) {
            withContext(NonCancellable) { runCleanups(SessionEndReason.LOGOUT) }
        }
        restored = true
        val signedIn = session.account.toSignedIn()
        _state.value = signedIn
        return DataResult.Success(signedIn)
    }
    /**
     * `POST /auth/logout` with the current token (bounded wait, failures ignored), then always
     * clears the local session, runs the cleanups and publishes SignedOut. Returns Success once
     * the local session is gone, also when the server could not be reached.
     */
    override suspend fun logout(): DataResult<Unit> {
        logoutInProgress.set(true)
        try {
            if (mutex.withLock { loadLocked() } != null) {
                withTimeoutOrNull(logoutTimeoutMillis) {
                    safeApiCallNoContent { sessionService().logout() }
                }
            }
        } finally {
            withContext(NonCancellable) {
                endSession(SessionEndReason.LOGOUT, SessionState.SignedOut)
                logoutInProgress.set(false)
            }
        }
        return DataResult.Success(Unit)
    }
    override suspend fun onAccountDeleted() {
        withContext(NonCancellable) {
            endSession(SessionEndReason.ACCOUNT_DELETED, SessionState.Expired(ExpiryReason.ACCOUNT_DELETED))
        }
    }
    // ---- AuthTokenSource ----
    /**
     * The current access token, or null when signed out. Loads the stored session on first use,
     * so requests made before [restore] finishes are authenticated too. When the token is known
     * to be expired it is refreshed first (proactive refresh); this also recovers after a
     * transient refresh failure. If the refresh fails transiently, the old token is returned and
     * the server's 401 decides.
     */
    override suspend fun accessToken(): String? {
        val current = credentials ?: if (loaded) null else mutex.withLock { loadLocked() }
        if (current == null) return null
        val at = now()
        if (!current.isRefreshDue(at) || at.isBefore(proactiveRetryAt)) return current.tokens.accessToken
        return when (val outcome = refresh(current.tokens.accessToken)) {
            is RefreshOutcome.Fresh -> outcome.accessToken
            RefreshOutcome.Transient -> current.tokens.accessToken
            is RefreshOutcome.Rejected, RefreshOutcome.NoSession -> null
        }
    }
    /** Single-flight `POST /auth/refresh`. Null when signed out, rejected, or the refresh failed. */
    override suspend fun refreshAccessToken(staleToken: String?): String? =
        (refresh(staleToken) as? RefreshOutcome.Fresh)?.accessToken
    /**
     * Called by `TokenRefreshCoordinator` for a 401 other than `token_expired`, a rejected retry,
     * or a failed refresh. Ends the session as Expired(REVOKED) unless the failure was a transient
     * refresh failure for the current token (then the session is kept and refreshed later), or a
     * logout is in progress, or there is no session.
     */
    override suspend fun onSessionRevoked() {
        if (logoutInProgress.get()) return
        val revoked = withContext(NonCancellable) {
            mutex.withLock {
                val current = loadLocked() ?: return@withLock false
                if (current.tokens.accessToken == transientFailureToken) return@withLock false
                clearCredentialsLocked()
                true
            }
        }
        if (revoked) finishSessionEnd(SessionEndReason.SESSION_EXPIRED, SessionState.Expired(ExpiryReason.REVOKED))
    }
    override suspend fun accountId(): String? =
        (credentials ?: if (loaded) null else mutex.withLock { loadLocked() })?.account?.userId

    /** Both values come from one [Credentials] snapshot, so they always belong together. */
    override suspend fun accountToken(): AccountToken? {
        accessToken() ?: return null
        return credentials?.let { AccountToken(it.account.userId, it.tokens.accessToken) }
    }

    // ---- internals ----
    /**
     * Single-flight refresh. The rotation runs non-cancellably: once `/auth/refresh` is sent, the
     * result is always applied, because the old refresh token is used up either way.
     */
    private suspend fun refresh(staleToken: String?): RefreshOutcome {
        val outcome = withContext(NonCancellable) { mutex.withLock { refreshLocked(staleToken) } }
        if (outcome is RefreshOutcome.Rejected && !logoutInProgress.get()) {
            finishSessionEnd(SessionEndReason.SESSION_EXPIRED, SessionState.Expired(outcome.reason))
        }
        return outcome
    }
    /** Call with [mutex] held. */
    private suspend fun refreshLocked(staleToken: String?): RefreshOutcome {
        val current = loadLocked() ?: return RefreshOutcome.NoSession
        // Another caller already rotated: hand out the new token without a second request.
        if (staleToken != null && current.tokens.accessToken != staleToken) return RefreshOutcome.Fresh(current.tokens.accessToken)
        return when (val rotation = rotate(current.tokens.refreshToken)) {
            is Rotation.Rotated -> {
                credentials = Credentials.received(rotation.tokens, current.account, now())
                transientFailureToken = null
                proactiveRetryAt = Instant.MIN
                // The stored refresh token is now used; never leave it behind for the next start.
                if (!tokenStore.save(rotation.tokens)) tokenStore.clear()
                RefreshOutcome.Fresh(rotation.tokens.accessToken)
            }
            Rotation.Transient -> {
                transientFailureToken = current.tokens.accessToken
                proactiveRetryAt = now().plus(PROACTIVE_RETRY_BACKOFF)
                RefreshOutcome.Transient
            }
            is Rotation.Rejected -> {
                clearCredentialsLocked()
                RefreshOutcome.Rejected(rotation.reason)
            }
        }
    }
    /** One `POST /auth/refresh`. Call with [mutex] held, in a non-cancellable context. */
    private suspend fun rotate(refreshToken: String): Rotation {
        val response: Response<TokenPairDto> = try {
            authService.refreshSession(RefreshRequestDto(refreshToken))
        } catch (cancellation: CancellationException) {
            throw cancellation
        } catch (_: Exception) {
            // IOException (offline, timeout), API not configured, undecodable body.
            return Rotation.Transient
        }
        if (response.isSuccessful) {
            val tokens = response.body()?.toAuthTokens() ?: return Rotation.Transient
            return Rotation.Rotated(tokens)
        }
        return when (response.code()) {
            HTTP_UNAUTHORIZED -> Rotation.Rejected(
                when (errorCode(response)) {
                    CODE_REFRESH_TOKEN_REUSED, CODE_SESSION_REVOKED -> ExpiryReason.REVOKED
                    else -> ExpiryReason.REFRESH_FAILED
                },
            )
            HTTP_FORBIDDEN -> Rotation.Rejected(ExpiryReason.REVOKED)
            // The stored refresh token is malformed and can never be accepted.
            HTTP_BAD_REQUEST, HTTP_UNPROCESSABLE -> Rotation.Rejected(ExpiryReason.REFRESH_FAILED)
            else -> Rotation.Transient
        }
    }
    private suspend fun endSession(reason: SessionEndReason, endState: SessionState) {
        mutex.withLock { clearCredentialsLocked() }
        finishSessionEnd(reason, endState)
    }
    /** Call with [mutex] held. */
    private suspend fun clearCredentialsLocked() {
        credentials = null
        loaded = true
        transientFailureToken = null
        proactiveRetryAt = Instant.MIN
        tokenStore.clear()
    }
    /** Runs the cleanups, then publishes [endState]. Never called with [mutex] held. */
    private suspend fun finishSessionEnd(reason: SessionEndReason, endState: SessionState) {
        withContext(NonCancellable) {
            runCleanups(reason)
            restored = true
            _state.value = endState
        }
    }
    private suspend fun runCleanups(reason: SessionEndReason) {
        for (cleanup in cleanups()) {
            try {
                cleanup.onSessionEnded(reason)
            } catch (_: Exception) {
                // One failing cleanup must not keep the others from running.
            }
        }
    }
    /** Call with [mutex] held. */
    private suspend fun loadLocked(): Credentials? {
        if (!loaded) {
            credentials = tokenStore.readSession()?.let { Credentials.restored(it.tokens, it.account) }
            loaded = true
        }
        return credentials
    }
    private fun errorCode(response: Response<*>): String? = try {
        response.errorBody()?.use { body ->
            RovaJson.instance.parseToJsonElement(body.string()).jsonObject["code"]?.jsonPrimitive?.contentOrNull
        }
    } catch (_: Exception) {
        null
    }
    private class Credentials(
        val tokens: AuthTokens,
        val account: SessionAccount,
        /** When to refresh proactively; null when the expiry is unknown or the device clock is ahead. */
        private val refreshDueAt: Instant?,
    ) {
        fun isAccessExpired(at: Instant): Boolean =
            tokens.accessTokenExpiresAt?.let { !at.isBefore(it.minus(EXPIRY_MARGIN)) } ?: false
        fun isRefreshDue(at: Instant): Boolean = refreshDueAt != null && !at.isBefore(refreshDueAt)
        override fun toString(): String = "Credentials(<redacted>)"
        companion object {
            /** Loaded from storage: an already expired token is due at once. */
            fun restored(tokens: AuthTokens, account: SessionAccount) =
                Credentials(tokens, account, tokens.accessTokenExpiresAt?.minus(EXPIRY_MARGIN))
            /**
             * Just received from the server. When the token already looks expired by the device
             * clock (clock ahead of the server), there is no proactive refresh: it would rotate on
             * every request. The server's 401 decides instead.
             */
            fun received(tokens: AuthTokens, account: SessionAccount, at: Instant) =
                Credentials(tokens, account, tokens.accessTokenExpiresAt?.minus(EXPIRY_MARGIN)?.takeIf { it.isAfter(at) })
        }
    }
    private sealed interface RefreshOutcome {
        data class Fresh(val accessToken: String) : RefreshOutcome {
            override fun toString(): String = "Fresh(<redacted>)"
        }
        data object Transient : RefreshOutcome
        data class Rejected(val reason: ExpiryReason) : RefreshOutcome
        data object NoSession : RefreshOutcome
    }
    private sealed interface Rotation {
        class Rotated(val tokens: AuthTokens) : Rotation
        data object Transient : Rotation
        class Rejected(val reason: ExpiryReason) : Rotation
    }
    companion object {
        /** Tokens this close to expiry count as expired (clock skew, request latency). */
        val EXPIRY_MARGIN: Duration = Duration.ofSeconds(60)
        /** Wait after a transient refresh failure before the next proactive attempt. */
        val PROACTIVE_RETRY_BACKOFF: Duration = Duration.ofSeconds(30)
        const val LOGOUT_TIMEOUT_MILLIS: Long = 10_000
        const val CODE_REFRESH_TOKEN_REUSED = "refresh_token_reused"
        const val CODE_SESSION_REVOKED = "session_revoked"
        const val CODE_INVALID_REFRESH_TOKEN = "invalid_refresh_token"
        private const val HTTP_BAD_REQUEST = 400
        private const val HTTP_UNAUTHORIZED = 401
        private const val HTTP_FORBIDDEN = 403
        private const val HTTP_UNPROCESSABLE = 422
    }
}
private fun SessionAccount.toSignedIn() = SessionState.SignedIn(userId = userId, displayName = displayName, email = email)
private fun TokenPairDto.toAuthTokens(): AuthTokens? {
    if (accessToken.isBlank() || refreshToken.isBlank()) return null
    return AuthTokens(accessToken, refreshToken, Timestamps.parseOrNull(accessExpiresAt))
}
private fun SignInResponseDto.toStoredSession(): StoredSession {
    if (accessToken.isBlank() || refreshToken.isBlank() || user.id.isBlank()) {
        throw ContractMappingException("SignInResponse without tokens or user id")
    }
    return StoredSession(
        tokens = AuthTokens(accessToken, refreshToken, Timestamps.parseOrNull(accessExpiresAt)),
        account = SessionAccount(userId = user.id, displayName = user.displayName, email = user.email),
    )
}
