package com.rova.core.network.dto

import com.rova.core.network.call.FreshnessCarrier
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
@SerialName("ConditionsResponse")
data class ConditionsResponseDto(
    @SerialName("items") val items: List<CrowdConditionDto>,
    @SerialName("freshness") override val freshness: FreshnessDto,
    @SerialName("attributions") val attributions: List<DiscoveryAttributionDto> = emptyList(),
) : FreshnessCarrier

/** Venue-level aggregate; never an individual position. */
@Serializable
@SerialName("HeatCell")
data class HeatCellDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("location") val location: GeoPointDto,
    @SerialName("level") val level: CrowdLevelDto,
    @SerialName("status") val status: HeatCellStatusDto,
    @SerialName("confidence") val confidence: ConfidenceDto,
)

@Serializable
@SerialName("HeatmapResponse")
data class HeatmapResponseDto(
    @SerialName("cells") val cells: List<HeatCellDto>,
    @SerialName("freshness") override val freshness: FreshnessDto,
    @SerialName("provider_cells") val providerCells: List<ProviderHeatCellDto> = emptyList(),
    @SerialName("attributions") val attributions: List<DiscoveryAttributionDto> = emptyList(),
) : FreshnessCarrier

@Serializable
@SerialName("ProviderHeatCell")
data class ProviderHeatCellDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("location") val location: GeoPointDto,
    @SerialName("level") val level: CrowdLevelDto,
    @SerialName("relative_busyness") val relativeBusyness: Int,
    @SerialName("as_of") val asOf: String?,
    @SerialName("valid_until") val validUntil: String,
)

/** BestTime typical week (0.8.0). Not live and not a visitor count; no screen uses it yet. */
@Serializable
@SerialName("TypicalWeekResponse")
data class TypicalWeekResponseDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("status") val status: TypicalWeekStatusDto,
    @SerialName("reason") val reason: String?,
    @SerialName("data_type") val dataType: String = "typical_week",
    @SerialName("source") val source: String = "besttime",
    @SerialName("timezone") val timezone: String?,
    @SerialName("retrieved_at") val retrievedAt: String?,
    @SerialName("stale") val stale: Boolean,
    @SerialName("days") val days: List<TypicalDayDto>,
    @SerialName("today") val today: Int?,
    @SerialName("dwell_time_minutes") val dwellTimeMinutes: Map<String, Int>?,
    @SerialName("disclaimer") val disclaimer: String = "",
    @SerialName("attributions") val attributions: List<DiscoveryAttributionDto> = emptyList(),
)

@Serializable
@SerialName("TypicalDay")
data class TypicalDayDto(
    @SerialName("day") val day: Int,
    @SerialName("hours") val hours: List<TypicalHourDto>,
    @SerialName("busy_hours") val busyHours: List<Int>,
    @SerialName("quiet_hours") val quietHours: List<Int>,
    @SerialName("quietest_open_hours") val quietestOpenHours: List<Int>,
    @SerialName("busiest_hours") val busiestHours: List<Int>,
    @SerialName("opening") val opening: List<TypicalOpeningDto>,
    @SerialName("open_24h") val open24h: Boolean,
)

@Serializable
@SerialName("TypicalHour")
data class TypicalHourDto(
    @SerialName("hour") val hour: Int,
    @SerialName("relative_busyness") val relativeBusyness: Int?,
)

@Serializable
@SerialName("TypicalOpening")
data class TypicalOpeningDto(
    @SerialName("opens") val opens: String,
    @SerialName("closes") val closes: String,
)

@Serializable
@SerialName("PredictionWindow")
data class PredictionWindowDto(
    @SerialName("window_start") val windowStart: String,
    @SerialName("window_end") val windowEnd: String,
    @SerialName("level") val level: CrowdLevelDto,
    @SerialName("confidence") val confidence: ConfidenceDto,
)

