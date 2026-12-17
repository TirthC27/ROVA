package com.rova.core.network.mapper

import com.rova.core.model.ConfidenceLevel
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdHeatCell
import com.rova.core.model.CrowdLevel
import com.rova.core.model.CrowdPrediction
import com.rova.core.model.EntityId
import com.rova.core.model.QuietAlternative
import com.rova.core.model.QuietNearbyResult
import com.rova.core.network.call.Timestamps
import com.rova.core.network.dto.CrowdAlertSubscriptionDto
import com.rova.core.network.dto.CrowdConditionDto
import com.rova.core.network.dto.CrowdConditionsDto
import com.rova.core.network.dto.CrowdHeatCellDto
import com.rova.core.network.dto.CrowdPredictionDto
import com.rova.core.network.dto.CrowdPredictionsDto
import com.rova.core.network.dto.QuietAlternativeDto
import com.rova.core.network.dto.QuietNearbyResultDto

/*
 * Crowd rules (KIRO_LOCAL.md "Crowd contract"):
 *  - Missing crowd data is CrowdCondition.Unavailable, never LOW and never zero.
 *  - Unknown classification values map to UNAVAILABLE; unknown categories map to UNKNOWN.
 *  - occupancy_percent is kept only when the server names its denominator (occupancy_basis)
 *    and the value is 0..100. The client never computes a percentage.
 */

fun String?.toCrowdClassification(): CrowdClassification = when (this) {
    "observed" -> CrowdClassification.OBSERVED
    "estimated" -> CrowdClassification.ESTIMATED
    "predicted" -> CrowdClassification.PREDICTED
    else -> CrowdClassification.UNAVAILABLE
}

fun String?.toCrowdLevel(): CrowdLevel = when (this) {
    "low" -> CrowdLevel.LOW
    "moderate" -> CrowdLevel.MODERATE
    "high" -> CrowdLevel.HIGH
    else -> CrowdLevel.UNKNOWN
}

fun String?.toConfidenceLevel(): ConfidenceLevel? = when (this) {
    "low" -> ConfidenceLevel.LOW
    "medium" -> ConfidenceLevel.MEDIUM
    "high" -> ConfidenceLevel.HIGH
    else -> null
}

/** Contract value for an alert threshold. UNKNOWN is not a valid threshold. */
fun CrowdLevel.toThresholdValue(): String = when (this) {
    CrowdLevel.LOW -> "low"
    CrowdLevel.MODERATE -> "moderate"
    CrowdLevel.HIGH -> "high"
    CrowdLevel.UNKNOWN -> throw IllegalArgumentException("UNKNOWN is not a crowd alert threshold")
}

/** Null (not evaluated) and unusable conditions become [CrowdCondition.Unavailable]. */
fun CrowdConditionDto?.toDomain(): CrowdCondition {
    if (this == null) return CrowdCondition.Unavailable
    val classification = classification.toCrowdClassification()
    if (classification == CrowdClassification.UNAVAILABLE) return CrowdCondition.Unavailable
    val level = category.toCrowdLevel()
    return CrowdCondition(
        classification = if (level == CrowdLevel.UNKNOWN) CrowdClassification.UNAVAILABLE else classification,
        level = level,
        confidence = confidence.toConfidenceLevel(),
        occupancyPercent = occupancyPercent?.takeIf { !occupancyBasis.isNullOrBlank() && it in 0..100 },
        asOf = Timestamps.parseOrNull(asOf),
        validUntil = Timestamps.parseOrNull(validUntil),
    )
}

/**
 * One condition per requested destination. Destinations the server did not return are
 * [CrowdCondition.Unavailable]; destinations that were not requested are ignored.
 */
fun CrowdConditionsDto.toConditionMap(requested: Collection<EntityId>): Map<EntityId, CrowdCondition> {
    val byId = conditions.associate { it.destinationId to it.condition.toDomain() }
    return requested.associateWith { id -> byId[id] ?: CrowdCondition.Unavailable }
}

/** Anonymous aggregate cells only. Cells with invalid centres are dropped. */
fun CrowdConditionsDto.toHeatCells(): List<CrowdHeatCell> = cells.mapNotNull { it.toDomain() }

fun CrowdHeatCellDto.toDomain(): CrowdHeatCell? {
    val center = center.toDomain() ?: return null
    if (radiusM < 0) return null
    val classification = classification.toCrowdClassification()
    return CrowdHeatCell(
        center = center,
        radiusMeters = radiusM,
        level = if (classification == CrowdClassification.UNAVAILABLE) CrowdLevel.UNKNOWN else category.toCrowdLevel(),
        classification = classification,
    )
}

/** Predictions with unparseable or inverted windows are dropped. */
fun CrowdPredictionsDto.toDomain(): List<CrowdPrediction> = predictions.mapNotNull { it.toDomain() }

fun CrowdPredictionDto.toDomain(): CrowdPrediction? {
    val start = Timestamps.parseOrNull(windowStart) ?: return null
    val end = Timestamps.parseOrNull(windowEnd) ?: return null
    if (!end.isAfter(start)) return null
    return CrowdPrediction(
        destinationId = destinationId,
        windowStart = start,
        windowEnd = end,
        level = category.toCrowdLevel(),
        confidence = confidence.toConfidenceLevel(),
    )
}

fun QuietAlternativeDto.toDomain(): QuietAlternative = QuietAlternative(
    destination = destination.toDomain(),
    relativeReductionPercent = relativeReductionPercent?.takeIf { it in 0..100 },
    extraTravelMinutes = extraTravelMinutes,
)

fun QuietNearbyResultDto.toDomain(): QuietNearbyResult = QuietNearbyResult(
    reference = reference?.toDomain(),
    alternatives = alternatives.map { it.toDomain() },
    insufficientEvidence = insufficientEvidence,
)

fun CrowdAlertSubscriptionDto.toDomain(): CrowdAlertSubscription = CrowdAlertSubscription(
    id = id,
    destinationId = destinationId,
    destinationName = destinationName,
    threshold = threshold.toCrowdLevel(),
    enabled = enabled,
)
