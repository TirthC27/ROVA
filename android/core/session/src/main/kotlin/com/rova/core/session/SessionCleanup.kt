package com.rova.core.session
/** Why a session ended. Passed to every [SessionCleanup]. */
enum class SessionEndReason {
    /** The user signed out (`SessionRepository.logout`), or signed in to a different account. */
    LOGOUT,
    /** The server revoked the session or the refresh token was rejected (`SessionState.Expired`). */
    SESSION_EXPIRED,
    /** The account was deleted server-side (`SessionRepository.onAccountDeleted`). */
    ACCOUNT_DELETED,
}
/**
 * Hook that clears data belonging to the signed-in account when its session ends (ADR-A251).
 * Multibound: contribute an implementation from any module with
 *
 * ```
 * @Binds @IntoSet abstract fun bindMyCleanup(impl: MyCleanup): SessionCleanup
 * ```
 *
 * Contract:
 * - Called once per session end, for every [SessionEndReason], after the tokens are cleared and
 *   before the final [SessionState] (SignedOut or Expired) is published. Observers of
 *   `SessionRepository.state` therefore never see the end state while old data is still present.
 * - Runs sequentially in a non-cancellable context. An exception is swallowed and the remaining
 *   cleanups still run, so implementations should be idempotent and quick.
 * - Must be local-only. The bearer token is already gone, and the server invalidates the
 *   session's push tokens itself on logout and revocation (AUTHENTICATION.md).
 * - Clear user-scoped data for every reason (caches, wishlist, pending mutations, notifications,
 *   entitlement proof). Preferences are cleared only for [SessionEndReason.ACCOUNT_DELETED]
 *   (LOCAL_DATA_AND_CACHING.md). Offline map packages survive logout and expiry.
 */
interface SessionCleanup {
    suspend fun onSessionEnded(reason: SessionEndReason)
}
