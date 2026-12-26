package com.rova.core.data.presence

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.cache.CacheKeys
import com.rova.core.data.cache.CachedReads
import com.rova.core.datastore.RovaPreferencesDataSource
import com.rova.core.network.auth.AccountBound
import com.rova.core.network.auth.AuthTokenSource
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.dto.LocationAuthorizationDto
import com.rova.core.network.dto.LocationAuthorizationUpdateDto
import com.rova.core.network.dto.MeDto
import com.rova.core.network.http.RovaHeaders
import com.rova.core.network.service.ProfileService
import dagger.Lazy
import dagger.hilt.EntryPoint
import dagger.hilt.InstallIn
import dagger.hilt.android.EntryPointAccessors
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.util.UUID
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton

/** A withdrawal the server has not confirmed. [id] tells two withdrawals of one account apart. */
private data class PendingWithdrawal(val accountId: String, val id: String, val disclosureVersion: String) {
    fun encode(): String = listOf(accountId, id, disclosureVersion).joinToString(SEPARATOR)

    companion object {
        private const val SEPARATOR = "\u001F"

        fun decode(entry: String): PendingWithdrawal? = entry.split(SEPARATOR, limit = 3)
            .takeIf { it.size == 3 }
            ?.let { PendingWithdrawal(it[0], it[1], it[2]) }
    }
}

/**
 * Location withdrawals waiting for the server (`PUT /me/location-authorization`, idempotent).
 * Each is bound to the account that made it: it is sent only with that account's token, and
 * survives app restarts, sign-out and another account's use of the device.
 */
@Singleton
class ConsentWithdrawals @Inject internal constructor(
    private val profile: Lazy<ProfileService>,
    private val preferences: RovaPreferencesDataSource,
    private val tokens: AuthTokenSource,
    private val scheduler: WithdrawalScheduler,
    private val cache: CachedReads,
) {
    /** Orders sends against later grants. [record] does not take it: withdrawing never waits. */
    private val mutex = Mutex()

    internal val pendingForAccount: Flow<Boolean> = preferences.pendingWithdrawals
        .map { entries ->
            val account = accountId()
            account != null && entries.any { PendingWithdrawal.decode(it)?.accountId == account }
        }
        .distinctUntilChanged()

    internal suspend fun accountId(): String? = quietly { tokens.accountId() }

    /** True when the current account, or an account that cannot be identified, has one pending. */
    internal suspend fun isPending(): Boolean {
        val entries = preferences.pendingWithdrawals.first()
        if (entries.isEmpty()) return false
        val account = accountId() ?: return true
        return entries.any { PendingWithdrawal.decode(it)?.accountId == account }
    }

    /** Persists the withdrawal and queues its delivery. False when it could not be recorded. */
    internal suspend fun record(disclosureVersion: String): Boolean {
        val account = accountId() ?: return false
        val entry = PendingWithdrawal(account, UUID.randomUUID().toString(), disclosureVersion).encode()
        quietly {
            preferences.updatePendingWithdrawals { entries -> entries.without(account) + entry }
            scheduler.schedule(replace = true)
        } ?: return false
        return true
    }

    /** Re-queues delivery for the signed-in account, restarting the backoff. */
    internal suspend fun resume() {
        if (accountId() != null && isPending()) scheduler.schedule(replace = true)
    }

    internal suspend fun forget(accountId: String?) {
        if (accountId == null) return
        quietly { preferences.updatePendingWithdrawals { it.without(accountId) } }
    }

    /**
     * An explicit grant by the current account. When the server accepts it, it supersedes the
     * withdrawal that was pending before the request; one recorded meanwhile stays.
     */
    internal suspend fun <T> grant(send: suspend () -> DataResult<T>): DataResult<T> = mutex.withLock {
        val account = accountId()
        val superseded = preferences.pendingWithdrawals.first()
            .filterTo(mutableSetOf()) { PendingWithdrawal.decode(it)?.accountId == account }
        val result = send()
        if (result is DataResult.Success && superseded.isNotEmpty()) {
            quietly { preferences.updatePendingWithdrawals { it - superseded } }
        }
        result
    }

    /**
     * Sends the signed-in account's pending withdrawal. Any 2xx confirms it. Returns null when
     * there is nothing this session may send (signed out, or only other accounts are pending).
     */
    internal suspend fun sync(): DataResult<Unit>? = mutex.withLock {
        val session = quietly { tokens.accountToken() } ?: return null
        val entry = preferences.pendingWithdrawals.first()
            .firstOrNull { PendingWithdrawal.decode(it)?.accountId == session.accountId }
            ?: return null
        val pending = PendingWithdrawal.decode(entry) ?: return null
        var result = send(pending, session.accessToken)
        if (result is DataResult.Failure && result.error == RovaError.SessionExpired) {
            quietly { tokens.refreshAccessToken(session.accessToken) }
            val renewed = quietly { tokens.accountToken() }
            if (renewed != null && renewed.accountId == pending.accountId && renewed.accessToken != session.accessToken) {
                result = send(pending, renewed.accessToken)
            }
        }
        when (result) {
            is DataResult.Failure -> result
            is DataResult.Success -> {
                quietly { updateCachedProfile(pending.accountId, result.data) }
                quietly { preferences.updatePendingWithdrawals { it - entry } }
                DataResult.Success(Unit)
            }
        }
    }

    private suspend fun send(pending: PendingWithdrawal, token: String): DataResult<LocationAuthorizationDto> = safeApiCall({
        profile.get().setLocationAuthorization(
            LocationAuthorizationUpdateDto(false, pending.disclosureVersion),
            RovaHeaders.bearer(token),
            AccountBound,
        )
    }) { it }

    /** So that an offline start after the confirmation does not show the consent as granted. */
    private suspend fun updateCachedProfile(accountId: String, authorization: LocationAuthorizationDto) {
        val key = CacheKeys.of(CacheKeys.PROFILE, "me") ?: return
        val me = cache.getDto(key, MeDto.serializer())?.takeIf { it.id == accountId } ?: return
        cache.put(key, MeDto.serializer(), me.copy(locationAuthorization = authorization))
    }

    private fun Set<String>.without(accountId: String): Set<String> =
        filterTo(mutableSetOf()) { PendingWithdrawal.decode(it)?.accountId != accountId }

    private suspend fun <T> quietly(block: suspend () -> T): T? = try {
        block()
    } catch (cancellation: CancellationException) {
        throw cancellation
    } catch (_: Exception) {
        null
    }
}

