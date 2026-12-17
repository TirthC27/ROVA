package com.rova.core.network.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/*
 * Hand-written DTOs mirroring the pinned OpenAPI document (ADR-A008). Conventions:
 *  - The class-level @SerialName equals the contract schema name; the conformance test uses it.
 *  - Property @SerialName values are the contract's snake_case names.
 *  - Enum-like values are Strings; mappers convert them and map unknown values safely.
 *  - Nullable properties default to null and lists default to empty, so a missing optional
 *    value never fails decoding. Numbers never default to zero.
 */

@Serializable
@SerialName("Error")
data class ErrorDto(
    @SerialName("code") val code: String,
    @SerialName("message") val message: String,
    @SerialName("request_id") val requestId: String? = null,
    @SerialName("field_errors") val fieldErrors: List<FieldErrorDto>? = null,
)

@Serializable
@SerialName("FieldError")
data class FieldErrorDto(
    @SerialName("field") val field: String,
    @SerialName("message") val message: String,
)

@Serializable
@SerialName("GeoPoint")
data class GeoPointDto(
    @SerialName("lat") val lat: Double,
    @SerialName("lon") val lon: Double,
)

@Serializable
@SerialName("GeoBounds")
data class GeoBoundsDto(
    @SerialName("south") val south: Double,
    @SerialName("west") val west: Double,
    @SerialName("north") val north: Double,
    @SerialName("east") val east: Double,
)

@Serializable
@SerialName("Money")
data class MoneyDto(
    @SerialName("amount_minor") val amountMinor: Long,
    @SerialName("currency") val currency: String,
)

@Serializable
@SerialName("Photo")
data class PhotoDto(
    @SerialName("url") val url: String,
    @SerialName("width") val width: Int? = null,
    @SerialName("height") val height: Int? = null,
    @SerialName("attribution") val attribution: String? = null,
    @SerialName("license") val license: String? = null,
    @SerialName("alt_text") val altText: String? = null,
)

@Serializable
@SerialName("Area")
data class AreaDto(
    @SerialName("id") val id: String,
    @SerialName("name") val name: String,
    @SerialName("parent_name") val parentName: String? = null,
    @SerialName("center") val center: GeoPointDto? = null,
    @SerialName("bounds") val bounds: GeoBoundsDto? = null,
)
