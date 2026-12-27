package com.rova.core.network.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/*
 * Hand-written DTOs for contracts/openapi.yaml 0.2.0 (ADR-A008, ADR-A203). Conventions, checked by
 * ContractConformanceTest:
 *  - The class-level @SerialName is the contract schema name.
 *  - Property @SerialName values are the contract's snake_case names.
 *  - Required properties have no Kotlin default; optional properties have one.
 *  - Nullable (`anyOf: [T, null]`) properties are Kotlin-nullable; nothing else is.
 *  - Timestamps and dates stay ISO 8601 strings; mappers parse them.
 *  - Crowd numbers never default to zero.
 */

/** Standard error envelope. */
@Serializable
@SerialName("ErrorResponse")
data class ErrorResponseDto(
    @SerialName("code") val code: String,
    @SerialName("message") val message: String,
    @SerialName("request_id") val requestId: String,
    @SerialName("field_errors") val fieldErrors: List<FieldErrorDto>? = null,
)

@Serializable
@SerialName("FieldError")
data class FieldErrorDto(
    @SerialName("field") val field: String,
    @SerialName("code") val code: String,
    @SerialName("message") val message: String,
)

/** FastAPI request validation body, declared for 422 on `/auth/google` and `/auth/refresh`. */
@Serializable
@SerialName("HTTPValidationError")
data class HttpValidationErrorDto(
    @SerialName("detail") val detail: List<ValidationErrorDto> = emptyList(),
)

@Serializable
@SerialName("ValidationError")
data class ValidationErrorDto(
    /** Path to the invalid value: strings and integers. */
    @SerialName("loc") val loc: List<JsonPrimitive>,
    @SerialName("msg") val msg: String,
    @SerialName("type") val type: String,
    @SerialName("input") val input: JsonElement? = null,
    @SerialName("ctx") val ctx: JsonObject = JsonObject(emptyMap()),
)

/** WGS84 point. Never logged. */
@Serializable
@SerialName("GeoPoint")
data class GeoPointDto(
    @SerialName("lat") val lat: Double,
    @SerialName("lon") val lon: Double,
) {
    override fun toString(): String = "GeoPointDto(<redacted>)"
}

@Serializable
@SerialName("BBox")
data class BBoxDto(
    @SerialName("min_lon") val minLon: Double,
    @SerialName("min_lat") val minLat: Double,
    @SerialName("max_lon") val maxLon: Double,
    @SerialName("max_lat") val maxLat: Double,
)

@Serializable
@SerialName("Money")
data class MoneyDto(
    @SerialName("amount_minor") val amountMinor: Long,
    @SerialName("currency") val currency: String,
)

/** Cache freshness metadata. Clients may show cached data until `stale_after`, then mark it stale. */
@Serializable
@SerialName("Freshness")
data class FreshnessDto(
    @SerialName("generated_at") val generatedAt: String,
    @SerialName("as_of") val asOf: String?,
    @SerialName("stale_after") val staleAfter: String?,
    @SerialName("max_age_seconds") val maxAgeSeconds: Long,
)

/** Content attribution (`app__domains__discovery__schemas__Attribution`). */
@Serializable
@SerialName("app__domains__discovery__schemas__Attribution")
data class DiscoveryAttributionDto(
    @SerialName("source_name") val sourceName: String,
    @SerialName("license_name") val licenseName: String,
    @SerialName("license_url") val licenseUrl: String?,
    @SerialName("text") val text: String,
    @SerialName("source_url") val sourceUrl: String?,
    /** Page to link from [text] (OpenStreetMap: the copyright page). 0.6.0. */
    @SerialName("attribution_url") val attributionUrl: String? = null,
    /** ODbL sources only: the ODbL 4.3 notice, shown where source and licence details are listed. 0.6.0. */
    @SerialName("license_notice") val licenseNotice: String? = null,
    /** ODbL sources only: where ROVA offers its OSM-derived database (ROVA-OpenData). Null until published. 0.6.0. */
    @SerialName("database_url") val databaseUrl: String? = null,
)

/** Map package attribution (`app__domains__maps__schemas__Attribution`). */
@Serializable
@SerialName("app__domains__maps__schemas__Attribution")
data class MapAttributionDto(
    @SerialName("text") val text: String,
    @SerialName("license_name") val licenseName: String,
    @SerialName("license_url") val licenseUrl: String?,
)

@Serializable
@SerialName("Photo")
data class PhotoDto(
    @SerialName("id") val id: String,
    @SerialName("url") val url: String,
    @SerialName("thumbnail_url") val thumbnailUrl: String?,
    @SerialName("width") val width: Int?,
    @SerialName("height") val height: Int?,
    @SerialName("author") val author: String,
    @SerialName("attribution") val attribution: DiscoveryAttributionDto,
)

@Serializable
@SerialName("PlaceRef")
data class PlaceRefDto(
    @SerialName("id") val id: String,
    @SerialName("name") val name: String,
    @SerialName("admin_name") val adminName: String?,
    @SerialName("country_code") val countryCode: String,
    @SerialName("kind") val kind: String,
)

/**
 * Crowd contract. `unavailable` means no reliable evidence; it never means quiet or zero visitors.
 * `estimated_visitors` exists only for `observed` data from an authorized source.
 */
@Serializable
@SerialName("CrowdCondition")
data class CrowdConditionDto(
    @SerialName("destination_id") val destinationId: String,
    @SerialName("status") val status: CrowdStatusDto,
    @SerialName("level") val level: CrowdLevelDto?,
    @SerialName("basis") val basis: CrowdBasisDto?,
    @SerialName("estimated_visitors") val estimatedVisitors: Int?,
    @SerialName("confidence") val confidence: ConfidenceDto?,
    @SerialName("reason") val reason: String?,
    @SerialName("as_of") val asOf: String?,
    @SerialName("valid_until") val validUntil: String?,
    /** `rova | besttime` (0.8.0). */
    @SerialName("source") val source: CrowdSourceDto? = null,
    @SerialName("relative_busyness") val relativeBusyness: Int? = null,
    @SerialName("retrieved_at") val retrievedAt: String? = null,
    /** Usual pattern for this hour, never current; only when unavailable (0.10.0). */
    @SerialName("typical") val typical: TypicalNowDto? = null,
)

@Serializable
@SerialName("TypicalNow")
data class TypicalNowDto(
    @SerialName("level") val level: CrowdLevelDto,
    @SerialName("relative_busyness") val relativeBusyness: Int,
    @SerialName("hour_start") val hourStart: String,
    @SerialName("valid_until") val validUntil: String,
    @SerialName("retrieved_at") val retrievedAt: String,
)

@Serializable
@SerialName("Availability")
data class AvailabilityStatusDto(
    @SerialName("status") val status: SectionAvailabilityStatusDto,
    @SerialName("reason") val reason: String? = null,
)
