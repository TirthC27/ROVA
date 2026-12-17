package com.rova.core.demo.maps

import com.rova.core.demo.backend.wire.DemoJson
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

/** `demo/maps/packages.json`, generated at build time from the real PMTiles files (ADR-A014). */
@Serializable
data class DemoMapPackages(
    val sourceUrl: String,
    val build: String,
    val basemapSchema: String,
    val attribution: String,
    val licenseName: String,
    val licenseUrl: String,
    val packages: List<DemoMapPackage>,
)

@Serializable
data class DemoMapPackage(
    val regionId: String,
    val packageId: String,
    val slug: String,
    val name: String,
    val assetPath: String,
    val fileName: String,
    val sizeBytes: Long,
    val sha256: String,
    val version: Int,
    val dataAsOf: String,
    val bounds: DemoBounds,
    val minZoom: Int,
    val maxZoom: Int,
    val boundary: JsonObject? = null,
    val boundaryAttribution: String? = null,
)

@Serializable
data class DemoBounds(val minLon: Double, val minLat: Double, val maxLon: Double, val maxLat: Double)

class DemoMapCatalog(val packages: DemoMapPackages) {
    fun byRegion(regionId: String): DemoMapPackage? = packages.packages.firstOrNull { it.regionId == regionId }
    fun byPackage(packageId: String): DemoMapPackage? = packages.packages.firstOrNull { it.packageId == packageId }

    companion object {
        const val PACKAGES_PATH = "demo/maps/packages.json"
        const val STYLE_PATH = "demo/maps/style.json"
        const val ASSET_ROOT = "demo/maps/"

        fun load(assets: DemoAssetSource): DemoMapCatalog =
            DemoMapCatalog(DemoJson.decodeFromString(DemoMapPackages.serializer(), assets.readText(PACKAGES_PATH)))
    }
}
