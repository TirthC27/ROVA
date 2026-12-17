package com.rova.core.database.cache

import com.rova.core.database.dao.CachedDocumentDao
import com.rova.core.database.model.CachedDocumentEntity
import com.rova.core.model.Freshness
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import java.time.Duration
import java.time.Instant

/** [CacheStore] backed by `cached_documents`. [now] is injectable for tests. */
class RoomCacheStore(
    private val dao: CachedDocumentDao,
    private val now: () -> Instant = Instant::now,
) : CacheStore {

    override suspend fun put(key: CacheKey, payloadJson: String, asOf: Instant?, validUntil: Instant?) {
        dao.upsert(
            CachedDocumentEntity(
                cacheKey = key.value,
                keyPrefix = key.prefix,
                payloadJson = payloadJson,
                fetchedAt = now(),
                asOf = asOf,
                validUntil = validUntil,
            ),
        )
    }

    override suspend fun get(key: CacheKey, policy: FreshnessPolicy): CacheEntry? {
        val entity = dao.get(key.value) ?: return null
        val at = now()
        if (policy.isExpired(entity.fetchedAt, at)) {
            dao.delete(key.value)
            return null
        }
        return entity.toEntry(key, policy, at)
    }

    override fun observe(key: CacheKey, policy: FreshnessPolicy): Flow<CacheEntry?> =
        dao.observe(key.value)
            .map { entity ->
                val at = now()
                entity?.takeUnless { policy.isExpired(it.fetchedAt, at) }?.toEntry(key, policy, at)
            }
            .distinctUntilChanged()

    override suspend fun entries(prefix: String, policy: FreshnessPolicy): List<CacheEntry> {
        val at = now()
        return dao.getByPrefix(prefix)
            .filterNot { policy.isExpired(it.fetchedAt, at) }
            .mapNotNull { entity ->
                val key = runCatching { CacheKey(entity.keyPrefix, entity.cacheKey.removePrefix("${entity.keyPrefix}/")) }.getOrNull()
                key?.let { entity.toEntry(it, policy, at) }
            }
    }

    override suspend fun invalidate(key: CacheKey) {
        dao.delete(key.value)
    }

    override suspend fun invalidatePrefix(prefix: String) {
        dao.deleteByPrefix(prefix)
    }

    override suspend fun prune(maxRetention: Duration): Int = dao.deleteFetchedBefore(now().minus(maxRetention))

    override suspend fun clear() {
        dao.deleteAll()
    }

    private fun CachedDocumentEntity.toEntry(key: CacheKey, policy: FreshnessPolicy, at: Instant) = CacheEntry(
        key = key,
        payloadJson = payloadJson,
        fetchedAt = fetchedAt,
        freshness = Freshness(asOf = asOf, validUntil = validUntil),
        isStale = policy.isStale(fetchedAt, validUntil, at),
    )
}
