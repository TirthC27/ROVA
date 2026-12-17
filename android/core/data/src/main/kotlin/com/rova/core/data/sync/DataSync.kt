package com.rova.core.data.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.notifications.CachedNotificationRepository
import com.rova.core.data.session.AccountState
import com.rova.core.data.wishlist.OfflineFirstWishlistRepository
import dagger.hilt.EntryPoint
import dagger.hilt.InstallIn
import dagger.hilt.android.EntryPointAccessors
import dagger.hilt.components.SingletonComponent
import javax.inject.Inject
import javax.inject.Singleton

/** Result of one [DataSync.syncNow]. */
enum class SyncOutcome {
    /** Queued changes were sent and server changes applied. */
    SYNCED,

    /** No session: nothing was sent. */
    NOT_SIGNED_IN,

    /** A transient failure (offline, 5xx, rate limit): try again later. */
    RETRY_LATER,

    /** A failure retrying will not fix (for example the API is not configured). */
    FAILED,
}

/**
 * Public entry points of the user-data sync (ADR-A275): queued wishlist mutations and their
 * `since` delta, plus queued notification read receipts.
 *
 * Integration (coordinator / Lane A):
 * - call [start] once from `RovaApplication.onCreate()`: it requests a sync now when signed in
 *   and on every offline-to-online transition;
 * - call [onSignedIn] after a successful sign-in (session hook).
 * Local wishlist changes request a sync themselves. Logout cancels it through `DataCleanup`.
 */
@Singleton
class DataSync @Inject internal constructor(
    private val wishlist: OfflineFirstWishlistRepository,
    private val notifications: CachedNotificationRepository,
    private val account: AccountState,
    private val triggers: SyncTriggers,
) {
    fun start() = triggers.start()

    fun onSignedIn() = triggers.requestSync()

    /** Runs one sync in the calling coroutine. [UserDataSyncWorker] uses it. */
    suspend fun syncNow(): SyncOutcome {
        if (!account.isSignedIn()) return SyncOutcome.NOT_SIGNED_IN
        val wishlistResult = wishlist.sync()
        val readsSent = notifications.replayPendingReads()
        return when (wishlistResult) {
            is DataResult.Success -> if (readsSent) SyncOutcome.SYNCED else SyncOutcome.RETRY_LATER
            is DataResult.Failure -> when (wishlistResult.error) {
                RovaError.Offline, is RovaError.RateLimited, is RovaError.Server, is RovaError.Unknown -> SyncOutcome.RETRY_LATER
                RovaError.SessionExpired -> SyncOutcome.NOT_SIGNED_IN
                else -> SyncOutcome.FAILED
            }
        }
    }
}

/**
 * Background sync job, scheduled by [WorkManagerSyncScheduler] with a network constraint. Built
 * by WorkManager's default factory; dependencies come from a Hilt entry point (as in
 * `:core:maps`). Tests pass [injected] directly.
 */
class UserDataSyncWorker internal constructor(
    appContext: Context,
    params: WorkerParameters,
    private val injected: DataSync?,
) : CoroutineWorker(appContext, params) {

    constructor(appContext: Context, params: WorkerParameters) : this(appContext, params, null)

    @EntryPoint
    @InstallIn(SingletonComponent::class)
    interface SyncEntryPoint {
        fun dataSync(): DataSync
    }

    override suspend fun doWork(): Result {
        val sync = injected ?: EntryPointAccessors.fromApplication(applicationContext, SyncEntryPoint::class.java).dataSync()
        return when (sync.syncNow()) {
            SyncOutcome.SYNCED, SyncOutcome.NOT_SIGNED_IN, SyncOutcome.FAILED -> Result.success()
            SyncOutcome.RETRY_LATER -> if (runAttemptCount + 1 < MAX_ATTEMPTS) Result.retry() else Result.success()
        }
    }

    companion object {
        const val MAX_ATTEMPTS = 8
    }
}
