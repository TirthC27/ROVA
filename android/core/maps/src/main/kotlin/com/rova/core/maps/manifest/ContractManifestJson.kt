package com.rova.core.maps.manifest

import com.rova.core.model.GeoBounds
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import java.time.Instant

/*
 * Wire shape of contract 0.2.0 `PackageManifest` (contracts/openapi.yaml, components/schemas)
 * and its mapping to [OfflinePackageManifest]. :core:network owns the API DTOs (ADR-A008); this
 * copy exists so map manifests from any source (API, demo backend, dev map server) are validated
 * and mapped by one tested function. Lane C may map its own DTO to [OfflinePackageManifest]
 * instead, or pass the raw body to [ContractManifestJson.decode].
 */

@Serializable
data class PackageManifestWire(
    @SerialName("manifest_version") val manifestVersion: Int = 1,
    val region: MapRegionWire,
    @SerialName("package_id") val packageId: String,
    val kind: String,
    val version: Long,
    val format: String,
    @SerialName("format_version") val formatVersion: Int,
    @SerialName("tile_type") val tileType: String,
    @SerialName("tile_encoding") val tileEncoding: String? = null,
    @SerialName("min_zoom") val minZoom: Int,
    @SerialName("max_zoom") val maxZoom: Int,
    @SerialName("min_client_schema") val minClientSchema: Int,
    @SerialName("total_size_bytes") val totalSizeBytes: Long,
    @SerialName("data_as_of") val dataAsOf: String? = null,
    val entitlement: String,
    val attribution: AttributionWire,
    val assets: List<ManifestAssetWire>,
    @SerialName("offline_policy") val offlinePolicy: OfflinePolicyWire,
    @SerialName("generated_at") val generatedAt: String? = null,
)

@Serializable
data class MapRegionWire(
    val id: String,
    val slug: String? = null,
    val name: String,
    val kind: String? = null,
    @SerialName("country_code") val countryCode: String? = null,
    val bounds: BBoxWire? = null,
    @SerialName("boundary_quality") val boundaryQuality: String? = null,
)

@Serializable
data class BBoxWire(
    @SerialName("min_lon") val minLon: Double,
    @SerialName("min_lat") val minLat: Double,
    @SerialName("max_lon") val maxLon: Double,
    @SerialName("max_lat") val maxLat: Double,
)

@Serializable
data class AttributionWire(
    val text: String,
    @SerialName("license_name") val licenseName: String,
    @SerialName("license_url") val licenseUrl: String? = null,
)

@Serializable
data class ManifestAssetWire(
    val role: String,
    val url: String,
    @SerialName("url_expires_at") val urlExpiresAt: String? = null,
    @SerialName("size_bytes") val sizeBytes: Long,
    val sha256: String,
    @SerialName("content_type") val contentType: String,
    val details: JsonObject = JsonObject(emptyMap()),
)

@Serializable
data class OfflinePolicyWire(
    @SerialName("works_offline") val worksOffline: Boolean = true,
    @SerialName("requires_network") val requiresNetwork: Boolean = false,
    @SerialName("entitlement_check") val entitlementCheck: String,
    @SerialName("offline_routing") val offlineRouting: Boolean = false,
)

/** Thrown when a manifest cannot be mapped (unknown enum value, bad timestamp). */
class ManifestFormatException(message: String) : IllegalArgumentException(message)

object ContractManifestJson {
    val json: Json = Json {
        ignoreUnknownKeys = true
        explicitNulls = false
    }

    fun decode(body: String): OfflinePackageManifest = json.decodeFromString(PackageManifestWire.serializer(), body).toDomain()

    fun encode(wire: PackageManifestWire): String = json.encodeToString(PackageManifestWire.serializer(), wire)
}

fun PackageManifestWire.toDomain(): OfflinePackageManifest = OfflinePackageManifest(
    regionId = region.id,
    regionName = region.name,
    regionBounds = region.bounds?.let { GeoBounds(south = it.minLat, west = it.minLon, north = it.maxLat, east = it.maxLon) },
    packageId = packageId,
    kind = when (kind) {
        "basemap_2d" -> PackageKind.BASEMAP_2D
        "terrain_3d" -> PackageKind.TERRAIN_3D
        else -> throw ManifestFormatException("Unknown package kind")
    },
    version = version.toString(),
    format = format,
    formatVersion = formatVersion,
    tileType = tileType,
    tileEncoding = tileEncoding,
    minZoom = minZoom,
    maxZoom = maxZoom,
    minClientSchema = minClientSchema,
    totalSizeBytes = totalSizeBytes,
    dataAsOf = dataAsOf?.let(::parseInstant),
    entitlement = when (entitlement) {
        "free" -> PackageEntitlement.FREE
        "plus" -> PackageEntitlement.PLUS
        else -> throw ManifestFormatException("Unknown entitlement")
    },
    attribution = PackageAttribution(attribution.text, attribution.licenseName, attribution.licenseUrl),
    assets = assets.mapNotNull { asset ->
        // Unknown roles from a newer server are ignored rather than failing the whole package.
        val role = AssetRole.fromWire(asset.role) ?: return@mapNotNull null
        ManifestAsset(
            role = role,
            url = asset.url,
            urlExpiresAt = asset.urlExpiresAt?.let(::parseInstant),
            sizeBytes = asset.sizeBytes,
            sha256 = asset.sha256.lowercase(),
            contentType = asset.contentType,
            detailsPath = (asset.details["path"] as? JsonPrimitive)?.takeIf { it.isString }?.contentOrNull,
            flavor = (asset.details["flavor"] as? JsonPrimitive)?.takeIf { it.isString }?.contentOrNull,
        )
    },
    entitlementCheck = offlinePolicy.entitlementCheck,
    generatedAt = generatedAt?.let(::parseInstant),
)

private fun parseInstant(value: String): Instant = try {
    Instant.parse(value)
} catch (e: java.time.format.DateTimeParseException) {
    // Contract timestamps are ISO 8601 with offset, e.g. 2026-12-17T10:00:00+00:00.
    try {
        java.time.OffsetDateTime.parse(value).toInstant()
    } catch (e2: java.time.format.DateTimeParseException) {
        throw ManifestFormatException("Invalid timestamp")
    }
}
