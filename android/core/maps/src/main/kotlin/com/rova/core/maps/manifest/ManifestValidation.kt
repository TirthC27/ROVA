package com.rova.core.maps.manifest

/** Why a manifest cannot be downloaded. The code is stored as the package failure reason. */
enum class ManifestProblem(val code: String) {
    UNSUPPORTED_FORMAT("unsupported_format"),
    UNSUPPORTED_CLIENT_SCHEMA("unsupported_client_schema"),
    MISSING_TILES("missing_tiles"),
    DUPLICATE_TILES("duplicate_tiles"),
    INVALID_CHECKSUM("invalid_checksum"),
    INVALID_SIZE("invalid_size"),
    SIZE_MISMATCH("size_mismatch"),
    INVALID_URL("invalid_url"),
    INVALID_ID("invalid_id"),
    INVALID_ASSET_PATH("invalid_asset_path"),
}

/**
 * Validates a manifest before any byte is downloaded. Region ID and version become path segments
 * under `files/offline_maps/`, and asset paths come from the server, so all of them are checked
 * against traversal.
 */
object ManifestValidation {
    private val SHA256 = Regex("^[0-9a-f]{64}$")
    private val SAFE_SEGMENT = Regex("^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")

    fun problems(manifest: OfflinePackageManifest): List<ManifestProblem> = buildList {
        if (manifest.format != "pmtiles" || manifest.formatVersion != 3) add(ManifestProblem.UNSUPPORTED_FORMAT)
        if (manifest.minClientSchema > ROVA_OFFLINE_CLIENT_SCHEMA) add(ManifestProblem.UNSUPPORTED_CLIENT_SCHEMA)
        if (!isSafeSegment(manifest.regionId) || !isSafeSegment(manifest.version)) add(ManifestProblem.INVALID_ID)
        val tiles = manifest.assets.count { it.role == AssetRole.TILES }
        if (tiles == 0) add(ManifestProblem.MISSING_TILES)
        if (tiles > 1) add(ManifestProblem.DUPLICATE_TILES)
        if (manifest.assets.any { !SHA256.matches(it.sha256) }) add(ManifestProblem.INVALID_CHECKSUM)
        if (manifest.assets.any { it.sizeBytes <= 0 }) add(ManifestProblem.INVALID_SIZE)
        if (manifest.assets.sumOf { it.sizeBytes } != manifest.totalSizeBytes) add(ManifestProblem.SIZE_MISMATCH)
        if (manifest.assets.any { !isAllowedUrl(it.url) }) add(ManifestProblem.INVALID_URL)
        val paths = manifest.assets.map { installPath(it) }
        if (paths.any { it == null } || paths.toSet().size != paths.size) add(ManifestProblem.INVALID_ASSET_PATH)
    }

    fun isSafeSegment(value: String): Boolean = SAFE_SEGMENT.matches(value) && value != "." && value != ".."

    /**
     * Relative install path inside `files/offline_maps/<regionId>/<version>/`:
     * tiles → `tiles.pmtiles`, style → `style.json`, glyphs → `glyphs/<details.path>`,
     * sprite → `sprite/<details.path>`. Glyph and sprite assets without a valid path are kept
     * under `extra/<sha256>` (downloaded and verified, not used for rendering).
     */
    fun installPath(asset: ManifestAsset): String? = when (asset.role) {
        AssetRole.TILES -> TILES_FILE
        AssetRole.STYLE -> STYLE_FILE
        AssetRole.GLYPHS, AssetRole.SPRITE -> {
            val path = asset.detailsPath
            when {
                path == null -> "extra/${asset.sha256}"
                isSafeRelativePath(path) -> "${if (asset.role == AssetRole.GLYPHS) GLYPHS_DIR else SPRITE_DIR}/$path"
                else -> null
            }
        }
    }

    fun isSafeRelativePath(path: String): Boolean {
        if (path.isEmpty() || path.length > 200 || path.startsWith("/") || path.contains('\\') || path.contains('\u0000')) return false
        val segments = path.split('/')
        return segments.all { it.isNotEmpty() && it != "." && it != ".." && !it.contains(':') }
    }

    /** https everywhere; http is accepted for development servers (the platform cleartext policy still applies). */
    private fun isAllowedUrl(url: String): Boolean {
        val lower = url.lowercase()
        return lower.startsWith("https://") || lower.startsWith("http://")
    }

    const val TILES_FILE = "tiles.pmtiles"
    const val STYLE_FILE = "style.json"
    const val GLYPHS_DIR = "glyphs"
    const val SPRITE_DIR = "sprite"
}
