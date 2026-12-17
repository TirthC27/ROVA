package com.rova.core.database.cache

import com.rova.core.model.Freshness
import kotlinx.coroutines.flow.Flow
import java.time.Duration
import java.time.Instant

/**
 * Key of a cached document: `<prefix>/<id>`. The prefix is a namespace such as `explore` or
 * `destination` and is indexed for [CacheStore.invalidatePrefix].
 *
 * Keys must use server IDs (destination ID, area ID). Never put device coordinates or tokens in
 * a key; ids that look like decimal coordinates are rejected.
 */
data class CacheKey(val prefix: String, val id: String) {
    init {
        require(PREFIX.matches(prefix)) { "cache key prefix must match ${PREFIX.pattern}" }
        require(id.isNotEmpty()) { "cache key id must not be empty" }
        require(!COORDINATE_LIKE.containsMatchIn(id)) { "cache key id must not contain coordinates" }
    }

    val value: String get() = "$prefix/$id"

    override fun toString(): String = value

    companion object {
        private val PREFIX = Regex("[a-z0-9][a-z0-9_.-]*")
        private val COORDINATE_LIKE = Regex("""-?\d{1,3}\.\d{4,}""")

        /** Joins [parts] with `/`, for example `CacheKey.of("explore", "area", areaId)`. */
        fun of(prefix: String, vararg parts: String): CacheKey = CacheKey(prefix, parts.joinToString("/"))
    }
}

/**
 * Client-side freshness policy, applied on read.
 *
 * - When the server sent `valid_until`, it alone decides staleness.
 * - Otherwise a document is stale once it is older (by `fetched_at`) than [fallbackMaxAge].
 * - Documents fetched longer ago than [maxRetention] are treated as absent (bounded cache) and
 *   are deleted on read or by [CacheStore.prune].
 *
 * Stale documents are still returned so screens can show them offline with their timestamp.
 */
data class FreshnessPolicy(
    val fallbackMaxAge: Duration,
    val maxRetention: Duration,
) {
    init {
        require(!fallbackMaxAge.isNegative) { "fallbackMaxAge must not be negative" }
        require(!maxRetention.isNegative) { "maxRetention must not be negative" }
    }

    fun isStale(fetchedAt: Instant, validUntil: Instant?, now: Instant): Boolean =
        if (validUntil != null) now.isAfter(validUntil) else now.isAfter(fetchedAt.plus(fallbackMaxAge))

    fun isExpired(fetchedAt: Instant, now: Instant): Boolean = now.isAfter(fetchedAt.plus(maxRetention))

    companion object {
        val Default = FreshnessPolicy(fallbackMaxAge = Duration.ofMinutes(15), maxRetention = Duration.ofDays(7))
    }
}

/** A cached document as read through [CacheStore]. */
data class CacheEntry(
    val key: CacheKey,
    val payloadJson: String,
    /** Device time when the payload was stored. */
    val fetchedAt: Instant,
    /** Server freshness metadata exactly as received (no client defaults). */
    val freshness: Freshness,
    /** Computed with the read's [FreshnessPolicy] at read/emission time. */
    val isStale: Boolean,
)

/**
 * Generic cache of API payloads in `rova-cache.db`. Feature repositories serialize their DTOs
 * to JSON and store them here; a payload that no longer decodes after an app update should be
 * treated as a miss and invalidated by the caller.
 */
interface CacheStore {
    /** Stores or replaces [key]. [asOf] and [validUntil] come from the server response. */
    suspend fun put(key: CacheKey, payloadJson: String, asOf: Instant?, validUntil: Instant?)

    /** Returns the entry (possibly stale) or null when absent or past [FreshnessPolicy.maxRetention]. */
    suspend fun get(key: CacheKey, policy: FreshnessPolicy = FreshnessPolicy.Default): CacheEntry?

    /**
     * Emits the entry whenever it changes (null when absent or expired). Staleness is computed
     * per emission; the flow does not re-emit just because time passes.
     */
    fun observe(key: CacheKey, policy: FreshnessPolicy = FreshnessPolicy.Default): Flow<CacheEntry?>

    /**
     * Every unexpired document in namespace [prefix], newest first. Used to find one item inside
     * cached list pages when the contract has no single-item read (CC-21, CC-22).
     */
    suspend fun entries(prefix: String, policy: FreshnessPolicy = FreshnessPolicy.Default): List<CacheEntry>

    suspend fun invalidate(key: CacheKey)

    /** Removes every document whose key prefix equals [prefix] (exact namespace match). */
    suspend fun invalidatePrefix(prefix: String)

    /** Deletes documents fetched longer ago than [maxRetention]. Returns the number removed. */
    suspend fun prune(maxRetention: Duration = FreshnessPolicy.Default.maxRetention): Int

    /** Removes every cached document (logout, account deletion). */
    suspend fun clear()
}
