package com.rova.core.network.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

/*
 * Venue presence (contract 0.9.0): `GET /geofences`, `POST /crowds/presence`, `GET /crowds/presence`.
 * No presence DTO has a coordinate or device identifier field.
 */

@Serializable(with = PresenceBoundaryTypeDto.Serializer::class)
enum class PresenceBoundaryTypeDto(override val wire: String) : WireEnum {
    MAPPED("mapped"), ASSOCIATED("associated"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<PresenceBoundaryTypeDto>("PresenceBoundaryType", PresenceBoundaryTypeDto.entries, PresenceBoundaryTypeDto.UNKNOWN)
}

@Serializable(with = PresenceBoundaryConfidenceDto.Serializer::class)
enum class PresenceBoundaryConfidenceDto(override val wire: String) : WireEnum {
    HIGH("high"), MEDIUM("medium"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<PresenceBoundaryConfidenceDto>(
        "PresenceBoundaryConfidence",
        PresenceBoundaryConfidenceDto.entries,
        PresenceBoundaryConfidenceDto.UNKNOWN,
    )
}

@Serializable(with = PresenceEventTypeDto.Serializer::class)
enum class PresenceEventTypeDto(override val wire: String) : WireEnum {
    CONFIRMED_PRESENCE("confirmed_presence"), PRESENCE_HEARTBEAT("presence_heartbeat"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<PresenceEventTypeDto>("PresenceEventType", PresenceEventTypeDto.entries, PresenceEventTypeDto.UNKNOWN)
}

@Serializable(with = PresenceAccuracyBandDto.Serializer::class)
enum class PresenceAccuracyBandDto(override val wire: String) : WireEnum {
    HIGH("high"), MEDIUM("medium"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<PresenceAccuracyBandDto>("PresenceAccuracyBand", PresenceAccuracyBandDto.entries, PresenceAccuracyBandDto.UNKNOWN)
}

@Serializable(with = PresenceResultStatusDto.Serializer::class)
enum class PresenceResultStatusDto(override val wire: String) : WireEnum {
    ACCEPTED("accepted"), DUPLICATE("duplicate"), TOO_SOON("too_soon"), STALE("stale"), SUPERSEDED("superseded"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<PresenceResultStatusDto>("PresenceResultStatus", PresenceResultStatusDto.entries, PresenceResultStatusDto.UNKNOWN)
}

@Serializable(with = CommunityPresenceStatusDto.Serializer::class)
enum class CommunityPresenceStatusDto(override val wire: String) : WireEnum {
    AVAILABLE("available"), INSUFFICIENT_DATA("insufficient_data"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<CommunityPresenceStatusDto>("CommunityPresenceStatus", CommunityPresenceStatusDto.entries, CommunityPresenceStatusDto.UNKNOWN)
}

@Serializable(with = CommunityPresenceReasonDto.Serializer::class)
enum class CommunityPresenceReasonDto(override val wire: String) : WireEnum {
    DISPLAY_DISABLED("display_disabled"), BELOW_THRESHOLD("below_threshold"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<CommunityPresenceReasonDto>("CommunityPresenceReason", CommunityPresenceReasonDto.entries, CommunityPresenceReasonDto.UNKNOWN)
}

@Serializable(with = ContributorBandDto.Serializer::class)
enum class ContributorBandDto(override val wire: String) : WireEnum {
    FROM_10("10-24"), FROM_25("25-99"), FROM_100("100+"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<ContributorBandDto>("ContributorBand", ContributorBandDto.entries, ContributorBandDto.UNKNOWN)
}

@Serializable(with = PresenceFreshnessDto.Serializer::class)
enum class PresenceFreshnessDto(override val wire: String) : WireEnum {
    FRESH("fresh"), RECENT("recent"), UNKNOWN(UNKNOWN_WIRE);

    object Serializer : WireEnumSerializer<PresenceFreshnessDto>("PresenceFreshness", PresenceFreshnessDto.entries, PresenceFreshnessDto.UNKNOWN)
}

@Serializable
@SerialName("GeofenceCellResponse")
data class GeofenceCellResponseDto(
    @SerialName("cell") val cell: String,
    @SerialName("venues") val venues: List<GeofenceVenueDto>,
    @SerialName("truncated") val truncated: Boolean,
    @SerialName("policy") val policy: PresencePolicyDto,
    @SerialName("attributions") val attributions: List<DiscoveryAttributionDto>,
)

@Serializable
@SerialName("GeofenceVenue")
data class GeofenceVenueDto(
    @SerialName("venue_id") val venueId: String,
    @SerialName("category") val category: String,
    @SerialName("location") val location: GeoPointDto,
    @SerialName("geometry") val geometry: JsonObject,
    @SerialName("boundary_type") val boundaryType: PresenceBoundaryTypeDto,
    @SerialName("boundary_confidence") val boundaryConfidence: PresenceBoundaryConfidenceDto,
    @SerialName("boundary_version") val boundaryVersion: String,
    @SerialName("contribution_eligible") val contributionEligible: Boolean,
    @SerialName("monitoring") val monitoring: MonitoringCircleDto,
)

@Serializable
@SerialName("MonitoringCircle")
data class MonitoringCircleDto(
    @SerialName("center") val center: GeoPointDto,
    @SerialName("radius_m") val radiusM: Int,
)

@Serializable
@SerialName("PresencePolicy")
data class PresencePolicyDto(
    @SerialName("min_dwell_seconds") val minDwellSeconds: Int,
    @SerialName("heartbeat_interval_seconds") val heartbeatIntervalSeconds: Int,
    @SerialName("fresh_window_seconds") val freshWindowSeconds: Int,
    @SerialName("expiry_grace_seconds") val expiryGraceSeconds: Int,
    @SerialName("queue_expiry_seconds") val queueExpirySeconds: Int,
    @SerialName("observation_bucket_seconds") val observationBucketSeconds: Int,
    @SerialName("max_accuracy_m") val maxAccuracyM: Int,
)

@Serializable
@SerialName("PresenceEventIn")
data class PresenceEventInDto(
    @SerialName("venue_id") val venueId: String,
    @SerialName("event_id") val eventId: String,
    @SerialName("boundary_version") val boundaryVersion: String,
    @SerialName("event_type") val eventType: PresenceEventTypeDto,
    @SerialName("observation_window") val observationWindow: String,
    @SerialName("accuracy_band") val accuracyBand: PresenceAccuracyBandDto,
    /** Generation of the authorization the observation was made under; never updated afterwards (0.12.0). */
    @SerialName("consent_generation") val consentGeneration: Int? = null,
)

@Serializable
@SerialName("PresenceEventResult")
data class PresenceEventResultDto(
    @SerialName("event_id") val eventId: String,
    @SerialName("status") val status: PresenceResultStatusDto,
    @SerialName("expires_at") val expiresAt: String?,
    @SerialName("next_heartbeat_seconds") val nextHeartbeatSeconds: Int,
    @SerialName("server_time") val serverTime: String,
    /** The account's current generation (0.12.0). */
    @SerialName("consent_generation") val consentGeneration: Int = 1,
)

@Serializable
@SerialName("CommunityPresence")
data class CommunityPresenceDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("status") val status: CommunityPresenceStatusDto,
    @SerialName("reason") val reason: CommunityPresenceReasonDto?,
    @SerialName("contributor_band") val contributorBand: ContributorBandDto?,
    @SerialName("freshness") val freshness: PresenceFreshnessDto?,
    @SerialName("window_seconds") val windowSeconds: Int,
    @SerialName("as_of") val asOf: String?,
)
