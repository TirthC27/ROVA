package com.rova.core.data.notifications

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.cache.CacheKeys
import com.rova.core.data.cache.CachedReads
import com.rova.core.data.cache.DataClock
import com.rova.core.data.cache.isServableFromCache
import com.rova.core.data.cache.mapCatching
import com.rova.core.data.cache.mappingFailure
import com.rova.core.data.repository.NotificationRepository
import com.rova.core.data.sync.SyncTriggers
import com.rova.core.database.dao.NotificationDao
import com.rova.core.database.dao.SyncStateDao
import com.rova.core.database.model.NotificationEntity
import com.rova.core.model.AppNotification
import com.rova.core.model.EntityId
import com.rova.core.model.Freshness
import com.rova.core.model.NotificationPreferences
import com.rova.core.model.Page
import com.rova.core.network.RovaJson
import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.call.PageLimits
import com.rova.core.network.call.Timestamps
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.call.safeApiCallNoContent
import com.rova.core.network.dto.NotificationOutDto
import com.rova.core.network.dto.NotificationPrefsDto
import com.rova.core.network.dto.NotificationTypeDto
import com.rova.core.network.mapper.pushToken
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.mapper.toUpdateDto
import com.rova.core.network.service.NotificationsService
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.serialization.builtins.MapSerializer
import kotlinx.serialization.builtins.serializer
import kotlinx.serialization.json.JsonPrimitive
import java.time.Duration
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Notification inbox cached in Room (`notifications`) with offline read receipts (ADR-A277).
 *
 * - [inbox] first replays pending read receipts, then merges the server page into Room. Offline,
 *   the first page is answered from Room (stale, as of the last fetch).
 * - [observeUnreadCount] is the server `unread_count` of the latest inbox response, minus reads
 *   made on this device that the server has not received; before any response it is the local
 *   unread count.
 * - [markRead] records the read locally first; when the request fails transiently it stays queued
 *   and the call succeeds. [markAllRead] needs the network.
 */
