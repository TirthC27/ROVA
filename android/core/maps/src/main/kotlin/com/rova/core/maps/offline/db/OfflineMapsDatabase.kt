package com.rova.core.maps.offline.db

import androidx.room.ColumnInfo
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.Transaction
import androidx.room.Update
import com.rova.core.model.OfflinePackageState
import kotlinx.coroutines.flow.Flow

/**
 * One offline package version of a region. A region can have two rows while an update downloads:
 * the INSTALLED (or UPDATE_AVAILABLE) one keeps rendering until the new one is installed.
 * No user data and no coordinates beyond the region's public bounds.
 */
@Entity(
    tableName = "offline_packages",
    indices = [Index(value = ["region_id", "version"], unique = true), Index("region_id")],
)
data class OfflinePackageEntity(
    /** `<regionId>@<version>`; also the WorkManager input. */
    @androidx.room.PrimaryKey @ColumnInfo(name = "key") val key: String,
    @ColumnInfo(name = "region_id") val regionId: String,
    @ColumnInfo(name = "region_name") val regionName: String,
    @ColumnInfo(name = "version") val version: String,
    @ColumnInfo(name = "package_id") val packageId: String,
    @ColumnInfo(name = "format") val format: String,
    @ColumnInfo(name = "tile_type") val tileType: String,
    @ColumnInfo(name = "min_zoom") val minZoom: Int,
    @ColumnInfo(name = "max_zoom") val maxZoom: Int,
    @ColumnInfo(name = "state") val state: OfflinePackageState,
    @ColumnInfo(name = "bytes_downloaded") val bytesDownloaded: Long,
    @ColumnInfo(name = "total_bytes") val totalBytes: Long,
    /** SHA-256 of the tiles archive (the package's identity). */
    @ColumnInfo(name = "sha256") val sha256: String,
    @ColumnInfo(name = "attribution") val attribution: String,
    @ColumnInfo(name = "license_name") val licenseName: String,
    @ColumnInfo(name = "license_url") val licenseUrl: String?,
    @ColumnInfo(name = "bounds_south") val boundsSouth: Double?,
    @ColumnInfo(name = "bounds_west") val boundsWest: Double?,
    @ColumnInfo(name = "bounds_north") val boundsNorth: Double?,
    @ColumnInfo(name = "bounds_east") val boundsEast: Double?,
    /** Absolute install directory once INSTALLED, else null. */
    @ColumnInfo(name = "local_path") val localPath: String?,
    @ColumnInfo(name = "installed_at") val installedAtMillis: Long?,
    @ColumnInfo(name = "failure_reason") val failureReason: String?,
    /** Newer version advertised by the server for an installed package. */
    @ColumnInfo(name = "latest_version") val latestVersion: String?,
    @ColumnInfo(name = "created_at") val createdAtMillis: Long,
    @ColumnInfo(name = "updated_at") val updatedAtMillis: Long,
)

/** One file of a package. Progress here is the length of the verified-so-far partial file. */
@Entity(
    tableName = "offline_assets",
    primaryKeys = ["package_key", "install_path"],
    foreignKeys = [
        ForeignKey(
            entity = OfflinePackageEntity::class,
            parentColumns = ["key"],
            childColumns = ["package_key"],
            onDelete = ForeignKey.CASCADE,
        ),
    ],
)
data class OfflineAssetEntity(
    @ColumnInfo(name = "package_key") val packageKey: String,
    /** Relative path inside the package directory (validated, no traversal). */
    @ColumnInfo(name = "install_path") val installPath: String,
    @ColumnInfo(name = "role") val role: String,
    @ColumnInfo(name = "url") val url: String,
    @ColumnInfo(name = "url_expires_at") val urlExpiresAtMillis: Long?,
    @ColumnInfo(name = "size_bytes") val sizeBytes: Long,
    @ColumnInfo(name = "sha256") val sha256: String,
    @ColumnInfo(name = "content_type") val contentType: String,
    @ColumnInfo(name = "bytes_downloaded") val bytesDownloaded: Long,
    @ColumnInfo(name = "verified") val verified: Boolean,
)

