package com.rova.core.network.auth

import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.http.RovaHeaders
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.Authenticator
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route

/**
 * Single-flight token refresh shared by [TokenRefreshAuthenticator] (network 401s) and
 * [AuthInterceptor] (401s answered by an environment interceptor, such as the demo backend,
 * which OkHttp's authenticator never sees).
 *
 * Rules (docs/backend/AUTHENTICATION.md, "Android client rules"):
 * - Only `401 token_expired` (or a 401 without a readable code) triggers `/auth/refresh`. Any other
 *   401 code (`session_revoked`, `invalid_token`, ...) revokes the session locally.
 * - Concurrent 401s are serialised by a [Mutex]. The first caller refreshes; callers that waited
 *   see that the current token differs from the one their request used and retry with it, so N
 *   concurrent 401s cause exactly one [AuthTokenSource.refreshAccessToken] call. This also keeps
 *   two refreshes from presenting the same single-use refresh token (`refresh_token_reused`).
 * - Each request is retried at most once. A 401 for the retry means the session is gone.
 * - When the refresh fails (null or throws), [AuthTokenSource.onSessionRevoked] is called once for
 *   that stale token and the 401 reaches the caller, which maps it to `RovaError.SessionExpired`.
 */
class TokenRefreshCoordinator(private val tokenSource: AuthTokenSource) {
    private val mutex = Mutex()

    @Volatile
    private var lastFailedToken: String? = null

    /**
     * Returns the token to retry with, or null when the request must not be retried.
     * Blocks the calling OkHttp thread while another caller refreshes.
     */
    fun tokenForRetry(staleToken: String, errorCode: String?, isRetry: Boolean): String? = runBlocking {
        if (isRetry || (errorCode != null && errorCode != ApiErrorCodes.TOKEN_EXPIRED)) {
            revokeOnce(staleToken)
            return@runBlocking null
        }
        mutex.withLock {
            if (staleToken == lastFailedToken) return@withLock null
            val current = try {
                tokenSource.accessToken()
            } catch (cancellation: CancellationException) {
                throw cancellation
            } catch (_: Exception) {
                null
            }
            if (!current.isNullOrBlank() && current != staleToken) return@withLock current
            val refreshed = try {
                tokenSource.refreshAccessToken(staleToken)
            } catch (cancellation: CancellationException) {
                throw cancellation
            } catch (_: Exception) {
                null
            }
            if (refreshed.isNullOrBlank()) {
                revokeLocked(staleToken)
                null
            } else {
                refreshed
            }
        }
    }

    private suspend fun revokeOnce(token: String) = mutex.withLock { revokeLocked(token) }

    private suspend fun revokeLocked(token: String) {
        if (lastFailedToken == token) return
        lastFailedToken = token
        try {
            tokenSource.onSessionRevoked()
        } catch (cancellation: CancellationException) {
            throw cancellation
        } catch (_: Exception) {
            // Revocation handling must never break the response path.
        }
    }

    companion object {
        private const val MAX_ERROR_PEEK_BYTES = 16L * 1024
        private val json = Json { ignoreUnknownKeys = true }

        /** The bearer token a request carried, or null. */
        fun bearerToken(request: Request): String? =
            request.header(RovaHeaders.AUTHORIZATION)
                ?.takeIf { it.startsWith(BEARER_PREFIX, ignoreCase = true) }
                ?.substring(BEARER_PREFIX.length)
                ?.trim()
                ?.takeIf { it.isNotEmpty() }

        /** The contract error `code` of a 401, read without consuming the body. */
        fun errorCode(response: Response): String? = try {
            val text = response.peekBody(MAX_ERROR_PEEK_BYTES).string()
            json.parseToJsonElement(text).jsonObject["code"]?.jsonPrimitive?.contentOrNull
        } catch (_: Exception) {
            null
        }

        private const val BEARER_PREFIX = "Bearer "
    }
}

/** OkHttp [Authenticator] for network 401s; see [TokenRefreshCoordinator] for the rules. */
class TokenRefreshAuthenticator(private val coordinator: TokenRefreshCoordinator) : Authenticator {

    constructor(tokenSource: AuthTokenSource) : this(TokenRefreshCoordinator(tokenSource))

    override fun authenticate(route: Route?, response: Response): Request? {
        val failedRequest = response.request
        if (failedRequest.tag(AccountBound::class.java) != null) return null
        val staleToken = TokenRefreshCoordinator.bearerToken(failedRequest) ?: return null
        val newToken = coordinator.tokenForRetry(
            staleToken = staleToken,
            errorCode = TokenRefreshCoordinator.errorCode(response),
            isRetry = response.priorResponse != null,
        ) ?: return null
        return failedRequest.newBuilder()
            .header(RovaHeaders.AUTHORIZATION, RovaHeaders.bearer(newToken))
            .build()
    }
}
