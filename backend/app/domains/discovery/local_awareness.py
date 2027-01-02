"""Local Awareness: community-contributed, place-scoped practical tips (Transport / Expenses / Food).

This is not Local Experiences and has no booking. Each item is source-backed by a signed-in contributor
whose device location was verified near the subject when posting. Items expire (validity window), can be
voted on, and are hidden pending review after repeated flags. It is not presented as live or official.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Header, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from app.core.db import utcnow
from app.core.deps import DB, OPTIONAL_AUTH_OPENAPI, CurrentUser, OptionalUser
from app.core.errors import ApiError, ErrorResponse, forbidden, not_found
from app.core.geo import distance_m, lat_expr, lon_expr, point, snap, within_radius
from app.core.idempotency import run_idempotent
from app.core.ratelimit import Limit, enforce
from app.core.schemas import GeoPoint, decode_cursor, encode_cursor
from app.domains.billing.service import has_active_plus
from app.domains.discovery import publication
from app.domains.discovery.models import (
    Destination,
    LocalAwarenessCategory,
    LocalAwarenessFlag,
    LocalAwarenessReport,
    LocalAwarenessVote,
    Place,
)
from app.domains.discovery.schemas import (
    FlagRequest,
    LocalAwarenessAuthor,
    LocalAwarenessCreate,
    LocalAwarenessFeed,
    LocalAwarenessItem,
    LocalAwarenessVotes,
    PlaceRef,
    VoteRequest,
)
from app.domains.discovery.schemas import LocalAwarenessCategory as CategoryOut
from app.domains.discovery.service import freshness
from app.domains.media import service as media
from app.domains.users.deletion import is_leaving
from app.domains.users.lifecycle import DELETION_STATES
from app.domains.users.models import User
from app.domains.users.service import has_consent

router = APIRouter(prefix="/local-awareness", tags=["local-awareness"])
E = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
}

VALIDITY = timedelta(days=30)
MAX_VERIFY_DISTANCE_M = 5_000
FLAGS_TO_HIDE = 3


async def _items(session: DB, rows: list, viewer: uuid.UUID | None) -> list[LocalAwarenessItem]:
    if not rows:
        return []
    cats = {c.code: c.label for c in (await session.scalars(select(LocalAwarenessCategory))).all()}
    ids = [r[0].id for r in rows]
    photos = await media.uploads_by_id(session, {r[0].photo_upload_id for r in rows})
    my_votes: dict[uuid.UUID, int] = {}
    if viewer:
        my_votes = dict(
            (
                await session.execute(
                    select(LocalAwarenessVote.report_id, LocalAwarenessVote.value).where(
                        LocalAwarenessVote.report_id.in_(ids), LocalAwarenessVote.user_id == viewer
                    )
                )
            ).all()
        )
    place_ids = {r[0].place_id for r in rows if r[0].place_id}
    places = (
        {p.id: p for p in (await session.scalars(select(Place).where(Place.id.in_(place_ids)))).all()}
        if place_ids
        else {}
    )
    linked = [r[0].destination_id for r in rows if r[0].destination_id]
    merged: set[uuid.UUID] = set()  # the post keeps its own place and location, but this link cannot be opened
    if linked:
        merged = set(
            await session.scalars(
                select(Destination.id).where(
                    Destination.id.in_(linked),
                    Destination.status == "inactive",
                    Destination.inactive_reason == "merged",
                )
            )
        )
    visible = None  # None: no filtering of the destination links
    if publication.publication_filter_enabled():
        visible = await publication.eligible_ids(session, linked)
    out = []
    for rep, lat, lon, name in rows:
        pl = places.get(rep.place_id) if rep.place_id else None
        out.append(
            LocalAwarenessItem(
                id=rep.id,
                category=rep.category,
                category_label=cats[rep.category],
                title=rep.title,
                body=rep.body,
                location_label=rep.location_label,
                location=GeoPoint(lat=lat, lon=lon),
                place=PlaceRef(
                    id=pl.id, name=pl.name, admin_name=pl.admin_name, country_code=pl.country_code, kind=pl.kind
                )
                if pl
                else None,
                destination_id=rep.destination_id
                if rep.destination_id not in merged and (visible is None or rep.destination_id in visible)
                else None,
                sticker_id=rep.sticker_id,
                photo_url=media.photo_url(photos.get(rep.photo_upload_id), viewer),
                author=LocalAwarenessAuthor(display_name=name),
                location_verified=rep.location_verified,
                votes=LocalAwarenessVotes(up=rep.upvotes, down=rep.downvotes, my_vote=my_votes.get(rep.id)),
                created_at=rep.created_at,
                valid_until=rep.valid_until,
                is_mine=viewer == rep.author_user_id,
            )
        )
    return out


def _select():  # noqa: ANN202
    return select(
        LocalAwarenessReport,
        lat_expr(LocalAwarenessReport.location),
        lon_expr(LocalAwarenessReport.location),
        User.display_name,
    ).join(User, User.id == LocalAwarenessReport.author_user_id)


@router.get(
    "",
    response_model=LocalAwarenessFeed,
    responses=E,
    operation_id="getLocalAwareness",
    openapi_extra=OPTIONAL_AUTH_OPENAPI,
    summary="Local Awareness feed for a place or area, newest first",
)
async def feed(
    session: DB,
    p: OptionalUser,
    place_id: uuid.UUID | None = None,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lon: Annotated[float | None, Query(ge=-180, le=180)] = None,
    radius_m: Annotated[int, Query(ge=500, le=50_000)] = 25_000,
    category: Annotated[list[str] | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: str | None = None,
) -> LocalAwarenessFeed:
    """Scope by `place_id` (uses the place boundary when available, else `radius_m` around it) or by
    `lat`/`lon` + `radius_m`. Filter with one or more `category` values (transport, expenses, food).
    Free feeds contain the five most recent active entries in the area before filtering. Plus has no such cap."""
    cats = (
        await session.scalars(
            select(LocalAwarenessCategory)
            .where(LocalAwarenessCategory.active)
            .order_by(LocalAwarenessCategory.sort_order)
        )
    ).all()
    codes = {c.code for c in cats}
    if category and any(c not in codes for c in category):
        raise ApiError(422, "unknown_category", "Unknown Local Awareness category.")
    now = utcnow()
    q = _select().where(LocalAwarenessReport.status == "published", LocalAwarenessReport.valid_until > now)
    q = q.where(User.status.not_in(DELETION_STATES))  # hidden while the author's account is being deleted
    if place_id:
        place = (
            await session.execute(
                select(Place, lat_expr(Place.location), lon_expr(Place.location)).where(Place.id == place_id)
            )
        ).first()
        if place is None:
            raise not_found("place")
        if place[0].boundary is not None:
            boundary = select(Place.boundary).where(Place.id == place_id).scalar_subquery()
            q = q.where(func.ST_Covers(boundary, LocalAwarenessReport.location))
        else:
            q = q.where(within_radius(LocalAwarenessReport.location, place[1], place[2], radius_m))
    elif lat is not None and lon is not None:
        q = q.where(within_radius(LocalAwarenessReport.location, lat, lon, radius_m))
    else:
        raise ApiError(422, "location_required", "Provide place_id or lat/lon.")
    # Apply the regional allowance before filters and cursors, so neither can
    # reveal older posts outside the same five-entry window.
    if not p or not await has_active_plus(session, p.user_id):
        allowed = (
            q.with_only_columns(LocalAwarenessReport.id)
            .order_by(LocalAwarenessReport.created_at.desc(), LocalAwarenessReport.id.desc())
            .limit(5)
        )
        q = q.where(LocalAwarenessReport.id.in_(allowed))
    if category:
        q = q.where(LocalAwarenessReport.category.in_(category))
    c = decode_cursor(cursor)
    if c:
        try:
            stamp = datetime.fromisoformat(c["t"])
            last_id = uuid.UUID(c["id"])
        except (KeyError, ValueError, TypeError, AttributeError) as exc:
            raise ApiError(422, "invalid_cursor", "Invalid cursor.") from exc
        q = q.where(
            or_(
                LocalAwarenessReport.created_at < stamp,
                and_(LocalAwarenessReport.created_at == stamp, LocalAwarenessReport.id < last_id),
            )
        )
    rows = list(
        (
            await session.execute(
                q.order_by(LocalAwarenessReport.created_at.desc(), LocalAwarenessReport.id.desc()).limit(limit + 1)
            )
        ).all()
    )
    nxt = None
    if len(rows) > limit:
        rows = rows[:limit]
        nxt = encode_cursor({"t": rows[-1][0].created_at.isoformat(), "id": str(rows[-1][0].id)})
    items = await _items(session, rows, p.user_id if p else None)
    return LocalAwarenessFeed(
        categories=[CategoryOut(code=c.code, label=c.label) for c in cats],
        items=items,
        next_cursor=nxt,
        freshness=freshness(items[0].created_at if items else None, 120),
    )


@router.post(
    "",
    status_code=201,
    response_model=LocalAwarenessItem,
    responses=E,
    operation_id="createLocalAwarenessReport",
    summary="Post a Local Awareness tip",
)
async def create(
    body: LocalAwarenessCreate,
    p: CurrentUser,
    session: DB,
    request: Request,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> JSONResponse:
    """Requires `community_sharing` consent and a current device fix within 5 km of the subject location.
    The device fix is used only for verification and is not stored. Limit: 10 posts per user per day."""

    async def handler() -> tuple[int, LocalAwarenessItem]:
        if not await has_consent(session, p.user_id, "community_sharing", lock=True):
            raise forbidden("consent_required", "Community sharing consent is required to post.")
        await enforce(Limit("la_post", 10, 86_400), str(p.user_id))
        if not await session.get(LocalAwarenessCategory, body.category):
            raise ApiError(422, "unknown_category", "Unknown category.")
        if body.place_id and not await session.get(Place, body.place_id):
            raise not_found("place")
        if (
            body.destination_id
            and publication.publication_filter_enabled()
            and not await publication.is_eligible(session, body.destination_id)
        ):
            raise not_found("destination")
        d = await session.scalar(select(distance_m(point(body.lat, body.lon), body.current_lat, body.current_lon)))
        if d is None or d - min(body.current_accuracy_m, 500) > MAX_VERIFY_DISTANCE_M:
            raise ApiError(422, "location_not_verified", "You need to be near the place you are reporting on to post.")
        slat, slon = snap(body.lat, body.lon)
        place_id = body.place_id
        if place_id is None:
            place_id = await session.scalar(
                select(Place.id)
                .where(Place.boundary.is_not(None), func.ST_Covers(Place.boundary, point(slat, slon)))
                .order_by(func.ST_Area(Place.boundary))
                .limit(1)
            )
        rep = LocalAwarenessReport(
            author_user_id=p.user_id,
            category=body.category,
            place_id=place_id,
            destination_id=body.destination_id,
            location_label=body.location_label.strip(),
            location=f"SRID=4326;POINT({slon} {slat})",
            title=body.title.strip(),
            body=body.body.strip(),
            location_verified=True,
            sticker_id=body.sticker_id,
            photo_upload_id=await media.claim_for(session, body.photo_upload_id, p.user_id, "local_awareness"),
            valid_until=utcnow() + VALIDITY,
        )
        session.add(rep)
        await session.flush()
        row = (await session.execute(_select().where(LocalAwarenessReport.id == rep.id))).one()
        item = (await _items(session, [row], p.user_id))[0]
        await session.commit()
        return 201, item

    return await run_idempotent(request, session, str(p.user_id), idempotency_key, body, handler)


async def _get_visible(session: DB, report_id: uuid.UUID) -> LocalAwarenessReport:
    rep = await session.get(LocalAwarenessReport, report_id, with_for_update=True)
    if rep is None or rep.status != "published" or await is_leaving(session, rep.author_user_id):
        raise not_found("report")
    return rep


async def _recount(session: DB, report_id: uuid.UUID) -> None:
    up = select(func.count()).where(LocalAwarenessVote.report_id == report_id, LocalAwarenessVote.value == 1)
    down = select(func.count()).where(LocalAwarenessVote.report_id == report_id, LocalAwarenessVote.value == -1)
    await session.execute(
        update(LocalAwarenessReport)
        .where(LocalAwarenessReport.id == report_id)
        .values(upvotes=up.scalar_subquery(), downvotes=down.scalar_subquery())
    )


@router.put(
    "/{report_id}/vote",
    response_model=LocalAwarenessVotes,
    responses=E,
    operation_id="voteLocalAwareness",
    summary="Up-vote (+1) or down-vote (-1) a tip; idempotent",
)
async def vote(report_id: uuid.UUID, body: VoteRequest, p: CurrentUser, session: DB) -> LocalAwarenessVotes:
    rep = await _get_visible(session, report_id)
    if rep.author_user_id == p.user_id:
        raise forbidden("cannot_vote_own", "You cannot vote on your own tip.")
    await session.execute(
        insert(LocalAwarenessVote)
        .values(report_id=report_id, user_id=p.user_id, value=body.value)
        .on_conflict_do_update(index_elements=["report_id", "user_id"], set_={"value": body.value})
    )
    await _recount(session, report_id)
    await session.commit()
    await session.refresh(rep)
    return LocalAwarenessVotes(up=rep.upvotes, down=rep.downvotes, my_vote=body.value)


@router.delete(
    "/{report_id}/vote",
    response_model=LocalAwarenessVotes,
    responses=E,
    operation_id="unvoteLocalAwareness",
    summary="Remove my vote",
)
async def unvote(report_id: uuid.UUID, p: CurrentUser, session: DB) -> LocalAwarenessVotes:
    rep = await _get_visible(session, report_id)
    await session.execute(
        delete(LocalAwarenessVote).where(
            LocalAwarenessVote.report_id == report_id, LocalAwarenessVote.user_id == p.user_id
        )
    )
    await _recount(session, report_id)
    await session.commit()
    await session.refresh(rep)
    return LocalAwarenessVotes(up=rep.upvotes, down=rep.downvotes, my_vote=None)


@router.post(
    "/{report_id}/flags",
    status_code=204,
    responses=E,
    operation_id="flagLocalAwareness",
    summary="Report a tip for review",
)
async def flag(report_id: uuid.UUID, body: FlagRequest, p: CurrentUser, session: DB) -> Response:
    rep = await _get_visible(session, report_id)
    res = await session.execute(
        insert(LocalAwarenessFlag)
        .values(report_id=report_id, user_id=p.user_id, reason=body.reason)
        .on_conflict_do_nothing()
        .returning(LocalAwarenessFlag.user_id)
    )
    if res.scalar_one_or_none() is not None:
        rep.flag_count += 1
        if body.reason == "inappropriate_photo":
            await media.hide_for_review(session, rep.photo_upload_id)
        if rep.flag_count >= FLAGS_TO_HIDE:
            rep.status = "hidden_pending_review"
    await session.commit()
    return Response(status_code=204)


@router.delete(
    "/{report_id}", status_code=204, responses=E, operation_id="deleteLocalAwarenessReport", summary="Delete my own tip"
)
async def remove(report_id: uuid.UUID, p: CurrentUser, session: DB) -> Response:
    rep = await session.get(LocalAwarenessReport, report_id, with_for_update=True)
    if rep is None or rep.author_user_id != p.user_id:
        raise not_found("report")  # same response for others' reports: no existence oracle
    photo = await media.discard(session, rep.photo_upload_id, post_id=rep.id)
    await session.delete(rep)
    await session.commit()
    media.remove_file(photo)
    return Response(status_code=204)