@Dao
interface OfflinePackageDao {
    @Query("SELECT * FROM offline_packages ORDER BY region_name, created_at")
    fun observeAll(): Flow<List<OfflinePackageEntity>>

    @Query("SELECT * FROM offline_packages WHERE region_id = :regionId ORDER BY created_at")
    fun observeRegion(regionId: String): Flow<List<OfflinePackageEntity>>

    @Query("SELECT * FROM offline_packages WHERE region_id = :regionId ORDER BY created_at")
    suspend fun forRegion(regionId: String): List<OfflinePackageEntity>

    @Query("SELECT * FROM offline_packages WHERE `key` = :key")
    suspend fun get(key: String): OfflinePackageEntity?

    @Query("SELECT * FROM offline_packages WHERE state IN (:states)")
    suspend fun inStates(states: List<OfflinePackageState>): List<OfflinePackageEntity>

    @Query("SELECT * FROM offline_packages")
    suspend fun all(): List<OfflinePackageEntity>

    @Query("SELECT * FROM offline_assets WHERE package_key = :key ORDER BY install_path")
    suspend fun assets(key: String): List<OfflineAssetEntity>

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertPackage(entity: OfflinePackageEntity)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertAssets(assets: List<OfflineAssetEntity>)

    @Update
    suspend fun updateAsset(asset: OfflineAssetEntity)

    @Transaction
    suspend fun insertPackageWithAssets(entity: OfflinePackageEntity, assets: List<OfflineAssetEntity>) {
        insertPackage(entity)
        upsertAssets(assets)
    }

    @Query(
        "UPDATE offline_packages SET state = :state, failure_reason = :reason, updated_at = :now WHERE `key` = :key",
    )
    suspend fun setState(key: String, state: OfflinePackageState, reason: String?, now: Long): Int

    /** Moves a package to [to] only if it is currently in one of [from]; returns rows changed. */
    @Query(
        "UPDATE offline_packages SET state = :to, failure_reason = :reason, updated_at = :now " +
            "WHERE `key` = :key AND state IN (:from)",
    )
    suspend fun transition(key: String, from: List<OfflinePackageState>, to: OfflinePackageState, reason: String?, now: Long): Int

    @Query("UPDATE offline_packages SET bytes_downloaded = :bytes, updated_at = :now WHERE `key` = :key")
    suspend fun setProgress(key: String, bytes: Long, now: Long)

    @Query(
        "UPDATE offline_packages SET state = 'INSTALLED', local_path = :path, installed_at = :now, " +
            "bytes_downloaded = total_bytes, failure_reason = NULL, updated_at = :now WHERE `key` = :key",
    )
    suspend fun markInstalled(key: String, path: String, now: Long)

    @Query(
        "UPDATE offline_packages SET state = 'UPDATE_AVAILABLE', latest_version = :latest, updated_at = :now " +
            "WHERE `key` = :key AND state = 'INSTALLED'",
    )
    suspend fun markUpdateAvailable(key: String, latest: String, now: Long)

    @Query("UPDATE offline_assets SET url = :url, url_expires_at = :expiresAt WHERE package_key = :key AND sha256 = :sha256")
    suspend fun refreshAssetUrl(key: String, sha256: String, url: String, expiresAt: Long?): Int

    @Query("DELETE FROM offline_packages WHERE `key` = :key")
    suspend fun delete(key: String)
}

@Database(
    entities = [OfflinePackageEntity::class, OfflineAssetEntity::class],
    version = 1,
    exportSchema = true,
)
abstract class OfflineMapsDatabase : RoomDatabase() {
    abstract fun packages(): OfflinePackageDao

    companion object {
        const val NAME = "offline-maps.db"
    }
}
