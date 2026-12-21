package com.rova.core.network.mapper

import com.rova.core.model.BoundaryQuality
import com.rova.core.model.MapAssetRole
import com.rova.core.model.MapPackageAsset
import com.rova.core.model.MapPackageKind
import com.rova.core.model.MapPackageSummary
import com.rova.core.model.MapRegion
import com.rova.core.model.MapRegionManifest
import com.rova.core.model.OfflineEntitlementCheck
import com.rova.core.model.PlusFeature
import com.rova.core.model.TerrainAvailability
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.Timestamps
import com.rova.core.network.dto.AssetRoleDto
import com.rova.core.network.dto.AvailabilityDto
import com.rova.core.network.dto.BoundaryQualityDto
import com.rova.core.network.dto.EntitlementCheckDto
import com.rova.core.network.dto.ManifestAssetDto
import com.rova.core.network.dto.MapRegionDetailDto
import com.rova.core.network.dto.MapRegionDto
import com.rova.core.network.dto.PackageKindDto
import com.rova.core.network.dto.PackageManifestDto
import com.rova.core.network.dto.PackageSummaryDto
import com.rova.core.network.dto.TerrainManifestResponseDto
import com.rova.core.network.dto.TierDto

/** Manifest schema versions this client understands (`manifest_version`, `min_client_schema`). */
const val SUPPORTED_MANIFEST_SCHEMA = 1

/** The only package format in 0.2.0. */
const val PACKAGE_FORMAT_PMTILES = "pmtiles"

/** An unknown boundary quality is treated as `bbox_only`: never claim a real outline. */
fun BoundaryQualityDto.toDomain(): BoundaryQuality = when (this) {
    BoundaryQualityDto.OFFICIAL -> BoundaryQuality.OFFICIAL
    BoundaryQualityDto.OSM -> BoundaryQuality.OSM
    BoundaryQualityDto.BBOX_ONLY, BoundaryQualityDto.UNKNOWN -> BoundaryQuality.BBOX_ONLY
}

private fun PackageKindDto.toDomainOrNull(): MapPackageKind? = when (this) {
    PackageKindDto.BASEMAP_2D -> MapPackageKind.BASEMAP_2D
    PackageKindDto.TERRAIN_3D -> MapPackageKind.TERRAIN_3D
    PackageKindDto.UNKNOWN -> null
}

/**
 * Packages of an unknown kind are dropped. An unknown entitlement is treated as Plus, so the app
 * never offers a download it may not be entitled to; the server still decides.
 */
fun PackageSummaryDto.toDomainOrNull(): MapPackageSummary? = kind.toDomainOrNull()?.let { mappedKind ->
    MapPackageSummary(
        id = id,
        kind = mappedKind,
        version = version,
        sizeBytes = sizeBytes,
        requiresPlus = entitlement != TierDto.FREE,
        dataAsOf = Timestamps.parseOrNull(dataAsOf),
        publishedAt = Timestamps.parseOrNull(publishedAt),
    )
}

private fun List<PackageSummaryDto>.toPackages(): List<MapPackageSummary> = mapNotNull { it.toDomainOrNull() }

private fun List<MapPackageSummary>.latestBasemap(): MapPackageSummary? =
    filter { it.kind == MapPackageKind.BASEMAP_2D }.maxByOrNull { it.version }

fun MapRegionDto.toDomain(): MapRegion {
    val packageList = packages.toPackages()
    val basemap = packageList.latestBasemap()
    return MapRegion(
        id = id,
        name = name,
        parentName = null,
        bounds = bounds.toDomain(),
        boundaryGeoJson = null,
        estimatedSizeBytes = basemap?.sizeBytes,
        latestVersion = basemap?.version?.toString(),
        slug = slug,
        kind = kind,
        countryCode = countryCode,
        boundaryQuality = boundaryQuality.toDomain(),
        packages = packageList,
        boundaryAttribution = null,
    )
}

/** `boundary` is kept as GeoJSON text only when the server has an authorized boundary. */
fun MapRegionDetailDto.toDomain(): MapRegion {
    val packageList = packages.toPackages()
    val basemap = packageList.latestBasemap()
    val quality = boundaryQuality.toDomain()
    return MapRegion(
        id = id,
        name = name,
        parentName = null,
        bounds = bounds.toDomain(),
        boundaryGeoJson = if (quality == BoundaryQuality.BBOX_ONLY) null else boundary?.toString(),
        estimatedSizeBytes = basemap?.sizeBytes,
        latestVersion = basemap?.version?.toString(),
        slug = slug,
        kind = kind,
        countryCode = countryCode,
        boundaryQuality = quality,
        packages = packageList,
        boundaryAttribution = boundaryAttribution,
    )
}

