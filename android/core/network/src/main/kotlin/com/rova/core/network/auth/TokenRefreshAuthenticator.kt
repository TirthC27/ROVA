package com.rova.core.network.auth

import com.rova.core.network.http.RovaHeaders
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import okhttp3.Authenticator
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route

/**
 * Handles 401 responses with one single-flight token refresh.
 *
 * - Concurrent 401s are serialised by a [Mutex]. The first caller refreshes; callers that
 *   waited see that the current token differs from the one their request used and retry with
 *   it, so N concurrent 401s cause exactly one [AuthTokenSource.refreshAccessToken] call.
 * - Each request is retried at most once. A 401 for a request that already carried a freshly
 *   refreshed token means the session was revoked.
 * - When the refresh fails (returns null or throws), [AuthTokenSource.onSessionRevoked] is
 *   called once for that stale token and the 401 is returned to the caller, which maps it to
 *   `RovaError.SessionExpired`.
 * - Requests sent without a token are not retried: there is nothing to refresh.
 *
 * The refresh itself must not run on this client (it would deadlock the dispatcher while
 * callers wait here). `:core:session` calls `/auth/refresh` through `AuthService`, which uses
 * the separate auth client from `NetworkModule`.
 */
class TokenRefreshAuthenticator(private val tokenSource: AuthTokenSource) : Authenticator {
    private val mutex = Mutex()

    @Volatile
    private var lastFailedToken: String? = null

    override fun authenticate(route: Route?, response: Response): Request? {
        val failedRequest = response.request
        val staleToken = failedRequest.header(RovaHeaders.AUTHORIZATION)?.removeBearer() ?: return null

        if (response.priorResponse != null) {
            // The retry with a refreshed token was rejected as well.
            runBlocking { revokeOnce(staleToken) }
            return null
        }

        val newToken = runBlocking {
            mutex.withLock {
                if (staleToken == lastFailedToken) return@withLock null
                val current = runCatching { tokenSource.accessToken() }.getOrNull()
                if (!current.isNullOrBlank() && current != staleToken) {
                    current
                } else {
                    val refreshed = try {
                        tokenSource.refreshAccessToken(staleToken)
                    } catch (cancellation: kotlinx.coroutines.CancellationException) {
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
        } ?: return null

        return failedRequest.newBuilder()
            .header(RovaHeaders.AUTHORIZATION, RovaHeaders.bearer(newToken))
            .build()
    }

    private suspend fun revokeOnce(token: String) = mutex.withLock { revokeLocked(token) }

    private suspend fun revokeLocked(token: String) {
        if (lastFailedToken == token) return
        lastFailedToken = token
        runCatching { tokenSource.onSessionRevoked() }
    }

    private fun String.removeBearer(): String? =
        takeIf { it.startsWith(BEARER_PREFIX, ignoreCase = true) }?.substring(BEARER_PREFIX.length)?.trim()

    private companion object {
        const val BEARER_PREFIX = "Bearer "
    }
}
