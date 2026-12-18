package com.rova.core.data.community

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.account.invalidIdempotencyKey
import com.rova.core.data.cache.CacheKeys
import com.rova.core.data.cache.CachedReads
import com.rova.core.data.cache.ItemIndex
import com.rova.core.data.cache.mapSafely
import com.rova.core.data.cache.withoutDeviceDistance
import com.rova.core.data.repository.FootprintRepository
import com.rova.core.data.repository.LocalAwarenessRepository
import com.rova.core.model.AreaSelection
import com.rova.core.model.CommunityExperienceSummary
import com.rova.core.model.CommunityFootprint
import com.rova.core.model.CommunityFootprintSort
import com.rova.core.model.EntityId
import com.rova.core.model.Footprint
import com.rova.core.model.FootprintDraft
import com.rova.core.model.FootprintUpdate
import com.rova.core.model.LocalAwarenessCategoryCode
import com.rova.core.model.LocalAwarenessTip
import com.rova.core.model.LocalAwarenessTipDraft
import com.rova.core.model.LocalAwarenessTipFeed
import com.rova.core.model.Page
import com.rova.core.model.PointsWallet
import com.rova.core.model.ReactionCounts
import com.rova.core.model.ReactionKind
import com.rova.core.model.TipFlagReason
import com.rova.core.model.TipVotes
import com.rova.core.model.VoteValue
import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.PageLimits
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.call.safeApiCallNoContent
import com.rova.core.network.call.toPage
import com.rova.core.network.dto.CommunityFootprintDto
import com.rova.core.network.dto.CommunityFootprintPageDto
import com.rova.core.network.dto.CommunitySummaryDto
import com.rova.core.network.dto.FootprintPageDto
import com.rova.core.network.dto.LocalAwarenessFeedDto
import com.rova.core.network.dto.LocalAwarenessItemDto
import com.rova.core.network.dto.ReactionCountsDto
import com.rova.core.network.dto.RewardsDto
import com.rova.core.network.mapper.AreaQuery
import com.rova.core.network.mapper.toCategoryQuery
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.mapper.toDomainOrNull
import com.rova.core.network.mapper.toDto
import com.rova.core.network.mapper.toDtoOrNull
import com.rova.core.network.mapper.toWallet
import com.rova.core.network.service.CreatorService
import com.rova.core.network.service.FootprintsService
import com.rova.core.network.service.LocalAwarenessService
import javax.inject.Inject
import javax.inject.Singleton

/** In-memory indexes of loaded list items, for the single-item reads missing from the contract. */
@Singleton
internal class CommunityIndexes @Inject constructor() {
    val tips = ItemIndex<LocalAwarenessItemDto> { it.id }
    val communityFootprints = ItemIndex<CommunityFootprintDto> { it.id }

    fun clear() {
        tips.clear()
        communityFootprints.clear()
    }
}

/**
 * `/local-awareness`. First feed pages are cached per area and category filter
 * (`local-awareness/place/<id>/<categories>` or `local-awareness/device/<categories>`).
 * [tip] answers from loaded pages or cached first pages (CC-21); expired tips are NotFound.
 */
