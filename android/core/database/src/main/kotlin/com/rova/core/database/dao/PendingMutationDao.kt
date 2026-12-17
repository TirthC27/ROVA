package com.rova.core.database.dao

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import com.rova.core.database.model.PendingMutationEntity
import kotlinx.coroutines.flow.Flow
import java.time.Instant

/**
 * Queue of idempotent mutations waiting to be sent. Items are processed in
 * `next_attempt_at`, then insertion, order. Callers that need strict per-target ordering
 * (for example add then remove of the same item) must coalesce before enqueueing; the
 * wishlist uses `wishlist_items.pending_op` for that.
 */
@Dao
interface PendingMutationDao {
    /** Returns the row ID, or -1 when a mutation with the same idempotency key is already queued. */
    @Insert(onConflict = OnConflictStrategy.IGNORE)
    suspend fun enqueue(mutation: PendingMutationEntity): Long

    @Query(
        "SELECT * FROM pending_mutations WHERE next_attempt_at <= :now " +
            "ORDER BY next_attempt_at ASC, id ASC LIMIT :limit",
    )
    suspend fun peekDue(now: Instant, limit: Int): List<PendingMutationEntity>

    @Query("SELECT * FROM pending_mutations WHERE id = :id")
    suspend fun get(id: Long): PendingMutationEntity?

    @Query("SELECT * FROM pending_mutations WHERE idempotency_key = :idempotencyKey")
    suspend fun getByIdempotencyKey(idempotencyKey: String): PendingMutationEntity?

    /** Records a failed attempt and schedules the next one (backoff is the caller's policy). */
    @Query(
        "UPDATE pending_mutations SET attempts = attempts + 1, last_error = :error, " +
            "next_attempt_at = :nextAttemptAt WHERE id = :id",
    )
    suspend fun markAttempted(id: Long, error: String?, nextAttemptAt: Instant): Int

    @Query("DELETE FROM pending_mutations WHERE id = :id")
    suspend fun delete(id: Long): Int

    /** Earliest scheduled attempt, for scheduling the sync worker; null when the queue is empty. */
    @Query("SELECT MIN(next_attempt_at) FROM pending_mutations")
    suspend fun nextAttemptAt(): Instant?

    @Query("SELECT COUNT(*) FROM pending_mutations")
    fun observeCount(): Flow<Int>

    @Query("DELETE FROM pending_mutations")
    suspend fun deleteAll()
}