internal interface WithdrawalScheduler {
    /** Queues the delivery job; [replace] restarts a job already waiting in backoff. */
    fun schedule(replace: Boolean)
}

/**
 * One unique job that waits for a network. It has its own name and no presence tag, so stopping
 * monitoring never cancels it.
 */
internal class WorkManagerWithdrawalScheduler @Inject constructor(
    @ApplicationContext private val context: Context,
) : WithdrawalScheduler {
    override fun schedule(replace: Boolean) {
        val request = OneTimeWorkRequestBuilder<ConsentWithdrawalWorker>()
            .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
            // Exponential from 30 s; WorkManager caps the delay at five hours.
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, BACKOFF_SECONDS, TimeUnit.SECONDS)
            .build()
        val policy = if (replace) ExistingWorkPolicy.REPLACE else ExistingWorkPolicy.KEEP
        WorkManager.getInstance(context).enqueueUniqueWork(WORK_NAME, policy, request)
    }

    companion object {
        const val WORK_NAME = "rova-consent-withdrawal"
        private const val BACKOFF_SECONDS = 30L
    }
}

/** Retries every failure until the server confirms: a withdrawal is never dropped. */
class ConsentWithdrawalWorker(appContext: Context, params: WorkerParameters) : CoroutineWorker(appContext, params) {

    @EntryPoint
    @InstallIn(SingletonComponent::class)
    interface WithdrawalEntryPoint {
        fun consentWithdrawals(): ConsentWithdrawals
    }

    override suspend fun doWork(): Result {
        val withdrawals =
            EntryPointAccessors.fromApplication(applicationContext, WithdrawalEntryPoint::class.java).consentWithdrawals()
        return if (withdrawals.sync() is DataResult.Failure) Result.retry() else Result.success()
    }
}
