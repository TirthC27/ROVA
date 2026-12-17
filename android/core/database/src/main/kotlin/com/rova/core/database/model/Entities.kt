package com.rova.core.database.model

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import java.time.Instant

/**
 * A cached API payload, stored as the serialized JSON string the feature lane decoded from the
 * network. Freshness metadata comes from the server (`as_of`, `valid_until`); `fetched_at` is
 * the device time the payload was stored.
 */
@Entity(
    tableName = "cached_documents",
    indices = [Index(value = ["key_prefix"], name = "index_cached_documents_key_prefix")],
)
data class CachedDocumentEntity(
    /** Full key, `<prefix>/<id>` (see `CacheKey`). */
    @PrimaryKey @ColumnInfo(name = "cache_key") val cacheKey: String,
    /** First key segment, indexed so a whole namespace can be invalidated cheaply. */
    @ColumnInfo(name = "key_prefix") val keyPrefix: String,
    @ColumnInfo(name = "payload_json") val payloadJson: String,
    @ColumnInfo(name = "fetched_at") val fetchedAt: Instant,
    @ColumnInfo(name = "as_of") val asOf: Instant?,
    @ColumnInfo(name = "valid_until") val validUntil: Instant?,
)

/** Local sync intent for a wishlist row. */
enum class PendingOp { NONE, ADD, REMOVE }

/**
 * Wishlist row with the snapshot needed to render the list offline. Never stores the
 * destination coordinates or any device location.
 */
@Entity(tableName = "wishlist_items")
data class WishlistItemEntity(
    @PrimaryKey @ColumnInfo(name = "destination_id") val destinationId: String,
    @ColumnInfo(name = "name") val name: String,
    @ColumnInfo(name = "region_name") val regionName: String?,
    @ColumnInfo(name = "cover_photo_url") val coverPhotoUrl: String?,
    @ColumnInfo(name = "cover_photo_attribution") val coverPhotoAttribution: String?,
    @ColumnInfo(name = "cover_photo_license") val coverPhotoLicense: String?,
    @ColumnInfo(name = "cover_photo_alt_text") val coverPhotoAltText: String?,
    @ColumnInfo(name = "added_at") val addedAt: Instant,
    @ColumnInfo(name = "pending_op") val pendingOp: PendingOp,
    @ColumnInfo(name = "updated_at") val updatedAt: Instant,
)

/**
 * Queued mutation for an endpoint whose contract supports idempotent retry. [payloadJson] and
 * [lastError] must never contain tokens, device coordinates or raw response bodies.
 */
@Entity(
    tableName = "pending_mutations",
    indices = [
        Index(value = ["idempotency_key"], name = "index_pending_mutations_idempotency_key", unique = true),
        Index(value = ["next_attempt_at"], name = "index_pending_mutations_next_attempt_at"),
    ],
)
data class PendingMutationEntity(
    @PrimaryKey(autoGenerate = true) @ColumnInfo(name = "id") val id: Long = 0,
    /** Mutation kind, for example `wishlist.add`. Interpreted by the sync worker. */
    @ColumnInfo(name = "type") val type: String,
    @ColumnInfo(name = "payload_json") val payloadJson: String,
    /** Sent as the Idempotency-Key header; unique so the same operation is queued once. */
    @ColumnInfo(name = "idempotency_key") val idempotencyKey: String,
    @ColumnInfo(name = "created_at") val createdAt: Instant,
    @ColumnInfo(name = "attempts") val attempts: Int = 0,
    /** Short error code or HTTP status of the last failed attempt. */
    @ColumnInfo(name = "last_error") val lastError: String? = null,
    @ColumnInfo(name = "next_attempt_at") val nextAttemptAt: Instant,
)

/** Cached notification inbox item. */
@Entity(
    tableName = "notifications",
    indices = [Index(value = ["created_at"], name = "index_notifications_created_at")],
)
data class NotificationEntity(
    @PrimaryKey @ColumnInfo(name = "id") val id: String,
    /** Server notification type, stored verbatim so unknown future types survive. */
    @ColumnInfo(name = "type") val type: String,
    @ColumnInfo(name = "title") val title: String,
    @ColumnInfo(name = "body") val body: String?,
    @ColumnInfo(name = "created_at") val createdAt: Instant,
    @ColumnInfo(name = "read_at") val readAt: Instant?,
    /** Server-supplied deep link; validated against the allowlist before opening. */
    @ColumnInfo(name = "deep_link") val deepLink: String?,
    /** True when the user read it locally and the read receipt has not reached the server. */
    @ColumnInfo(name = "local_read_pending") val localReadPending: Boolean = false,
)
