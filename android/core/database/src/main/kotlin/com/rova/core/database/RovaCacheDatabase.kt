package com.rova.core.database

import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.TypeConverters
import androidx.room.migration.Migration
import com.rova.core.database.dao.CachedDocumentDao
import com.rova.core.database.dao.NotificationDao
import com.rova.core.database.dao.PendingMutationDao
import com.rova.core.database.dao.WishlistDao
import com.rova.core.database.model.CachedDocumentEntity
import com.rova.core.database.model.NotificationEntity
import com.rova.core.database.model.PendingMutationEntity
import com.rova.core.database.model.WishlistItemEntity

/**
 * General app cache database (`rova-cache.db`). Excluded from cloud backup and device transfer
 * (app `backup_rules.xml` / `data_extraction_rules.xml`, `database` domain).
 *
 * Privacy rules for every table: no tokens, no device coordinates. When a location-derived
 * result must be cached, it is keyed by the server area ID and name only.
 *
 * Schema changes: bump [VERSION], export the schema (`core/database/schemas`), add a
 * migration to [RovaCacheMigrations.ALL] and cover it in `RovaCacheMigrationTest`.
 * Offline map packages live in their own database in `:core:maps` (ADR-A009).
 */
@Database(
    entities = [
        CachedDocumentEntity::class,
        WishlistItemEntity::class,
        PendingMutationEntity::class,
        NotificationEntity::class,
    ],
    version = RovaCacheDatabase.VERSION,
    exportSchema = true,
)
@TypeConverters(InstantConverters::class)
abstract class RovaCacheDatabase : RoomDatabase() {
    abstract fun cachedDocumentDao(): CachedDocumentDao
    abstract fun wishlistDao(): WishlistDao
    abstract fun pendingMutationDao(): PendingMutationDao
    abstract fun notificationDao(): NotificationDao

    companion object {
        const val VERSION = 1
        const val FILE_NAME = "rova-cache.db"
    }
}

/** Ordered list of every schema migration. Empty while the schema is at version 1. */
object RovaCacheMigrations {
    val ALL: Array<Migration> = emptyArray()
}
