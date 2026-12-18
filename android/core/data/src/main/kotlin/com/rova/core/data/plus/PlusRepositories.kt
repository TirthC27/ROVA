package com.rova.core.data.plus

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.account.invalidIdempotencyKey
import com.rova.core.data.account.invalidInput
import com.rova.core.data.cache.CacheKeys
import com.rova.core.data.cache.CachedReads
import com.rova.core.data.cache.mapCatching
import com.rova.core.data.cache.mappingFailure
import com.rova.core.data.repository.CreatorRepository
import com.rova.core.data.repository.PlansRepository
import com.rova.core.data.repository.PurchaseRepository
import com.rova.core.model.CreatorApplication
import com.rova.core.model.CreatorApplicationDraft
import com.rova.core.model.CreatorDashboard
import com.rova.core.model.CreatorOverview
import com.rova.core.model.CreatorRewards
import com.rova.core.model.EntityId
import com.rova.core.model.Freshness
import com.rova.core.model.Plan
import com.rova.core.model.PlanCatalog
import com.rova.core.model.PlanMarket
import com.rova.core.model.PurchaseKind
import com.rova.core.model.PurchaseVerification
import com.rova.core.model.ReferralAttribution
import com.rova.core.model.ReferralStats
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.PageLimits
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.dto.ApplicationDto
import com.rova.core.network.dto.CreatorMeDto
import com.rova.core.network.dto.PlansResponseDto
import com.rova.core.network.dto.ReferralStatsDto
import com.rova.core.network.dto.RewardsDto
import com.rova.core.network.mapper.creatorDashboard
import com.rova.core.network.mapper.referralApply
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.mapper.toDomainOrNull
import com.rova.core.network.mapper.toDto
import com.rova.core.network.mapper.verifyPurchaseRequest
import com.rova.core.network.service.BillingService
import com.rova.core.network.service.CreatorService
import kotlinx.serialization.builtins.ListSerializer
import javax.inject.Inject
import javax.inject.Singleton

/** `GET /plans`, cached per market (`plans/<IN|INTL|auto>`) for display only. */
@Singleton
internal class NetworkPlansRepository @Inject constructor(
    private val service: BillingService,
    private val cache: CachedReads,
) : PlansRepository {
    override suspend fun plans(): DataResult<List<Plan>> = when (val result = catalog(null)) {
        is DataResult.Success -> DataResult.Success(result.data.plans, result.freshness)
        is DataResult.Failure -> result
    }

    override suspend fun catalog(market: PlanMarket?): DataResult<PlanCatalog> = cache.read(
        key = CacheKeys.of(CacheKeys.PLANS, market?.name ?: "auto"),
        serializer = PlansResponseDto.serializer(),
        call = { service.listPlans(market?.toDto()) },
        transform = { it.toDomainOrNull() ?: throw ContractMappingException("Unknown plan market") },
    )
}

/**
 * `POST /billing/verify`. Never cached and never grants anything locally: the caller refreshes
 * `PlusGate` with the returned entitlements (ADR-A280).
 */
@Singleton
internal class NetworkPurchaseRepository @Inject constructor(
    private val service: BillingService,
) : PurchaseRepository {
    override suspend fun verify(
        kind: PurchaseKind,
        productId: String,
        purchaseToken: String,
        idempotencyKey: String,
        provider: com.rova.core.model.StoreProvider,
    ): DataResult<PurchaseVerification> {
        invalidIdempotencyKey(idempotencyKey)?.let { return it }
        if (productId.isBlank() || purchaseToken.isBlank()) return invalidInput("purchase_token", "Missing purchase details.")
        return safeApiCall({ service.verifyPurchase(verifyPurchaseRequest(kind, productId, purchaseToken, provider), idempotencyKey) }) {
            it.toDomain()
        }
    }
}

/**
 * The `/creators` operations. Cached user data: `creator/me`, `creator/applications`, `creator/referrals` and
 * the rewards first page (`rewards/first`, shared with the points wallet). Submitting or
 * withdrawing drops the creator copies.
 */
