package com.rova.core.network.auth

/**
 * Published interface (Task 2) that breaks the network <-> session cycle: :core:network asks
 * for tokens through this interface and :core:session implements it.
 */
interface AuthTokenSource {
    /** Current access token, or null when signed out. */
    suspend fun accessToken(): String?

    /**
     * Refreshes the access token. Implementations must be single-flight: concurrent callers
     * share one refresh request. Returns the new token, or null if the session is no longer valid.
     */
    suspend fun refreshAccessToken(staleToken: String?): String?

    /** Called when the server reports the session as revoked (401 after refresh). */
    suspend fun onSessionRevoked()

    /** User id of the stored session, or null when signed out. Never refreshes. */
    suspend fun accountId(): String? = null

    /** The access token together with the account it belongs to, or null when signed out. */
    suspend fun accountToken(): AccountToken? = null
}

class AccountToken(val accountId: String, val accessToken: String) {
    override fun toString(): String = "AccountToken(<redacted>)"
}

/**
 * Retrofit `@Tag` for a request that sets its own `Authorization` header for one account: a 401 is
 * returned to the caller and is never retried with whatever token is current by then.
 */
object AccountBound
