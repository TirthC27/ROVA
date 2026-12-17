package com.rova.core.demo.backend.core

import com.google.crypto.tink.subtle.Ed25519Sign
import com.rova.core.demo.backend.wire.DemoJson
import com.rova.core.demo.backend.wire.Jwk
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.security.MessageDigest
import java.util.Base64

/**
 * Signs the offline entitlement proof exactly as OFFLINE_ENTITLEMENTS.md and ADR-B009 describe:
 * an EdDSA (Ed25519) JWT with `iss=rova`, `aud=rova-android-offline`, `sub`, `tier=plus`,
 * `features`, `iat` and `exp`, verifiable against `GET /entitlements/keys` (JWKS, `kid` =
 * first 16 hex chars of SHA-256 of the raw public key, like the backend).
 *
 * The demo key is derived deterministically from the seed version, so it is stable across
 * launches and resets of the same dataset. It is a DEMO key: it signs nothing outside the
 * demo backend and is not secret.
 */
class OfflineProofSigner(seedVersion: Int) {
    private val keyPair = Ed25519Sign.KeyPair.newKeyPairFromSeed(
        MessageDigest.getInstance("SHA-256").digest("rova-demo-entitlement-key:v$seedVersion".toByteArray()),
    )
    private val signer = Ed25519Sign(keyPair.privateKey)
    val publicKey: ByteArray get() = keyPair.publicKey.copyOf()
    val kid: String = sha256Hex(keyPair.publicKey).take(16)

    fun jwk(): Jwk = Jwk(x = b64(keyPair.publicKey), kid = kid)

    fun sign(userId: String, issuedAtSeconds: Long, expiresAtSeconds: Long): String {
        val header = JsonObject(mapOf("alg" to JsonPrimitive("EdDSA"), "typ" to JsonPrimitive("JWT"), "kid" to JsonPrimitive(kid)))
        val claims = JsonObject(
            mapOf(
                "iss" to JsonPrimitive("rova"),
                "aud" to JsonPrimitive("rova-android-offline"),
                "sub" to JsonPrimitive(userId),
                "tier" to JsonPrimitive("plus"),
                "features" to JsonArray(FEATURES.map { JsonPrimitive(it) }),
                "iat" to JsonPrimitive(issuedAtSeconds),
                "exp" to JsonPrimitive(expiresAtSeconds),
            ),
        )
        val signingInput = b64(DemoJson.encodeToString(JsonObject.serializer(), header).toByteArray()) + "." +
            b64(DemoJson.encodeToString(JsonObject.serializer(), claims).toByteArray())
        return signingInput + "." + b64(signer.sign(signingInput.toByteArray(Charsets.US_ASCII)))
    }

    companion object {
        val FEATURES = listOf("hidden_gems", "terrain_3d", "crowd_predictions")
        const val OFFLINE_GRACE_DAYS = 7L

        fun b64(bytes: ByteArray): String = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes)
    }
}
