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
 * The account a stored session belongs to (contract `Me.id`, `display_name`, `email`), kept so
 * the session can be restored offline. [toString] never prints the name or email.
 */
data class SessionAccount(
    val userId: String,
    val displayName: String?,
    val email: String?,
) {
    override fun toString(): String = "SessionAccount(userId=$userId, <redacted>)"
}
/** Tokens plus the account they belong to. */
data class StoredSession(val tokens: AuthTokens, val account: SessionAccount)
/**
 * Encrypted at-rest storage for the session tokens and the signed-in account. Implementations
 * never throw for storage failures and never log token values, names or emails.
 */
interface TokenStore {
    /**
     * Persists [tokens] (token rotation), replacing the stored tokens and keeping the stored
     * account. Returns false when secure storage is unavailable (for example, the Android
     * Keystore cannot be used). The caller may then keep the session in memory only; the user
     * signs in again after the process ends.
     */
    suspend fun save(tokens: AuthTokens): Boolean
    /**
     * Returns the stored tokens, or null when there are none or they can no longer be decrypted.
     * Undecryptable tokens (keystore key invalidated, corrupted data) are cleared, so the user
     * re-authenticates instead of the app crashing.
     */
    suspend fun read(): AuthTokens?
    /**
     * Persists a new session (sign-in), replacing everything stored, in one atomic write.
     * Returns false when secure storage is unavailable, as [save] does.
     */
    suspend fun saveSession(session: StoredSession): Boolean
    /**
     * Returns the stored tokens and account, or null when either is missing or undecryptable.
     * A record with tokens but no account is unusable and is cleared.
     */
    suspend fun readSession(): StoredSession?
    /** Deletes the stored tokens and account (logout, revoked session, account deletion). */
    suspend fun clear()
}
