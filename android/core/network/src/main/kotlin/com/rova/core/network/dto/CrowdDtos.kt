package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import com.rova.core.network.call.FreshnessDto
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// /crowds/conditions, /crowds/predictions, /crowds/observations, /quiet-nearby, /crowd-alerts

/**
 * Crowd condition. A missing `classification` or `category` decodes as unavailable/unknown, and
 * `occupancy_percent` has no default, so missing data can never become "low" or zero.
 */
@Serializable
@SerialName("CrowdCondition")
data class CrowdConditionDto(
    @SerialName("classification") val classification: String = "unavailable",
    @SerialName("category") val category: String = "unknown",
    @SerialName("confidence") val confidence: String? = null,
    @SerialName("occupancy_percent") val occupancyPercent: Int? = null,
    @SerialName("occupancy_basis") val occupancyBasis: String? = null,
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto

@Serializable
@SerialName("DestinationCrowdCondition")
data class DestinationCrowdConditionDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("condition") val condition: CrowdConditionDto,
)

@Serializable
@SerialName("CrowdHeatCell")
data class CrowdHeatCellDto(
    @SerialName("center") val center: GeoPointDto,
    @SerialName("radius_m") val radiusM: Double,
    @SerialName("category") val category: String = "unknown",
    @SerialName("classification") val classification: String = "unavailable",
)

@Serializable
@SerialName("CrowdConditions")
data class CrowdConditionsDto(
    @SerialName("conditions") val conditions: List<DestinationCrowdConditionDto> = emptyList(),
    @SerialName("cells") val cells: List<CrowdHeatCellDto> = emptyList(),
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto

@Serializable
@SerialName("CrowdPrediction")
data class CrowdPredictionDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("window_start") val windowStart: String,
    @SerialName("window_end") val windowEnd: String,
    @SerialName("category") val category: String = "unknown",
    @SerialName("confidence") val confidence: String? = null,
)

@Serializable
@SerialName("CrowdPredictions")
data class CrowdPredictionsDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("predictions") val predictions: List<CrowdPredictionDto> = emptyList(),
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto

@Serializable
@SerialName("CrowdObservationSample")
data class CrowdObservationSampleDto(
    @SerialName("observed_at") val observedAt: String,
    @SerialName("location") val location: GeoPointDto,
    @SerialName("accuracy_m") val accuracyM: Double? = null,
) {
    override fun toString(): String = "CrowdObservationSampleDto(<redacted>)"
}

@Serializable
@SerialName("CrowdObservationBatch")
data class CrowdObservationBatchDto(
    @SerialName("consent_version") val consentVersion: String,
    @SerialName("samples") val samples: List<CrowdObservationSampleDto>,
) {
    override fun toString(): String = "CrowdObservationBatchDto(samples=${samples.size})"
}

@Serializable
@SerialName("CrowdObservationReceipt")
data class CrowdObservationReceiptDto(
    @SerialName("accepted") val accepted: Int,
    @SerialName("rejected") val rejected: Int,
)

@Serializable
@SerialName("QuietAlternative")
data class QuietAlternativeDto(
    @SerialName("destination") val destination: DestinationSummaryDto,
    @SerialName("relative_reduction_percent") val relativeReductionPercent: Int? = null,
    @SerialName("extra_travel_minutes") val extraTravelMinutes: Int? = null,
)

@Serializable
@SerialName("QuietNearbyResult")
data class QuietNearbyResultDto(
    @SerialName("reference") val reference: DestinationSummaryDto? = null,
    @SerialName("alternatives") val alternatives: List<QuietAlternativeDto> = emptyList(),
    @SerialName("insufficient_evidence") val insufficientEvidence: Boolean,
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto

@Serializable
@SerialName("CrowdAlertSubscription")
data class CrowdAlertSubscriptionDto(
    @SerialName("id") val id: String,
    @SerialName("destination_id") val destinationId: String,
    @SerialName("destination_name") val destinationName: String,
    @SerialName("threshold") val threshold: String,
    @SerialName("enabled") val enabled: Boolean,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
@SerialName("CrowdAlertCreateRequest")
data class CrowdAlertCreateRequestDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("threshold") val threshold: String,
)

@Serializable
@SerialName("CrowdAlertSubscriptionPage")
data class CrowdAlertSubscriptionPageDto(
    @SerialName("items") override val items: List<CrowdAlertSubscriptionDto> = emptyList(),
    @SerialName("next_cursor") override val nextCursor: String? = null,
) : CursorPageDto<CrowdAlertSubscriptionDto>
