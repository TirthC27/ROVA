package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
@SerialName("PackageSummary")
data class PackageSummaryDto(
    @SerialName("id") val id: String,
    @SerialName("kind") val kind: PackageKindDto,
    @SerialName("version") val version: Int,
    /** Total bytes of all assets. */
    @SerialName("size_bytes") val sizeBytes: Long,
    @SerialName("entitlement") val entitlement: TierDto,
    @SerialName("data_as_of") val dataAsOf: String?,
    @SerialName("published_at") val publishedAt: String?,
)

@Serializable
@SerialName("MapRegion")
data class MapRegionDto(
    @SerialName("id") val id: String,
    @SerialName("slug") val slug: String,
    @SerialName("name") val name: String,
    @SerialName("kind") val kind: String,
    @SerialName("country_code") val countryCode: String,
    @SerialName("bounds") val bounds: BBoxDto,
    /** `bbox_only`: no authorized boundary; the app must show a rectangle. */
    @SerialName("boundary_quality") val boundaryQuality: BoundaryQualityDto,
    @SerialName("packages") val packages: List<PackageSummaryDto>,
)

@Serializable
@SerialName("MapRegionDetail")
data class MapRegionDetailDto(
    @SerialName("id") val id: String,
    @SerialName("slug") val slug: String,
    @SerialName("name") val name: String,
    @SerialName("kind") val kind: String,
    @SerialName("country_code") val countryCode: String,
    @SerialName("bounds") val bounds: BBoxDto,
    @SerialName("boundary_quality") val boundaryQuality: BoundaryQualityDto,
    @SerialName("packages") val packages: List<PackageSummaryDto>,
    /** Simplified GeoJSON MultiPolygon; null when `bbox_only`. */
    @SerialName("boundary") val boundary: JsonObject?,
    @SerialName("boundary_attribution") val boundaryAttribution: String?,
)

@Serializable
@SerialName("RegionPage")
data class RegionPageDto(
    @SerialName("items") override val items: List<MapRegionDto>,
    @SerialName("next_cursor") override val nextCursor: String?,
) : CursorPageDto<MapRegionDto>

/** One package file. [url] is short-lived and Range-capable. */
@Serializable
@SerialName("ManifestAsset")
data class ManifestAssetDto(
    @SerialName("role") val role: AssetRoleDto,
    @SerialName("url") val url: String,
    @SerialName("url_expires_at") val urlExpiresAt: String,
    @SerialName("size_bytes") val sizeBytes: Long,
    /** Lower-case hex SHA-256 of the complete file. */
    @SerialName("sha256") val sha256: String,
    @SerialName("content_type") val contentType: String,
    @SerialName("details") val details: JsonObject,
) {
    override fun toString(): String = "ManifestAssetDto(role=$role, sizeBytes=$sizeBytes, url=<redacted>)"
}

@Serializable
@SerialName("OfflinePolicy")
data class OfflinePolicyDto(
    @SerialName("works_offline") val worksOffline: Boolean = true,
    @SerialName("requires_network") val requiresNetwork: Boolean = false,
    @SerialName("entitlement_check") val entitlementCheck: EntitlementCheckDto,
    @SerialName("offline_routing") val offlineRouting: Boolean = false,
)

@Serializable
@SerialName("PackageManifest")
data class PackageManifestDto(
    @SerialName("manifest_version") val manifestVersion: Int = 1,
    @SerialName("region") val region: MapRegionDto,
    @SerialName("package_id") val packageId: String,
    @SerialName("kind") val kind: PackageKindDto,
    @SerialName("version") val version: Int,
    /** Always `pmtiles`. */
    @SerialName("format") val format: String,
    @SerialName("format_version") val formatVersion: Int,
    @SerialName("tile_type") val tileType: TileTypeDto,
    @SerialName("tile_encoding") val tileEncoding: TileEncodingDto?,
    @SerialName("min_zoom") val minZoom: Int,
    @SerialName("max_zoom") val maxZoom: Int,
    @SerialName("min_client_schema") val minClientSchema: Int,
    @SerialName("total_size_bytes") val totalSizeBytes: Long,
    @SerialName("data_as_of") val dataAsOf: String?,
    @SerialName("entitlement") val entitlement: TierDto,
    @SerialName("attribution") val attribution: MapAttributionDto,
    @SerialName("assets") val assets: List<ManifestAssetDto>,
    @SerialName("offline_policy") val offlinePolicy: OfflinePolicyDto,
    @SerialName("generated_at") val generatedAt: String,
)

@Serializable
@SerialName("TerrainManifestResponse")
data class TerrainManifestResponseDto(
    @SerialName("availability") val availability: AvailabilityDto,
    @SerialName("reason") val reason: String?,
    @SerialName("manifest") val manifest: PackageManifestDto?,
)
