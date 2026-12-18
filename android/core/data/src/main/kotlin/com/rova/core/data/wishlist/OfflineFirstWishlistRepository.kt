package com.rova.core.data.wishlist

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.cache.DataClock
import com.rova.core.data.discovery.DestinationSnapshots
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.data.session.AccountState
import com.rova.core.data.sync.IdempotencyKeys
import com.rova.core.data.sync.SyncTriggers
import com.rova.core.database.dao.PendingMutationDao
import com.rova.core.database.dao.SyncStateDao
import com.rova.core.database.dao.WishlistDao
import com.rova.core.database.dao.WishlistMutations
import com.rova.core.database.model.PendingMutationEntity
import com.rova.core.database.model.PendingOp
import com.rova.core.database.model.WishlistItemEntity
import com.rova.core.model.CrowdCondition
import com.rova.core.model.DestinationSummary
import com.rova.core.model.EntityId
import com.rova.core.model.Photo
import com.rova.core.model.WishlistItem
import com.rova.core.network.call.PageLimits
import com.rova.core.network.call.Timestamps
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.call.safeApiCallNoContent
import com.rova.core.network.dto.DestinationSummaryDto
import com.rova.core.network.dto.WishlistEntryDto
import com.rova.core.network.dto.WishlistPageDto
import com.rova.core.network.mapper.CROWD_REASON_NOT_PROVIDED
import com.rova.core.network.service.WishlistService
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.time.Duration
import java.time.Instant
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Offline-first wishlist (ADR-A274).
 *
 * - [observeWishlist] and [observeIsWishlisted] read `wishlist_items` only.
 * - [add] and [remove] change Room at once and queue one `pending_mutations` row per destination
 *   (`wishlist.save` / `wishlist.remove` plus an idempotency key), then ask for a background sync.
 *   They need a session: signed out they fail with `SessionExpired` and record nothing.
 * - [sync] replays the queue (`PUT` / `DELETE /wishlist/{id}`), then pulls changes with
 *   `GET /wishlist?since=<sync_token>` and applies tombstones. Without a token it pulls the full
 *   list. A replay that fails keeps the row and its key, so the next attempt is the same mutation.
 *
 * Contract 0.2.0 declares no `Idempotency-Key` on the wishlist operations (ADR-A207): the key
 * identifies the queued intent locally and is not sent. `PUT` and `DELETE` are idempotent.
 */