@Singleton
internal class NetworkCreatorRepository @Inject constructor(
    private val service: CreatorService,
    private val cache: CachedReads,
) : CreatorRepository {

    override suspend fun myApplication(): DataResult<CreatorApplication?> = when (val result = overview()) {
        is DataResult.Success -> DataResult.Success(result.data.application, result.freshness)
        is DataResult.Failure -> result
    }

    override suspend fun apply(draft: CreatorApplicationDraft, idempotencyKey: String?): DataResult<CreatorApplication> {
        invalidIdempotencyKey(idempotencyKey)?.let { return it }
        val result = safeApiCall({ service.submitCreatorApplication(draft.toDto(), idempotencyKey) }) { it.toDomain() }
        if (result is DataResult.Success) cache.invalidatePrefix(CacheKeys.CREATOR)
        return result
    }

    override suspend fun applications(): DataResult<List<CreatorApplication>> = cache.read(
        key = CacheKeys.of(CacheKeys.CREATOR, "applications"),
        serializer = ListSerializer(ApplicationDto.serializer()),
        call = { service.listMyCreatorApplications() },
        transform = { list -> list.map { it.toDomain() } },
    )

    override suspend fun withdraw(applicationId: EntityId): DataResult<CreatorApplication> {
        val result = safeApiCall({ service.withdrawCreatorApplication(applicationId) }) { it.toDomain() }
        if (result is DataResult.Success) cache.invalidatePrefix(CacheKeys.CREATOR)
        return result
    }

    override suspend fun overview(): DataResult<CreatorOverview> = cache.read(
        key = CacheKeys.of(CacheKeys.CREATOR, "me"),
        serializer = CreatorMeDto.serializer(),
        call = { service.getCreatorMe() },
        transform = { it.toDomain() },
    )

    /**
     * Composed from `/creators/me`, `/creators/referrals` (creators only; `403 not_a_creator` means
     * no referral data) and `/creators/rewards`. If any part was served from cache, the result
     * carries the oldest part's freshness.
     */
    override suspend fun dashboard(): DataResult<CreatorDashboard> {
        val overview = when (val result = overview()) {
            is DataResult.Success -> result
            is DataResult.Failure -> return result
        }
        val rewards = when (val result = rewards(null)) {
            is DataResult.Success -> result
            is DataResult.Failure -> return result
        }
        val referrals: DataResult.Success<ReferralStats>? = if (overview.data.creator == null) {
            null
        } else {
            when (val result = referrals(null)) {
                is DataResult.Success -> result
                is DataResult.Failure -> if (result.error is RovaError.Forbidden) null else return result
            }
        }
        val freshness = listOfNotNull(overview.freshness, rewards.freshness, referrals?.freshness).oldest()
        return mapCatching(Unit) { creatorDashboard(overview.data, referrals?.data, rewards.data) }
            .fold({ DataResult.Success(it, freshness) }, { mappingFailure(it) })
    }

    override suspend fun referrals(cursor: String?): DataResult<ReferralStats> = cache.read(
        key = if (cursor == null) CacheKeys.of(CacheKeys.CREATOR, "referrals") else null,
        serializer = ReferralStatsDto.serializer(),
        call = { service.getMyReferrals(limit = PageLimits.ACCOUNT_MAX, cursor = cursor) },
        transform = { it.toDomain() },
    )

    override suspend fun rewards(cursor: String?): DataResult<CreatorRewards> = cache.read(
        key = if (cursor == null) CacheKeys.of(CacheKeys.REWARDS, CacheKeys.FIRST_PAGE) else null,
        serializer = RewardsDto.serializer(),
        call = { service.getRewards(limit = PageLimits.ACCOUNT_MAX, cursor = cursor) },
        transform = { it.toDomain() },
    )

    override suspend fun applyReferralCode(code: String): DataResult<ReferralAttribution> {
        val body = runCatching { referralApply(code) }
            .getOrElse { return invalidInput("code", "Referral codes are 6 to 24 letters, digits or dashes.") }
        return safeApiCall({ service.applyReferralCode(body) }) { it.toDomain() }
    }

    /** The part with the earliest `validUntil` (unknown validity counts as fresh). */
    private fun List<Freshness>.oldest(): Freshness =
        filter { it.validUntil != null }.minByOrNull { it.validUntil!! } ?: firstOrNull() ?: Freshness.Unknown
}
