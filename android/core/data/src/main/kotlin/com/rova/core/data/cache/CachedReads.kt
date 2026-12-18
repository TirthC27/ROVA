package com.rova.core.data.cache

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.database.cache.CacheEntry
import com.rova.core.database.cache.CacheKey
import com.rova.core.database.cache.CacheStore
import com.rova.core.database.cache.FreshnessPolicy
import com.rova.core.model.Freshness
import com.rova.core.network.RovaJson
import com.rova.core.network.call.cacheableUntil
import com.rova.core.network.call.safeApiCall
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.serialization.KSerializer
import kotlinx.serialization.json.Json
import retrofit2.Response
import java.time.Instant
import javax.inject.Inject
import javax.inject.Singleton

/** Device time for the data layer. Bound to the system clock; tests pass their own. */
internal fun interface DataClock {
    fun now(): Instant

    companion object {
        val System = DataClock { Instant.now() }
    }
}

/**
 * Read-through cache over [CacheStore] (ADR-A270). Response DTOs are stored as JSON and mapped
 * again on every read, so a mapper fix also applies to cached data.
 *
 * - Network success: the DTO is stored with the server `as_of` and `stale_after` (or
 *   `generated_at + max_age_seconds`) and returned with the server [Freshness].
 * - Transient failure (`Offline`, HTTP 5xx, `RateLimited`) with a cached copy: the copy is
 *   returned as [DataResult.Success] with [servedOfflineFreshness], which is always stale, so the
 *   UI shows it with its "as of" time. Without a copy the failure is returned unchanged.
 * - `NotFound` and `Forbidden` delete the cached copy (gone, or no longer entitled) and are
 *   returned unchanged. Other failures never use the cache.
 *
 * A payload that no longer decodes (app update) is a miss and is deleted. A DTO that cannot be
 * encoded (it holds a value this app version does not know) is returned but not cached.
 */