@Singleton
internal class OfflineFirstWishlistRepository @Inject constructor(
    private val service: WishlistService,
    private val wishlistDao: WishlistDao,
    private val mutationDao: PendingMutationDao,
    private val syncState: SyncStateDao,
    private val account: AccountState,
    private val snapshots: DestinationSnapshots,
    private val triggers: SyncTriggers,
    private val keys: IdempotencyKeys,
    private val clock: DataClock,
) : WishlistRepository {
    private val syncMutex = Mutex()

    override fun observeWishlist(): Flow<List<WishlistItem>> = wishlistDao.observeVisible()
        .map { rows -> rows.map { it.toWishlistItem() } }
        .distinctUntilChanged()
        .onStart { triggers.start() }

    override fun observeIsWishlisted(destinationId: EntityId): Flow<Boolean> =
        wishlistDao.observeIsWishlisted(destinationId).distinctUntilChanged()

    override suspend fun add(destinationId: EntityId): DataResult<Unit> {
        if (!account.isSignedIn()) return DataResult.Failure(RovaError.SessionExpired)
        val now = clock.now()
        // Without any loaded copy of the destination the row has an empty name until the
        // server's reply to the PUT fills in the snapshot; nothing is invented.
        val snapshot = snapshots.find(destinationId)?.toWishlistEntity(addedAt = now, now = now)
            ?: emptySnapshot(destinationId, now, now)
        wishlistDao.recordAdd(snapshot, now, keys.newKey())
        triggers.requestSync()
        return DataResult.Success(Unit)
    }

    override suspend fun remove(destinationId: EntityId): DataResult<Unit> {
        if (!account.isSignedIn()) return DataResult.Failure(RovaError.SessionExpired)
        wishlistDao.recordRemove(destinationId, clock.now(), keys.newKey())
        triggers.requestSync()
        return DataResult.Success(Unit)
    }

    override suspend fun sync(): DataResult<Unit> = syncMutex.withLock {
        if (!account.isSignedIn()) return@withLock DataResult.Failure(RovaError.SessionExpired)
        replayQueue()?.let { return@withLock it }
        pullChanges()
    }

    /** True while a local change waits for the server. */
    suspend fun hasPendingChanges(): Boolean =
        mutationDao.peekDueForTargets(WishlistMutations.TARGET_PREFIX, farFuture(), limit = 1).isNotEmpty()

    /** Replays every queued mutation, oldest first. Returns the failure that stopped it, or null. */
    private suspend fun replayQueue(): DataResult.Failure? {
        repeat(MAX_REPLAY_ROUNDS) {
            val batch = mutationDao.peekDueForTargets(WishlistMutations.TARGET_PREFIX, farFuture(), REPLAY_BATCH)
            if (batch.isEmpty()) return null
            for (mutation in batch) {
                replay(mutation)?.let { return it }
            }
        }
        return null
    }

    private suspend fun replay(mutation: PendingMutationEntity): DataResult.Failure? {
        val destinationId = WishlistMutations.destinationId(mutation.targetKey)
        return when (mutation.type) {
            WishlistMutations.TYPE_SAVE -> when (val result = safeApiCall({ service.saveToWishlist(destinationId) }) { it }) {
                is DataResult.Success -> {
                    wishlistDao.onReplaySucceeded(destinationId, PendingOp.ADD, mutation.idempotencyKey, result.data.toSnapshotOrNull())
                    null
                }
                is DataResult.Failure -> onReplayFailure(mutation, destinationId, PendingOp.ADD, result)
            }
            WishlistMutations.TYPE_REMOVE -> when (val result = safeApiCallNoContent { service.removeFromWishlist(destinationId) }) {
                is DataResult.Success -> {
                    wishlistDao.onReplaySucceeded(destinationId, PendingOp.REMOVE, mutation.idempotencyKey)
                    null
                }
                is DataResult.Failure ->
                    if (result.error is RovaError.NotFound) {
                        // Already gone on the server: the intent is satisfied.
                        wishlistDao.onReplaySucceeded(destinationId, PendingOp.REMOVE, mutation.idempotencyKey)
                        null
                    } else {
                        onReplayFailure(mutation, destinationId, PendingOp.REMOVE, result)
                    }
            }
            else -> {
                // A row this version does not understand (for example `legacy/<id>`): drop it.
                mutationDao.delete(mutation.id)
                null
            }
        }
    }

    /**
     * Permanent refusals (404 unknown destination, 400/409/422) drop the intent. Anything else
     * keeps the row and its key for the next sync and stops this one.
     */
    private suspend fun onReplayFailure(
        mutation: PendingMutationEntity,
        destinationId: String,
        op: PendingOp,
        failure: DataResult.Failure,
    ): DataResult.Failure? {
        val error = failure.error
        val permanent = error is RovaError.NotFound || error is RovaError.Validation
        // A request the server keeps refusing for another reason (undecodable reply, 403) must not
        // block the queue forever; the next pull restores the server's state of the item.
        val givenUp = (error is RovaError.Unknown || error is RovaError.Forbidden) && mutation.attempts + 1 >= MAX_ATTEMPTS
        if (permanent || givenUp) {
            wishlistDao.onReplayRejected(destinationId, op, mutation.idempotencyKey)
            return null
        }
        mutationDao.markAttempted(mutation.id, error.shortCode(), clock.now())
        return failure
    }

    /** `GET /wishlist?since=` delta (or the full list without a token), every page, then applied at once. */
    private suspend fun pullChanges(): DataResult<Unit> {
        val since = syncState.get(SYNC_TOKEN)
        val pages = when (val result = fetchAll(since)) {
            is DataResult.Success -> result.data
            is DataResult.Failure -> {
                if (since == null || result.error !is RovaError.Validation) return result
                // The server no longer accepts the token: start over with a full sync.
                syncState.delete(SYNC_TOKEN)
                when (val full = fetchAll(null)) {
                    is DataResult.Success -> return apply(full.data, fullSync = true)
                    is DataResult.Failure -> return full
                }
            }
        }
        return apply(pages, fullSync = since == null)
    }

    private suspend fun apply(pages: List<WishlistPageDto>, fullSync: Boolean): DataResult<Unit> {
        val entries = pages.flatMap { it.items }
        val now = clock.now()
        val saved = entries.filter { it.saved }.map { entry ->
            val addedAt = Timestamps.parseOrNull(entry.updatedAt) ?: now
            // The contract sends the destination with every save; if it is missing, keep whatever
            // snapshot this device has (an empty name otherwise) rather than dropping the save.
            (entry.destination ?: snapshots.find(entry.destinationId))?.toWishlistEntity(addedAt, now)
                ?: wishlistDao.get(entry.destinationId)?.copy(addedAt = addedAt, pendingOp = PendingOp.NONE, updatedAt = now)
                ?: emptySnapshot(entry.destinationId, addedAt, now).copy(pendingOp = PendingOp.NONE)
        }
        val tombstones = entries.filterNot { it.saved }.map { it.destinationId }
        if (fullSync) wishlistDao.replaceSynced(saved) else wishlistDao.applyDelta(saved, tombstones)
        pages.lastOrNull()?.syncToken?.takeIf { it.isNotBlank() }?.let { syncState.put(SYNC_TOKEN, it, now) }
        return DataResult.Success(Unit)
    }

    private suspend fun fetchAll(since: String?): DataResult<List<WishlistPageDto>> {
        val pages = mutableListOf<WishlistPageDto>()
        val seen = HashSet<String>()
        var cursor: String? = null
        repeat(MAX_PAGES) {
            when (val page = safeApiCall({ service.getWishlist(since = since, limit = PageLimits.ACCOUNT_MAX, cursor = cursor) }) { it }) {
                is DataResult.Failure -> return page
                is DataResult.Success -> {
                    pages += page.data
                    val next = page.data.nextCursor?.takeIf { it.isNotBlank() }
                    if (next == null || !seen.add(next)) return DataResult.Success(pages)
                    cursor = next
                }
            }
        }
        return DataResult.Success(pages)
    }

    private fun WishlistEntryDto.toSnapshotOrNull(): WishlistItemEntity? {
        val now = clock.now()
        return destination?.toWishlistEntity(addedAt = Timestamps.parseOrNull(updatedAt) ?: now, now = now)
    }

    private fun farFuture(): Instant = clock.now().plus(Duration.ofDays(3650))

    companion object {
        /** `sync_state` name of the last `WishlistPage.sync_token`. */
        const val SYNC_TOKEN = "wishlist.sync_token"
        private const val REPLAY_BATCH = 20
        private const val MAX_REPLAY_ROUNDS = 10
        private const val MAX_PAGES = 50
        private const val MAX_ATTEMPTS = 10
    }
}