@Singleton
internal class NetworkLocalAwarenessRepository @Inject constructor(
    private val service: LocalAwarenessService,
    private val cache: CachedReads,
    private val indexes: CommunityIndexes,
) : LocalAwarenessRepository {

    override suspend fun feed(
        area: AreaSelection,
        categories: Set<LocalAwarenessCategoryCode>,
        cursor: String?,
    ): DataResult<LocalAwarenessTipFeed> {
        val query = AreaQuery.withPlace(area) ?: return AreaQuery.locationRequired
        val categoryQuery = categories.toCategoryQuery()
        val key = if (cursor == null) {
            CacheKeys.areaScope(area)?.let { scope ->
                CacheKeys.of(CacheKeys.LOCAL_AWARENESS, *(scope + (categoryQuery?.joinToString(",") ?: "all")).toTypedArray())
            }
        } else {
            null
        }
        return cache.read(
            key = key,
            serializer = LocalAwarenessFeedDto.serializer(),
            call = {
                service.getLocalAwareness(
                    placeId = query.placeId,
                    lat = query.lat,
                    lon = query.lon,
                    category = categoryQuery,
                    limit = PageLimits.DISCOVERY_MAX,
                    cursor = cursor,
                )
            },
            transform = { dto ->
                indexes.tips.record(dto.items)
                dto.toDomain()
            },
        )
    }

    override suspend fun tip(id: EntityId): DataResult<LocalAwarenessTip> {
        val dto = indexes.tips.get(id)
            ?: cache.documents(CacheKeys.LOCAL_AWARENESS, LocalAwarenessFeedDto.serializer())
                .asSequence().flatMap { it.items.asSequence() }.firstOrNull { it.id == id }
            ?: return DataResult.Failure(RovaError.NotFound)
        val tip = dto.toDomainOrNull() ?: return DataResult.Failure(RovaError.NotFound)
        if (tip.validUntil.isBefore(cache.now())) return DataResult.Failure(RovaError.NotFound)
        return DataResult.Success(tip)
    }

    override suspend fun post(draft: LocalAwarenessTipDraft, idempotencyKey: String?): DataResult<LocalAwarenessTip> {
        invalidIdempotencyKey(idempotencyKey)?.let { return it }
        val body = draft.toDtoOrNull() ?: return DataResult.Failure(
            RovaError.Validation(
                message = "Choose a category.",
                fieldErrors = mapOf("category" to "Unknown category."),
                code = ApiErrorCodes.VALIDATION_FAILED,
            ),
        )
        return safeApiCall({ service.createLocalAwarenessReport(body, idempotencyKey) }) { item ->
            val tip = item.toDomainOrNull() ?: throw ContractMappingException("Tip could not be mapped")
            indexes.tips.record(listOf(item))
            tip
        }
    }

    override suspend fun vote(tipId: EntityId, value: VoteValue): DataResult<TipVotes> =
        safeApiCall({ service.voteLocalAwareness(tipId, value.toDto()) }) { votes ->
            indexes.tips.update(tipId) { it.copy(votes = votes) }
            votes.toDomain()
        }

    override suspend fun removeVote(tipId: EntityId): DataResult<TipVotes> =
        safeApiCall({ service.unvoteLocalAwareness(tipId) }) { votes ->
            indexes.tips.update(tipId) { it.copy(votes = votes) }
            votes.toDomain()
        }

    override suspend fun flag(tipId: EntityId, reason: TipFlagReason): DataResult<Unit> =
        safeApiCallNoContent { service.flagLocalAwareness(tipId, reason.toDto()) }

    /** On success the tip leaves the index and cached feeds are dropped so it cannot reappear offline. */
    override suspend fun delete(tipId: EntityId): DataResult<Unit> {
        val result = safeApiCallNoContent { service.deleteLocalAwarenessReport(tipId) }
        if (result is DataResult.Success) {
            indexes.tips.remove(tipId)
            cache.invalidatePrefix(CacheKeys.LOCAL_AWARENESS)
        }
        return result
    }
}

/**
 * `/footprints`, `/footprints/community`, reactions and the points wallet (`/creators/rewards`).
 * Cached: community first pages per scope and sort, community summaries, my first page and the
 * rewards first page. [communityFootprint] answers from loaded or cached pages (CC-22).
 */
