from __future__ import annotations

import json
import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse
from sqlalchemy import Select, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.deps import DB, CurrentUser, PlusUser
from app.core.errors import ApiError, ErrorResponse, not_found, plus_required
from app.core.geo import bbox_envelope, parse_bbox
from app.core.models import DataSource
from app.core.schemas import BBox, cursor_text, cursor_uuid, decode_cursor, encode_cursor
from app.core.storage import local_path, signed_download, verify_local_token
from app.domains.billing.service import has_active_plus
from app.domains.maps.models import MapPackage, MapPackageAsset
from app.domains.maps.models import MapRegion as RegionRow
from app.domains.maps.schemas import (
    Attribution,
    ManifestAsset,
    MapRegion,
    MapRegionDetail,
    OfflinePolicy,
    PackageManifest,
    PackageSummary,
    RegionPage,
    TerrainManifestResponse,
)

router = APIRouter(prefix="/maps", tags=["offline-maps"])
E = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}

_BOUNDS = (
    func.ST_XMin(func.geometry(RegionRow.bounds)),
    func.ST_YMin(func.geometry(RegionRow.bounds)),
    func.ST_XMax(func.geometry(RegionRow.bounds)),
    func.ST_YMax(func.geometry(RegionRow.bounds)),
)


def _region_query() -> Select:
    return select(RegionRow, *_BOUNDS)


async def _packages(session: AsyncSession, region_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[PackageSummary]]:
    if not region_ids:
        return {}
    size = (
        select(func.coalesce(func.sum(MapPackageAsset.size_bytes), 0))
        .where(MapPackageAsset.package_id == MapPackage.id)
        .scalar_subquery()
    )
    rows = (
        await session.execute(
            select(MapPackage, size)
            .where(MapPackage.region_id.in_(region_ids), MapPackage.status == "published")
            .ext(distinct_on(MapPackage.region_id, MapPackage.kind))
            .order_by(MapPackage.region_id, MapPackage.kind, MapPackage.version.desc())
        )
    ).all()
    out: dict[uuid.UUID, list[PackageSummary]] = {}
    for pkg, total in rows:
        out.setdefault(pkg.region_id, []).append(
            PackageSummary(
                id=pkg.id,
                kind=pkg.kind,
                version=pkg.version,
                size_bytes=int(total),
                entitlement=pkg.entitlement,
                data_as_of=pkg.data_as_of,
                published_at=pkg.published_at,
            )
        )
    return out


def _region_out(r: RegionRow, b: tuple, pkgs: list[PackageSummary]) -> MapRegion:
    return MapRegion(
        id=r.id,
        slug=r.slug,
        name=r.name,
        kind=r.kind,
        country_code=r.country_code,
        bounds=BBox(min_lon=b[0], min_lat=b[1], max_lon=b[2], max_lat=b[3]),
        boundary_quality=r.boundary_quality,
        packages=pkgs,
    )


@router.get(
    "/regions",
    response_model=RegionPage,
    responses=E,
    operation_id="listMapRegions",
    summary="Search downloadable map regions by name or bounding box",
)
async def list_regions(
    session: DB,
    q: Annotated[str | None, Query(min_length=2, max_length=80)] = None,
    bbox: str | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: str | None = None,
) -> RegionPage:
    """Neither parameter assumes the user's location. Only regions with at least one published package are
    listed."""
    has_pkg = (
        select(MapPackage.id).where(MapPackage.region_id == RegionRow.id, MapPackage.status == "published").exists()
    )
    query = _region_query().where(has_pkg)
    if q:
        ql = q.lower()
        query = query.where(or_(func.lower(RegionRow.name).op("%")(ql), func.lower(RegionRow.name).contains(ql)))
    if bbox:
        query = query.where(func.ST_Intersects(RegionRow.bounds, bbox_envelope(*parse_bbox(bbox))))
    c = decode_cursor(cursor)
    if c:
        query = query.where(
            or_(
                RegionRow.name > cursor_text(c, "n"),
                (RegionRow.name == cursor_text(c, "n")) & (RegionRow.id > cursor_uuid(c)),
            )
        )
    rows = list((await session.execute(query.order_by(RegionRow.name, RegionRow.id).limit(limit + 1))).all())
    nxt = None
    if len(rows) > limit:
        rows = rows[:limit]
        nxt = encode_cursor({"n": rows[-1][0].name, "id": str(rows[-1][0].id)})
    pk = await _packages(session, [r[0].id for r in rows])
    return RegionPage(items=[_region_out(r[0], r[1:], pk.get(r[0].id, [])) for r in rows], next_cursor=nxt)


