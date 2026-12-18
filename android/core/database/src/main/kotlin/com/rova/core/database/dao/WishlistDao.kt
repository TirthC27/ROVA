package com.rova.core.database.dao

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Transaction
import androidx.room.Upsert
import com.rova.core.database.model.PendingMutationEntity
import com.rova.core.database.model.PendingOp
import com.rova.core.database.model.WishlistItemEntity
import kotlinx.coroutines.flow.Flow
import java.time.Instant

/** Operation names and target keys of queued wishlist mutations (`pending_mutations`). */
object WishlistMutations {
    /** `PUT /wishlist/{destination_id}`. */
    const val TYPE_SAVE = "wishlist.save"

    /** `DELETE /wishlist/{destination_id}`. */
    const val TYPE_REMOVE = "wishlist.remove"

    const val TARGET_PREFIX = "wishlist/"

    fun targetKey(destinationId: String): String = TARGET_PREFIX + destinationId

    fun destinationId(targetKey: String): String = targetKey.removePrefix(TARGET_PREFIX)
}

/**
 * Wishlist rows plus their queued server mutations.
 *
 * - `wishlist_items.pending_op` is the latest local intent and drives what the UI shows.
 * - `pending_mutations` holds one row per destination (`wishlist/<id>`) with the operation and
 *   its idempotency key. A changed intent replaces the row with a new key; retrying keeps it.
 *
 * Both are always changed in one transaction. Server add/remove are idempotent, so replaying the
 * latest intent is always safe.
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

    // ---- pending_mutations rows for wishlist targets ----

    @Query("SELECT * FROM pending_mutations WHERE target_key = :targetKey")
    protected abstract suspend fun mutationFor(targetKey: String): PendingMutationEntity?

    @Query("DELETE FROM pending_mutations WHERE target_key = :targetKey")
    protected abstract suspend fun deleteMutationFor(targetKey: String): Int

    @Query("DELETE FROM pending_mutations WHERE idempotency_key = :idempotencyKey")
    protected abstract suspend fun deleteMutationByKey(idempotencyKey: String): Int

    @Insert(onConflict = OnConflictStrategy.ABORT)
    protected abstract suspend fun insertMutation(mutation: PendingMutationEntity): Long

    @Query("SELECT target_key FROM pending_mutations WHERE substr(target_key, 1, 9) = 'wishlist/'")
    protected abstract suspend fun pendingMutationTargets(): List<String>

    /** The queued mutation for [destinationId], if any. */
    suspend fun pendingMutation(destinationId: String): PendingMutationEntity? =
        mutationFor(WishlistMutations.targetKey(destinationId))

    /**
     * Local add (works offline). [snapshot] supplies the display fields; `pendingOp`, `addedAt`
     * and `updatedAt` are set here. An item that is already synced only gets its snapshot
     * refreshed. A snapshot with an empty name never overwrites a known one.
     */
    @Transaction
    open suspend fun markAdded(snapshot: WishlistItemEntity, now: Instant) {
        val existing = get(snapshot.destinationId)
        val fields = mergeSnapshot(existing, snapshot)
        val updated = if (existing != null && existing.pendingOp != PendingOp.REMOVE) {
            fields.copy(addedAt = existing.addedAt, pendingOp = existing.pendingOp, updatedAt = now)
        } else {
            fields.copy(addedAt = now, pendingOp = PendingOp.ADD, updatedAt = now)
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
     * Records a save intent and queues `wishlist.save` for it. Returns the queued mutation, or
     * null when the server already has the item (nothing to send). [newIdempotencyKey] is used
     * only when a new mutation is queued; a queued save keeps its key.
     */
    @Transaction
    open suspend fun recordAdd(snapshot: WishlistItemEntity, now: Instant, newIdempotencyKey: String): PendingMutationEntity? {
        val existing = get(snapshot.destinationId)
        markAdded(snapshot, now)
        if (existing?.pendingOp == PendingOp.NONE) return null
        return ensureMutation(snapshot.destinationId, WishlistMutations.TYPE_SAVE, newIdempotencyKey, now)
    }

    /**
     * Records a remove intent and queues `wishlist.remove`. It is queued even when there is no
     * local row (the server may hold an item this device has not synced yet); DELETE is idempotent.
     */
    @Transaction
    open suspend fun recordRemove(destinationId: String, now: Instant, newIdempotencyKey: String): PendingMutationEntity {
        markRemoved(destinationId, now)
        return ensureMutation(destinationId, WishlistMutations.TYPE_REMOVE, newIdempotencyKey, now)
    }

    /**
     * The server accepted the mutation with [idempotencyKey]. Compare-and-set: if the user has
     * changed the intent since (the row now carries another key), nothing changes. A save may
     * pass the server's [serverSnapshot] to refresh the display fields.
     */
    @Transaction
    open suspend fun onReplaySucceeded(
        destinationId: String,
        op: PendingOp,
        idempotencyKey: String,
        serverSnapshot: WishlistItemEntity? = null,
    ) {
        if (deleteMutationByKey(idempotencyKey) == 0) return
        when (op) {
            PendingOp.ADD -> {
                val row = get(destinationId)
                if (row != null && row.pendingOp == PendingOp.ADD) {
                    val fields = mergeSnapshot(row, serverSnapshot ?: row)
                    upsert(fields.copy(addedAt = serverSnapshot?.addedAt ?: row.addedAt, pendingOp = PendingOp.NONE))
                }
            }
            PendingOp.REMOVE -> deleteIfPendingOp(destinationId, PendingOp.REMOVE)
            PendingOp.NONE -> Unit
        }
    }

    /**
     * The server refused the mutation permanently (for example 404: unknown destination). The
     * queued row is dropped and the local intent is undone. Compare-and-set like [onReplaySucceeded].
     */
    @Transaction
    open suspend fun onReplayRejected(destinationId: String, op: PendingOp, idempotencyKey: String) {
        if (deleteMutationByKey(idempotencyKey) == 0) return
        when (op) {
            PendingOp.ADD -> deleteIfPendingOp(destinationId, PendingOp.ADD)
            PendingOp.REMOVE -> deleteIfPendingOp(destinationId, PendingOp.REMOVE)
            PendingOp.NONE -> Unit
        }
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
        val pendingIds = pendingIds()
        deleteSynced()
        upsertAll(
            serverItems
                .filterNot { it.destinationId in pendingIds }
                .map { it.copy(pendingOp = PendingOp.NONE) },
        )
    }

    /**
     * Applies a delta sync (`GET /wishlist?since=`): [saved] entries are upserted and
     * [tombstones] (`saved = false`) delete the local row. Destinations with a pending local
     * intent or a queued mutation are skipped: the local intent is replayed to the server first
     * and wins until then.
     */
    @Transaction
    open suspend fun applyDelta(saved: List<WishlistItemEntity>, tombstones: List<String>) {
        val pendingIds = pendingIds()
        upsertAll(
            saved.filterNot { it.destinationId in pendingIds }.map { server ->
                mergeSnapshot(get(server.destinationId), server).copy(addedAt = server.addedAt, pendingOp = PendingOp.NONE)
            },
        )
        tombstones.filterNot { it in pendingIds }.forEach { deleteIfPendingOp(it, PendingOp.NONE) }
    }

    private suspend fun pendingIds(): Set<String> =
        pending().mapTo(HashSet()) { it.destinationId } +
            pendingMutationTargets().map(WishlistMutations::destinationId)

    private suspend fun ensureMutation(destinationId: String, type: String, newKey: String, now: Instant): PendingMutationEntity {
        val target = WishlistMutations.targetKey(destinationId)
        val existing = mutationFor(target)
        if (existing != null && existing.type == type) return existing
        deleteMutationFor(target)
        val mutation = PendingMutationEntity(
            type = type,
            targetKey = target,
            payloadJson = "{}",
            idempotencyKey = newKey,
            createdAt = now,
            nextAttemptAt = now,
        )
        val id = insertMutation(mutation)
        return mutation.copy(id = id)
    }

    /** Display fields from [incoming], except that an empty name never replaces a known snapshot. */
    private fun mergeSnapshot(existing: WishlistItemEntity?, incoming: WishlistItemEntity): WishlistItemEntity =
        if (existing != null && incoming.name.isEmpty() && existing.name.isNotEmpty()) {
            existing.copy(destinationId = incoming.destinationId)
        } else {
            incoming
        }
}
