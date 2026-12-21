package com.rova.core.network.mapper

import com.rova.core.model.LocalAwarenessCategory
import com.rova.core.model.LocalAwarenessCategoryCode
import com.rova.core.model.LocalAwarenessTip
import com.rova.core.model.LocalAwarenessTipDraft
import com.rova.core.model.LocalAwarenessTipFeed
import com.rova.core.model.TipFlagReason
import com.rova.core.model.TipVotes
import com.rova.core.model.VoteValue
import com.rova.core.network.call.Timestamps
import com.rova.core.network.dto.FlagReasonDto
import com.rova.core.network.dto.FlagRequestDto
import com.rova.core.network.dto.LocalAwarenessCategoryDto
import com.rova.core.network.dto.LocalAwarenessCategoryItemDto
import com.rova.core.network.dto.LocalAwarenessCreateDto
import com.rova.core.network.dto.LocalAwarenessFeedDto
import com.rova.core.network.dto.LocalAwarenessItemDto
import com.rova.core.network.dto.LocalAwarenessVotesDto
import com.rova.core.network.dto.VoteRequestDto

fun LocalAwarenessCategoryDto.toDomain(): LocalAwarenessCategoryCode = when (this) {
    LocalAwarenessCategoryDto.TRANSPORT -> LocalAwarenessCategoryCode.TRANSPORT
    LocalAwarenessCategoryDto.EXPENSES -> LocalAwarenessCategoryCode.EXPENSES
    LocalAwarenessCategoryDto.FOOD -> LocalAwarenessCategoryCode.FOOD
    LocalAwarenessCategoryDto.UNKNOWN -> LocalAwarenessCategoryCode.UNKNOWN
}

/** Null for UNKNOWN: an unknown category cannot be sent. */
fun LocalAwarenessCategoryCode.toDtoOrNull(): LocalAwarenessCategoryDto? = when (this) {
    LocalAwarenessCategoryCode.TRANSPORT -> LocalAwarenessCategoryDto.TRANSPORT
    LocalAwarenessCategoryCode.EXPENSES -> LocalAwarenessCategoryDto.EXPENSES
    LocalAwarenessCategoryCode.FOOD -> LocalAwarenessCategoryDto.FOOD
    LocalAwarenessCategoryCode.UNKNOWN -> null
}

/** `category` query values for a filter; an empty set means all categories (parameter omitted). */
fun Set<LocalAwarenessCategoryCode>.toCategoryQuery(): List<String>? =
    mapNotNull { it.toDtoOrNull()?.wire }.sorted().takeIf { it.isNotEmpty() }

fun VoteValue.toDto(): VoteRequestDto = VoteRequestDto(value = wire)

fun LocalAwarenessVotesDto.toDomain(): TipVotes = TipVotes(
    up = up,
    down = down,
    myVote = VoteValue.entries.firstOrNull { it.wire == myVote },
)

private fun LocalAwarenessCategoryItemDto.toDomain(): LocalAwarenessCategory =
    LocalAwarenessCategory(code = code.toDomain(), label = label)

/** Tips with an unknown category or invalid coordinates are dropped (null). */
fun LocalAwarenessItemDto.toDomainOrNull(): LocalAwarenessTip? {
    val code = category.toDomain().takeIf { it != LocalAwarenessCategoryCode.UNKNOWN } ?: return null
    val point = location.toDomainOrNull() ?: return null
    return LocalAwarenessTip(
        id = id,
        category = LocalAwarenessCategory(code = code, label = categoryLabel),
        title = title,
        body = body,
        locationLabel = locationLabel,
        location = point,
        place = place?.toDomain(),
        destinationId = destinationId,
        photoUrl = photoUrl,
        stickerId = stickerId,
        authorDisplayName = author.displayName,
        locationVerified = locationVerified,
        votes = votes.toDomain(),
        createdAt = Timestamps.parse(createdAt, "LocalAwarenessItem.created_at"),
        validUntil = Timestamps.parse(validUntil, "LocalAwarenessItem.valid_until"),
        isMine = isMine,
    )
}

fun LocalAwarenessFeedDto.toDomain(): LocalAwarenessTipFeed = LocalAwarenessTipFeed(
    categories = categories.map { it.toDomain() }.filter { it.code != LocalAwarenessCategoryCode.UNKNOWN },
    items = items.mapNotNull { it.toDomainOrNull() },
    nextCursor = nextCursor?.takeIf { it.isNotBlank() },
    coverage = coverage,
)

/** Null when the category is UNKNOWN. Coordinates are sent unrounded: they verify presence. */
fun LocalAwarenessTipDraft.toDtoOrNull(): LocalAwarenessCreateDto? {
    val categoryDto = category.toDtoOrNull() ?: return null
    return LocalAwarenessCreateDto(
        category = categoryDto,
        title = title,
        body = body,
        locationLabel = locationLabel,
        lat = subjectLocation.latitude,
        lon = subjectLocation.longitude,
        currentLat = currentLocation.latitude,
        currentLon = currentLocation.longitude,
        currentAccuracyM = currentAccuracyMeters,
        stickerId = stickerId?.let { id -> com.rova.core.network.dto.StickerDto.entries.first { it.wire == id } },
        photoUploadId = photoUploadId,
        placeId = placeId,
        destinationId = destinationId,
    )
}

fun TipFlagReason.toDto(): FlagRequestDto = FlagRequestDto(
    reason = when (this) {
        TipFlagReason.INACCURATE -> FlagReasonDto.INACCURATE
        TipFlagReason.OUTDATED -> FlagReasonDto.OUTDATED
        TipFlagReason.OFFENSIVE -> FlagReasonDto.OFFENSIVE
        TipFlagReason.SPAM -> FlagReasonDto.SPAM
        TipFlagReason.PERSONAL_INFO -> FlagReasonDto.PERSONAL_INFO
        TipFlagReason.OTHER -> FlagReasonDto.OTHER
    },
)