internal fun emptySnapshot(destinationId: EntityId, addedAt: Instant, now: Instant): WishlistItemEntity = WishlistItemEntity(
    destinationId = destinationId,
    name = "",
    regionName = null,
    coverPhotoUrl = null,
    coverPhotoAttribution = null,
    coverPhotoLicense = null,
    coverPhotoAltText = null,
    addedAt = addedAt,
    pendingOp = PendingOp.ADD,
    updatedAt = now,
)

/** Display snapshot for a wishlist row. Coordinates and device distances are never stored. */
internal fun DestinationSummaryDto.toWishlistEntity(addedAt: Instant, now: Instant): WishlistItemEntity = WishlistItemEntity(
    destinationId = id,
    name = name,
    regionName = place?.name,
    coverPhotoUrl = primaryPhoto?.url,
    coverPhotoAttribution = primaryPhoto?.attribution?.text,
    coverPhotoLicense = primaryPhoto?.attribution?.licenseName,
    coverPhotoAltText = null,
    addedAt = addedAt,
    pendingOp = PendingOp.NONE,
    updatedAt = now,
    category = category,
    categoryLabel = categoryLabel,
    countryCode = countryCode,
    isHiddenGem = isHiddenGem,
    coverPhotoThumbnailUrl = primaryPhoto?.thumbnailUrl,
    coverPhotoAuthor = primaryPhoto?.author,
)

/**
 * A row as a list item. Crowd data is live and not stored with the row, so it is unavailable
 * (never low); the screen loads current conditions separately.
 */
internal fun WishlistItemEntity.toWishlistItem(): WishlistItem = WishlistItem(
    destination = DestinationSummary(
        id = destinationId,
        name = name,
        regionName = regionName,
        location = null,
        coverPhoto = coverPhotoUrl?.let { url ->
            Photo(
                url = url,
                width = null,
                height = null,
                attribution = coverPhotoAttribution,
                license = coverPhotoLicense,
                altText = coverPhotoAltText,
                thumbnailUrl = coverPhotoThumbnailUrl,
                author = coverPhotoAuthor,
            )
        },
        crowd = CrowdCondition.unavailable(destinationId = destinationId, reason = CROWD_REASON_NOT_PROVIDED),
        distanceMeters = null,
        travelMinutes = null,
        category = category,
        categoryLabel = categoryLabel,
        countryCode = countryCode,
        isHiddenGem = isHiddenGem,
    ),
    addedAt = addedAt,
    pendingSync = pendingOp != PendingOp.NONE,
)

/** Short, log-safe description of a failure for `pending_mutations.last_error`. */
internal fun RovaError.shortCode(): String = when (this) {
    RovaError.Offline -> "offline"
    RovaError.SessionExpired -> "session_expired"
    RovaError.NotFound -> "not_found"
    is RovaError.Forbidden -> code ?: "forbidden"
    is RovaError.Validation -> code ?: "validation"
    is RovaError.RateLimited -> "rate_limited"
    is RovaError.Server -> "http_$httpStatus"
    is RovaError.NotConfigured -> "not_configured"
    is RovaError.Unknown -> "unknown"
}
