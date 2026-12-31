package com.rova.core.data.cleanup

import com.rova.core.data.community.CommunityIndexes
import com.rova.core.data.discovery.DestinationSnapshots
import com.rova.core.data.discovery.DeviceAreaMemo
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.data.sync.SyncTriggers
import com.rova.core.database.CacheDatabaseCleaner
import com.rova.core.maps.OfflineRegionManager
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.first
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Wipes user-scoped local data (ADR-A273). Lane C-session's multibound cleanup hook in
 * `:core:session` calls it; the coordinator wires it at integration:
 *
 * ```kotlin
 * class DataSessionCleanup @Inject constructor(private val data: DataCleanup) : SessionCleanup {
 *     override suspend fun onSignedOut() = data.onSignedOut()
 *     override suspend fun onAccountDeleted() = data.onAccountDeleted()
 * }
 * // @Binds @IntoSet abstract fun bind(impl: DataSessionCleanup): SessionCleanup
 * ```
 *
 * Every step runs even when an earlier one fails; the first failure is rethrown at the end.
 */
@Singleton
class DataCleanup @Inject internal constructor(
    private val database: CacheDatabaseCleaner,
    private val preferences: UserPreferencesRepository,
    private val offlineRegions: OfflineRegionManager,
    private val triggers: SyncTriggers,
    private val snapshots: DestinationSnapshots,
    private val community: CommunityIndexes,
    private val deviceAreaMemo: DeviceAreaMemo,
) {
    /**
     * Logout: cancels the background sync and deletes every cached document, the wishlist, queued
     * mutations, notifications, sync state and in-memory indexes (including the device-area explore
     * memo). Preferences (theme, appearance, onboarding progress) and offline map packages are kept:
     * they belong to the device user.
     */
    suspend fun onSignedOut() {
        runAll(
            { triggers.cancel() },
            { database.clearAll() },
            { snapshots.clear() },
            { community.clear() },
            { deviceAreaMemo.clear() },
        )
    }

    /**
     * Account deletion: everything [onSignedOut] removes, plus the local preferences and every
     * offline map package (deleted through [OfflineRegionManager.delete], which also stops
     * running downloads).
     */
    suspend fun onAccountDeleted() {
        runAll(
            { onSignedOut() },
            { preferences.clearAll() },
            {
                offlineRegions.observePackages().first().map { it.regionId }.distinct().forEach { offlineRegions.delete(it) }
            },
        )
    }

    private suspend fun runAll(vararg steps: suspend () -> Unit) {
        var firstFailure: Exception? = null
        for (step in steps) {
            try {
                step()
            } catch (cancellation: CancellationException) {
                throw cancellation
            } catch (e: Exception) {
                if (firstFailure == null) firstFailure = e
            }
        }
        firstFailure?.let { throw it }
    }
}
