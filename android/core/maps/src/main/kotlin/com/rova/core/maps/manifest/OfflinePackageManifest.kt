package com.rova.core.maps.manifest

import com.rova.core.model.EntityId
import com.rova.core.model.GeoBounds
import java.time.Instant

/**
 * Offline package manifest as published by contract 0.2.0 (`PackageManifest`, ADR-B010):
 * one PMTiles archive plus optional style, glyph and sprite assets, each with a short-lived
 * signed URL, size and SHA-256.
 *
 * `com.rova.core.model.MapRegionManifest` predates the canonical contract and has a single
 * download URL, so the offline package manager uses this complete type (ADR-A301).
 */
data class OfflinePackageManifest(
    val regionId: EntityId,
    val regionName: String,
    val regionBounds: GeoBounds?,
    val packageId: EntityId,
    val kind: PackageKind,
    /** Contract `version` (integer), kept as its decimal string. */
    val version: String,
    /** Contract `format`; only "pmtiles" is supported. */
    val format: String,
    val formatVersion: Int,
    /** "mvt", "png" or "webp". */
    val tileType: String,
    /** "terrarium" or "mapbox" for raster-dem packages, otherwise null. */
    val tileEncoding: String?,
    val minZoom: Int,
    val maxZoom: Int,
    val minClientSchema: Int,
    val totalSizeBytes: Long,
    val dataAsOf: Instant?,
    val entitlement: PackageEntitlement,
    val attribution: PackageAttribution,
    val assets: List<ManifestAsset>,
    /** "none" for free 2D packages, "offline_entitlement_proof" for Plus packages. */
    val entitlementCheck: String,
    val generatedAt: Instant?,
) {
    val tilesAsset: ManifestAsset? get() = assets.firstOrNull { it.role == AssetRole.TILES }
}

enum class PackageKind { BASEMAP_2D, TERRAIN_3D }

enum class PackageEntitlement { FREE, PLUS }

enum class AssetRole(val wire: String) {
    TILES("tiles"),
    STYLE("style"),
    GLYPHS("glyphs"),
    SPRITE("sprite"),
    ROUTING("routing"),
    RELIEF("relief"),
    ;

    companion object {
        fun fromWire(value: String): AssetRole? = entries.firstOrNull { it.wire == value }
    }
}

/** Attribution and licence that must be displayed wherever the package is rendered. */
data class PackageAttribution(
    val text: String,
    val licenseName: String,
    val licenseUrl: String?,
)

data class ManifestAsset(
    val role: AssetRole,
    /** Short-lived signed URL that supports HTTP Range. */
    val url: String,
    val urlExpiresAt: Instant?,
    val sizeBytes: Long,
    /** Lower-case hex SHA-256 of the complete file. */
    val sha256: String,
    val contentType: String,
    /**
     * Relative install path for glyph and sprite assets, from contract `details.path`
     * (for example `Noto Sans Regular/0-255.pbf` or `sprite@2x.png`). Null for tiles and style.
     */
    val detailsPath: String?,
    /**
     * Contract 0.3.0 `details.flavor` of a style asset (`light` or `dark`). Null for other roles
     * and for single-style packages.
     */
    val flavor: String? = null,
) {
    /**
     * Contract 0.3.0 ships the styles, `glyphs.zip` and `sprites.zip` as assets shared by every
     * region (same SHA-256). They are stored once under `offline_maps/.shared/<sha256>/`.
     */
    val isShared: Boolean get() = ManifestValidation.installPath(this)?.let(ManifestValidation::isShared) == true
}

/** Supported client schema for [OfflinePackageManifest.minClientSchema]. */
const val ROVA_OFFLINE_CLIENT_SCHEMA: Int = 1
