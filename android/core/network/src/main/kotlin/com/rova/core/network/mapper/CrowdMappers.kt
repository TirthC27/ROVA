package com.rova.core.network.mapper

import com.rova.core.model.BestTimeWindow
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdForecast
import com.rova.core.model.CrowdHeatCell
import com.rova.core.model.CrowdLevel
import com.rova.core.model.CrowdObservation
import com.rova.core.model.CrowdObservationReceipt
import com.rova.core.model.CrowdPrediction
import com.rova.core.model.DestinationSummary
import com.rova.core.model.EntityId
import com.rova.core.model.Photo
import com.rova.core.model.PredictionDay
import com.rova.core.model.QuietAlternative
import com.rova.core.model.QuietNearbyAvailability
import com.rova.core.model.QuietNearbyResult
import com.rova.core.model.QuietReason
import com.rova.core.model.QuietReasonCode
import com.rova.core.model.QuietVerification
import com.rova.core.network.call.Timestamps
import com.rova.core.network.dto.AlertCreateDto
import com.rova.core.network.dto.AlertSubscriptionDto
import com.rova.core.network.dto.AlertTriggerDto
import com.rova.core.network.dto.BestTimeDto
import com.rova.core.network.dto.ConditionsResponseDto
import com.rova.core.network.dto.CrowdLevelDto
import com.rova.core.network.dto.HeatCellDto
import com.rova.core.network.dto.HeatCellStatusDto
import com.rova.core.network.dto.HeatmapResponseDto
import com.rova.core.network.dto.ObservationBatchDto
import com.rova.core.network.dto.ObservationInDto
import com.rova.core.network.dto.ObservationResultDto
import com.rova.core.network.dto.PredictionResponseDto
import com.rova.core.network.dto.PredictionStatusDto
import com.rova.core.network.dto.QuietAlternativeDto
import com.rova.core.network.dto.QuietAvailabilityDto
import com.rova.core.network.dto.QuietNearbyResponseDto
import com.rova.core.network.dto.QuietReasonCodeDto
import com.rova.core.network.dto.QuietReasonDto
import com.rova.core.network.dto.QuietVerificationDto

/** Contract limit for `GET /crowds/conditions?destination_id=`. */
const val MAX_CONDITION_IDS = 100

/** Contract limits for `POST /crowds/observations`. */
const val MAX_OBSERVATIONS_PER_BATCH = 20
const val MAX_OBSERVATION_ACCURACY_M = 100.0

/**
 * Conditions keyed by destination. Every id in [requested] is present: ids the server did not
 * return are [CrowdCondition.Unavailable] (`not_provided`), never low.
 */
fun ConditionsResponseDto.toDomain(requested: Collection<EntityId> = emptyList()): Map<EntityId, CrowdCondition> {
    val byId = items.associate { it.destinationId to it.toDomain() }
    val missing = requested.filterNot { it in byId }
        .associateWith { CrowdCondition.unavailable(destinationId = it, reason = CROWD_REASON_NOT_PROVIDED) }
    return byId + missing
}

/** Cells with a level this app does not know are dropped: an unknown level is never drawn. */
fun HeatCellDto.toDomainOrNull(): CrowdHeatCell? {
    val level = level.toDomain().takeIf { it != CrowdLevel.UNKNOWN } ?: return null
    val center = location.toDomainOrNull() ?: return null
    val classification = when (status) {
        HeatCellStatusDto.OBSERVED -> CrowdClassification.OBSERVED
        HeatCellStatusDto.ESTIMATED -> CrowdClassification.ESTIMATED
        HeatCellStatusDto.UNKNOWN -> return null
    }
    return CrowdHeatCell(
        center = center,
        radiusMeters = CrowdHeatCell.VENUE_POINT_RADIUS_METERS,
        level = level,
        classification = classification,
        destinationId = destinationId,
        confidence = confidence.toDomain(),
    )
}

fun HeatmapResponseDto.toDomain(): List<CrowdHeatCell> = cells.mapNotNull { it.toDomainOrNull() }

