package com.rova.core.data.crowd

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.cache.CacheKeys
import com.rova.core.data.cache.CachedReads
import com.rova.core.data.cache.DataClock
import com.rova.core.data.cache.isServableFromCache
import com.rova.core.data.cache.mapSafely
import com.rova.core.data.repository.CrowdContributionRepository
import com.rova.core.data.repository.CrowdRepository
import com.rova.core.data.session.AccountState
import com.rova.core.datastore.RovaPreferencesDataSource
import com.rova.core.model.AreaSelection
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdForecast
import com.rova.core.model.CrowdHeatCell
import com.rova.core.model.CrowdLevel
import com.rova.core.model.CrowdObservation
import com.rova.core.model.CrowdObservationReceipt
import com.rova.core.model.EntityId
import com.rova.core.model.GeoBounds
import com.rova.core.model.PredictionDay
import com.rova.core.model.QuietNearbyResult
import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.call.safeApiCallNoContent
import com.rova.core.network.dto.AlertSubscriptionDto
import com.rova.core.network.mapper.AreaQuery
import com.rova.core.network.mapper.MAX_CONDITION_IDS
import com.rova.core.network.mapper.MAX_OBSERVATIONS_PER_BATCH
import com.rova.core.network.mapper.alertCreate
import com.rova.core.network.mapper.toBatchOrNull
import com.rova.core.network.mapper.toBboxQuery
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.mapper.toDomainOrNull
import com.rova.core.network.mapper.toQuery
import com.rova.core.network.service.CrowdService
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.emitAll
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flow
import kotlinx.serialization.builtins.ListSerializer
import java.time.Duration
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Crowd reads are live data and are not cached (ADR-A270): offline they fail with
 * `RovaError.Offline` and the UI shows crowd data as unavailable. Crowd conditions embedded in
 * cached destination or explore payloads keep their own `valid_until`. Alert subscriptions are
 * user data and are cached as `crowd-alerts/list`.
 */
@Singleton
internal class NetworkCrowdRepository @Inject constructor(
    private val service: CrowdService,
    private val cache: CachedReads,
) : CrowdRepository {

    /** Splits more than [MAX_CONDITION_IDS] ids into several requests; every id is in the result. */
    override suspend fun conditions(destinationIds: List<EntityId>): DataResult<Map<EntityId, CrowdCondition>> {
        val ids = destinationIds.distinct()
        if (ids.isEmpty()) return DataResult.Success(emptyMap())
        val merged = LinkedHashMap<EntityId, CrowdCondition>()
        var first: DataResult.Success<Map<EntityId, CrowdCondition>>? = null
        for (chunk in ids.chunked(MAX_CONDITION_IDS)) {
            when (val result = safeApiCall({ service.getCrowdConditions(destinationIds = chunk) }) { it.toDomain(chunk) }) {
                is DataResult.Failure -> return result
                is DataResult.Success -> {
                    if (first == null) first = result
                    merged += result.data
                }
            }
        }
        return DataResult.Success(merged, first?.freshness ?: com.rova.core.model.Freshness.Unknown)
    }

    override suspend fun conditionsIn(bounds: GeoBounds): DataResult<Map<EntityId, CrowdCondition>> =
        safeApiCall({ service.getCrowdConditions(bbox = bounds.toBboxQuery()) }) { it.toDomain() }

    override suspend fun heatmap(bounds: GeoBounds): DataResult<List<CrowdHeatCell>> =
        safeApiCall({ service.getCrowdHeatmap(bounds.toBboxQuery()) }) { it.toDomain() }

    override suspend fun quietNearby(area: AreaSelection, referenceDestinationId: EntityId?): DataResult<QuietNearbyResult> {
        if (referenceDestinationId != null) {
            return safeApiCall({ service.getQuietNearby(destinationId = referenceDestinationId) }) { it.toDomain() }
        }
        val query = AreaQuery.pointOnly(area) ?: return AreaQuery.locationRequired
        return safeApiCall({ service.getQuietNearby(lat = query.lat, lon = query.lon) }) { it.toDomain() }
    }

    override suspend fun forecast(destinationId: EntityId, day: PredictionDay): DataResult<CrowdForecast> =
        safeApiCall({ service.getCrowdPredictions(destinationId = destinationId, day = day.toQuery()) }) { it.toDomain() }

    override fun observeAlertSubscriptions(): Flow<DataResult<List<CrowdAlertSubscription>>> = flow {
        val key = alertsKey
        val cached = cache.observe(key, alertListSerializer) { list -> list.toSubscriptions() }.first()
        if (cached != null) emit(cached)
        val network = safeApiCall({ service.listCrowdAlerts() }) { it }
        when (network) {
            is DataResult.Success -> {
                when (val mapped = network.mapSafely { it.toSubscriptions() }) {
                    is DataResult.Success -> {
                        cache.put(key, alertListSerializer, network.data)
                        emit(mapped)
                    }
                    is DataResult.Failure -> emit(mapped)
                }
            }
            is DataResult.Failure -> when {
                cached == null -> emit(network)
                network.error.isServableFromCache() ->
                    cache.servedOffline(key, alertListSerializer) { it.toSubscriptions() }?.let { emit(it) }
                else -> emit(network)
            }
        }
        emitAll(cache.observe(key, alertListSerializer) { it.toSubscriptions() }.drop(1).filterNotNull())
    }

    override suspend fun subscribeAlert(destinationId: EntityId, threshold: CrowdLevel): DataResult<CrowdAlertSubscription> {
        val body = alertCreate(destinationId, threshold) ?: return DataResult.Failure(
            RovaError.Validation(
                message = "Crowd alerts use a LOW or HIGH threshold.",
                fieldErrors = mapOf("trigger_level" to "Must be low or high."),
                code = ApiErrorCodes.VALIDATION_FAILED,
            ),
        )
        val result = safeApiCall({ service.createCrowdAlert(body) }) { it }
        if (result is DataResult.Failure) return result
        val dto = (result as DataResult.Success).data
        val mapped = result.mapSafely { it.toDomainOrNull() ?: throw ContractMappingException("Unknown alert trigger") }
        if (mapped is DataResult.Success) {
            updateCachedAlerts { list -> list.filterNot { it.id == dto.id } + dto }
        }
        return mapped
    }

    override suspend fun unsubscribeAlert(subscriptionId: EntityId): DataResult<Unit> {
        val result = safeApiCallNoContent { service.deleteCrowdAlert(subscriptionId) }
        if (result is DataResult.Success || (result as DataResult.Failure).error is RovaError.NotFound) {
            updateCachedAlerts { list -> list.filterNot { it.id == subscriptionId } }
        }
        return result
    }

    private suspend fun updateCachedAlerts(change: (List<AlertSubscriptionDto>) -> List<AlertSubscriptionDto>) {
        val current = cache.getDto(alertsKey, alertListSerializer) ?: return
        cache.put(alertsKey, alertListSerializer, change(current))
    }

    private val alertsKey = checkNotNull(CacheKeys.of(CacheKeys.CROWD_ALERTS, "list"))

    private fun List<AlertSubscriptionDto>.toSubscriptions(): List<CrowdAlertSubscription> = mapNotNull { it.toDomainOrNull() }

    private companion object {
        val alertListSerializer = ListSerializer(AlertSubscriptionDto.serializer())
    }
}

