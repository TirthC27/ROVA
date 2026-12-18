package com.rova.core.database

import androidx.room.withTransaction
import javax.inject.Inject

/**
 * Wipes user-scoped local data in `rova-cache.db`. The session layer calls [clearAll] on logout
 * and after account deletion. Offline map packages are separate (`:core:maps`) and are not
 * touched here.
 */
interface CacheDatabaseCleaner {
    /** Deletes cached documents, wishlist rows, queued mutations, notifications and sync state atomically. */
    suspend fun clearAll()
}

internal class RoomCacheDatabaseCleaner @Inject constructor(
    private val database: RovaCacheDatabase,
) : CacheDatabaseCleaner {
    override suspend fun clearAll() {
        database.withTransaction {
            database.cachedDocumentDao().deleteAll()
            database.wishlistDao().deleteAll()
            database.pendingMutationDao().deleteAll()
            database.notificationDao().deleteAll()
            database.syncStateDao().deleteAll()
        }
    }
}
