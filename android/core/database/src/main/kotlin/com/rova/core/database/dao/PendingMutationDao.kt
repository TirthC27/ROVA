package com.rova.core.database.dao

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import com.rova.core.database.model.PendingMutationEntity
import kotlinx.coroutines.flow.Flow
import java.time.Instant

/**
 * Queue of mutations waiting to be sent, one row per target (`target_key`). Items are processed
 * in `next_attempt_at`, then insertion, order. A newer intent for the same target replaces the
 * older row (see `WishlistDao.recordAdd` / `recordRemove`), so per-target ordering never matters.
 */
@Dao
interface PendingMutationDao {
    /**
     * Returns the row ID, or -1 when a mutation with the same idempotency key or the same target
     * is already queued.
     */
    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun enqueue(mutation: PendingMutationEntity): Long

    @Query(
        "SELECT * FROM pending_mutations WHERE next_attempt_at <= :now " +
            "ORDER BY next_attempt_at ASC, id ASC LIMIT :limit",
    )
    suspend fun peekDue(now: Instant, limit: Int): List<PendingMutationEntity>

    /** Due rows whose target starts with [targetPrefix] (for example `wishlist/`). */
    @Query(
        "SELECT * FROM pending_mutations WHERE next_attempt_at <= :now AND substr(target_key, 1, length(:targetPrefix)) = :targetPrefix " +
            "ORDER BY next_attempt_at ASC, id ASC LIMIT :limit",
    )
    suspend fun peekDueForTargets(targetPrefix: String, now: Instant, limit: Int): List<PendingMutationEntity>

    @Query("SELECT * FROM pending_mutations WHERE id = :id")
    suspend fun get(id: Long): PendingMutationEntity?

    @Query("SELECT * FROM pending_mutations WHERE idempotency_key = :idempotencyKey")
    suspend fun getByIdempotencyKey(idempotencyKey: String): PendingMutationEntity?

    @Query("SELECT * FROM pending_mutations WHERE target_key = :targetKey")
    suspend fun getByTarget(targetKey: String): PendingMutationEntity?

    /** Records a failed attempt and schedules the next one (backoff is the caller's policy). */
    @Query(
        "UPDATE pending_mutations SET attempts = attempts + 1, last_error = :error, " +
            "next_attempt_at = :nextAttemptAt WHERE id = :id",
    )
    suspend fun markAttempted(id: Long, error: String?, nextAttemptAt: Instant): Int

    @Query("DELETE FROM pending_mutations WHERE id = :id")
    suspend fun delete(id: Long): Int

    /** Compare-and-set completion: removes the row only while it still carries [idempotencyKey]. */
    @Query("DELETE FROM pending_mutations WHERE idempotency_key = :idempotencyKey")
    suspend fun deleteByIdempotencyKey(idempotencyKey: String): Int

    /** Earliest scheduled attempt, for scheduling the sync worker; null when the queue is empty. */
    @Query("SELECT MIN(next_attempt_at) FROM pending_mutations")
    suspend fun nextAttemptAt(): Instant?

    @Query("SELECT COUNT(*) FROM pending_mutations")
    fun observeCount(): Flow<Int>

    @Query("SELECT COUNT(*) FROM pending_mutations")
    suspend fun count(): Int

    @Query("DELETE FROM pending_mutations")
    suspend fun deleteAll()
}