fun PredictionDay.toQuery(): String = when (this) {
    PredictionDay.TODAY -> "today"
    PredictionDay.TOMORROW -> "tomorrow"
}

private fun BestTimeDto.toDomainOrNull(): BestTimeWindow? {
    val level = level.toDomain().takeIf { it != CrowdLevel.UNKNOWN } ?: return null
    return BestTimeWindow(
        start = Timestamps.parse(start, "BestTime.start"),
        end = Timestamps.parse(end, "BestTime.end"),
        level = level,
    )
}

/**
 * Plus forecast. Only `predicted` responses carry windows; anything else (including an unknown
 * status) is unavailable. Windows with an unknown level are dropped.
 */
fun PredictionResponseDto.toDomain(): CrowdForecast {
    val available = status == PredictionStatusDto.PREDICTED
    return CrowdForecast(
        destinationId = destinationId,
        available = available,
        unavailableReason = if (available) null else reason ?: "unavailable",
        windows = if (!available) {
            emptyList()
        } else {
            windows.filter { it.level != CrowdLevelDto.UNKNOWN }.map { window ->
                CrowdPrediction(
                    destinationId = destinationId,
                    windowStart = Timestamps.parse(window.windowStart, "PredictionWindow.window_start"),
                    windowEnd = Timestamps.parse(window.windowEnd, "PredictionWindow.window_end"),
                    level = window.level.toDomain(),
                    confidence = window.confidence.toDomain(),
                )
            }
        },
        bestTime = if (available) bestTime?.toDomainOrNull() else null,
        method = method,
        holdoutAccuracy = holdoutAccuracy,
        trainedAt = Timestamps.parseOrNull(trainedAt),
        disclaimer = disclaimer,
    )
}

private fun QuietReasonDto.toDomain(): QuietReason = QuietReason(
    code = when (code) {
        QuietReasonCodeDto.LESS_CROWDED -> QuietReasonCode.LESS_CROWDED
        QuietReasonCodeDto.NEARBY -> QuietReasonCode.NEARBY
        QuietReasonCodeDto.SIMILAR_CATEGORY -> QuietReasonCode.SIMILAR_CATEGORY
        QuietReasonCodeDto.MATCHES_THEME -> QuietReasonCode.MATCHES_THEME
        QuietReasonCodeDto.OPEN_NOW -> QuietReasonCode.OPEN_NOW
        QuietReasonCodeDto.UNVERIFIED_CROWD -> QuietReasonCode.UNVERIFIED_CROWD
        QuietReasonCodeDto.UNKNOWN -> QuietReasonCode.UNKNOWN
    },
    text = text,
)

/**
 * An alternative. An unknown verification value is treated as UNVERIFIED (no "quieter" claim).
 * The contract gives only `primary_photo_url`, without attribution (CC-20), so the photo carries no
 * credit. Percentages and travel times are not in the contract and stay null.
 */
fun QuietAlternativeDto.toDomainOrNull(): QuietAlternative? {
    val point = location.toDomainOrNull() ?: return null
    val verification = when (verification) {
        QuietVerificationDto.VERIFIED_QUIETER -> QuietVerification.VERIFIED_QUIETER
        QuietVerificationDto.VERIFIED_LOW -> QuietVerification.VERIFIED_LOW
        QuietVerificationDto.UNVERIFIED, QuietVerificationDto.UNKNOWN -> QuietVerification.UNVERIFIED
    }
    val reasonList = reasons.map { it.toDomain() }.filter { reason ->
        // A "less crowded" reason is only shown with verified evidence.
        reason.code != QuietReasonCode.UNKNOWN &&
            (reason.code != QuietReasonCode.LESS_CROWDED || verification == QuietVerification.VERIFIED_QUIETER)
    }
    return QuietAlternative(
        destination = DestinationSummary(
            id = destinationId,
            name = name,
            regionName = null,
            location = point,
            coverPhoto = primaryPhotoUrl?.let { url ->
                Photo(url = url, width = null, height = null, attribution = null, license = null, altText = null)
            },
            crowd = crowd.toDomain(),
            distanceMeters = distanceM,
            travelMinutes = null,
            category = category,
        ),
        relativeReductionPercent = null,
        extraTravelMinutes = null,
        verification = verification,
        reasons = reasonList,
        score = score,
        distanceFromOriginMeters = distanceFromOriginM,
    )
}

