package com.rova.core.entitlements
import com.rova.core.session.SessionCleanup
import com.rova.core.session.SessionEndReason
/**
 * Deletes the cached entitlements, offline proofs and JWKS copies of every user when a session
 * ends, whatever the reason. The gate's in-memory state is reset by the session state change.
 */
internal class EntitlementsSessionCleanup(private val cache: EntitlementsCache) : SessionCleanup {
    override suspend fun onSessionEnded(reason: SessionEndReason) {
        cache.clear()
    }
}
