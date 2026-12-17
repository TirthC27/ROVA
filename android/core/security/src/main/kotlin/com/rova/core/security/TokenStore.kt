package com.rova.core.security

import java.time.Instant

/** ROVA session credentials. [toString] never prints token values. */
data class AuthTokens(
    val accessToken: String,
    val refreshToken: String,
    /** Access-token expiry reported by the server; null when unknown. */
    val accessTokenExpiresAt: Instant?,
) {
    override fun toString(): String = "AuthTokens(<redacted>, expiresAt=$accessTokenExpiresAt)"
}

/**
 * Encrypted at-rest storage for the session tokens. Implementations never throw for storage
 * failures and never log token values.
 */
interface TokenStore {
    /**
     * Persists [tokens], replacing any stored ones. Returns false when secure storage is
     * unavailable (for example, the Android Keystore cannot be used). The caller may then keep
     * the session in memory only; the user signs in again after the process ends.
     */
    suspend fun save(tokens: AuthTokens): Boolean

    /**
     * Returns the stored tokens, or null when there are none or they can no longer be decrypted.
     * Undecryptable tokens (keystore key invalidated, corrupted data) are cleared, so the user
     * re-authenticates instead of the app crashing.
     */
    suspend fun read(): AuthTokens?

    /** Deletes the stored tokens (logout, revoked session, account deletion). */
    suspend fun clear()
}