/**
 * `POST /crowds/observations`. Data minimisation on the device: nothing is sent without the local
 * `location_contribution` consent or a session, fixes older than [MAX_FIX_AGE] are dropped, and
 * larger sets are split into batches of [MAX_OBSERVATIONS_PER_BATCH].
 */
@Singleton
internal class NetworkCrowdContributionRepository @Inject constructor(
    private val service: CrowdService,
    private val preferences: RovaPreferencesDataSource,
    private val account: AccountState,
    private val clock: DataClock,
) : CrowdContributionRepository {
    override suspend fun submit(observations: List<CrowdObservation>): DataResult<CrowdObservationReceipt> {
        if (!preferences.data.first().crowdContributionConsent) {
            return DataResult.Failure(RovaError.Forbidden(ApiErrorCodes.CONSENT_REQUIRED, "Crowd contribution is not enabled."))
        }
        if (!account.isSignedIn()) return DataResult.Failure(RovaError.SessionExpired)
        val now = clock.now()
        val recent = observations.filter { observation ->
            !observation.observedAt.isBefore(now.minus(MAX_FIX_AGE)) && !observation.observedAt.isAfter(now.plus(CLOCK_SKEW))
        }
        val batches = recent.chunked(MAX_OBSERVATIONS_PER_BATCH).mapNotNull { it.toBatchOrNull() }
        if (batches.isEmpty()) {
            return DataResult.Failure(
                RovaError.Validation(message = "No recent, accurate location fixes to send.", code = ApiErrorCodes.VALIDATION_FAILED),
            )
        }
        var accepted = 0
        var discarded = observations.size - batches.sumOf { it.observations.size }
        for (batch in batches) {
            when (val result = safeApiCall({ service.submitCrowdObservations(batch) }) { it.toDomain() }) {
                is DataResult.Failure -> return result
                is DataResult.Success -> {
                    accepted += result.data.accepted
                    discarded += result.data.discarded
                }
            }
        }
        return DataResult.Success(CrowdObservationReceipt(accepted = accepted, discarded = discarded))
    }

    private companion object {
        /** Contract: observations at most 10 minutes old. */
        val MAX_FIX_AGE: Duration = Duration.ofMinutes(10)
        val CLOCK_SKEW: Duration = Duration.ofMinutes(1)
    }
}
