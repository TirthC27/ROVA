package com.rova.core.database.dao

import androidx.room.Dao
import androidx.room.Query
import androidx.room.Transaction
import androidx.room.Upsert
import com.rova.core.database.model.PendingOp
import com.rova.core.database.model.WishlistItemEntity
import kotlinx.coroutines.flow.Flow
import java.time.Instant

/**
 * Wishlist rows. `pending_op` holds the latest local intent and is the sync source of truth:
 * server add/remove are idempotent, so replaying the latest intent is always safe.
 */
@Dao
abstract class WishlistDao {
    /** Synced items and pending additions, newest first. Pending removals are hidden. */
    @Query("SELECT * FROM wishlist_items WHERE pending_op != 'REMOVE' ORDER BY added_at DESC, destination_id ASC")
    abstract fun observeVisible(): Flow<List<WishlistItemEntity>>

    @Query("SELECT EXISTS(SELECT 1 FROM wishlist_items WHERE destination_id = :destinationId AND pending_op != 'REMOVE')")
    abstract fun observeIsWishlisted(destinationId: String): Flow<Boolean>

    @Query("SELECT * FROM wishlist_items WHERE destination_id = :destinationId")
    abstract suspend fun get(destinationId: String): WishlistItemEntity?

    /** Rows waiting to sync, oldest change first. */
    @Query("SELECT * FROM wishlist_items WHERE pending_op != 'NONE' ORDER BY updated_at ASC, destination_id ASC")
    abstract suspend fun pending(): List<WishlistItemEntity>

    @Query("SELECT COUNT(*) FROM wishlist_items WHERE pending_op != 'NONE'")
    abstract fun observePendingCount(): Flow<Int>

    @Upsert
    abstract suspend fun upsert(item: WishlistItemEntity)

    @Upsert
    abstract suspend fun upsertAll(items: List<WishlistItemEntity>)

    @Query("UPDATE wishlist_items SET pending_op = :op, updated_at = :updatedAt WHERE destination_id = :destinationId")
    abstract suspend fun setPendingOp(destinationId: String, op: PendingOp, updatedAt: Instant): Int

    @Query("DELETE FROM wishlist_items WHERE destination_id = :destinationId")
    abstract suspend fun delete(destinationId: String): Int

    @Query("DELETE FROM wishlist_items WHERE destination_id = :destinationId AND pending_op = :expected")
    protected abstract suspend fun deleteIfPendingOp(destinationId: String, expected: PendingOp): Int

    @Query(
        "UPDATE wishlist_items SET pending_op = 'NONE' " +
            "WHERE destination_id = :destinationId AND pending_op = :expected",
    )
    protected abstract suspend fun clearPendingOpIf(destinationId: String, expected: PendingOp): Int

    @Query("DELETE FROM wishlist_items WHERE pending_op = 'NONE'")
    protected abstract suspend fun deleteSynced()

    @Query("DELETE FROM wishlist_items")
    abstract suspend fun deleteAll()

    /**
     * Local add (works offline). [snapshot] supplies the display fields; its `pendingOp`,
     * `addedAt` and `updatedAt` are set here. An item that is already synced only gets its
     * snapshot refreshed.
     */
    @Transaction
    open suspend fun markAdded(snapshot: WishlistItemEntity, now: Instant) {
        val existing = get(snapshot.destinationId)
        val updated = if (existing != null && existing.pendingOp != PendingOp.REMOVE) {
            snapshot.copy(addedAt = existing.addedAt, pendingOp = existing.pendingOp, updatedAt = now)
        } else {
            snapshot.copy(addedAt = now, pendingOp = PendingOp.ADD, updatedAt = now)
        }
        upsert(updated)
    }

    /** Local remove (works offline). Returns false when the destination is not in the wishlist. */
    @Transaction
    open suspend fun markRemoved(destinationId: String, now: Instant): Boolean {
        val existing = get(destinationId) ?: return false
        if (existing.pendingOp == PendingOp.REMOVE) return true
        setPendingOp(destinationId, PendingOp.REMOVE, now)
        return true
    }

    /**
     * Records that the server accepted [op] for [destinationId]. Compare-and-set: if the user
     * changed the intent while the request was in flight, the newer intent stays pending.
     */
    @Transaction
    open suspend fun onSyncSucceeded(destinationId: String, op: PendingOp) {
        when (op) {
            PendingOp.ADD -> clearPendingOpIf(destinationId, PendingOp.ADD)
            PendingOp.REMOVE -> deleteIfPendingOp(destinationId, PendingOp.REMOVE)
            PendingOp.NONE -> Unit
        }
    }

    /**
     * Replaces synced rows with the server list (`GET /wishlist`). Rows with a pending local
     * intent win over the server copy until they sync.
     */
    @Transaction
    open suspend fun replaceSynced(serverItems: List<WishlistItemEntity>) {
        val pendingIds = pending().mapTo(HashSet()) { it.destinationId }
        deleteSynced()
        upsertAll(
            serverItems
                .filterNot { it.destinationId in pendingIds }
                .map { it.copy(pendingOp = PendingOp.NONE) },
        )
    }
}
