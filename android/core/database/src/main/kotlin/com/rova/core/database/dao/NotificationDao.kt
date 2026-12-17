package com.rova.core.database.dao

import androidx.room.Dao
import androidx.room.Query
import androidx.room.Transaction
import androidx.room.Upsert
import com.rova.core.database.model.NotificationEntity
import kotlinx.coroutines.flow.Flow
import java.time.Instant

/** Cached notification inbox with offline read receipts. */
@Dao
abstract class NotificationDao {
    @Query("SELECT * FROM notifications ORDER BY created_at DESC, id DESC")
    abstract fun observeAll(): Flow<List<NotificationEntity>>

    /** Newest first; for the offline inbox. */
    @Query("SELECT * FROM notifications ORDER BY created_at DESC, id DESC LIMIT :limit")
    abstract suspend fun latest(limit: Int): List<NotificationEntity>

    @Query("SELECT * FROM notifications WHERE read_at IS NULL ORDER BY created_at DESC, id DESC LIMIT :limit")
    abstract suspend fun latestUnread(limit: Int): List<NotificationEntity>

    /** Unread rows in the local cache. The server's `unread_count` may be higher (unloaded pages). */
    @Query("SELECT COUNT(*) FROM notifications WHERE read_at IS NULL")
    abstract fun observeUnreadCount(): Flow<Int>

    @Query("SELECT * FROM notifications WHERE id = :id")
    abstract suspend fun get(id: String): NotificationEntity?

    @Query("SELECT * FROM notifications WHERE id IN (:ids)")
    abstract suspend fun getAll(ids: List<String>): List<NotificationEntity>

    @Upsert
    protected abstract suspend fun upsertAll(items: List<NotificationEntity>)

    /** Read receipts waiting for `markRead` on the server. */
    @Query("SELECT * FROM notifications WHERE local_read_pending = 1 ORDER BY read_at ASC")
    abstract suspend fun pendingReads(): List<NotificationEntity>

    @Query("SELECT COUNT(*) FROM notifications WHERE local_read_pending = 1")
    abstract suspend fun pendingReadCount(): Int

    /** Marks an unread item as read locally. Returns false if it was missing or already read. */
    @Query(
        "UPDATE notifications SET read_at = :readAt, local_read_pending = 1 " +
            "WHERE id = :id AND read_at IS NULL",
    )
    protected abstract suspend fun markReadLocallyInternal(id: String, readAt: Instant): Int

    suspend fun markReadLocally(id: String, readAt: Instant): Boolean = markReadLocallyInternal(id, readAt) > 0

    @Query("UPDATE notifications SET local_read_pending = 0 WHERE id = :id")
    abstract suspend fun markReadSynced(id: String): Int

    /** After `POST /notifications/read-all` succeeded: every cached item is read and synced. */
    @Query("UPDATE notifications SET read_at = COALESCE(read_at, :readAt), local_read_pending = 0")
    abstract suspend fun markAllReadSynced(readAt: Instant): Int

    @Query("DELETE FROM notifications WHERE created_at < :cutoff AND local_read_pending = 0")
    abstract suspend fun deleteCreatedBefore(cutoff: Instant): Int

    @Query("DELETE FROM notifications")
    abstract suspend fun deleteAll()

    /**
     * Merges a server page. A local read that has not synced yet is kept, so a stale server
     * copy cannot flip the item back to unread. A server read clears the pending flag.
     */
    @Transaction
    open suspend fun mergeFromServer(serverItems: List<NotificationEntity>) {
        if (serverItems.isEmpty()) return
        val local = getAll(serverItems.map { it.id }).associateBy { it.id }
        upsertAll(
            serverItems.map { server ->
                val existing = local[server.id]
                when {
                    existing?.localReadPending == true && server.readAt == null ->
                        server.copy(readAt = existing.readAt, localReadPending = true)
                    else -> server.copy(localReadPending = false)
                }
            },
        )
    }
}
