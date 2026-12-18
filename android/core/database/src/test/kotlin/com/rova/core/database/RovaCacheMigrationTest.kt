package com.rova.core.database

import android.content.Context
import androidx.room.Room
import androidx.room.testing.MigrationTestHelper
import androidx.sqlite.driver.AndroidSQLiteDriver
import androidx.sqlite.execSQL
import androidx.test.core.app.ApplicationProvider
import androidx.test.platform.app.InstrumentationRegistry
import com.rova.core.database.model.PendingOp
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File
import java.time.Instant

/**
 * Migration harness. Schemas are read from `core/database/schemas` (exposed as test assets).
 *
 * The helper uses the [AndroidSQLiteDriver]. The SupportSQLite flavour of [MigrationTestHelper]
 * cannot run on Windows hosts: `SupportSQLiteDriver` compares file names after the last `/` and
 * rejects backslash paths.
 *
 * When the schema moves to version N:
 *  1. add `MIGRATION_(N-1)_N` to [RovaCacheMigrations.ALL];
 *  2. add a test that creates the database at N-1, inserts rows with raw SQL, calls
 *     `helper.runMigrationsAndValidate(N, RovaCacheMigrations.ALL.toList())` and checks the data.
 * [everyVersionMigratesToLatestAndValidates] then covers the whole chain automatically.
 */
@RunWith(RobolectricTestRunner::class)
class RovaCacheMigrationTest {
    private val context: Context = ApplicationProvider.getApplicationContext()
    private val createdFiles = mutableListOf<File>()

    private fun newHelper(name: String): MigrationTestHelper {
        val file = context.getDatabasePath(name)
        file.parentFile?.mkdirs()
        context.deleteDatabase(name)
        createdFiles += file
        return MigrationTestHelper(
            instrumentation = InstrumentationRegistry.getInstrumentation(),
            file = file,
            driver = AndroidSQLiteDriver(),
            databaseClass = RovaCacheDatabase::class,
        )
    }

    @After
    fun tearDown() {
        createdFiles.forEach { context.deleteDatabase(it.name) }
    }

    @Test
    fun schemaVersion1MatchesExportedSchema() {
        val helper = newHelper(TEST_DB)
        helper.createDatabase(1).close()
        // Re-opens at version 1 and validates every table, column and index against 1.json.
        helper.runMigrationsAndValidate(1, emptyList()).close()
    }

    @Test
    fun migration1To2KeepsRowsAndAddsColumns() = runTest {
        val helper = newHelper(TEST_DB)
        val connection = helper.createDatabase(1)
        try {
            connection.execSQL(
                "INSERT INTO wishlist_items (destination_id, name, region_name, cover_photo_url, " +
                    "cover_photo_attribution, cover_photo_license, cover_photo_alt_text, added_at, " +
                    "pending_op, updated_at) VALUES ('d1', 'Cola Beach', 'South Goa', 'https://img/1.jpg', " +
                    "'Photo: A', 'CC BY 4.0', NULL, 1000, 'ADD', 2000)",
            )
            connection.execSQL(
                "INSERT INTO pending_mutations (id, type, payload_json, idempotency_key, created_at, attempts, " +
                    "last_error, next_attempt_at) VALUES (7, 'wishlist.add', '{}', 'k-legacy', 1000, 2, 'HTTP_503', 3000)",
            )
            connection.execSQL(
                "INSERT INTO notifications (id, type, title, body, created_at, read_at, deep_link, local_read_pending) " +
                    "VALUES ('n1', 'crowd_alert', 'Quiet now', 'Body', 1000, NULL, NULL, 0)",
            )
        } finally {
            connection.close()
        }

        helper.runMigrationsAndValidate(2, listOf(RovaCacheMigrations.MIGRATION_1_2)).close()

        val database = Room.databaseBuilder(context, RovaCacheDatabase::class.java, TEST_DB)
            .setDriver(AndroidSQLiteDriver())
            .addMigrations(*RovaCacheMigrations.ALL)
            .build()
        try {
            val item = checkNotNull(database.wishlistDao().get("d1"))
            assertEquals("Cola Beach", item.name)
            assertEquals("https://img/1.jpg", item.coverPhotoUrl)
            assertEquals(PendingOp.ADD, item.pendingOp)
            assertEquals(false, item.isHiddenGem)
            assertEquals(null, item.categoryLabel)

            val mutation = checkNotNull(database.pendingMutationDao().getByIdempotencyKey("k-legacy"))
            assertEquals(7L, mutation.id)
            assertEquals("legacy/7", mutation.targetKey)
            assertEquals(2, mutation.attempts)
            assertEquals("HTTP_503", mutation.lastError)

            assertEquals("{}", checkNotNull(database.notificationDao().get("n1")).payloadJson)
            assertEquals(null, database.syncStateDao().get("wishlist.sync_token"))
        } finally {
            database.close()
        }
    }

    @Test
    fun everyVersionMigratesToLatestAndValidates() {
        for (version in FIRST_VERSION..RovaCacheDatabase.VERSION) {
            val helper = newHelper("$TEST_DB-from-$version")
            helper.createDatabase(version).close()
            helper.runMigrationsAndValidate(RovaCacheDatabase.VERSION, RovaCacheMigrations.ALL.toList()).close()
        }
    }

    @Test
    fun roomOpensDatabaseCreatedFromExportedSchemaAndReadsRows() = runTest {
        val helper = newHelper(TEST_DB)
        val connection = helper.createDatabase(1)
        try {
            connection.execSQL(
                "INSERT INTO wishlist_items (destination_id, name, region_name, cover_photo_url, " +
                    "cover_photo_attribution, cover_photo_license, cover_photo_alt_text, added_at, " +
                    "pending_op, updated_at) VALUES ('d1', 'Cola Beach', 'South Goa', NULL, NULL, NULL, " +
                    "NULL, 1000, 'ADD', 2000)",
            )
            connection.execSQL(
                "INSERT INTO cached_documents (cache_key, key_prefix, payload_json, fetched_at, as_of, " +
                    "valid_until) VALUES ('destination/d1', 'destination', '{}', 3000, NULL, NULL)",
            )
        } finally {
            connection.close()
        }

        // Opening with the real Room database fails if the compiled entities do not match the
        // exported schema identity hash, so this also catches a schema change without a version bump.
        val database = Room.databaseBuilder(context, RovaCacheDatabase::class.java, TEST_DB)
            .setDriver(AndroidSQLiteDriver())
            .addMigrations(*RovaCacheMigrations.ALL)
            .build()
        try {
            val item = checkNotNull(database.wishlistDao().get("d1"))
            assertEquals("Cola Beach", item.name)
            assertEquals(PendingOp.ADD, item.pendingOp)
            assertEquals(Instant.ofEpochMilli(1000), item.addedAt)
            assertEquals(1, database.cachedDocumentDao().count())
        } finally {
            database.close()
        }
    }

    private companion object {
        const val TEST_DB = "rova-cache-migration-test.db"
        const val FIRST_VERSION = 1
    }
}
