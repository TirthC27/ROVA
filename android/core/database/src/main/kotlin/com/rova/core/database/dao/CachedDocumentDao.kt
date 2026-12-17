package com.rova.core.database.dao

import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import com.rova.core.database.model.CachedDocumentEntity
import kotlinx.coroutines.flow.Flow
import java.time.Instant

/** Raw access to `cached_documents`. Feature code should normally use `CacheStore`. */
@Dao
interface CachedDocumentDao {
    @Upsert
    suspend fun upsert(document: CachedDocumentEntity)

    @Query("SELECT * FROM cached_documents WHERE cache_key = :key")
    suspend fun get(key: String): CachedDocumentEntity?

    @Query("SELECT * FROM cached_documents WHERE cache_key = :key")
    fun observe(key: String): Flow<CachedDocumentEntity?>

    /** Uses `index_cached_documents_key_prefix`. */
    @Query("SELECT * FROM cached_documents WHERE key_prefix = :prefix ORDER BY fetched_at DESC")
    suspend fun getByPrefix(prefix: String): List<CachedDocumentEntity>

    @Query("DELETE FROM cached_documents WHERE cache_key = :key")
    suspend fun delete(key: String): Int

    /** Uses `index_cached_documents_key_prefix`. */
    @Query("DELETE FROM cached_documents WHERE key_prefix = :prefix")
    suspend fun deleteByPrefix(prefix: String): Int

    @Query("DELETE FROM cached_documents WHERE fetched_at < :cutoff")
    suspend fun deleteFetchedBefore(cutoff: Instant): Int

    @Query("SELECT COUNT(*) FROM cached_documents")
    suspend fun count(): Int

    @Query("DELETE FROM cached_documents")
    suspend fun deleteAll()
}
