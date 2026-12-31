package com.rova.core.data.cache

import com.rova.core.common.dispatchers.Dispatcher
import com.rova.core.common.dispatchers.RovaDispatchers
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.RefreshPolicy
import com.rova.core.database.cache.CacheEntry
import com.rova.core.database.cache.CacheKey
import com.rova.core.database.cache.CacheStore
import com.rova.core.database.cache.FreshnessPolicy
import com.rova.core.model.Freshness
import com.rova.core.network.RovaJson
import com.rova.core.network.call.cacheableUntil
import com.rova.core.network.call.safeApiCall
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext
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
    /** Mapping, sanitizing and JSON work runs here, never on the caller's (main) thread. */
    @Dispatcher(RovaDispatchers.Default) private val default: CoroutineDispatcher,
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
    ): DataResult<T> = readSourced(key, serializer, policy, sanitizeForCache, call = call, transform = transform).result

    /**
     * [read] with its provenance: [Sourced.refreshError] is the network error behind a served-offline
     * copy, and [Sourced.revalidateAt] the effective validity of a network result (the earlier of the
     * server envelope, or the [FreshnessPolicy.fallbackMaxAge] when it sent none, and
     * [contentValidUntil]). [Sourced.fromCache] is always false.
     */
    suspend fun <D, T> readSourced(
        key: CacheKey?,
        serializer: KSerializer<D>,
        policy: FreshnessPolicy = FreshnessPolicy.Default,
        sanitizeForCache: (D) -> D = { it },
        contentValidUntil: (D) -> Instant? = { null },
        call: suspend () -> Response<D>,
        transform: (D) -> T,
    ): Sourced<T> {
        val network = safeApiCall(call) { it }
        return when (network) {
            is DataResult.Success -> {
                val mapped = withContext(default) { mapCatching(network.data, transform) }
                    .getOrElse { return Sourced(mappingFailure(it), fromCache = false, revalidateAt = null) }
                if (key != null) put(key, serializer, withContext(default) { sanitizeForCache(network.data) }, network.freshness)
                val envelope = network.freshness.cacheableUntil() ?: clock.now().plus(policy.fallbackMaxAge)
                Sourced(
                    DataResult.Success(mapped, network.freshness),
                    fromCache = false,
                    revalidateAt = earliest(envelope, contentValidUntil(network.data)),
                )
            }
            is DataResult.Failure -> {
                val result = onFailure(key, serializer, policy, network.error, transform)
                Sourced(result, fromCache = false, revalidateAt = null, refreshError = network.error.takeIf { result is DataResult.Success })
            }
        }
    }

    /**
     * Cache-first read (C1 decisions, C2). A finite flow with one or two emissions, never zero:
     *
     * 1. [RefreshPolicy.Always]: no cached emission; one [readSourced] result (network result,
     *    served-offline copy for `Offline`/5xx/`RateLimited`, or the failure).
     * 2. [RefreshPolicy.IfStale], no copy or an undecodable one: one [readSourced] result.
     * 3. A copy that decodes is emitted first (`fromCache = true`, [cachedFreshness]). Its effective
     *    validity is the earlier of the server envelope (or the existing fallback when the server sent
     *    none) and [contentValidUntil]. Before it, the flow completes without a request.
     * 4. Otherwise the [readSourced] result follows, whatever it is; no failure is dropped.
     *
     * No client lifetime is added: every validity comes from the response.
     */
    fun <D, T> stream(
        key: CacheKey,
        serializer: KSerializer<D>,
        policy: FreshnessPolicy = FreshnessPolicy.Default,
        refresh: RefreshPolicy = RefreshPolicy.IfStale,
        sanitizeForCache: (D) -> D = { it },
        contentValidUntil: (D) -> Instant? = { null },
        call: suspend () -> Response<D>,
        transform: (D) -> T,
    ): Flow<Sourced<T>> = flow {
        suspend fun network(): Sourced<T> = readSourced(key, serializer, policy, sanitizeForCache, contentValidUntil, call, transform)
        if (refresh == RefreshPolicy.Always) {
            emit(network())
            return@flow
        }
        val entry = safeGet(key, policy)
        val dto = entry?.let { cached -> runCatching { json.decodeFromString(serializer, cached.payloadJson) }.getOrNull() }
        val mapped = dto?.let { mapCatching(it, transform) }
        if (entry == null || dto == null || mapped == null || mapped.isFailure) {
            if (entry != null) invalidate(key)
            emit(network())
            return@flow
        }
        val freshness = cachedFreshness(entry, policy)
        val validUntil = earliest(checkNotNull(freshness.validUntil), contentValidUntil(dto))
        emit(Sourced(DataResult.Success(mapped.getOrThrow(), freshness), fromCache = true, revalidateAt = validUntil))
        if (clock.now().isBefore(validUntil)) return@flow
        emit(network())
    }.flowOn(default)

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
    ): Flow<DataResult.Success<T>?> = store.observe(key, policy).map<CacheEntry?, DataResult.Success<T>?> { entry ->
        entry?.let { cached -> decode(cached, serializer, transform).getOrNull()?.let { DataResult.Success(it, cachedFreshness(cached, policy)) } }
    }.flowOn(default)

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
            val payload = withContext(default) { json.encodeToString(serializer, dto) }
            store.put(key, payload, freshness.asOf, freshness.cacheableUntil())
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

/**
 * A read result with where it came from (P1-03).
 *
 * - [fromCache]: true only for the saved copy emitted before a revalidation and for a device-area
 *   memo emission. A served-offline copy has `fromCache = false` and a non-null [refreshError].
 * - [revalidateAt]: the effective validity of the data in [result] (the earlier of the server
 *   envelope and the earliest usable embedded `valid_until`); null for a failure or a served-offline copy.
 * - [refreshError]: the network error behind a served-offline copy (`Offline`, 5xx, `RateLimited`
 *   with its `Retry-After`), so a failed refresh is never mistaken for fresh data; null otherwise.
 */
data class Sourced<out T>(
    val result: DataResult<T>,
    val fromCache: Boolean,
    val revalidateAt: Instant?,
    val refreshError: RovaError? = null,
)

/** The earlier of [validUntil] and [other], ignoring a null [other]. */
internal fun earliest(validUntil: Instant, other: Instant?): Instant =
    if (other != null && other.isBefore(validUntil)) other else validUntil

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