private fun ManifestAssetDto.toDomainOrNull(): MapPackageAsset? {
    val mappedRole = when (role) {
        AssetRoleDto.TILES -> MapAssetRole.TILES
        AssetRoleDto.STYLE -> MapAssetRole.STYLE
        AssetRoleDto.GLYPHS -> MapAssetRole.GLYPHS
        AssetRoleDto.SPRITE -> MapAssetRole.SPRITE
        AssetRoleDto.RELIEF -> MapAssetRole.RELIEF
        AssetRoleDto.ROUTING -> MapAssetRole.ROUTING
        AssetRoleDto.UNKNOWN -> return null
    }
    return MapPackageAsset(
        role = mappedRole,
        url = url,
        urlExpiresAt = Timestamps.parse(urlExpiresAt, "ManifestAsset.url_expires_at"),
        sizeBytes = sizeBytes,
        sha256 = sha256.lowercase(),
        contentType = contentType,
        detailsJson = details.toString(),
    )
}

/**
 * Package manifest to the domain. Fails ([ContractMappingException] -> `RovaError.Unknown`) when
 * the client cannot install the package safely: a format other than PMTiles, a schema newer than
 * [SUPPORTED_MANIFEST_SCHEMA], an unknown package kind, or no `tiles` asset.
 */
fun PackageManifestDto.toDomain(): MapRegionManifest {
    if (format != PACKAGE_FORMAT_PMTILES) throw ContractMappingException("Unsupported package format '$format'")
    if (minClientSchema > SUPPORTED_MANIFEST_SCHEMA) {
        throw ContractMappingException("Manifest needs client schema $minClientSchema; this app supports $SUPPORTED_MANIFEST_SCHEMA")
    }
    val mappedKind = kind.toDomainOrNull() ?: throw ContractMappingException("Unknown package kind")
    val mappedAssets = assets.mapNotNull { it.toDomainOrNull() }
    val tiles = mappedAssets.firstOrNull { it.role == MapAssetRole.TILES }
        ?: throw ContractMappingException("Manifest has no tiles asset")
    val requiresPlus = entitlement != TierDto.FREE
    return MapRegionManifest(
        regionId = region.id,
        version = version.toString(),
        format = format,
        sizeBytes = tiles.sizeBytes,
        sha256 = tiles.sha256,
        downloadUrl = tiles.url,
        downloadExpiresAt = tiles.urlExpiresAt,
        attribution = attribution.text,
        license = attribution.licenseName,
        requiredEntitlement = if (requiresPlus && mappedKind == MapPackageKind.TERRAIN_3D) PlusFeature.TERRAIN_3D else null,
        minAppVersion = null,
        packageId = packageId,
        kind = mappedKind,
        formatVersion = formatVersion,
        tileType = tileType.wire.takeUnless { it.startsWith('\u0000') },
        tileEncoding = tileEncoding?.wire?.takeUnless { it.startsWith('\u0000') },
        minZoom = minZoom,
        maxZoom = maxZoom,
        minClientSchema = minClientSchema,
        totalSizeBytes = totalSizeBytes,
        dataAsOf = Timestamps.parseOrNull(dataAsOf),
        requiresPlus = requiresPlus,
        licenseUrl = attribution.licenseUrl,
        assets = mappedAssets,
        entitlementCheck = if (offlinePolicy.entitlementCheck == EntitlementCheckDto.NONE && !requiresPlus) {
            OfflineEntitlementCheck.NONE
        } else {
            OfflineEntitlementCheck.OFFLINE_ENTITLEMENT_PROOF
        },
        offlineRoutingAvailable = false,
        generatedAt = Timestamps.parseOrNull(generatedAt),
        region = region.toDomain(),
    )
}

/** An unknown availability, or "available" without a manifest, is unavailable. */
fun TerrainManifestResponseDto.toDomain(): TerrainAvailability {
    val manifestDto = manifest
    return if (availability == AvailabilityDto.AVAILABLE && manifestDto != null) {
        TerrainAvailability.Available(manifestDto.toDomain())
    } else {
        TerrainAvailability.Unavailable(reason)
    }
}