@router.get(
    "/regions/{region_id}",
    response_model=MapRegionDetail,
    responses=E,
    operation_id="getMapRegion",
    summary="Region detail with simplified boundary for the selection preview",
)
async def get_region(region_id: uuid.UUID, session: DB) -> MapRegionDetail:
    row = (
        await session.execute(
            _region_query()
            .add_columns(
                func.ST_AsGeoJSON(
                    func.ST_Multi(func.ST_SimplifyPreserveTopology(func.geometry(RegionRow.boundary), 0.0005)), 5
                )
            )
            .where(RegionRow.id == region_id)
        )
    ).first()
    if row is None:
        raise not_found("region")
    r = row[0]
    src = await session.get(DataSource, r.boundary_source_id) if r.boundary_source_id else None
    pk = await _packages(session, [r.id])
    base = _region_out(r, row[1:5], pk.get(r.id, []))
    return MapRegionDetail(
        **base.model_dump(),
        boundary=json.loads(row[5]) if row[5] else None,
        boundary_attribution=src.attribution_text if src else None,
    )


async def _manifest(session: AsyncSession, region_id: uuid.UUID, kind: str) -> PackageManifest | None:
    row = (await session.execute(_region_query().where(RegionRow.id == region_id))).first()
    if row is None:
        raise not_found("region")
    pkg = await session.scalar(
        select(MapPackage)
        .where(MapPackage.region_id == region_id, MapPackage.kind == kind, MapPackage.status == "published")
        .order_by(MapPackage.version.desc())
        .limit(1)
    )
    if pkg is None:
        return None
    assets = (
        await session.scalars(
            select(MapPackageAsset)
            .where(MapPackageAsset.package_id == pkg.id)
            .order_by(MapPackageAsset.role, MapPackageAsset.storage_key)
        )
    ).all()
    src = await session.get(DataSource, pkg.data_source_id)
    assert src is not None
    pk = await _packages(session, [region_id])
    out_assets = []
    for a in assets:
        su = signed_download(a.storage_key)
        out_assets.append(
            ManifestAsset(
                role=a.role,
                url=su.url,
                url_expires_at=su.expires_at,
                size_bytes=a.size_bytes,
                sha256=a.sha256,
                content_type=a.content_type,
                details=a.details,
            )
        )
    return PackageManifest(
        region=_region_out(row[0], row[1:], pk.get(region_id, [])),
        package_id=pkg.id,
        kind=pkg.kind,
        version=pkg.version,
        format=pkg.format,
        format_version=pkg.format_version,
        tile_type=pkg.tile_type,
        tile_encoding=pkg.tile_encoding,
        min_zoom=pkg.min_zoom,
        max_zoom=pkg.max_zoom,
        min_client_schema=pkg.min_client_schema,
        total_size_bytes=sum(a.size_bytes for a in assets),
        data_as_of=pkg.data_as_of,
        entitlement=pkg.entitlement,
        attribution=Attribution(
            text=src.attribution_text
            + "".join(
                " ? " + a.details["attribution"]
                for a in assets
                if a.role in {"relief", "routing"} and a.details and isinstance(a.details.get("attribution"), str)
            ),
            license_name=src.license_name,
            license_url=src.license_url,
        ),
        assets=out_assets,
        offline_policy=OfflinePolicy(
            entitlement_check="none" if pkg.entitlement == "free" else "offline_entitlement_proof"
        ),
        generated_at=utcnow(),
    )


@router.get(
    "/regions/{region_id}/manifest",
    response_model=PackageManifest,
    responses=E,
    operation_id="getMapRegionManifest",
    summary="Download manifest for the region's standard 2D map",
)
async def region_manifest(region_id: uuid.UUID, p: CurrentUser, session: DB) -> PackageManifest:
    m = await _manifest(session, region_id, "basemap_2d")
    if m is None:
        raise ApiError(404, "package_not_available", "No published 2D map package exists for this region yet.")
    if m.entitlement == "plus" and not await has_active_plus(session, p.user_id):
        raise plus_required()
    return m


@router.get(
    "/terrain/manifest",
    response_model=TerrainManifestResponse,
    responses=E,
    operation_id="getTerrainManifest",
    summary="ROVA Plus: advanced 3D terrain package manifest",
)
async def terrain_manifest(region_id: uuid.UUID, p: PlusUser, session: DB) -> TerrainManifestResponse:
    """Standalone Plus map feature (raster-dem PMTiles). Not related to trekking or routing."""
    m = await _manifest(session, region_id, "terrain_3d")
    if m is None:
        return TerrainManifestResponse(
            availability="unavailable", reason="no_terrain_package_for_region", manifest=None
        )
    return TerrainManifestResponse(availability="available", reason=None, manifest=m)


@router.get(
    "/files/{token}",
    responses={200: {"content": {"application/octet-stream": {}}}, **E},
    operation_id="downloadMapFile",
    summary="Signed, resumable file download (local storage backend)",
    response_class=FileResponse,
)
async def download(token: str) -> FileResponse:
    """Only active when ROVA_STORAGE_BACKEND=local. Honours `Range` for resumable downloads."""
    if get_settings().storage_backend != "local":
        raise not_found("file")
    key = verify_local_token(token)
    path = local_path(key)
    if not path.is_file():
        raise not_found("file")
    return FileResponse(path, filename=path.name, headers={"Cache-Control": "private, max-age=3600"})