@Serializable
@SerialName("BestTime")
data class BestTimeDto(
    @SerialName("start") val start: String,
    @SerialName("end") val end: String,
    @SerialName("level") val level: CrowdLevelDto,
)

@Serializable
@SerialName("PredictionResponse")
data class PredictionResponseDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("status") val status: PredictionStatusDto,
    @SerialName("reason") val reason: String?,
    @SerialName("method") val method: String?,
    @SerialName("holdout_accuracy") val holdoutAccuracy: Double?,
    @SerialName("windows") val windows: List<PredictionWindowDto>,
    @SerialName("best_time") val bestTime: BestTimeDto?,
    @SerialName("trained_at") val trainedAt: String?,
    @SerialName("disclaimer") val disclaimer: String = DEFAULT_DISCLAIMER,
) {
    companion object {
        const val DEFAULT_DISCLAIMER: String =
            "Forecast based on past ROVA contributor patterns; estimates may change."
    }
}

@Serializable
@SerialName("QuietReason")
data class QuietReasonDto(
    @SerialName("code") val code: QuietReasonCodeDto,
    @SerialName("text") val text: String,
)

@Serializable
@SerialName("QuietAlternative")
data class QuietAlternativeDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("name") val name: String,
    @SerialName("category") val category: String,
    @SerialName("location") val location: GeoPointDto,
    @SerialName("distance_m") val distanceM: Double,
    @SerialName("distance_from_origin_m") val distanceFromOriginM: Double?,
    @SerialName("crowd") val crowd: CrowdConditionDto,
    @SerialName("verification") val verification: QuietVerificationDto,
    @SerialName("reasons") val reasons: List<QuietReasonDto>,
    @SerialName("score") val score: Double,
    @SerialName("primary_photo_url") val primaryPhotoUrl: String?,
)

@Serializable
@SerialName("QuietNearbyResponse")
data class QuietNearbyResponseDto(
    @SerialName("origin") val origin: GeoPointDto,
    @SerialName("origin_destination_id") val originDestinationId: String?,
    @SerialName("origin_crowd") val originCrowd: CrowdConditionDto?,
    @SerialName("alternatives") val alternatives: List<QuietAlternativeDto>,
    @SerialName("availability") val availability: QuietAvailabilityDto,
    @SerialName("freshness") override val freshness: FreshnessDto,
    /** Distinct data sources of the origin and the alternatives (OpenStreetMap once). 0.7.0. */
    @SerialName("attributions") val attributions: List<DiscoveryAttributionDto> = emptyList(),
) : FreshnessCarrier

@Serializable
@SerialName("AlertCreate")
data class AlertCreateDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("trigger_level") val triggerLevel: AlertTriggerDto,
)

@Serializable
@SerialName("AlertSubscription")
data class AlertSubscriptionDto(
    @SerialName("id") val id: String,
    @SerialName("destination_id") val destinationId: String,
    @SerialName("destination_name") val destinationName: String,
    @SerialName("trigger_level") val triggerLevel: AlertTriggerDto,
    @SerialName("created_at") val createdAt: String,
    @SerialName("last_notified_at") val lastNotifiedAt: String?,
)

/** One opted-in device fix. Never logged. */
@Serializable
@SerialName("ObservationIn")
data class ObservationInDto(
    @SerialName("lat") val lat: Double,
    @SerialName("lon") val lon: Double,
    /** (0, 100] metres. */
    @SerialName("accuracy_m") val accuracyM: Double,
    @SerialName("observed_at") val observedAt: String,
) {
    override fun toString(): String = "ObservationInDto(<redacted>)"
}

/** 1..20 observations. */
@Serializable
@SerialName("ObservationBatch")
data class ObservationBatchDto(
    @SerialName("observations") val observations: List<ObservationInDto>,
)

@Serializable
@SerialName("ObservationResult")
data class ObservationResultDto(
    @SerialName("accepted") val accepted: Int,
    @SerialName("discarded") val discarded: Int,
)