@Singleton
internal class NetworkFootprintRepository @Inject constructor(
    private val service: FootprintsService,
    private val creatorService: CreatorService,
    private val cache: CachedReads,
    private val indexes: CommunityIndexes,
) : FootprintRepository {

    override suspend fun community(
        area: AreaSelection,
        cursor: String?,
        sort: CommunityFootprintSort,
        destinationId: EntityId?,
    ): DataResult<Page<CommunityFootprint>> {
        val query = AreaQuery.withPlace(area)
        if (query == null && destinationId == null) return AreaQuery.locationRequired
        val scope = destinationId?.let { listOf("destination", it) } ?: CacheKeys.areaScope(area)
        val key = if (cursor == null) scope?.let { CacheKeys.of(CacheKeys.COMMUNITY_FOOTPRINTS, *(it + sort.name.lowercase()).toTypedArray()) } else null
        val device = area is AreaSelection.DeviceLocation
        return cache.read(
            key = key,
            serializer = CommunityFootprintPageDto.serializer(),
            sanitizeForCache = { dto ->
                if (device) dto.copy(items = dto.items.map { it.copy(destination = it.destination.withoutDeviceDistance()) }) else dto
            },
            call = {
                service.getCommunityFootprints(
                    lat = query?.lat,
                    lon = query?.lon,
                    placeId = query?.placeId,
                    destinationId = destinationId,
                    sort = sort.toDto(),
                    limit = PageLimits.ACCOUNT_MAX,
                    cursor = cursor,
                )
            },
            transform = { dto ->
                indexes.communityFootprints.record(dto.items)
                dto.toPage { it.toDomain() }
            },
        )
    }

    override suspend fun communityFootprint(id: EntityId): DataResult<CommunityFootprint> {
        val dto = indexes.communityFootprints.get(id)
            ?: cache.documents(CacheKeys.COMMUNITY_FOOTPRINTS, CommunityFootprintPageDto.serializer())
                .asSequence().flatMap { it.items.asSequence() }.firstOrNull { it.id == id }
            ?: return DataResult.Failure(RovaError.NotFound)
        return DataResult.Success(dto).mapSafely { it.toDomain() }
    }

    override suspend fun communitySummary(destinationId: EntityId): DataResult<CommunityExperienceSummary> = cache.read(
        key = CacheKeys.of(CacheKeys.FOOTPRINT_SUMMARY, destinationId),
        serializer = CommunitySummaryDto.serializer(),
        call = { service.getCommunityFootprintSummary(destinationId) },
        transform = { it.toDomain() },
    )

    override suspend fun mine(cursor: String?): DataResult<Page<Footprint>> = cache.read(
        key = if (cursor == null) CacheKeys.of(CacheKeys.MY_FOOTPRINTS, CacheKeys.FIRST_PAGE) else null,
        serializer = FootprintPageDto.serializer(),
        call = { service.listMyFootprints(limit = PageLimits.ACCOUNT_MAX, cursor = cursor) },
        transform = { dto -> dto.toPage { it.toDomain() } },
    )

    override suspend fun create(draft: FootprintDraft, idempotencyKey: String?): DataResult<Footprint> {
        invalidIdempotencyKey(idempotencyKey)?.let { return it }
        val result = safeApiCall({ service.createFootprint(draft.toDto(), idempotencyKey) }) { it.toDomain() }
        if (result is DataResult.Success) invalidateMine(draft.destinationId)
        return result
    }

    override suspend fun update(id: EntityId, update: FootprintUpdate): DataResult<Footprint> {
        val result = safeApiCall({ service.updateFootprint(id, update.toDto()) }) { it.toDomain() }
        if (result is DataResult.Success) {
            cache.invalidatePrefix(CacheKeys.MY_FOOTPRINTS)
            cache.invalidatePrefix(CacheKeys.FOOTPRINT_SUMMARY)
        }
        return result
    }

    /** Deleting reverses any point it earned, so the rewards copy is dropped as well. */
    override suspend fun delete(id: EntityId): DataResult<Unit> {
        val result = safeApiCallNoContent { service.deleteFootprint(id) }
        if (result is DataResult.Success) {
            indexes.communityFootprints.remove(id)
            cache.invalidatePrefix(CacheKeys.COMMUNITY_FOOTPRINTS)
            invalidateMine(destinationId = null)
        }
        return result
    }

    override suspend fun react(id: EntityId, kind: ReactionKind): DataResult<ReactionCounts> =
        safeApiCall({ service.addFootprintReaction(id, kind.toDto()) }) { counts -> counts.applyTo(id) }

    override suspend fun removeReaction(id: EntityId, kind: ReactionKind): DataResult<ReactionCounts> =
        safeApiCall({ service.removeFootprintReaction(id, kind.toDto()) }) { counts -> counts.applyTo(id) }

    override suspend fun wallet(cursor: String?): DataResult<PointsWallet> = cache.read(
        key = if (cursor == null) CacheKeys.of(CacheKeys.REWARDS, CacheKeys.FIRST_PAGE) else null,
        serializer = RewardsDto.serializer(),
        call = { creatorService.getRewards(limit = PageLimits.ACCOUNT_MAX, cursor = cursor) },
        transform = RewardsDto::toWallet,
    )

    private fun ReactionCountsDto.applyTo(id: EntityId): ReactionCounts {
        indexes.communityFootprints.update(id) {
            it.copy(sameExperienceCount = sameExperienceCount, helpfulCount = helpfulCount, myReactions = myReactions)
        }
        return toDomain()
    }

    private suspend fun invalidateMine(destinationId: EntityId?) {
        cache.invalidatePrefix(CacheKeys.MY_FOOTPRINTS)
        cache.invalidatePrefix(CacheKeys.REWARDS)
        if (destinationId == null) {
            cache.invalidatePrefix(CacheKeys.FOOTPRINT_SUMMARY)
        } else {
            CacheKeys.of(CacheKeys.FOOTPRINT_SUMMARY, destinationId)?.let { cache.invalidate(it) }
        }
    }
}
