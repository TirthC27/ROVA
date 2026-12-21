package com.rova.core.data.maps

import com.rova.core.common.result.DataResult
import com.rova.core.data.cache.CacheKeys
import com.rova.core.data.cache.CachedReads
import com.rova.core.data.repository.MapRegionRepository
import com.rova.core.maps.manifest.AssetRole
import com.rova.core.maps.manifest.ManifestAsset
import com.rova.core.maps.manifest.OfflineManifestSource
import com.rova.core.maps.manifest.OfflinePackageManifest
import com.rova.core.maps.manifest.PackageAttribution
import com.rova.core.maps.manifest.PackageEntitlement
import com.rova.core.maps.manifest.PackageKind
import com.rova.core.model.EntityId
import com.rova.core.model.GeoBounds
import com.rova.core.model.MapRegion
import com.rova.core.model.MapRegionManifest
import com.rova.core.model.Page
import com.rova.core.model.TerrainAvailability
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.PageLimits
import com.rova.core.network.call.Timestamps
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.call.toPage
import com.rova.core.network.dto.AssetRoleDto
import com.rova.core.network.dto.EntitlementCheckDto
import com.rova.core.network.dto.MapRegionDetailDto
import com.rova.core.network.dto.PackageKindDto
import com.rova.core.network.dto.PackageManifestDto
import com.rova.core.network.dto.RegionPageDto
import com.rova.core.network.dto.TierDto
import com.rova.core.network.dto.TileEncodingDto
import com.rova.core.network.dto.TileTypeDto
import com.rova.core.network.mapper.toBboxQuery
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.service.MapsService
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import javax.inject.Inject
import javax.inject.Singleton

/**
 * `/maps/regions` and `/maps/regions/{id}` are cached (public catalogue; first pages without a
 * bbox, details per id). Manifests are never cached: their signed URLs are short-lived.
 */
@Singleton
internal class NetworkMapRegionRepository @Inject constructor(
    private val service: MapsService,
    private val cache: CachedReads,
) : MapRegionRepository {
    override suspend fun regions(query: String?, cursor: String?, bounds: GeoBounds?): DataResult<Page<MapRegion>> {
        val q = query?.trim()?.takeIf { it.isNotEmpty() }
        val key = if (cursor == null && bounds == null) CacheKeys.of(CacheKeys.MAP_REGIONS, CacheKeys.hash(q?.lowercase().orEmpty())) else null
        return cache.read(
            key = key,
            serializer = RegionPageDto.serializer(),
            call = { service.listMapRegions(q = q, bbox = bounds?.toBboxQuery(), limit = PageLimits.DISCOVERY_MAX, cursor = cursor) },
            transform = { dto -> dto.toPage { it.toDomain() } },
        )
    }

    override suspend fun region(id: EntityId): DataResult<MapRegion> = cache.read(
        key = CacheKeys.of(CacheKeys.MAP_REGION, id),
        serializer = MapRegionDetailDto.serializer(),
        call = { service.getMapRegion(id) },
        transform = { it.toDomain() },
    )

    override suspend fun manifest(regionId: EntityId): DataResult<MapRegionManifest> =
        safeApiCall({ service.getMapRegionManifest(regionId) }) { it.toDomain() }

    override suspend fun terrainManifest(regionId: EntityId): DataResult<TerrainAvailability> =
        safeApiCall({ service.getTerrainManifest(regionId) }) { it.toDomain() }
}

/**
 * [OfflineManifestSource] for `:core:maps` (ADR-A278): every call requests a fresh manifest, so
 * the downloader gets new signed URLs when the old ones expired. Never cached, never logged.
 */
@Singleton
internal class ApiOfflineManifestSource @Inject constructor(
    private val service: MapsService,
) : OfflineManifestSource {
    override suspend fun fetchManifest(regionId: EntityId): DataResult<OfflinePackageManifest> =
        safeApiCall({ service.getMapRegionManifest(regionId) }) { it.toOfflinePackageManifest() }
}

/**
 * Contract `PackageManifest` to the `:core:maps` package manifest. Values this app version cannot
 * install fail the mapping (`RovaError.Unknown`): an unknown package kind, tile type or tile
 * encoding. An unknown entitlement is treated as Plus and an unknown entitlement check as
 * `offline_entitlement_proof`, so nothing is assumed free. Assets of an unknown role are skipped.
 */
internal fun PackageManifestDto.toOfflinePackageManifest(): OfflinePackageManifest = OfflinePackageManifest(
    regionId = region.id,
    regionName = region.name,
    regionBounds = region.bounds.toDomain(),
    packageId = packageId,
    kind = when (kind) {
        PackageKindDto.BASEMAP_2D -> PackageKind.BASEMAP_2D
        PackageKindDto.TERRAIN_3D -> PackageKind.TERRAIN_3D
        PackageKindDto.UNKNOWN -> throw ContractMappingException("Unknown package kind")
    },
    version = version.toString(),
    format = format,
    formatVersion = formatVersion,
    tileType = when (tileType) {
        TileTypeDto.UNKNOWN -> throw ContractMappingException("Unknown tile type")
        else -> tileType.wire
    },
    tileEncoding = when (tileEncoding) {
        null -> null
        TileEncodingDto.UNKNOWN -> throw ContractMappingException("Unknown tile encoding")
        else -> tileEncoding?.wire
    },
    minZoom = minZoom,
    maxZoom = maxZoom,
    minClientSchema = minClientSchema,
    totalSizeBytes = totalSizeBytes,
    dataAsOf = Timestamps.parseOrNull(dataAsOf),
    entitlement = if (entitlement == TierDto.FREE) PackageEntitlement.FREE else PackageEntitlement.PLUS,
    attribution = PackageAttribution(text = attribution.text, licenseName = attribution.licenseName, licenseUrl = attribution.licenseUrl),
    assets = assets.mapNotNull { asset ->
        val role = when (asset.role) {
            AssetRoleDto.TILES -> AssetRole.TILES
            AssetRoleDto.STYLE -> AssetRole.STYLE
            AssetRoleDto.GLYPHS -> AssetRole.GLYPHS
            AssetRoleDto.RELIEF -> AssetRole.RELIEF
        AssetRoleDto.ROUTING -> AssetRole.ROUTING
            AssetRoleDto.SPRITE -> AssetRole.SPRITE
            AssetRoleDto.UNKNOWN -> return@mapNotNull null
        }
        ManifestAsset(
            role = role,
            url = asset.url,
            urlExpiresAt = Timestamps.parse(asset.urlExpiresAt, "ManifestAsset.url_expires_at"),
            sizeBytes = asset.sizeBytes,
            sha256 = asset.sha256.lowercase(),
            contentType = asset.contentType,
            detailsPath = (asset.details["path"] as? JsonPrimitive)?.takeIf { it.isString }?.contentOrNull,
            flavor = (asset.details["flavor"] as? JsonPrimitive)?.takeIf { it.isString }?.contentOrNull,
        )
    },
    entitlementCheck = when (offlinePolicy.entitlementCheck) {
        EntitlementCheckDto.NONE -> EntitlementCheckDto.NONE.wire
        else -> EntitlementCheckDto.OFFLINE_ENTITLEMENT_PROOF.wire
    },
    generatedAt = Timestamps.parseOrNull(generatedAt),
)