@Singleton
internal class CachedReads @Inject constructor(
    private val store: CacheStore,
    private val clock: DataClock,
) {
    private val json: Json = RovaJson.instance

    /** [key] null disables caching for this call (for example a location-keyed query). */
    suspend fun <D, T> read(
        key: CacheKey?,
        serializer: KSerializer<D>,
        policy: FreshnessPolicy = FreshnessPolicy.Default,
        sanitizeForCache: (D) -> D = { it },
        call: suspend () -> Response<D>,
        transform: (D) -> T,
    ): DataResult<T> {
        val network = safeApiCall(call) { it }
        return when (network) {
            is DataResult.Success -> {
                val mapped = mapCatching(network.data, transform).getOrElse { return mappingFailure(it) }
                if (key != null) put(key, serializer, sanitizeForCache(network.data), network.freshness)
                DataResult.Success(mapped, network.freshness)
            }
            is DataResult.Failure -> onFailure(key, serializer, policy, network.error, transform)
        }
    }

    /** The cached copy presented as served offline, or null when absent, expired or undecodable. */
    suspend fun <D, T> servedOffline(
        key: CacheKey,
        serializer: KSerializer<D>,
        policy: FreshnessPolicy = FreshnessPolicy.Default,
        transform: (D) -> T,
    ): DataResult.Success<T>? {
        val entry = safeGet(key, policy) ?: return null
        val data = decode(entry, serializer, transform).getOrElse { return null }
        return DataResult.Success(data, servedOfflineFreshness(entry))
    }

    /** Emits the cached copy (with [cachedFreshness]) whenever it changes; null when absent. */
    fun <D, T> observe(
        key: CacheKey,
        serializer: KSerializer<D>,
        policy: FreshnessPolicy = FreshnessPolicy.Default,
        transform: (D) -> T,
    ): Flow<DataResult.Success<T>?> = store.observe(key, policy).map { entry ->
        entry?.let { cached -> decode(cached, serializer, transform).getOrNull()?.let { DataResult.Success(it, cachedFreshness(cached, policy)) } }
    }

    /** Decoded DTOs of every cached document in [prefix] (newest first). Undecodable ones are skipped. */
    suspend fun <D> documents(prefix: String, serializer: KSerializer<D>, policy: FreshnessPolicy = FreshnessPolicy.Default): List<D> =
        try {
            store.entries(prefix, policy).mapNotNull { entry -> runCatching { json.decodeFromString(serializer, entry.payloadJson) }.getOrNull() }
        } catch (cancellation: CancellationException) {
            throw cancellation
        } catch (_: Exception) {
            emptyList()
        }

    /** Stores [dto] under [key]. Never fails the caller: a write error only means no cache. */
    suspend fun <D> put(key: CacheKey, serializer: KSerializer<D>, dto: D, freshness: Freshness = Freshness.Unknown) {
        try {
            store.put(key, json.encodeToString(serializer, dto), freshness.asOf, freshness.cacheableUntil())
        } catch (cancellation: CancellationException) {
            throw cancellation
        } catch (_: Exception) {
            // Unencodable value (UNKNOWN enum) or a database error: the result is still returned.
        }
    }

    /** The cached DTO itself (for read-modify-write of a cached document), or null. */
    suspend fun <D> getDto(key: CacheKey, serializer: KSerializer<D>, policy: FreshnessPolicy = FreshnessPolicy.Default): D? {
        val entry = safeGet(key, policy) ?: return null
        return runCatching { json.decodeFromString(serializer, entry.payloadJson) }.getOrNull()
    }

    suspend fun invalidate(key: CacheKey) = ignoringErrors { store.invalidate(key) }

    suspend fun invalidatePrefix(prefix: String) = ignoringErrors { store.invalidatePrefix(prefix) }

    private suspend fun <D, T> onFailure(
        key: CacheKey?,
        serializer: KSerializer<D>,
        policy: FreshnessPolicy,
        error: RovaError,
        transform: (D) -> T,
    ): DataResult<T> {
        if (key == null) return DataResult.Failure(error)
        return when {
            error.isServableFromCache() -> servedOffline(key, serializer, policy, transform) ?: DataResult.Failure(error)
            error is RovaError.NotFound || error is RovaError.Forbidden -> {
                invalidate(key)
                DataResult.Failure(error)
            }
            else -> DataResult.Failure(error)
        }
    }

    /**
     * Freshness of a copy served because the network failed: the server `as_of` (or the fetch time
     * when the server sent none) and a `validUntil` no later than the fetch time, so it is stale.
     */
    fun servedOfflineFreshness(entry: CacheEntry): Freshness {
        val validUntil = entry.freshness.validUntil?.let { minOf(it, entry.fetchedAt) } ?: entry.fetchedAt
        return Freshness(asOf = entry.freshness.asOf ?: entry.fetchedAt, validUntil = validUntil)
    }

    /**
     * Freshness of a cached copy shown before a refresh: the server values, or the client policy
     * (`fetched_at + fallbackMaxAge`) when the server gave no validity.
     */
    fun cachedFreshness(entry: CacheEntry, policy: FreshnessPolicy): Freshness = Freshness(
        asOf = entry.freshness.asOf ?: entry.fetchedAt,
        validUntil = entry.freshness.validUntil ?: entry.fetchedAt.plus(policy.fallbackMaxAge),
    )

    private suspend fun safeGet(key: CacheKey, policy: FreshnessPolicy): CacheEntry? = try {
        store.get(key, policy)
    } catch (cancellation: CancellationException) {
        throw cancellation
    } catch (_: Exception) {
        null
    }

    private suspend fun <D, T> decode(entry: CacheEntry, serializer: KSerializer<D>, transform: (D) -> T): Result<T> {
        val mapped = runCatching { json.decodeFromString(serializer, entry.payloadJson) }
            .fold(onSuccess = { dto -> mapCatching(dto, transform) }, onFailure = { Result.failure(it) })
        if (mapped.isFailure) invalidate(entry.key)
        return mapped
    }

    private suspend fun ignoringErrors(block: suspend () -> Unit) {
        try {
            block()
        } catch (cancellation: CancellationException) {
            throw cancellation
        } catch (_: Exception) {
            // Cache maintenance is best effort.
        }
    }

    /** Current device time, for callers that stamp derived values. */
    fun now(): Instant = clock.now()
}

/** Network failures for which a cached copy may be shown instead. */
internal fun RovaError.isServableFromCache(): Boolean = when (this) {
    RovaError.Offline, is RovaError.RateLimited -> true
    is RovaError.Server -> httpStatus >= 500
    else -> false
}

/** Runs a domain mapper; a contract mapping failure becomes a failed [Result] instead of an exception. */
internal inline fun <D, T> mapCatching(dto: D, transform: (D) -> T): Result<T> = try {
    Result.success(transform(dto))
} catch (cancellation: CancellationException) {
    throw cancellation
} catch (e: Exception) {
    Result.failure(e)
}

internal fun mappingFailure(cause: Throwable): DataResult.Failure = DataResult.Failure(RovaError.Unknown(cause))

/** [DataResult.map] for mappers that may throw on contract violations (becomes `RovaError.Unknown`). */
internal inline fun <T, R> DataResult<T>.mapSafely(transform: (T) -> R): DataResult<R> = when (this) {
    is DataResult.Success -> mapCatching(data, transform).fold({ DataResult.Success(it, freshness) }, { mappingFailure(it) })
    is DataResult.Failure -> this
}
