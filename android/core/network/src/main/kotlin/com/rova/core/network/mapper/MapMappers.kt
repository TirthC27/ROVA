package com.rova.core.network.mapper

import com.rova.core.model.MapRegion
import com.rova.core.model.MapRegionManifest
import com.rova.core.model.Page
import com.rova.core.model.TerrainManifest
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.Timestamps
import com.rova.core.network.call.toPage
import com.rova.core.network.dto.MapRegionDto
import com.rova.core.network.dto.MapRegionManifestDto
import com.rova.core.network.dto.MapRegionPageDto
import com.rova.core.network.dto.TerrainManifestDto

private val SHA256_HEX = Regex("^[0-9a-f]{64}$")

/** `boundary` is kept as the server's GeoJSON text; null means bounds only, never an invented outline. */
fun MapRegionDto.toDomain(): MapRegion = MapRegion(
    id = id,
    name = name,
    parentName = parentName,
    bounds = bounds.toDomain(),
    boundaryGeoJson = boundary?.toString(),
    estimatedSizeBytes = estimatedSizeBytes?.takeIf { it >= 0 },
    latestVersion = latestVersion,
)

fun MapRegionPageDto.toDomain(): Page<MapRegion> = toPage { it.toDomain() }

/**
 * Validates what an offline install depends on. A malformed checksum, a negative size or an
 * unknown required entitlement fails the mapping (`RovaError.Unknown` through safeApiCall):
 * the app must not download a package it cannot verify or entitle correctly.
 */
fun MapRegionManifestDto.toDomain(): MapRegionManifest {
    val checksum = sha256.lowercase()
    if (!SHA256_HEX.matches(checksum)) throw ContractMappingException("Invalid sha256 in manifest")
    if (sizeBytes < 0) throw ContractMappingException("Invalid size_bytes in manifest")
    val entitlement = requiredEntitlement?.let {
        it.toPlusFeatureOrNull() ?: throw ContractMappingException("Unknown required_entitlement in manifest")
    }
    return MapRegionManifest(
        regionId = regionId,
        version = version,
        format = format,
        sizeBytes = sizeBytes,
        sha256 = checksum,
        downloadUrl = downloadUrl,
        downloadExpiresAt = Timestamps.parseOrNull(downloadExpiresAt),
        attribution = attribution,
        license = license,
        requiredEntitlement = entitlement,
        minAppVersion = minAppVersion,
    )
}

fun TerrainManifestDto.toDomain(): TerrainManifest {
    if (minZoom < 0 || maxZoom < minZoom) throw ContractMappingException("Invalid zoom range in terrain manifest")
    return TerrainManifest(
        version = version,
        tileUrlTemplate = tileUrlTemplate,
        encoding = encoding,
        minZoom = minZoom,
        maxZoom = maxZoom,
        coverage = coverage?.toDomain(),
        attribution = attribution,
        license = license,
    )
}
