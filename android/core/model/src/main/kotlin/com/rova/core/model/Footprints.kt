package com.rova.core.model

import java.time.Instant

enum class FootprintStatus { PENDING, APPROVED, REJECTED }

/** A footprint the signed-in user left. Points are awarded by the server after approval. */
data class Footprint(
    val id: EntityId,
    val destinationId: EntityId?,
    val destinationName: String,
    val note: String?,
    val photo: Photo?,
    val createdAt: Instant,
    val status: FootprintStatus,
    val pointsAwarded: Int,
    val rejectionReason: String?,
)

/** Public community footprint. Never exposes individual coordinates or private identity. */
data class CommunityFootprint(
    val id: EntityId,
    val destinationId: EntityId?,
    val destinationName: String,
    val regionName: String?,
    val authorDisplayName: String?,
    val note: String?,
    val photo: Photo?,
    val createdAt: Instant,
)

data class CommunityFootprintSummary(
    val recent: List<CommunityFootprint>,
    val totalCount: Int?,
)

/** Draft for creating a footprint. Location is never attached implicitly. */
data class FootprintDraft(
    val destinationId: EntityId?,
    val note: String?,
    val photoUri: String?,
)

/** ROVA Points balance and history as reported by the server. */
data class PointsWallet(
    val balance: Int,
    val footprintPoints: Int,
    val referralPoints: Int,
    val history: List<PointsLedgerEntry>,
)

enum class PointsReason { FOOTPRINT_APPROVED, REFERRAL_VERIFIED, REVERSAL, ADJUSTMENT }

data class PointsLedgerEntry(
    val id: EntityId,
    val reason: PointsReason,
    val points: Int,
    val createdAt: Instant,
    val description: String?,
)