@Singleton
internal class CachedNotificationRepository @Inject constructor(
    private val service: NotificationsService,
    private val dao: NotificationDao,
    private val syncState: SyncStateDao,
    private val cache: CachedReads,
    private val triggers: SyncTriggers,
    private val clock: DataClock,
) : NotificationRepository {

    override suspend fun inbox(cursor: String?, unreadOnly: Boolean): DataResult<Page<AppNotification>> {
        replayPendingReads()
        val network = safeApiCall({
            service.listNotifications(unreadOnly = unreadOnly.takeIf { it }, limit = PageLimits.ACCOUNT_MAX, cursor = cursor)
        }) { it }
        return when (network) {
            is DataResult.Success -> {
                val page = network.data
                val entities = mapCatching(page.items) { items -> items.map { it.toEntity() } }.getOrElse { return mappingFailure(it) }
                val now = clock.now()
                dao.mergeFromServer(entities)
                syncState.put(UNREAD_COUNT, (page.unreadCount - dao.pendingReadCount()).coerceAtLeast(0).toString(), now)
                if (cursor == null) {
                    syncState.put(INBOX_FETCHED_AT, Timestamps.format(now), now)
                    dao.deleteCreatedBefore(now.minus(RETENTION))
                }
                val merged = dao.getAll(entities.map { it.id }).associateBy { it.id }
                val items = entities.mapNotNull { merged[it.id] ?: it }.map { it.toDomain() }
                DataResult.Success(Page(items = items, nextCursor = page.nextCursor?.takeIf { it.isNotBlank() }))
            }
            is DataResult.Failure -> offlineInbox(cursor, unreadOnly, network)
        }
    }

    /** The cached first page when the network failed transiently and the inbox was fetched before. */
    private suspend fun offlineInbox(cursor: String?, unreadOnly: Boolean, failure: DataResult.Failure): DataResult<Page<AppNotification>> {
        if (cursor != null || !failure.error.isServableFromCache()) return failure
        val fetchedAt = Timestamps.parseOrNull(syncState.get(INBOX_FETCHED_AT)) ?: return failure
        val rows = if (unreadOnly) dao.latestUnread(OFFLINE_PAGE) else dao.latest(OFFLINE_PAGE)
        return DataResult.Success(
            Page(items = rows.map { it.toDomain() }, nextCursor = null),
            Freshness(asOf = fetchedAt, validUntil = fetchedAt),
        )
    }

    override fun observeUnreadCount(): Flow<Int> =
        combine(syncState.observe(UNREAD_COUNT), dao.observeUnreadCount()) { server, local -> server?.toIntOrNull() ?: local }
            .distinctUntilChanged()

    override suspend fun markRead(id: EntityId): DataResult<Unit> {
        val now = clock.now()
        val markedLocally = dao.markReadLocally(id, now)
        if (markedLocally) adjustUnread { it - 1 }
        val result = safeApiCallNoContent { service.markNotificationRead(id) }
        if (result is DataResult.Success) {
            dao.markReadSynced(id)
            return result
        }
        val error = (result as DataResult.Failure).error
        return when {
            markedLocally && error.isServableFromCache() -> {
                // Queued: the receipt stays pending in Room and is sent by the next sync.
                triggers.requestSync()
                DataResult.Success(Unit)
            }
            error is RovaError.NotFound -> {
                dao.markReadSynced(id)
                result
            }
            else -> result
        }
    }

    override suspend fun markAllRead(): DataResult<Unit> {
        val result = safeApiCallNoContent { service.markAllNotificationsRead() }
        if (result is DataResult.Success) {
            val now = clock.now()
            dao.markAllReadSynced(now)
            syncState.put(UNREAD_COUNT, "0", now)
        }
        return result
    }

    /** Sends queued read receipts. Returns false when a transient failure stopped it. */
    suspend fun replayPendingReads(): Boolean {
        for (pending in dao.pendingReads()) {
            val result = safeApiCallNoContent { service.markNotificationRead(pending.id) }
            if (result is DataResult.Success) {
                dao.markReadSynced(pending.id)
                continue
            }
            val error = (result as DataResult.Failure).error
            when {
                error is RovaError.NotFound -> dao.markReadSynced(pending.id)
                error.isServableFromCache() -> return false
                else -> return true // session or configuration problem: keep the receipts for later
            }
        }
        return true
    }

    override suspend fun preferences(): DataResult<NotificationPreferences> = cache.read(
        key = prefsKey,
        serializer = NotificationPrefsDto.serializer(),
        call = { service.getNotificationPreferences() },
        transform = { it.toDomain() },
    )

    override suspend fun updatePreferences(preferences: NotificationPreferences): DataResult<NotificationPreferences> {
        val result = safeApiCall({ service.updateNotificationPreferences(preferences.toUpdateDto()) }) { it }
        if (result is DataResult.Success) cache.put(prefsKey, NotificationPrefsDto.serializer(), result.data)
        return when (result) {
            is DataResult.Success -> mapCatching(result.data) { it.toDomain() }.fold({ DataResult.Success(it, result.freshness) }, { mappingFailure(it) })
            is DataResult.Failure -> result
        }
    }

    override suspend fun registerPushToken(token: String, provider: String): DataResult<Unit> {
        if (provider != PROVIDER_FCM) return invalid("provider", "Only fcm push tokens can be registered.")
        val body = runCatching { pushToken(token) }.getOrElse { return invalid("token", "Push token has an invalid length.") }
        return safeApiCallNoContent { service.registerPushToken(body) }
    }

    override suspend fun unregisterPushToken(token: String): DataResult<Unit> {
        val body = runCatching { pushToken(token) }.getOrElse { return invalid("token", "Push token has an invalid length.") }
        return safeApiCallNoContent { service.unregisterPushToken(body) }
    }

    private suspend fun adjustUnread(change: (Int) -> Int) {
        val current = syncState.get(UNREAD_COUNT)?.toIntOrNull() ?: return
        syncState.put(UNREAD_COUNT, change(current).coerceAtLeast(0).toString(), clock.now())
    }

    private val prefsKey = checkNotNull(CacheKeys.of(CacheKeys.NOTIFICATION_PREFS, "me"))

    private fun invalid(field: String, message: String) = DataResult.Failure(
        RovaError.Validation(message = message, fieldErrors = mapOf(field to message), code = ApiErrorCodes.VALIDATION_FAILED),
    )

    companion object {
        const val UNREAD_COUNT = "notifications.unread_count"
        const val INBOX_FETCHED_AT = "notifications.fetched_at"
        const val PROVIDER_FCM = "fcm"
        private const val OFFLINE_PAGE = 100
        private val RETENTION: Duration = Duration.ofDays(90)
    }
}

private val payloadSerializer = MapSerializer(String.serializer(), String.serializer())

/** Stores the contract type value verbatim (`unknown` for values this version does not know). */
internal fun NotificationOutDto.toEntity(): NotificationEntity = NotificationEntity(
    id = id,
    type = if (type == NotificationTypeDto.UNKNOWN) UNKNOWN_TYPE else type.wire,
    title = title,
    body = body,
    createdAt = Timestamps.parse(createdAt, "NotificationOut.created_at"),
    readAt = Timestamps.parseOrNull(readAt),
    deepLink = deepLink,
    payloadJson = RovaJson.instance.encodeToString(
        payloadSerializer,
        data.mapNotNull { (key, value) -> (value as? JsonPrimitive)?.let { key to it.content } }.toMap(),
    ),
)

internal fun NotificationEntity.toDomain(): AppNotification = AppNotification(
    id = id,
    type = (NotificationTypeDto.entries.firstOrNull { it.wire == type } ?: NotificationTypeDto.UNKNOWN).toDomain(),
    title = title,
    body = body,
    createdAt = createdAt,
    readAt = readAt,
    deepLink = deepLink,
    payload = runCatching { RovaJson.instance.decodeFromString(payloadSerializer, payloadJson) }.getOrDefault(emptyMap()),
)

private const val UNKNOWN_TYPE = "unknown"
