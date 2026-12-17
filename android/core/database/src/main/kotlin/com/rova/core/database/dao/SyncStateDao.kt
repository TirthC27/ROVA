package com.rova.core.database.dao

import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import com.rova.core.database.model.SyncStateEntity
import kotlinx.coroutines.flow.Flow
import java.time.Instant

/** Key-value sync state (`sync_state`). Names are fixed constants of the data layer. */
@Dao
abstract class SyncStateDao {
    @Query("SELECT value FROM sync_state WHERE name = :name")
    abstract suspend fun get(name: String): String?

    @Query("SELECT value FROM sync_state WHERE name = :name")
    abstract fun observe(name: String): Flow<String?>

    @Upsert
    protected abstract suspend fun upsert(entity: SyncStateEntity)

    suspend fun put(name: String, value: String, now: Instant) = upsert(SyncStateEntity(name, value, now))

    @Query("DELETE FROM sync_state WHERE name = :name")
    abstract suspend fun delete(name: String): Int

    @Query("DELETE FROM sync_state")
    abstract suspend fun deleteAll()
}
