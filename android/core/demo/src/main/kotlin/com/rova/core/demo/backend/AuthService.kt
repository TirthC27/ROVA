package com.rova.core.demo.backend

import com.rova.core.demo.backend.core.sha256Hex
import com.rova.core.demo.backend.http.ApiException
import com.rova.core.demo.backend.http.Call
import com.rova.core.demo.backend.wire.TokenPair
import com.rova.core.demo.backend.core.iso
import com.rova.core.demo.data.AccessTokenRow
import com.rova.core.demo.data.RefreshTokenRow
import com.rova.core.demo.data.SessionRow
import java.security.SecureRandom
import java.util.UUID

data class Principal(val userId: String, val sessionId: String)

/**
 * Sessions like ADR-B007: 15-minute access tokens bound to a session checked on every request,
 * 60-day single-use refresh tokens with reuse detection. Tokens are opaque random values stored
 * as SHA-256 hashes. DEMO tokens are meaningless to any real server.
 */
class AuthService(private val ctx: DemoContext) {
    private val random = SecureRandom()

    fun optionalPrincipal(call: Call): Principal? {
        val header = call.request.header("Authorization") ?: return null
        return resolve(header)
    }

    fun requirePrincipal(call: Call): Principal {
        val header = call.request.header("Authorization") ?: throw ApiException.unauthorized()
        return resolve(header)
    }

    private fun resolve(header: String): Principal {
        val parts = header.trim().split(Regex("\\s+"), limit = 2)
        if (parts.size != 2 || !parts[0].equals("Bearer", ignoreCase = true) || parts[1].isBlank()) {
            throw ApiException.unauthorized()
        }
        val row = ctx.dao.accessToken(sha256Hex(parts[1]))
            ?: throw ApiException.unauthorized("invalid_token", "The access token is invalid.")
        if (row.expiresAt <= ctx.now()) throw ApiException.unauthorized("token_expired", "The access token has expired.")
        val session = ctx.dao.session(row.sessionId)
        if (session == null || session.revokedAt != null || ctx.dao.user(row.userId) == null) {
            throw ApiException.unauthorized("session_revoked", "This session has ended. Please sign in again.")
        }
        return Principal(row.userId, row.sessionId)
    }

    fun createSession(userId: String, deviceLabel: String?): TokenPair {
        val now = ctx.now()
        val sessionId = UUID.randomUUID().toString()
        ctx.dao.insertSession(SessionRow(sessionId, userId, deviceLabel, now, now, null, null))
        return issue(sessionId, userId)
    }

    fun rotate(refreshToken: String): TokenPair {
        val now = ctx.now()
        val rt = ctx.dao.refreshToken(sha256Hex(refreshToken))
            ?: throw ApiException.unauthorized("invalid_refresh_token", "The refresh token is invalid or expired.")
        val session = ctx.dao.session(rt.sessionId)
        if (session == null || session.revokedAt != null) {
            throw ApiException.unauthorized("session_revoked", "This session has ended. Please sign in again.")
        }
        if (rt.usedAt != null) {
            // Reuse of a rotated token: likely theft. Revoke the whole session.
            ctx.dao.upsertSession(session.copy(revokedAt = now, revokeReason = "refresh_reuse"))
            throw ApiException.unauthorized("refresh_token_reused", "Session revoked because a refresh token was reused.")
        }
        if (rt.expiresAt <= now) throw ApiException.unauthorized("invalid_refresh_token", "The refresh token is invalid or expired.")
        ctx.dao.upsertRefreshToken(rt.copy(usedAt = now))
        ctx.dao.upsertSession(session.copy(lastUsedAt = now))
        return issue(session.id, session.userId)
    }

    fun revoke(sessionId: String, reason: String) {
        val now = ctx.now()
        ctx.dao.session(sessionId)?.takeIf { it.revokedAt == null }?.let {
            ctx.dao.upsertSession(it.copy(revokedAt = now, revokeReason = reason))
        }
        ctx.dao.pushTokensForSession(sessionId).filter { it.invalidatedAt == null }.forEach {
            ctx.dao.upsertPushToken(it.copy(invalidatedAt = now))
        }
    }

    private fun issue(sessionId: String, userId: String): TokenPair {
        val now = ctx.now()
        val access = "demo-at." + token()
        val refresh = "demo-rt." + token()
        val accessExp = now + ACCESS_TTL_MS
        val refreshExp = now + REFRESH_TTL_MS
        ctx.dao.insertAccessToken(AccessTokenRow(sha256Hex(access), sessionId, userId, accessExp))
        ctx.dao.insertRefreshToken(RefreshTokenRow(sha256Hex(refresh), sessionId, refreshExp, null))
        return TokenPair(accessToken = access, accessExpiresAt = accessExp.iso(), refreshToken = refresh, refreshExpiresAt = refreshExp.iso())
    }

    private fun token(): String {
        val bytes = ByteArray(32)
        random.nextBytes(bytes)
        return bytes.joinToString("") { "%02x".format(it) }
    }

    companion object {
        const val ACCESS_TTL_MS = 15 * 60 * 1000L
        const val REFRESH_TTL_MS = 60L * 24 * 3600 * 1000
    }
}
