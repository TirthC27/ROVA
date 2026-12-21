from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.core.schemas import ApiModel, BBox


class PackageSummary(ApiModel):
    id: uuid.UUID
    kind: Literal["basemap_2d", "terrain_3d"]
    version: int
    size_bytes: int = Field(description="Total bytes of all assets (calculated from stored files).")
    entitlement: Literal["free", "plus"]
    data_as_of: datetime | None
    published_at: datetime | None


class MapRegion(ApiModel):
    id: uuid.UUID
    slug: str
    name: str
    kind: str
    country_code: str
    bounds: BBox
    boundary_quality: Literal["official", "osm", "bbox_only"] = Field(
        description="bbox_only means no authorized boundary is available; the app must show a rectangle."
    )
    packages: list[PackageSummary]


class MapRegionDetail(MapRegion):
    boundary: dict[str, Any] | None = Field(
        description="Simplified GeoJSON MultiPolygon for the selection preview; null when bbox_only."
    )
    boundary_attribution: str | None


class RegionPage(ApiModel):
    items: list[MapRegion]
    next_cursor: str | None


class ManifestAsset(ApiModel):
    role: Literal["tiles", "style", "glyphs", "sprite", "routing", "relief"]
    url: str = Field(description="Short-lived signed URL. Supports HTTP Range for resumable download.")
    url_expires_at: datetime
    size_bytes: int
    sha256: str = Field(description="Lower-case hex SHA-256 of the complete file; verify after download.")
    content_type: str
    details: dict[str, Any]


class Attribution(ApiModel):
    text: str
    license_name: str
    license_url: str | None


class OfflinePolicy(ApiModel):
    works_offline: Literal[True] = True
    requires_network: Literal[False] = Field(
        default=False, description="Once downloaded and verified, rendering needs no server or tile requests."
    )
    entitlement_check: Literal["none", "offline_entitlement_proof"] = Field(
        description="'none' for free 2D packages. Plus packages require a valid offline entitlement proof "
        "from GET /entitlements (see docs/backend/OFFLINE_ENTITLEMENTS.md)."
    )
    offline_routing: Literal[False] = Field(default=False, description="Map packages contain no routing data.")


class PackageManifest(ApiModel):
    manifest_version: Literal[1] = 1
    region: MapRegion
    package_id: uuid.UUID
    kind: Literal["basemap_2d", "terrain_3d"]
    version: int
    format: Literal["pmtiles"]
    format_version: int
    tile_type: Literal["mvt", "png", "webp"]
    tile_encoding: Literal["terrarium", "mapbox"] | None
    min_zoom: int
    max_zoom: int
    min_client_schema: int
    total_size_bytes: int
    data_as_of: datetime | None
    entitlement: Literal["free", "plus"]
    attribution: Attribution
    assets: list[ManifestAsset]
    offline_policy: OfflinePolicy
    generated_at: datetime


class TerrainManifestResponse(ApiModel):
    availability: Literal["available", "unavailable"]
    reason: str | None
    manifest: PackageManifest | None
