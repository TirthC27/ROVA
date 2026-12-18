package com.rova.core.entitlements
import com.rova.core.database.cache.CacheKey
import com.rova.core.database.cache.CacheStore
import com.rova.core.database.cache.FreshnessPolicy
import com.rova.core.model.EntitlementGrant
import com.rova.core.model.EntitlementSource
import com.rova.core.model.EntitlementStatus
import com.rova.core.model.Entitlements
import com.rova.core.model.OfflineProofKey
import com.rova.core.model.PlusFeature
import com.rova.core.model.SubscriptionTier
import kotlinx.coroutines.CancellationException
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import java.time.Duration
import java.time.Instant
/** What the gate keeps per user: the last server entitlements and the JWKS that verifies its proof. */
internal data class CachedEntitlements(
    val entitlements: Entitlements,
    val keys: List<OfflineProofKey>,
    /** Device time of the last successful `GET /entitlements/keys`; null when never fetched. */
    val keysFetchedAt: Instant?,
)
/**
 * Offline copy of the entitlements in `CacheStore` (ADR-A255). One document per user,
 * key `entitlements/user/<userId>`, holding the domain [Entitlements] (including the signed
 * `offline_proof`) and the JWKS keys. Keys and proof live in one document so they always expire
 * and are cleared together. `as_of` and `offline_valid_until` are the document's freshness.
 *
 * The document uses Android's own schema (domain enum names, epoch millis), not the contract
 * DTO, so an enum value a newer server adds cannot make it unencodable. A document that does not
 * decode is treated as absent and deleted. Writes and reads never throw.
 */
internal class EntitlementsCache(private val store: CacheStore) {
    suspend fun read(userId: String): CachedEntitlements? {
        val key = key(userId) ?: return null
        val entry = guard { store.get(key, POLICY) } ?: return null
        val doc = try {
            json.decodeFromString(Document.serializer(), entry.payloadJson)
        } catch (cancellation: CancellationException) {
            throw cancellation
        } catch (_: Exception) {
            null
        }
        val decoded = doc?.takeIf { it.version == VERSION && it.userId == userId }?.toCached()
        if (decoded == null) guard { store.invalidate(key) }
        return decoded
    }
    suspend fun write(userId: String, value: CachedEntitlements) {
        val key = key(userId) ?: return
        guard {
            store.put(
                key = key,
                payloadJson = json.encodeToString(Document.serializer(), Document.of(userId, value)),
                asOf = value.entitlements.fetchedAt,
                validUntil = value.entitlements.offlineValidUntil,
            )
        }
    }
    /** Removes every user's document (logout, expiry, account deletion). */
    suspend fun clear() {
        guard { store.invalidatePrefix(PREFIX) }
    }
    private fun key(userId: String): CacheKey? = runCatching { CacheKey.of(PREFIX, "user", userId) }.getOrNull()
    private suspend fun <T> guard(block: suspend () -> T): T? = try {
        block()
    } catch (cancellation: CancellationException) {
        throw cancellation
    } catch (_: Exception) {
        // A broken cache only costs the offline grant; the gate then reports OfflineExpired/Unknown.
        null
    }
    @Serializable
    private data class Document(
        @SerialName("v") val version: Int,
        @SerialName("user_id") val userId: String,
        @SerialName("tier") val tier: String,
        @SerialName("features") val features: List<String>,
        @SerialName("source") val source: String,
        @SerialName("expires_at") val expiresAt: Long?,
        @SerialName("offline_valid_until") val offlineValidUntil: Long?,
        @SerialName("fetched_at") val fetchedAt: Long,
        @SerialName("offline_proof") val offlineProof: String?,
        @SerialName("grants") val grants: List<Grant>,
        @SerialName("keys") val keys: List<Key>,
        @SerialName("keys_fetched_at") val keysFetchedAt: Long?,
    ) {
        override fun toString(): String = "Document(userId=$userId, tier=$tier, <redacted>)"
        fun toCached(): CachedEntitlements = CachedEntitlements(
            entitlements = Entitlements(
                features = features.mapNotNull { name -> PlusFeature.entries.firstOrNull { it.name == name } }.toSet(),
                source = enumOr(source, EntitlementSource.NONE),
                expiresAt = expiresAt?.let(Instant::ofEpochMilli),
                offlineValidUntil = offlineValidUntil?.let(Instant::ofEpochMilli),
                fetchedAt = Instant.ofEpochMilli(fetchedAt),
                tier = enumOr(tier, SubscriptionTier.FREE),
                offlineProof = offlineProof,
                grants = grants.map { it.toDomain() },
            ),
            keys = keys.map { OfflineProofKey(it.keyId, it.x) },
            keysFetchedAt = keysFetchedAt?.let(Instant::ofEpochMilli),
        )
        companion object {
            fun of(userId: String, value: CachedEntitlements): Document = with(value.entitlements) {
                Document(
                    version = VERSION,
                    userId = userId,
                    tier = tier.name,
                    features = features.map { it.name },
                    source = source.name,
                    expiresAt = expiresAt?.toEpochMilli(),
                    offlineValidUntil = offlineValidUntil?.toEpochMilli(),
                    fetchedAt = fetchedAt.toEpochMilli(),
                    offlineProof = offlineProof,
                    grants = grants.map(Grant::of),
                    keys = value.keys.map { Key(it.keyId, it.publicKeyBase64Url) },
                    keysFetchedAt = value.keysFetchedAt?.toEpochMilli(),
                )
            }
        }
    }
    @Serializable
    private data class Grant(
        @SerialName("id") val id: String,
        @SerialName("source") val source: String,
        @SerialName("status") val status: String,
        @SerialName("starts_at") val startsAt: Long,
        @SerialName("ends_at") val endsAt: Long?,
        @SerialName("auto_renewing") val autoRenewing: Boolean?,
        @SerialName("plan_code") val planCode: String?,
    ) {
        fun toDomain() = EntitlementGrant(
            id = id,
            source = enumOr(source, EntitlementSource.NONE),
            status = enumOr(status, EntitlementStatus.UNKNOWN),
            startsAt = Instant.ofEpochMilli(startsAt),
            endsAt = endsAt?.let(Instant::ofEpochMilli),
            autoRenewing = autoRenewing,
            planCode = planCode,
        )
        companion object {
            fun of(grant: EntitlementGrant) = Grant(
                id = grant.id,
                source = grant.source.name,
                status = grant.status.name,
                startsAt = grant.startsAt.toEpochMilli(),
                endsAt = grant.endsAt?.toEpochMilli(),
                autoRenewing = grant.autoRenewing,
                planCode = grant.planCode,
            )
        }
    }
    @Serializable
    private data class Key(
        @SerialName("kid") val keyId: String,
        @SerialName("x") val x: String,
    )
    companion object {
        /** Cache key prefix: `entitlements/user/<userId>`. */
        const val PREFIX = "entitlements"
        private const val VERSION = 1
        /**
         * The proof is valid for at most 7 days (+5 min leeway). Keep the document a little longer
         * than CacheStore's default 7-day retention so the leeway is not cut off; the gate decides
         * validity from the proof itself, never from the document's age.
         */
        val POLICY = FreshnessPolicy(fallbackMaxAge = Duration.ofHours(24), maxRetention = Duration.ofDays(8))
        private val json = Json {
            ignoreUnknownKeys = true
            explicitNulls = true
            encodeDefaults = true
        }
    }
}
private inline fun <reified E : Enum<E>> enumOr(name: String, fallback: E): E =
    enumValues<E>().firstOrNull { it.name == name } ?: fallback
