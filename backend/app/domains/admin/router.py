"""Internal admin API (no admin frontend). Every mutation is audited. Requires the `admin` role
(creator review also allows `reviewer`)."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse
from pydantic import Field
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert

from app.core import audit, jobs
from app.core.config import get_settings
from app.core.db import utcnow
from app.core.deps import DB, AdminUser, ReviewerUser
from app.core.errors import ApiError, ErrorResponse, conflict, not_found
from app.core.models import DataSource
from app.core.schemas import ApiModel
from app.core.storage import local_path, validate_key
from app.domains.billing.models import BillingEvent, Entitlement, Plan, PlanProviderProduct, Purchase
from app.domains.creators import service as creators
from app.domains.creators.models import (
    Creator,
    CreatorApplication,
    CreatorRewardEligibility,
    ReferralAttribution,
)
from app.domains.discovery.models import Destination, DestinationPhoto, LocalAwarenessReport
from app.domains.maps.models import MapPackage, MapPackageAsset, MapRegion
from app.domains.users import lifecycle
from app.ops import status as ops_status

router = APIRouter(prefix="/internal/admin", tags=["internal-admin"])
E = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


def _rid(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


class Decision(ApiModel):
    note: str | None = Field(default=None, max_length=500)


class AdminApplication(ApiModel):
    id: uuid.UUID
    user_id: uuid.UUID
    status: str
    full_name: str
    contact_email: str
    instagram_handle: str | None
    x_handle: str | None
    audience_range: str
    submitted_at: datetime


class Ok(ApiModel):
    ok: Literal[True] = True
    id: str | None = None


# --- Creators -------------------------------------------------------------------------------


@router.get(
    "/creators/applications",
    response_model=list[AdminApplication],
    responses=E,
    operation_id="adminListCreatorApplications",
)
async def list_applications(
    _: ReviewerUser,
    session: DB,
    status: Literal["pending", "approved", "rejected", "withdrawn"] = "pending",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[AdminApplication]:
    query = select(CreatorApplication).where(CreatorApplication.status == status)
    if status == "pending":
        # The review queue leaves out applicants being deleted: they cannot be approved, and they return if the
        # account is restored. Decided and withdrawn applications stay listed as records. Filtered before the limit.
        query = query.where(~lifecycle.user_has_status(CreatorApplication.user_id, *lifecycle.DELETION_STATES))
    rows = (await session.scalars(query.order_by(CreatorApplication.submitted_at).limit(limit))).all()
    return [AdminApplication.model_validate(r) for r in rows]


@router.post(
    "/creators/applications/{application_id}/approve",
    response_model=Ok,
    responses=E,
    operation_id="adminApproveCreator",
    summary="Approve (capacity enforced in the database)",
)
async def approve(application_id: uuid.UUID, body: Decision, p: ReviewerUser, session: DB, request: Request) -> Ok:
    c = await creators.approve(session, application_id, p.user_id, body.note, _rid(request))
    await session.commit()
    return Ok(id=str(c.id))


@router.post(
    "/creators/applications/{application_id}/reject", response_model=Ok, responses=E, operation_id="adminRejectCreator"
)
async def reject(application_id: uuid.UUID, body: Decision, p: ReviewerUser, session: DB, request: Request) -> Ok:
    await creators.reject(session, application_id, p.user_id, body.note, _rid(request))
    await session.commit()
    return Ok(id=str(application_id))


class EndCreator(ApiModel):
    status: Literal["suspended", "revoked"]
    reason: str = Field(min_length=3, max_length=300)


@router.post(
    "/creators/{creator_id}/end",
    response_model=Ok,
    responses=E,
    operation_id="adminEndCreator",
    summary="Suspend or revoke a creator (complimentary Plus is revoked)",
)
async def end_creator(creator_id: uuid.UUID, body: EndCreator, p: AdminUser, session: DB, request: Request) -> Ok:
    await creators.end_creator(session, creator_id, body.status, p.user_id, body.reason, _rid(request))
    await session.commit()
    return Ok(id=str(creator_id))


class ProgrammeUpdate(ApiModel):
    terms_version: str | None = Field(default=None, min_length=1, max_length=32)
    terms_url: str | None = Field(default=None, pattern=r"^https://")
    capacity: int | None = Field(default=None, ge=0, le=100_000)


@router.patch("/creators/programme", response_model=Ok, responses=E, operation_id="adminUpdateCreatorProgramme")
async def update_programme(body: ProgrammeUpdate, p: AdminUser, session: DB, request: Request) -> Ok:
    prog = await session.get(type(await creators.programme(session)), 1, with_for_update=True)
    assert prog is not None
    changes = body.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(prog, k, v)
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action="creator_programme.updated",
        request_id=_rid(request),
        details=changes,
    )
    await session.commit()
    return Ok()


class RewardReview(ApiModel):
    status: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=500)


@router.get("/creators/rewards", responses=E, operation_id="adminListRewardEligibility")
async def list_rewards(_: AdminUser, session: DB) -> list[dict[str, Any]]:
    rows = (
        await session.scalars(select(CreatorRewardEligibility).order_by(CreatorRewardEligibility.qualified_at))
    ).all()
    return [
        {
            "id": str(r.id),
            "creator_id": str(r.creator_id),
            "reward": r.reward,
            "status": r.status,
            "active_paying_subscribers": r.active_paying_subscribers,
            "qualified_at": r.qualified_at.isoformat(),
        }
        for r in rows
    ]


@router.post(
    "/creators/rewards/{eligibility_id}/review",
    response_model=Ok,
    responses=E,
    operation_id="adminReviewReward",
    summary="Record review outcome (no booking or payout is automated)",
)
async def review_reward(
    eligibility_id: uuid.UUID, body: RewardReview, p: AdminUser, session: DB, request: Request
) -> Ok:
    r = await session.get(CreatorRewardEligibility, eligibility_id, with_for_update=True)
    if r is None:
        raise not_found("eligibility")
    if r.status != "pending_review":
        raise conflict("already_reviewed", "Already reviewed.")
    r.status, r.reviewed_at, r.reviewer_user_id, r.review_note = body.status, utcnow(), p.user_id, body.note
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action="creator.reward_reviewed",
        target_type="creator_reward",
        target_id=r.id,
        request_id=_rid(request),
        details={"status": body.status},
    )
    await session.commit()
    return Ok()


@router.get(
    "/abuse/referrals",
    responses=E,
    operation_id="adminReferralAbuseReport",
    summary="Creators ranked by reversed/converted referral ratio",
)
async def referral_abuse(_: AdminUser, session: DB) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            select(
                Creator.id,
                Creator.referral_code,
                func.count().filter(ReferralAttribution.status == "converted"),
                func.count().filter(ReferralAttribution.status == "reversed"),
                func.count(),
            )
            .join(ReferralAttribution, ReferralAttribution.creator_id == Creator.id)
            .group_by(Creator.id)
            .order_by(func.count().filter(ReferralAttribution.status == "reversed").desc())
            .limit(100)
        )
    ).all()
    return [
        {"creator_id": str(i), "referral_code": c, "converted": cv, "reversed": rv, "joined": total}
        for i, c, cv, rv, total in rows
    ]


# --- Content moderation & destination integrity ---------------------------------------------


class Moderate(ApiModel):
    action: Literal["restore", "remove"]


@router.get("/abuse/local-awareness", responses=E, operation_id="adminFlaggedLocalAwareness")
async def flagged(_: AdminUser, session: DB) -> list[dict[str, Any]]:
    rows = (
        await session.scalars(
            select(LocalAwarenessReport)
            .where(LocalAwarenessReport.status == "hidden_pending_review")
            .order_by(LocalAwarenessReport.updated_at)
        )
    ).all()
    return [
        {"id": str(r.id), "title": r.title, "body": r.body, "flags": r.flag_count, "category": r.category} for r in rows
    ]


@router.post(
    "/abuse/local-awareness/{report_id}", response_model=Ok, responses=E, operation_id="adminModerateLocalAwareness"
)
async def moderate(report_id: uuid.UUID, body: Moderate, p: AdminUser, session: DB, request: Request) -> Ok:
    r = await session.get(LocalAwarenessReport, report_id)
    if r is None:
        raise not_found("report")
    r.status = "published" if body.action == "restore" else "removed"
    if body.action == "restore":
        r.flag_count = 0
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action=f"local_awareness.{body.action}",
        target_type="local_awareness_report",
        target_id=r.id,
        request_id=_rid(request),
    )
    await session.commit()
    return Ok()


class DestinationAdminUpdate(ApiModel):
    is_hidden_gem: bool | None = None
    status: Literal["active", "inactive"] | None = None


@router.patch(
    "/destinations/{destination_id}",
    response_model=Ok,
    responses=E,
    operation_id="adminUpdateDestination",
    summary="Curate Hidden Gems / deactivate a destination",
)
async def update_destination(
    destination_id: uuid.UUID, body: DestinationAdminUpdate, p: AdminUser, session: DB, request: Request
) -> Ok:
    d = await session.get(Destination, destination_id)
    if d is None:
        raise not_found("destination")
    changes = body.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(d, k, v)
    if changes.get("status") == "inactive" and d.inactive_reason == "source_removed":
        d.inactive_reason = None  # now an editorial withdrawal: an import must not reactivate it (FIX B)
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action="destination.updated",
        target_type="destination",
        target_id=d.id,
        request_id=_rid(request),
        details=changes,
    )
    await session.commit()
    return Ok()


@router.get("/destinations/integrity", responses=E, operation_id="adminDestinationIntegrity")
async def integrity(_: AdminUser, session: DB) -> dict[str, Any]:
    has_photo = select(DestinationPhoto.id).where(DestinationPhoto.destination_id == Destination.id).exists()
    q = lambda *w: select(func.count()).select_from(Destination).where(*w)  # noqa: E731
    return {
        "active": await session.scalar(q(Destination.status == "active")),
        "inactive": await session.scalar(q(Destination.status == "inactive")),
        "active_without_photo": await session.scalar(q(Destination.status == "active", ~has_photo)),
        "active_without_description": await session.scalar(
            q(Destination.status == "active", Destination.description.is_(None))
        ),
        "hidden_gems": await session.scalar(q(Destination.is_hidden_gem.is_(True))),
        "with_verified_hours": await session.scalar(q(Destination.hours_verified_at.is_not(None))),
        "by_source": dict(
            (
                await session.execute(
                    select(DataSource.key, func.count())
                    .join(Destination, Destination.source_id == DataSource.id)
                    .group_by(DataSource.key)
                )
            ).all()
        ),
    }


@router.get("/providers", responses=E, operation_id="adminProviderHealth", summary="Data provider health")
async def providers(_: AdminUser, session: DB) -> list[dict[str, Any]]:
    rows = (await session.scalars(select(DataSource).order_by(DataSource.key))).all()
    return [
        {
            "key": s.key,
            "kind": s.kind,
            "active": s.active,
            "license": s.license_name,
            "last_success_at": s.last_success_at,
            "last_error_at": s.last_error_at,
            "last_error": s.last_error,
        }
        for s in rows
    ]


# --- Billing ---------------------------------------------------------------------------------


class PlanProductIn(ApiModel):
    plan_code: str
    provider: Literal["google_play"]
    product_id: str = Field(min_length=1, max_length=150)
    base_plan_id: str | None = Field(default=None, max_length=150)


@router.post(
    "/billing/plan-products",
    response_model=Ok,
    responses=E,
    operation_id="adminMapPlanProduct",
    summary="Owner configuration: map a plan to a Google Play product / base plan",
)
async def map_product(body: PlanProductIn, p: AdminUser, session: DB, request: Request) -> Ok:
    plan = await session.scalar(select(Plan).where(Plan.code == body.plan_code))
    if plan is None:
        raise not_found("plan")
    await session.execute(
        insert(PlanProviderProduct)
        .values(
            plan_id=plan.id, provider=body.provider, product_id=body.product_id, base_plan_id=body.base_plan_id or ""
        )
        .on_conflict_do_nothing()
    )
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action="billing.product_mapped",
        target_type="plan",
        target_id=plan.id,
        request_id=_rid(request),
        details=body.model_dump(),
    )
    await session.commit()
    return Ok()


@router.get("/billing/reconciliation", responses=E, operation_id="adminBillingReconciliation")
async def reconciliation(_: AdminUser, session: DB) -> dict[str, Any]:
    now = utcnow()
    c = lambda m, *w: select(func.count()).select_from(m).where(*w)  # noqa: E731
    return {
        "invalid_purchases": await session.scalar(c(Purchase, Purchase.state == "invalid")),
        "active_unacknowledged": await session.scalar(
            c(Purchase, Purchase.state == "active", Purchase.acknowledged.is_(False))
        ),
        "active_past_expiry": await session.scalar(
            c(Purchase, Purchase.state.in_(("active", "in_grace")), Purchase.expires_at < now)
        ),
        "unlinked_events": await session.scalar(c(BillingEvent, BillingEvent.result == "unlinked")),
        "entitlements_active": await session.scalar(c(Entitlement, Entitlement.status == "active")),
    }


@router.post("/billing/reconcile", response_model=Ok, responses=E, operation_id="adminTriggerReconcile")
async def trigger_reconcile(p: AdminUser, session: DB, request: Request) -> Ok:
    await jobs.enqueue(session, "billing_reconcile", {}, dedupe_key=f"billing_reconcile:manual:{utcnow():%Y%m%d%H%M}")
    audit.record(
        session, actor_type="admin", actor_id=p.user_id, action="billing.reconcile_requested", request_id=_rid(request)
    )
    await session.commit()
    return Ok()


class GrantIn(ApiModel):
    user_id: uuid.UUID
    ends_at: datetime
    reason: str = Field(min_length=3, max_length=300)


@router.post(
    "/entitlements/grant",
    response_model=Ok,
    responses=E,
    operation_id="adminGrantPlus",
    summary="Support goodwill grant of Plus until a date (is_paid = false)",
)
async def grant(body: GrantIn, p: AdminUser, session: DB, request: Request) -> Ok:
    if body.ends_at <= utcnow():
        raise ApiError(422, "invalid_period", "ends_at must be in the future.")
    e = Entitlement(
        user_id=body.user_id,
        source="admin_grant",
        status="active",
        is_paid=False,
        starts_at=utcnow(),
        ends_at=body.ends_at,
    )
    session.add(e)
    await session.flush()
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action="entitlement.granted",
        target_type="user",
        target_id=body.user_id,
        request_id=_rid(request),
        details={"reason": body.reason},
    )
    await session.commit()
    return Ok(id=str(e.id))


# --- Maps ------------------------------------------------------------------------------------


class SourceIn(ApiModel):
    key: str = Field(pattern=r"^[a-z0-9_.-]{3,64}$")
    name: str
    kind: Literal["destinations", "photos", "boundaries", "crowd", "maps", "terrain", "places", "hours", "community"]
    license_name: str
    license_url: str | None = None
    attribution_text: str
    terms_url: str | None = None


@router.post("/data-sources", response_model=Ok, responses=E, operation_id="adminRegisterDataSource")
async def register_source(body: SourceIn, p: AdminUser, session: DB, request: Request) -> Ok:
    res = await session.execute(
        insert(DataSource)
        .values(**body.model_dump())
        .on_conflict_do_update(index_elements=["key"], set_=body.model_dump(exclude={"key"}))
        .returning(DataSource.id)
    )
    sid = res.scalar_one()
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action="data_source.upserted",
        target_type="data_source",
        target_id=sid,
        request_id=_rid(request),
        details={"key": body.key},
    )
    await session.commit()
    from app.core import refcache

    refcache.cache.invalidate()  # this process at once; others within ROVA_REFERENCE_CACHE_SECONDS
    return Ok(id=str(sid))


class RegionIn(ApiModel):
    slug: str = Field(pattern=r"^[a-z0-9-]{3,80}$")
    name: str
    kind: Literal["country", "state", "district", "city", "area"]
    country_code: str = Field(pattern=r"^[A-Z]{2}$")
    bounds: tuple[float, float, float, float] = Field(description="min_lon, min_lat, max_lon, max_lat")
    boundary_geojson: dict[str, Any] | None = Field(default=None, description="Polygon/MultiPolygon, WGS84")
    boundary_quality: Literal["official", "osm", "bbox_only"]
    boundary_source_key: str | None = None


@router.post("/maps/regions", response_model=Ok, responses=E, operation_id="adminCreateMapRegion")
async def create_region(body: RegionIn, p: AdminUser, session: DB, request: Request) -> Ok:
    src_id = None
    if body.boundary_source_key:
        src_id = await session.scalar(select(DataSource.id).where(DataSource.key == body.boundary_source_key))
        if src_id is None:
            raise not_found("data source")
    boundary = None
    if body.boundary_geojson is not None:
        g = json.dumps(body.boundary_geojson)
        ok = await session.scalar(select(func.ST_IsValid(func.ST_GeomFromGeoJSON(g))))
        if not ok:
            raise ApiError(422, "invalid_geometry", "boundary_geojson is not a valid geometry.")
        boundary = func.geography(func.ST_Multi(func.ST_SetSRID(func.ST_GeomFromGeoJSON(g), 4326)))
    mn_lon, mn_lat, mx_lon, mx_lat = body.bounds
    region = MapRegion(
        slug=body.slug,
        name=body.name,
        kind=body.kind,
        country_code=body.country_code,
        boundary=boundary,
        bounds=func.geography(func.ST_MakeEnvelope(mn_lon, mn_lat, mx_lon, mx_lat, 4326)),
        boundary_quality=body.boundary_quality,
        boundary_source_id=src_id,
    )
    session.add(region)
    await session.flush()
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action="map_region.created",
        target_type="map_region",
        target_id=region.id,
        request_id=_rid(request),
    )
    await session.commit()
    return Ok(id=str(region.id))


class AssetIn(ApiModel):
    role: Literal["tiles", "style", "glyphs", "sprite", "routing", "relief"]
    storage_key: str
    content_type: str
    size_bytes: int | None = Field(default=None, gt=0, description="Required for s3; computed for local storage")
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    details: dict[str, Any] = Field(default_factory=dict)


class PackageIn(ApiModel):
    region_id: uuid.UUID
    kind: Literal["basemap_2d", "terrain_3d"]
    version: int = Field(ge=1)
    tile_type: Literal["mvt", "png", "webp"]
    tile_encoding: Literal["terrarium", "mapbox"] | None = None
    min_zoom: int = Field(ge=0, le=22)
    max_zoom: int = Field(ge=0, le=22)
    data_source_key: str
    data_as_of: datetime | None = None
    assets: list[AssetIn] = Field(min_length=1)


def _hash_file(key: str) -> tuple[int, str]:
    path = local_path(key)
    if not path.is_file():
        raise ApiError(422, "asset_missing", f"Storage object {key} does not exist.")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return path.stat().st_size, h.hexdigest()


@router.post(
    "/maps/packages",
    response_model=Ok,
    responses=E,
    operation_id="adminRegisterMapPackage",
    summary="Register a built package (draft). Sizes/checksums are computed from stored files.",
)
async def register_package(body: PackageIn, p: AdminUser, session: DB, request: Request) -> Ok:
    src_id = await session.scalar(select(DataSource.id).where(DataSource.key == body.data_source_key))
    if src_id is None:
        raise not_found("data source")
    if not await session.get(MapRegion, body.region_id):
        raise not_found("region")
    pkg = MapPackage(
        region_id=body.region_id,
        kind=body.kind,
        version=body.version,
        format="pmtiles",
        format_version=3,
        tile_type=body.tile_type,
        tile_encoding=body.tile_encoding,
        min_zoom=body.min_zoom,
        max_zoom=body.max_zoom,
        entitlement="plus" if body.kind == "terrain_3d" else "free",
        data_source_id=src_id,
        data_as_of=body.data_as_of,
    )
    session.add(pkg)
    await session.flush()
    local = get_settings().storage_backend == "local"
    for a in body.assets:
        validate_key(a.storage_key)
        if local:
            size, digest = _hash_file(a.storage_key)
            if a.sha256 and a.sha256 != digest:
                raise ApiError(422, "checksum_mismatch", f"sha256 mismatch for {a.storage_key}")
        else:
            if not (a.size_bytes and a.sha256):
                raise ApiError(422, "asset_metadata_required", "size_bytes and sha256 are required for s3 assets.")
            size, digest = a.size_bytes, a.sha256
        session.add(
            MapPackageAsset(
                package_id=pkg.id,
                role=a.role,
                storage_key=a.storage_key,
                size_bytes=size,
                sha256=digest,
                content_type=a.content_type,
                details=a.details,
            )
        )
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action="map_package.registered",
        target_type="map_package",
        target_id=pkg.id,
        request_id=_rid(request),
    )
    await session.commit()
    return Ok(id=str(pkg.id))


@router.post(
    "/maps/packages/{package_id}/publish", response_model=Ok, responses=E, operation_id="adminPublishMapPackage"
)
async def publish_package(package_id: uuid.UUID, p: AdminUser, session: DB, request: Request) -> Ok:
    pkg = await session.get(MapPackage, package_id, with_for_update=True)
    if pkg is None:
        raise not_found("package")
    if not await session.scalar(
        select(MapPackageAsset.id).where(MapPackageAsset.package_id == pkg.id, MapPackageAsset.role == "tiles")
    ):
        raise ApiError(422, "tiles_asset_required", "A package needs a tiles asset before publishing.")
    pkg.status, pkg.published_at = "published", utcnow()
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action="map_package.published",
        target_type="map_package",
        target_id=pkg.id,
        request_id=_rid(request),
    )
    await session.commit()
    return Ok()


class IngestIn(ApiModel):
    bbox: tuple[float, float, float, float] = Field(description="min_lon, min_lat, max_lon, max_lat (<= 1 deg^2)")


@router.post(
    "/ingestion/wikidata",
    response_model=Ok,
    responses=E,
    operation_id="adminQueueWikidataIngestion",
    summary="Queue a Wikidata/Commons destination import for a bbox (requires owner-enabled source)",
)
async def queue_ingestion(body: IngestIn, p: AdminUser, session: DB, request: Request) -> Ok:
    from app.core.geo import parse_bbox

    if not get_settings().wikidata_ingestion_enabled:
        raise ApiError(503, "wikidata_ingestion_not_enabled", "Destination source not approved/enabled (B-08).")
    b = parse_bbox(",".join(str(v) for v in body.bbox))
    if (b[2] - b[0]) * (b[3] - b[1]) > 1.0:
        raise ApiError(422, "bbox_too_large", "Ingestion bbox is limited to 1 square degree per job.")
    await jobs.enqueue(
        session, "ingest_wikidata", {"bbox": list(b)}, dedupe_key=f"ingest_wikidata:{b}:{utcnow():%Y%m%d%H}"
    )
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action="ingestion.queued",
        request_id=_rid(request),
        details={"bbox": list(b)},
    )
    await session.commit()
    return Ok()


class MediaModeration(ApiModel):
    action: Literal["approve", "reject", "remove"]


@router.get("/media", responses=E, operation_id="adminListMedia", summary="Photos awaiting moderation")
async def list_media(
    _: ReviewerUser,
    session: DB,
    status: Literal["pending_review", "approved", "rejected", "removed"] = "pending_review",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[dict[str, Any]]:
    from app.core.models import MediaUpload

    rows = (
        await session.scalars(
            select(MediaUpload).where(MediaUpload.status == status).order_by(MediaUpload.created_at).limit(limit)
        )
    ).all()
    base = get_settings().api_base_url.rstrip("/")
    return [
        {
            "id": str(m.id),
            "purpose": m.purpose,
            "status": m.status,
            "owner_user_id": str(m.owner_user_id),
            "url": f"{base}/api/v1/internal/admin/media/{m.id}/file",
            "created_at": m.created_at.isoformat(),
        }
        for m in rows
    ]


@router.get(
    "/media/{media_id}/file",
    responses=E,
    operation_id="adminGetMediaFile",
    response_class=FileResponse,
    summary="Moderator view of any photo",
)
async def media_file(media_id: uuid.UUID, _: ReviewerUser, session: DB) -> FileResponse:
    from app.core.models import MediaUpload

    m = await session.get(MediaUpload, media_id)
    path = local_path(m.storage_key) if m is not None else None
    if path is None or not path.is_file():  # a removed photo keeps its row after the file is deleted
        raise not_found("photo")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.post("/media/{media_id}", response_model=Ok, responses=E, operation_id="adminModerateMedia")
async def moderate_media(
    media_id: uuid.UUID, body: MediaModeration, p: ReviewerUser, session: DB, request: Request
) -> Ok:
    from app.core.models import MediaUpload

    m = await session.get(MediaUpload, media_id, with_for_update=True)
    if m is None:
        raise not_found("photo")
    if m.status == "removed":
        # Owner direction (Batch 1): permanent deletion is final. Moderation cannot approve or reject a removed
        # photo back into a state that `claim_for` or serving would accept; its file may already be gone.
        # Rejection stays a separate, reversible moderation state.
        if body.action == "remove":
            return Ok()
        raise conflict("photo_removed", "This photo was permanently removed and cannot be restored.")
    m.status = {"approve": "approved", "reject": "rejected", "remove": "removed"}[body.action]
    m.reviewed_at, m.reviewer_user_id = utcnow(), p.user_id
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action=f"media.{body.action}",
        target_type="media",
        target_id=m.id,
        request_id=_rid(request),
    )
    await session.commit()
    return Ok()


@router.get("/abuse/footprints", responses=E, operation_id="adminFlaggedFootprints")
async def flagged_footprints(_: AdminUser, session: DB) -> list[dict[str, Any]]:
    from app.domains.engagement.models import Footprint

    rows = (
        await session.scalars(
            select(Footprint)
            .where(Footprint.moderation_status == "hidden_pending_review")
            .order_by(Footprint.updated_at)
        )
    ).all()
    return [{"id": str(r.id), "review": r.review, "flags": r.flag_count, "tags": r.experience_tags} for r in rows]


@router.post("/abuse/footprints/{footprint_id}", response_model=Ok, responses=E, operation_id="adminModerateFootprint")
async def moderate_footprint(
    footprint_id: uuid.UUID, body: Moderate, p: AdminUser, session: DB, request: Request
) -> Ok:
    from app.domains.engagement.models import Footprint

    r = await session.get(Footprint, footprint_id)
    if r is None:
        raise not_found("footprint")
    r.moderation_status = "visible" if body.action == "restore" else "removed"
    if body.action == "restore":
        r.flag_count = 0
    audit.record(
        session,
        actor_type="admin",
        actor_id=p.user_id,
        action=f"footprint.{body.action}",
        target_type="footprint",
        target_id=r.id,
        request_id=_rid(request),
    )
    await session.commit()
    return Ok()


# --- Diagnostics -----------------------------------------------------------------------------


@router.get(
    "/diagnostics",
    responses=E,
    operation_id="adminDiagnostics",
    summary="Service diagnostics: missing configuration, DB/PostGIS versions, job queue",
)
async def diagnostics(_: AdminUser, session: DB) -> dict[str, Any]:
    return {
        "environment": get_settings().environment,
        "missing_configuration": get_settings().missing_dependencies(),
        "postgres": await session.scalar(text("select version()")),
        "postgis": await session.scalar(text("select postgis_lib_version()")),
        "migration": await session.scalar(text("select version_num from alembic_version")),
        "jobs": await jobs.queue_depth(session),
        "dead_jobs": [
            dict(r._mapping)
            for r in (
                await session.execute(
                    text(
                        "select id, kind, attempts, last_error from jobs where status='dead' "
                        "order by created_at desc limit 20"
                    )
                )
            ).all()
        ],
    }


# --- BestTime (Sprint 2) -------------------------------------------------------------------------------------------


@router.get("/besttime/usage", responses=E, operation_id="adminBestTimeUsage")
async def besttime_usage(_: AdminUser, session: DB) -> dict[str, Any]:
    """Credit budget, ledger by operation and country, cache counters, budget alerts and mapping states."""
    from app.domains.crowds.besttime.report import usage_report

    return await usage_report(session)


# --- Monitoring signals (docs/backend/OBSERVABILITY.md): counts, codes and timestamps only, never ids or values ------

WORKER_ACTIVE_WINDOW = timedelta(minutes=15)  # periodic jobs run every 5 minutes, so an alive worker claims within it
BUDGET_COUNTERS = ("blocked_budget", "blocked_cooldown", "blocked_circuit")


async def _availability_signal(session: DB) -> dict[str, Any]:
    migration = await session.scalar(text("select version_num from alembic_version"))
    return {"ready": migration is not None, "migration": migration}


async def _database_signal(session: DB, process: dict[str, Any]) -> dict[str, Any]:
    maximum = int(await session.scalar(text("show max_connections")))
    clients = "select count(*) from pg_stat_activity where backend_type = 'client backend'"
    total = int(await session.scalar(text(clients)))
    return {
        "max_connections": maximum,
        "total_connections": total,
        "utilisation": round(total / maximum, 3),
        "pool": process.get("pool"),  # the answering process
        "connect_errors": process["counters"].get("db_connect_errors", 0),  # answering process, current interval
    }


async def _job_failures_signal(session: DB) -> dict[str, Any]:
    rows = (
        await session.execute(
            text(
                "select kind, count(*) filter (where status = 'dead'), count(*) filter (where status = 'failed'), "
                "count(*) filter (where status = 'queued' and last_error is not null) from jobs "
                "where status in ('dead', 'failed') or (status = 'queued' and last_error is not null) group by kind"
            )
        )
    ).all()
    by_kind = {kind: {"dead": dead, "failed": failed, "retrying": retrying} for kind, dead, failed, retrying in rows}
    return {
        "failures_by_kind": by_kind,
        "media_cleanup_dead": by_kind.get("media_file_delete", {}).get("dead", 0),
    }


async def _workers_signal(session: DB) -> dict[str, Any]:
    active, last = (
        await session.execute(
            text("select count(distinct locked_by) filter (where locked_at >= :since), max(finished_at) from jobs"),
            {"since": utcnow() - WORKER_ACTIVE_WINDOW},
        )
    ).one()
    return {"active_last_15m": int(active or 0), "last_job_finished_at": last.isoformat() if last else None}


async def _account_deletions_signal(session: DB) -> dict[str, Any]:
    now = utcnow()
    failing, overdue, oldest = (
        await session.execute(
            text(
                "select count(*) filter (where attempts > 0), count(*) filter (where deadline_at <= :now), "
                "min(deadline_at) filter (where deadline_at <= :now) from account_deletions where completed_at is null"
            ),
            {"now": now},
        )
    ).one()
    return {
        "failed_deletions": failing,
        "overdue_deletions": overdue,
        "oldest_overdue_age_seconds": round((now - oldest).total_seconds()) if oldest else None,
    }


async def _besttime_signal(session: DB, budget: dict[str, Any]) -> dict[str, Any]:
    s = get_settings()
    exhausted = [
        f"{period}.{bucket}"
        for period in ("day", "month")
        for bucket, v in budget[period].items()
        if v["limit"] is None or v["used"] >= v["limit"]
    ]
    limits = {
        "day.forecast": s.besttime_forecast_daily_limit,
        "day.query": s.besttime_query_daily_limit,
        "month.forecast": s.besttime_forecast_monthly_limit,
        "month.query": s.besttime_query_monthly_limit,
        "month.total": s.besttime_total_monthly_limit,
    }
    counters = (
        await session.execute(
            text(
                "select coalesce(sum(blocked_budget), 0), coalesce(sum(blocked_cooldown), 0), "
                "coalesce(sum(blocked_circuit), 0) from besttime_counters where day = :day"
            ),
            {"day": utcnow().date()},
        )
    ).one()
    finished, failed, unknown = (
        await session.execute(
            text(
                "select count(*), count(*) filter (where status = 'failed'), "
                "count(*) filter (where status = 'unknown') from besttime_usage "
                "where status <> 'reserved' and created_at >= :since"
            ),
            {"since": utcnow() - timedelta(hours=24)},
        )
    ).one()
    return {
        "enabled": s.besttime_enabled,
        "exhausted_scopes": exhausted,
        "unconfigured_scopes": [scope for scope, limit in limits.items() if limit is None],
        "blocked_today": {name: int(n) for name, n in zip(BUDGET_COUNTERS, counters, strict=True)},
        "provider_calls_24h": {
            "finished": finished,
            "failed": failed,
            "unknown": unknown,
            "failure_rate": round((failed + unknown) / finished, 3) if finished else None,
        },
    }


def _backup_signal() -> dict[str, Any]:
    s = get_settings()
    last = ops_status.read_backup_status(s)
    age = None
    if last and last.get("status") == "ok":
        try:
            age = round((utcnow() - datetime.fromisoformat(last["finished_at"])).total_seconds())
        except (KeyError, TypeError, ValueError):
            age = None
    keys = ("status", "started_at", "finished_at", "offsite_copied", "error_code")
    return {
        "configured": bool(s.backup_dir),
        "offsite_configured": bool(s.backup_offsite_dir),
        "last": {k: last.get(k) for k in keys} if last else None,
        "last_ok_age_seconds": age,
    }


def _deletion_ledger_signal() -> dict[str, Any]:
    s = get_settings()
    last = ops_status.read_ledger_status(s)
    from app.ops import storage as independent_storage

    host = ops_status.read_storage_status(s)
    return {
        "mirror_configured": bool(s.deletion_ledger_mirror_dir),
        # Codes only: "ok", "unchecked" (no ROVA_INDEPENDENT_STORAGE_ID), "missing", "unavailable", "unidentified",
        # "wrong_identity", "not_independent", "not_a_directory", "not_configured".
        "mirror_storage": independent_storage.mirror_state(s).code,
        "identity_checked": bool(s.independent_storage_id),
        # As last seen by the host backup tooling, which also sees the off-site location.
        "host_storage_check": {k: host.get(k) for k in ("mirror", "offsite", "checked_at", "status") if k in host}
        if host
        else None,
        "last_check": last,
        "recovery": ops_status.read_recovery_state(s),
    }


@router.get("/metrics", responses=E, operation_id="adminMetrics")
async def admin_metrics(_: AdminUser, session: DB) -> dict[str, Any]:
    """Database-wide operating state (the same from every API process) plus this process's interval metrics.

    Connections by application and state; the ten slowest statements by mean time from `pg_stat_statements` when the
    extension is loaded (`null` otherwise); job queue depth, oldest queued age and dead jobs; BestTime credits used
    today and this month against the limits, provider calls in flight and the reconciliation backlog."""
    from app.core import metrics
    from app.domains.crowds.besttime import credits as bt_credits

    conns = (
        await session.execute(
            text(
                "select coalesce(application_name, ''), coalesce(state, ''), count(*) from pg_stat_activity "
                "where datname = current_database() group by 1, 2 order by 1, 2"
            )
        )
    ).all()
    slow = None
    if await session.scalar(text("select count(*) from pg_extension where extname = 'pg_stat_statements'")):
        try:
            async with session.begin_nested():
                rows = (
                    await session.execute(
                        text(
                            "select left(query, 200), calls, round(mean_exec_time::numeric, 2), "
                            "round(max_exec_time::numeric, 2) from pg_stat_statements "
                            "where dbid = (select oid from pg_database where datname = current_database()) "
                            "order by mean_exec_time desc limit 10"
                        )
                    )
                ).all()
            slow = [{"query": q, "calls": c, "mean_ms": float(m), "max_ms": float(x)} for q, c, m, x in rows]
        except Exception:  # noqa: BLE001 - not preloaded: the view exists but cannot be read
            slow = None
    jobs = (await session.execute(text("select status, count(*), min(run_at) from jobs group by status"))).all()
    oldest = await session.scalar(
        text("select extract(epoch from now() - min(run_at)) from jobs where status = 'queued' and run_at <= now()")
    )
    budget = await bt_credits.budget_state(session)
    in_flight = await session.scalar(
        text(
            "select count(*) from besttime_usage where status = 'reserved' "
            "and created_at > now() - make_interval(secs => :ttl)"
        ),
        {"ttl": bt_credits.flight_ttl_seconds()},
    )
    holds = {k: v for k, v in (await bt_credits.held_summary(session)).items() if k != "rows"}
    process = metrics.registry.snapshot(metrics.process_gauges())
    return {
        "availability": await _availability_signal(session),
        "database": {
            "connections": [{"application": a, "state": st, "count": n} for a, st, n in conns],
            **await _database_signal(session, process),
        },
        "slow_statements": slow,
        "jobs": {
            "by_status": {st: n for st, n, _ in jobs},
            "oldest_queued_age_seconds": round(float(oldest)) if oldest is not None else None,
            **await _job_failures_signal(session),
        },
        "workers": await _workers_signal(session),
        "accounts": await _account_deletions_signal(session),
        "besttime": {
            "budget": budget,
            "calls_in_flight": int(in_flight or 0),
            "holds": holds,
            **await _besttime_signal(session, budget),
        },
        "backup": _backup_signal(),
        "deletion_ledger": _deletion_ledger_signal(),
        "process": process,
    }


@router.get("/besttime/holds", responses=E, operation_id="adminBestTimeHolds")
async def besttime_holds(_: AdminUser, session: DB) -> dict[str, Any]:
    """Paid calls with an undetermined charge that each hold their venue on cached data: count, oldest age, credits at
    stake and the rows. Nothing is released automatically (founder decision 2026-12-29)."""
    from app.domains.crowds.besttime import credits as bt_credits

    return await bt_credits.held_summary(session)


class HoldResolution(ApiModel):
    credits: int = Field(ge=0, le=10, description="Confirmed charge for this call, from the BestTime dashboard")


@router.post(
    "/besttime/holds/{usage_id}/resolve", response_model=Ok, responses=E, operation_id="adminResolveBestTimeHold"
)
async def resolve_besttime_hold(usage_id: int, body: HoldResolution, p: AdminUser, session: DB, request: Request) -> Ok:
    """Record what one held call really cost (0 to its reserved credits), which releases its venue. Same rule as
    `scripts/besttime_reconcile.py resolve`; audited."""
    from app.domains.crowds.besttime import credits as bt_credits

    if not await bt_credits.resolve(session, usage_id, body.credits):
        raise ApiError(
            409,
            "hold_not_resolvable",
            "Not an unresolved call older than 10 minutes, or the credits are outside 0..reserved.",
        )
    audit.record(
        session,
        actor_type="user",
        actor_id=p.user_id,
        action="besttime.hold_resolved",
        request_id=_rid(request),
        details={"usage_id": usage_id, "credits": body.credits},
    )
    await session.commit()
    return Ok(id=str(usage_id))


@router.post(
    "/besttime/reconcile", responses={**E, 503: {"model": ErrorResponse}}, operation_id="adminBestTimeReconcile"
)
async def besttime_reconcile(p: AdminUser, session: DB, request: Request) -> dict[str, Any]:
    """Read the provider balance (GET /keys, free of charge) and store it next to ROVA's ledger totals."""
    from app.domains.crowds.besttime import credits as bt_credits
    from app.domains.crowds.besttime import service as bt
    from app.domains.crowds.besttime.types import BestTimeError

    if not bt.configured():
        raise ApiError(503, "besttime_not_configured", "BestTime is not enabled or its keys are missing.")
    try:
        ks = await bt.get_client().key_status()
    except BestTimeError as err:
        raise ApiError(503, "besttime_unavailable", f"BestTime balance unavailable ({err.kind}).") from None
    out = await bt_credits.record_balance(session, ks.credits_forecast, ks.credits_query)
    audit.record(session, actor_type="user", actor_id=p.user_id, action="besttime.reconcile", request_id=_rid(request))
    await session.commit()
    return out
