package com.rova.core.database

import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.TypeConverters
import androidx.room.migration.Migration
import androidx.sqlite.SQLiteConnection
import androidx.sqlite.execSQL
import com.rova.core.database.dao.CachedDocumentDao
import com.rova.core.database.dao.NotificationDao
import com.rova.core.database.dao.PendingMutationDao
import com.rova.core.database.dao.SyncStateDao
import com.rova.core.database.dao.WishlistDao
import com.rova.core.database.model.CachedDocumentEntity
import com.rova.core.database.model.NotificationEntity
import com.rova.core.database.model.PendingMutationEntity
import com.rova.core.database.model.SyncStateEntity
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
 *
 * Version history: 1 (Lane C-data), 2 (Lane C-impl, ADR-A276): wishlist display columns,
 * per-target `pending_mutations`, notification `payload_json`, `sync_state`.
 */
@Database(
    entities = [
        CachedDocumentEntity::class,
        WishlistItemEntity::class,
        PendingMutationEntity::class,
        NotificationEntity::class,
        SyncStateEntity::class,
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
    abstract fun syncStateDao(): SyncStateDao

    companion object {
        const val VERSION = 2
        const val FILE_NAME = "rova-cache.db"
    }
}

/** Ordered list of every schema migration. */
object RovaCacheMigrations {
    /**
     * 1 → 2:
     * - `wishlist_items`: display columns for offline rendering (category, label, country,
     *   hidden-gem flag, thumbnail, photo author). Existing rows keep their data.
     * - `pending_mutations`: rebuilt with a unique `target_key` (one intent per target). Rows
     *   from version 1 get `legacy/<id>` so they stay unique; version 1 never queued anything.
     * - `notifications`: `payload_json` (contract `data`), `{}` for existing rows.
     * - new `sync_state` table.
     */
    val MIGRATION_1_2: Migration = object : Migration(1, 2) {
        override fun migrate(connection: SQLiteConnection) {
            listOf(
                "ALTER TABLE `wishlist_items` ADD COLUMN `category` TEXT",
                "ALTER TABLE `wishlist_items` ADD COLUMN `category_label` TEXT",
                "ALTER TABLE `wishlist_items` ADD COLUMN `country_code` TEXT",
                "ALTER TABLE `wishlist_items` ADD COLUMN `is_hidden_gem` INTEGER NOT NULL DEFAULT 0",
                "ALTER TABLE `wishlist_items` ADD COLUMN `cover_photo_thumbnail_url` TEXT",
                "ALTER TABLE `wishlist_items` ADD COLUMN `cover_photo_author` TEXT",
                "ALTER TABLE `notifications` ADD COLUMN `payload_json` TEXT NOT NULL DEFAULT '{}'",
                "CREATE TABLE IF NOT EXISTS `pending_mutations_new` (`id` INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL, " +
                    "`type` TEXT NOT NULL, `target_key` TEXT NOT NULL, `payload_json` TEXT NOT NULL, " +
                    "`idempotency_key` TEXT NOT NULL, `created_at` INTEGER NOT NULL, `attempts` INTEGER NOT NULL, " +
                    "`last_error` TEXT, `next_attempt_at` INTEGER NOT NULL)",
                "INSERT INTO `pending_mutations_new` (`id`, `type`, `target_key`, `payload_json`, `idempotency_key`, " +
                    "`created_at`, `attempts`, `last_error`, `next_attempt_at`) " +
                    "SELECT `id`, `type`, 'legacy/' || `id`, `payload_json`, `idempotency_key`, `created_at`, " +
                    "`attempts`, `last_error`, `next_attempt_at` FROM `pending_mutations`",
                "DROP TABLE `pending_mutations`",
                "ALTER TABLE `pending_mutations_new` RENAME TO `pending_mutations`",
                "CREATE UNIQUE INDEX IF NOT EXISTS `index_pending_mutations_idempotency_key` ON `pending_mutations` (`idempotency_key`)",
                "CREATE UNIQUE INDEX IF NOT EXISTS `index_pending_mutations_target_key` ON `pending_mutations` (`target_key`)",
                "CREATE INDEX IF NOT EXISTS `index_pending_mutations_next_attempt_at` ON `pending_mutations` (`next_attempt_at`)",
                "CREATE TABLE IF NOT EXISTS `sync_state` (`name` TEXT NOT NULL, `value` TEXT NOT NULL, " +
                    "`updated_at` INTEGER NOT NULL, PRIMARY KEY(`name`))",
            ).forEach(connection::execSQL)
        }
    }

    val ALL: Array<Migration> = arrayOf(MIGRATION_1_2)
}
