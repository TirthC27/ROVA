package com.rova.core.session

import com.rova.core.common.result.DataResult
import com.rova.core.model.EntityId
import kotlinx.coroutines.flow.StateFlow

/** App-wide authentication state. */
sealed interface SessionState {
    /** Restoring a stored session at startup. */
    data object Restoring : SessionState

    data object SignedOut : SessionState

    data class SignedIn(val userId: EntityId, val displayName: String?, val email: String?) : SessionState

    /** Refresh failed or the server revoked the session; the user must sign in again. */
    data class Expired(val reason: ExpiryReason) : SessionState
}

enum class ExpiryReason { REFRESH_FAILED, REVOKED, ACCOUNT_DELETED }

/**
 * Published session interface (Task 2). Lane C implements it in this module using
 * POST /auth/google, POST /auth/refresh, POST /auth/logout and Keystore-backed token storage.
 */
interface SessionRepository {
    val state: StateFlow<SessionState>

    /** Restores the stored session (call once at startup). */
    suspend fun restore()

    /** Exchanges a Google ID token from Credential Manager for a ROVA session. */
    suspend fun signInWithGoogle(idToken: String): DataResult<SessionState.SignedIn>

    /**
     * DEMO flavour only: signs in with a demo test account through `POST /auth/demo`
     * ([accountKey] from `GET /environment`). Returns `NotConfigured("demo_sign_in")` without a
     * request in LIVE builds; a live backend refuses the call as well.
     */
    suspend fun signInWithDemoAccount(accountKey: String): DataResult<SessionState.SignedIn>

    /** Revokes the session server-side when reachable and always clears local credentials. */
    suspend fun logout(): DataResult<Unit>

    /** Called after account deletion succeeds server-side; wipes local session data. */
    suspend fun onAccountDeleted()
}
