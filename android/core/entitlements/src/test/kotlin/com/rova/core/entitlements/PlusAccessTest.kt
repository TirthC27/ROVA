package com.rova.core.entitlements

import com.google.crypto.tink.subtle.Ed25519Sign
import com.rova.core.common.result.RovaError
import com.rova.core.model.EntitlementSource
import com.rova.core.model.Entitlements
import com.rova.core.model.OfflineProofKey
import com.rova.core.model.PlusFeature
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.util.Base64

/** Pure Plus access decisions (ADR-A256) and the Ed25519 offline proof check (ADR-B009). */
class PlusAccessTest {

    private val user = "8a1f6a62-3c0d-4d9b-9a52-7f6f0b9f1c11"
    private val now = Instant.parse("2026-12-18T10:00:00Z")
    private val keyPair = Ed25519Sign.KeyPair.newKeyPair()
    private val keys = listOf(OfflineProofKey("k1", b64(keyPair.publicKey)))

    private fun b64(bytes: ByteArray) = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes)

    private fun jwt(
        claims: String,
        header: String = """{"alg":"EdDSA","kid":"k1","typ":"JWT"}""",
        signer: ByteArray = keyPair.privateKey,
    ): String {
        val signingInput = b64(header.toByteArray()) + "." + b64(claims.toByteArray())
        val signature = Ed25519Sign(signer).sign(signingInput.toByteArray(Charsets.US_ASCII))
        return signingInput + "." + b64(signature)
    }

    private fun claims(sub: String = user, exp: Instant = now.plusSeconds(3_600), tier: String = "plus") =
        """{"iss":"rova","aud":["rova-android-offline"],"sub":"$sub","tier":"$tier","features":["hidden_gems","crowd_predictions"],"iat":${now.minusSeconds(60).epochSecond},"exp":${exp.epochSecond}}"""

    private fun plus(proof: String?) = Entitlements(
        features = setOf(PlusFeature.HIDDEN_GEMS, PlusFeature.CROWD_PREDICTIONS),
        source = EntitlementSource.SUBSCRIPTION,
        expiresAt = now.plusSeconds(86_400),
        offlineValidUntil = now.plusSeconds(3_600),
        fetchedAt = now,
        offlineProof = proof,
    )

    private val free = Entitlements(emptySet(), EntitlementSource.NONE, null, null, now)

    private fun signedIn(entitlements: Entitlements?, fresh: Boolean, error: RovaError? = null, loading: Boolean = false) =
        GateState.SignedIn(
            userId = user,
            snapshot = entitlements?.let { Snapshot.of(user, CachedEntitlements(it, keys, now)) },
            fresh = fresh,
            loading = loading,
            error = error,
        )

    @Test
    fun `valid proof verifies and carries its features`() {
        val check = OfflineProofVerifier.verify(jwt(claims()), keys, user)
        assertTrue(check is ProofCheck.Valid)
        assertEquals(setOf(PlusFeature.HIDDEN_GEMS, PlusFeature.CROWD_PREDICTIONS), (check as ProofCheck.Valid).proof.features)
    }

    @Test
    fun `tampered, foreign-key, other-user and free-tier proofs are rejected`() {
        val good = jwt(claims())
        val parts = good.split('.')
        val tampered = parts[0] + "." + b64(claims(sub = user, tier = "plus").replace("hidden_gems", "terrain_3d").toByteArray()) + "." + parts[2]
        assertEquals(ProofCheck.Invalid("bad_signature"), OfflineProofVerifier.verify(tampered, keys, user))
        assertEquals(ProofCheck.Invalid("bad_signature"), OfflineProofVerifier.verify(jwt(claims(), signer = Ed25519Sign.KeyPair.newKeyPair().privateKey), keys, user))
        assertEquals(ProofCheck.Invalid("wrong_user"), OfflineProofVerifier.verify(good, keys, "someone-else"))
        assertEquals(ProofCheck.Invalid("not_plus"), OfflineProofVerifier.verify(jwt(claims(tier = "free")), keys, user))
        assertEquals(ProofCheck.Invalid("unsupported_alg"), OfflineProofVerifier.verify(jwt(claims(), header = """{"alg":"none","kid":"k1"}"""), keys, user))
        assertEquals(ProofCheck.Invalid("unknown_key"), OfflineProofVerifier.verify(good, emptyList(), user))
        assertEquals(ProofCheck.Invalid("malformed"), OfflineProofVerifier.verify("not-a-jwt", keys, user))
    }

    @Test
    fun `signed out and restoring never grant`() {
        assertEquals(FeatureAccess.SignInRequired, decide(PlusFeature.HIDDEN_GEMS, GateState.SignedOut, now).access)
        assertEquals(FeatureAccess.Checking, decide(PlusFeature.HIDDEN_GEMS, GateState.Restoring, now).access)
        assertEquals(FeatureAccess.Checking, decide(PlusFeature.HIDDEN_GEMS, signedIn(null, fresh = false, loading = true), now).access)
    }

    @Test
    fun `fresh server entitlements decide exactly`() {
        val state = signedIn(plus(proof = null), fresh = true)
        assertEquals(FeatureAccess.Granted, decide(PlusFeature.HIDDEN_GEMS, state, now).access)
        assertEquals(FeatureAccess.Locked, decide(PlusFeature.TERRAIN_3D, state, now).access)
        assertEquals(FeatureAccess.Locked, decide(PlusFeature.HIDDEN_GEMS, signedIn(free, fresh = true), now).access)
    }

    @Test
    fun `offline uses only a valid proof and expires with it`() {
        val offline = signedIn(plus(jwt(claims())), fresh = false, error = RovaError.Offline)
        assertEquals(FeatureAccess.Granted, decide(PlusFeature.HIDDEN_GEMS, offline, now).access)
        assertEquals(FeatureAccess.Locked, decide(PlusFeature.TERRAIN_3D, offline, now).access)
        assertEquals(FeatureAccess.OfflineExpired, decide(PlusFeature.HIDDEN_GEMS, offline, now.plusSeconds(3_600 + 301)).access)

        val noProof = signedIn(plus(proof = null), fresh = false, error = RovaError.Offline)
        assertEquals(FeatureAccess.OfflineExpired, decide(PlusFeature.HIDDEN_GEMS, noProof, now).access)
        val cachedFree = signedIn(free, fresh = false, error = RovaError.Offline)
        assertEquals(FeatureAccess.Locked, decide(PlusFeature.HIDDEN_GEMS, cachedFree, now).access)
    }

    @Test
    fun `a server refusal is not overridden by a cached proof`() {
        val forbidden = signedIn(plus(jwt(claims())), fresh = false, error = RovaError.Forbidden("plus_required", null))
        assertEquals(FeatureAccess.Unknown("plus_required"), decide(PlusFeature.HIDDEN_GEMS, forbidden, now).access)
    }
}