fun QuietNearbyResponseDto.toDomain(): QuietNearbyResult {
    val mappedAvailability = when (availability) {
        QuietAvailabilityDto.AVAILABLE -> QuietNearbyAvailability.AVAILABLE
        QuietAvailabilityDto.UNVERIFIED_ONLY -> QuietNearbyAvailability.UNVERIFIED_ONLY
        QuietAvailabilityDto.NO_CANDIDATES, QuietAvailabilityDto.UNKNOWN -> QuietNearbyAvailability.NO_CANDIDATES
    }
    return QuietNearbyResult(
        reference = null,
        alternatives = alternatives.mapNotNull { it.toDomainOrNull() },
        insufficientEvidence = mappedAvailability == QuietNearbyAvailability.UNVERIFIED_ONLY,
        origin = origin.toDomainOrNull(),
        originDestinationId = originDestinationId,
        originCrowd = originCrowd?.toDomain(),
        availability = mappedAvailability,
        attributions = attributions.toAttributions(),
    )
}

/** Alert threshold to the contract. Only LOW and HIGH are valid; anything else is rejected. */
fun CrowdLevel.toAlertTriggerOrNull(): AlertTriggerDto? = when (this) {
    CrowdLevel.LOW -> AlertTriggerDto.LOW
    CrowdLevel.HIGH -> AlertTriggerDto.HIGH
    CrowdLevel.MODERATE, CrowdLevel.UNKNOWN -> null
}

fun alertCreate(destinationId: EntityId, threshold: CrowdLevel): AlertCreateDto? =
    threshold.toAlertTriggerOrNull()?.let { AlertCreateDto(destinationId = destinationId, triggerLevel = it) }

/** Subscriptions with an unknown trigger are dropped. */
fun AlertSubscriptionDto.toDomainOrNull(): CrowdAlertSubscription? {
    val threshold = when (triggerLevel) {
        AlertTriggerDto.LOW -> CrowdLevel.LOW
        AlertTriggerDto.HIGH -> CrowdLevel.HIGH
        AlertTriggerDto.UNKNOWN -> return null
    }
    return CrowdAlertSubscription(
        id = id,
        destinationId = destinationId,
        destinationName = destinationName,
        threshold = threshold,
        enabled = true,
        createdAt = Timestamps.parseOrNull(createdAt),
        lastNotifiedAt = Timestamps.parseOrNull(lastNotifiedAt),
    )
}

/**
 * Observation batch for `POST /crowds/observations`. Fixes the server would refuse (accuracy
 * outside (0, 100] m) are dropped on the device. Returns null when nothing is left to send.
 * Callers split larger sets into batches of [MAX_OBSERVATIONS_PER_BATCH].
 */
fun List<CrowdObservation>.toBatchOrNull(): ObservationBatchDto? {
    val usable = filter { it.accuracyMeters > 0 && it.accuracyMeters <= MAX_OBSERVATION_ACCURACY_M }
        .take(MAX_OBSERVATIONS_PER_BATCH)
        .map { observation ->
            ObservationInDto(
                lat = observation.coordinates.latitude,
                lon = observation.coordinates.longitude,
                accuracyM = observation.accuracyMeters,
                observedAt = Timestamps.format(observation.observedAt),
            )
        }
    return usable.takeIf { it.isNotEmpty() }?.let(::ObservationBatchDto)
}

fun ObservationResultDto.toDomain(): CrowdObservationReceipt = CrowdObservationReceipt(accepted = accepted, discarded = discarded)
