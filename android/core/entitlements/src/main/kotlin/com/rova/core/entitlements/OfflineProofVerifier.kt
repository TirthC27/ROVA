package com.rova.core.entitlements
import com.google.crypto.tink.subtle.Ed25519Verify
import com.rova.core.model.OfflineProofKey
import com.rova.core.model.PlusFeature
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.longOrNull
import java.time.Duration
import java.time.Instant
import java.util.Base64
/** Claims of a verified offline entitlement proof. */
internal data class OfflineProof(
    val userId: String,
    val features: Set<PlusFeature>,
    val issuedAt: Instant?,
    val expiresAt: Instant,
) {
    /** Last instant the proof is honoured: `exp` plus the leeway. */
    val validUntil: Instant get() = expiresAt.plus(OfflineProofVerifier.LEEWAY)
    /** `iat - leeway <= now <= exp + leeway` (device clock, OFFLINE_ENTITLEMENTS.md). */
    fun isValidAt(now: Instant): Boolean =
        (issuedAt == null || !now.isBefore(issuedAt.minus(OfflineProofVerifier.LEEWAY))) && !now.isAfter(validUntil)
}
internal sealed interface ProofCheck {
    data class Valid(val proof: OfflineProof) : ProofCheck
    /** [reason] is a short diagnostic code; it never contains the proof. */
    data class Invalid(val reason: String) : ProofCheck
}
/**
 * Verifies the offline Plus proof from `GET /entitlements` (ADR-B009, OFFLINE_ENTITLEMENTS.md):
 * a compact EdDSA (Ed25519) JWT checked against the JWKS from `GET /entitlements/keys`.
 *
 * Checks: three Base64url parts; header `alg = EdDSA`; a key matching `kid` (every key when the
 * header has no `kid`); the Ed25519 signature over `header.payload`; `iss = rova`;
 * `aud` (string or array) contains `rova-android-offline`; `sub` equals the signed-in user;
 * `tier = plus`; numeric `exp`. The time window is checked separately with
 * [OfflineProof.isValidAt], so a verified proof can be re-evaluated as time passes.
 */
internal object OfflineProofVerifier {
    const val ISSUER = "rova"
    const val AUDIENCE = "rova-android-offline"
    /** Device-clock leeway on both ends of the proof's validity. */
    val LEEWAY: Duration = Duration.ofMinutes(5)
    private val json = Json { ignoreUnknownKeys = true }
    private val FEATURES = mapOf(
        "hidden_gems" to PlusFeature.HIDDEN_GEMS,
        "terrain_3d" to PlusFeature.TERRAIN_3D,
        "crowd_predictions" to PlusFeature.CROWD_PREDICTIONS,
    )
    /** The header `kid`, or null when absent or unreadable. */
    fun keyId(jwt: String): String? =
        jwt.split('.').takeIf { it.size == 3 }?.let { decodeObject(it[0]) }?.string("kid")
    fun verify(jwt: String, keys: List<OfflineProofKey>, expectedUserId: String): ProofCheck {
        val parts = jwt.split('.')
        if (parts.size != 3) return ProofCheck.Invalid("malformed")
        val header = decodeObject(parts[0]) ?: return ProofCheck.Invalid("malformed_header")
        if (header.string("alg") != "EdDSA") return ProofCheck.Invalid("unsupported_alg")
        val kid = header.string("kid")
        val candidates = if (kid != null) keys.filter { it.keyId == kid } else keys
        if (candidates.isEmpty()) return ProofCheck.Invalid("unknown_key")
        val signature = decodeBytes(parts[2]) ?: return ProofCheck.Invalid("malformed_signature")
        val signingInput = (parts[0] + "." + parts[1]).toByteArray(Charsets.US_ASCII)
        if (candidates.none { key -> signatureMatches(key, signature, signingInput) }) return ProofCheck.Invalid("bad_signature")
        val claims = decodeObject(parts[1]) ?: return ProofCheck.Invalid("malformed_claims")
        if (claims.string("iss") != ISSUER) return ProofCheck.Invalid("wrong_issuer")
        if (AUDIENCE !in claims.audiences()) return ProofCheck.Invalid("wrong_audience")
        val subject = claims.string("sub")
        if (subject.isNullOrEmpty() || subject != expectedUserId) return ProofCheck.Invalid("wrong_user")
        if (claims.string("tier") != "plus") return ProofCheck.Invalid("not_plus")
        val expiresAt = claims.epochSeconds("exp") ?: return ProofCheck.Invalid("missing_exp")
        val features = (claims["features"] as? JsonArray).orEmpty()
            .mapNotNull { (it as? JsonPrimitive)?.contentOrNull?.let(FEATURES::get) }
            .toSet()
        return ProofCheck.Valid(OfflineProof(subject, features, claims.epochSeconds("iat"), expiresAt))
    }
    private fun signatureMatches(key: OfflineProofKey, signature: ByteArray, signingInput: ByteArray): Boolean = try {
        val publicKey = decodeBytes(key.publicKeyBase64Url) ?: return false
        Ed25519Verify(publicKey).verify(signature, signingInput)
        true
    } catch (_: Exception) {
        // GeneralSecurityException for a bad signature, IllegalArgumentException for a bad key.
        false
    }
    private fun decodeBytes(base64Url: String): ByteArray? = try {
        if (base64Url.isEmpty()) null else Base64.getUrlDecoder().decode(base64Url)
    } catch (_: IllegalArgumentException) {
        null
    }
    private fun decodeObject(base64Url: String): JsonObject? = try {
        decodeBytes(base64Url)?.let { json.parseToJsonElement(String(it, Charsets.UTF_8)).jsonObject }
    } catch (_: Exception) {
        null
    }
    private fun JsonObject.string(name: String): String? = (this[name] as? JsonPrimitive)?.takeIf { it.isString }?.content
    private fun JsonObject.audiences(): List<String> = when (val aud: JsonElement? = this["aud"]) {
        is JsonPrimitive -> listOfNotNull(aud.takeIf { it.isString }?.content)
        is JsonArray -> aud.mapNotNull { (it as? JsonPrimitive)?.takeIf { p -> p.isString }?.content }
        else -> emptyList()
    }
    private fun JsonObject.epochSeconds(name: String): Instant? {
        val primitive = this[name] as? JsonPrimitive ?: return null
        if (primitive.isString) return null
        val seconds = primitive.longOrNull ?: primitive.doubleOrNull?.toLong() ?: return null
        return runCatching { Instant.ofEpochSecond(seconds) }.getOrNull()
    }
}
