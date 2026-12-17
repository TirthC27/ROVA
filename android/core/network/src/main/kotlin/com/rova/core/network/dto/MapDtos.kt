package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import com.rova.core.network.call.FreshnessDto
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

// /maps/regions, /maps/regions/{id}/manifest, /maps/terrain/manifest

/** `boundary` is raw GeoJSON (contract schema `GeoJsonGeometry`); null means bounds only. */
@Serializable
@SerialName("MapRegion")
data class MapRegionDto(
    @SerialName("id") val id: String,
    @SerialName("name") val name: String,
    @SerialName("parent_name") val parentName: String? = null,
    @SerialName("bounds") val bounds: GeoBoundsDto,
    @SerialName("boundary") val boundary: JsonObject? = null,
    @SerialName("estimated_size_bytes") val estimatedSizeBytes: Long? = null,
    @SerialName("latest_version") val latestVersion: String? = null,
)

@Serializable
@SerialName("MapRegionPage")
data class MapRegionPageDto(
    @SerialName("items") override val items: List<MapRegionDto> = emptyList(),
    @SerialName("next_cursor") override val nextCursor: String? = null,
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : CursorPageDto<MapRegionDto>, FreshnessDto

@Serializable
@SerialName("MapRegionManifest")
data class MapRegionManifestDto(
    @SerialName("region_id") val regionId: String,
    @SerialName("version") val version: String,
    @SerialName("format") val format: String,
    @SerialName("min_app_version") val minAppVersion: String? = null,
    @SerialName("bounds") val bounds: GeoBoundsDto,
    @SerialName("boundary") val boundary: JsonObject? = null,
    @SerialName("size_bytes") val sizeBytes: Long,
    @SerialName("sha256") val sha256: String,
    @SerialName("download_url") val downloadUrl: String,
    @SerialName("download_expires_at") val downloadExpiresAt: String? = null,
    @SerialName("attribution") val attribution: String,
    @SerialName("license") val license: String,
    @SerialName("license_url") val licenseUrl: String? = null,
    @SerialName("required_entitlement") val requiredEntitlement: String? = null,
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto {
    override fun toString(): String = "MapRegionManifestDto(regionId=$regionId, version=$version, <url redacted>)"
}

@Serializable
@SerialName("TerrainManifest")
data class TerrainManifestDto(
    @SerialName("version") val version: String,
    @SerialName("tile_url_template") val tileUrlTemplate: String,
    @SerialName("encoding") val encoding: String,
    @SerialName("tile_size") val tileSize: Int,
    @SerialName("min_zoom") val minZoom: Int,
    @SerialName("max_zoom") val maxZoom: Int,
    @SerialName("coverage") val coverage: GeoBoundsDto? = null,
    @SerialName("attribution") val attribution: String,
    @SerialName("license") val license: String,
    @SerialName("required_entitlement") val requiredEntitlement: String,
    @SerialName("url_expires_at") val urlExpiresAt: String? = null,
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto
