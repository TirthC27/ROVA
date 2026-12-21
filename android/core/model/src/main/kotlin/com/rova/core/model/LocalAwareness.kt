package com.rova.core.model

import java.time.Instant

/*
 * Local Awareness (ADR-B011): community-contributed, place-scoped tips with votes and flags.
 * Not "Local Experiences", not an official or live feed. The server labels coverage as
 * `community_reports`; the UI must not claim more.
 */

/** Contract categories (`transport`, `expenses`, `food`). [UNKNOWN] covers newer server values. */
enum class LocalAwarenessCategoryCode { TRANSPORT, EXPENSES, FOOD, UNKNOWN }

/** Server-defined category and its display label. The client never invents a taxonomy. */
data class LocalAwarenessCategory(val code: LocalAwarenessCategoryCode, val label: String)

/** Contract vote values: +1 up, -1 down. */
enum class VoteValue(val wire: Int) { UP(1), DOWN(-1) }

data class TipVotes(val up: Int, val down: Int, val myVote: VoteValue?)

/** One community tip (contract `LocalAwarenessItem`). */
data class LocalAwarenessTip(
    val id: EntityId,
    val category: LocalAwarenessCategory,
    val title: String,
    val body: String,
    val locationLabel: String,
    /** Subject location, coarsened by the server to about 110 m. */
    val location: Coordinates,
    val place: PlaceRef?,
    val destinationId: EntityId?,
    /** Always null until photo uploads exist (B-18). */
    val photoUrl: String?,
    /** Contributor's chosen display name; null if not set. */
    val authorDisplayName: String?,
    /** The author's device was near the subject when posting. */
    val locationVerified: Boolean,
    val votes: TipVotes,
    val createdAt: Instant,
    /** Tips expire after 30 days. */
    val validUntil: Instant,
    val isMine: Boolean,
    val stickerId: String? = null,
)

/** Contract `LocalAwarenessFeed`. */
data class LocalAwarenessTipFeed(
    val categories: List<LocalAwarenessCategory>,
    val items: List<LocalAwarenessTip>,
    val nextCursor: String?,
    /** Always `community_reports` in 0.2.0. */
    val coverage: String,
)

/**
 * Draft for `POST /local-awareness`. Needs the `community_sharing` consent and a current device fix
 * within 5 km of [subjectLocation]; the fix is used only for verification and never stored.
 */
data class LocalAwarenessTipDraft(
    val category: LocalAwarenessCategoryCode,
    val title: String,
    val body: String,
    val locationLabel: String,
    val subjectLocation: Coordinates,
    val currentLocation: Coordinates,
    /** Horizontal accuracy in metres; the server accepts (0, 500]. */
    val currentAccuracyMeters: Double,
    val placeId: EntityId? = null,
    val destinationId: EntityId? = null,
    val stickerId: String? = null,
    val photoUploadId: String? = null,
) {
    override fun toString(): String = "LocalAwarenessTipDraft(category=$category, location=<redacted>)"
}

/** Contract `FlagRequest.reason`. */
enum class TipFlagReason { INACCURATE, OUTDATED, OFFENSIVE, SPAM, PERSONAL_INFO, OTHER }
