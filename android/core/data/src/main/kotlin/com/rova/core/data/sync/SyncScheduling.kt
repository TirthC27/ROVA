package com.rova.core.data.sync

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import com.rova.core.common.dispatchers.ApplicationScope
import com.rova.core.common.network.ConnectivityMonitor
import com.rova.core.data.session.AccountState
import com.rova.core.database.cache.CacheStore
import com.rova.core.network.http.IdempotencyKeyInterceptor
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.filter
import kotlinx.coroutines.launch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import javax.inject.Inject
import javax.inject.Singleton

/** New idempotency keys for queued mutations (UUIDs). Tests pass deterministic keys. */
internal fun interface IdempotencyKeys {
    fun newKey(): String

    companion object {
        val Random = IdempotencyKeys { IdempotencyKeyInterceptor.newKey() }
    }
}

/** Schedules the background user-data sync ([UserDataSyncWorker]). */
internal interface SyncScheduler {
    /** Requests a sync as soon as the device is online. A newer request replaces a waiting one. */
    fun requestSync()

    /** Cancels scheduled and running syncs (logout). */
    fun cancel()
}

/**
 * WorkManager scheduling (ADR-A275): unique one-time work with a `CONNECTED` constraint, so a sync
 * queued offline runs when connectivity returns, also after process death. `REPLACE` keeps at
 * most one job; cancelling a running sync is safe because every step is idempotent and
 * compare-and-set.
 */
internal class WorkManagerSyncScheduler @Inject constructor(
    @ApplicationContext private val context: Context,
) : SyncScheduler {
    override fun requestSync() {
        val request = OneTimeWorkRequestBuilder<UserDataSyncWorker>()
            .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, BACKOFF_SECONDS, TimeUnit.SECONDS)
            .build()
        WorkManager.getInstance(context).enqueueUniqueWork(WORK_NAME, ExistingWorkPolicy.REPLACE, request)
    }

    override fun cancel() {
        WorkManager.getInstance(context).cancelUniqueWork(WORK_NAME)
    }

    companion object {
        const val WORK_NAME = "rova-user-data-sync"
        private const val BACKOFF_SECONDS = 30L
    }
}

/**
 * When a sync is requested: once at start-up when signed in, on every offline-to-online
 * transition when signed in, after sign-in ([DataSync.onSignedIn]) and after each local change.
 * [start] is idempotent; it runs from [DataSync.start] and, as a fallback, the first time the
 * wishlist is observed.
 */
@Singleton
internal class SyncTriggers @Inject constructor(
    private val scheduler: SyncScheduler,
    private val account: AccountState,
    private val connectivity: ConnectivityMonitor,
    @ApplicationScope private val scope: CoroutineScope,
    private val cache: CacheStore,
) {
    private val started = AtomicBoolean(false)

    fun start() {
        if (!started.compareAndSet(false, true)) return
        // Once per process: documents past their retention are otherwise removed only when re-read.
        scope.launch {
            try {
                cache.prune()
            } catch (cancellation: CancellationException) {
                throw cancellation
            } catch (_: Exception) {
                // Housekeeping only; the next process start tries again.
            }
        }
        scope.launch {
            if (account.isSignedIn()) scheduler.requestSync()
            connectivity.isOnline
                .distinctUntilChanged()
                .drop(1)
                .filter { online -> online }
                .collect { if (account.isSignedIn()) scheduler.requestSync() }
        }
    }

    fun requestSync() = scheduler.requestSync()

    fun cancel() = scheduler.cancel()
}
