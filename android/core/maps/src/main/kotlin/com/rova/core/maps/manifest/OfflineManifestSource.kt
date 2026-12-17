package com.rova.core.maps.manifest

import com.rova.core.common.result.DataResult
import com.rova.core.model.EntityId

/**
 * Re-requests a region's current manifest (`GET /api/v1/maps/regions/{region_id}/manifest`),
 * used when a signed download URL has expired mid-download (docs/backend/OFFLINE_ENTITLEMENTS.md).
 *
 * :core:maps never calls Retrofit. The data layer (Lane C) binds the implementation with
 * `@Binds`; until then the optional binding is absent and an expired URL fails the download with
 * the reason `manifest_refresh_unavailable` (the user can retry, which starts from a new manifest).
 */
fun interface OfflineManifestSource {
    suspend fun fetchManifest(regionId: EntityId): DataResult<OfflinePackageManifest>
}
