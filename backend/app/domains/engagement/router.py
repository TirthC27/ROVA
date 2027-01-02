from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Header, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import and_, any_, delete, func, literal, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.deps import DB, OPTIONAL_AUTH_OPENAPI, CurrentUser, OptionalUser
from app.core.errors import ApiError, ErrorResponse, forbidden, not_found
from app.core.geo import distance_m, within_radius
from app.core.idempotency import run_idempotent
from app.core.schemas import cursor_int, cursor_time, cursor_uuid, decode_cursor, encode_cursor
from app.domains.creators import points
from app.domains.creators.models import Creator, PointsLedgerEntry
from app.domains.discovery import publication, visit_verification
from app.domains.discovery import service as discovery
from app.domains.discovery.models import Destination, DestinationPublication
from app.domains.discovery.schemas import DestinationSummary
from app.domains.discovery.venues.hygiene import VisitorSuitability
from app.domains.engagement.models import Footprint as FootprintRow
from app.domains.engagement.models import FootprintFlag, FootprintReaction, WishlistItem
from app.domains.engagement.schemas import (
    Availability,
    CommunityFootprint,
    CommunityFootprintPage,
    CommunitySummary,
    Footprint,
    FootprintCreate,
    FootprintFlagRequest,
    FootprintPage,
    FootprintUpdate,
    ReactionCounts,
    TagCount,
    WishlistEntry,
    WishlistPage,
)
from app.domains.media import service as media
from app.domains.users.service import has_consent

router = APIRouter(tags=["wishlist-footprints"])
E = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}
Limit = Annotated[int, Query(ge=1, le=100)]
DAILY_FOOTPRINT_POINT_CAP = 20


async def _active_destination(session: AsyncSession, dest_id: uuid.UUID) -> Destination:
    d = await session.get(Destination, dest_id)
    if d is None or not await publication.is_eligible(session, dest_id):
        raise not_found("destination")
    return d


async def _summaries(session: AsyncSession, ids: list[uuid.UUID]) -> dict:
    if not ids:
        return {}
    rows = (await session.execute(discovery.base_query().where(Destination.id.in_(ids)))).all()
    return {s.id: s for s in await discovery.summaries(session, list(rows))}


async def _history_summaries(
    session: AsyncSession, ids: list[uuid.UUID], *, withdrawn: bool = True
) -> dict[uuid.UUID, DestinationSummary]:
    """Summaries for the caller's own records, which outlive a destination's deactivation (FINDING-1001) and, for
    footprints, its withdrawal from publication. Such a destination keeps only what identifies the place: no photo,
    crowd, boundary or Hidden Gem flag. `withdrawn=False` (saved places) leaves a withdrawn destination that is
    still active without a summary. Never use this for public responses."""
    sums = await _summaries(session, ids)
    missing = [i for i in ids if i not in sums]
    if missing:
        q = discovery.base_query(public=False).where(Destination.id.in_(missing))
        if not withdrawn:
            q = q.where(Destination.status != "active")
        rows = (await session.execute(q)).all()
        hidden = {"primary_photo": None, "is_hidden_gem": False, "boundary_type": "none"}
        for s in await discovery.summaries(session, list(rows), with_crowd=False):
            sums[s.id] = s.model_copy(update=hidden)
    return sums


async def _saved_states(session: AsyncSession, ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[Availability, bool]]:
    """For each destination a user saved: what it is now, and whether its details are withheld. Only a confirmed
    private residence is withheld here; what else a summary may show is `_history_summaries`.

    `merged` is a recorded merge. `withdrawn` is a person's decision (unpublished, rejected, deactivated, private
    residence). `temporarily_unavailable` can end without anyone reversing a decision: the source stopped listing the
    place (a later refresh reactivates it), or it is not published yet."""
    if not ids:
        return {}
    served = await publication.eligible_ids(session, ids)
    rows = await session.execute(
        select(
            Destination.id,
            Destination.status,
            Destination.inactive_reason,
            DestinationPublication.status.label("published"),
            DestinationPublication.visitor_suitability,
        )
        .outerjoin(DestinationPublication, DestinationPublication.destination_id == Destination.id)
        .where(Destination.id.in_(ids))
    )
    out: dict[uuid.UUID, tuple[Availability, bool]] = {}
    for r in rows:
        private = r.visitor_suitability == VisitorSuitability.PRIVATE_RESIDENCE
        state: Availability
        if r.inactive_reason == "merged":
            state = "merged"
        elif private:
            state = "withdrawn"
        elif r.id in served:
            state = "available"
        elif r.published in (publication.PublicationStatus.UNPUBLISHED, publication.PublicationStatus.REJECTED):
            state = "withdrawn"
        elif r.status == "active" or r.inactive_reason == "source_removed":
            state = "temporarily_unavailable"
        else:
            state = "withdrawn"
        out[r.id] = (state, private)
    return out


async def _wishlist_entries(session: AsyncSession, rows: list[WishlistItem]) -> list[WishlistEntry]:
    states = await _saved_states(session, [r.destination_id for r in rows])
    shown = [r.destination_id for r in rows if r.deleted_at is None and not states[r.destination_id][1]]
    sums = await _history_summaries(session, shown, withdrawn=False)
    return [
        WishlistEntry(
            destination_id=r.destination_id,
            saved=r.deleted_at is None,
            updated_at=r.updated_at,
            destination=sums.get(r.destination_id),
            availability=states[r.destination_id][0],
        )
        for r in rows
    ]


# --- Wishlist ---------------------------------------------------------------------------------


@router.get(
    "/wishlist",
    response_model=WishlistPage,
    responses=E,
    operation_id="getWishlist",
    summary="My saved destinations; with `since`, only changes (including removals) for offline sync",
)
async def get_wishlist(
    p: CurrentUser, session: DB, since: datetime | None = None, limit: Limit = 50, cursor: str | None = None
) -> WishlistPage:
    now = utcnow()
    q = select(WishlistItem).where(WishlistItem.user_id == p.user_id)
    q = q.where(WishlistItem.updated_at > since) if since else q.where(WishlistItem.deleted_at.is_(None))
    c = decode_cursor(cursor)
    if c:
        q = q.where(
            or_(
                WishlistItem.updated_at > cursor_time(c),
                and_(WishlistItem.updated_at == cursor_time(c), WishlistItem.destination_id > cursor_uuid(c)),
            )
        )
    rows = list(
        (await session.scalars(q.order_by(WishlistItem.updated_at, WishlistItem.destination_id).limit(limit + 1))).all()
    )
    nxt = None
    if len(rows) > limit:
        rows = rows[:limit]
        nxt = encode_cursor({"t": rows[-1].updated_at.isoformat(), "id": str(rows[-1].destination_id)})
    return WishlistPage(items=await _wishlist_entries(session, rows), next_cursor=nxt, sync_token=now)


@router.put(
    "/wishlist/{destination_id}",
    response_model=WishlistEntry,
    responses=E,
    operation_id="saveToWishlist",
    summary="Save a destination (idempotent)",
)
async def save(destination_id: uuid.UUID, p: CurrentUser, session: DB) -> WishlistEntry:
    await _active_destination(session, destination_id)
    now = utcnow()
    await session.execute(
        insert(WishlistItem)
        .values(user_id=p.user_id, destination_id=destination_id, updated_at=now)
        .on_conflict_do_update(
            index_elements=["user_id", "destination_id"],
            set_={"deleted_at": None, "updated_at": now},
            where=WishlistItem.deleted_at.is_not(None),
        )
    )
    await session.commit()
    item = await session.get(WishlistItem, (p.user_id, destination_id), populate_existing=True)
    assert item is not None
    return (await _wishlist_entries(session, [item]))[0]


@router.delete(
    "/wishlist/{destination_id}",
    status_code=204,
    responses=E,
    operation_id="removeFromWishlist",
    summary="Remove a destination (idempotent; leaves a sync tombstone)",
)
async def unsave(destination_id: uuid.UUID, p: CurrentUser, session: DB) -> Response:
    now = utcnow()
    await session.execute(
        update(WishlistItem)
        .where(
            WishlistItem.user_id == p.user_id,
            WishlistItem.destination_id == destination_id,
            WishlistItem.deleted_at.is_(None),
        )
        .values(deleted_at=now, updated_at=now)
    )
    await session.commit()
    return Response(status_code=204)


# --- Personal footprints -------------------------------------------------------------------------


async def _footprint_out(session: AsyncSession, rows: list[FootprintRow]) -> list[Footprint]:
    sums = await _history_summaries(session, list({r.destination_id for r in rows}))
    photos = await media.uploads_by_id(session, {r.photo_upload_id for r in rows})
    earned = {e.source_id: e.delta for e in await _awards(session, rows)}
    out = []
    for r in rows:
        out.append(
            Footprint(
                id=r.id,
                destination=sums[r.destination_id],
                visited_at=r.visited_at,
                location_verified=r.location_verified,
                visibility=r.visibility,
                experience_tags=r.experience_tags,
                review=r.review,
                sticker_id=r.sticker_id,
                photo_url=media.photo_url(photos.get(r.photo_upload_id), r.user_id),
                points_awarded=earned.get(str(r.id), 0),
                same_experience_count=r.same_experience_count,
                helpful_count=r.helpful_count,
                created_at=r.created_at,
            )
        )
    return out


async def _awards(session: AsyncSession, rows: list[FootprintRow]) -> list[PointsLedgerEntry]:
    """The point each of these footprints earned. Looked up by footprint, not by the destination in the
    idempotency key: a destination merge moves footprints and the ledger is append-only."""
    if not rows:
        return []
    q = select(PointsLedgerEntry).where(
        PointsLedgerEntry.user_id.in_({r.user_id for r in rows}),
        PointsLedgerEntry.reason == "qualifying_footprint",
        PointsLedgerEntry.source_id.in_([str(r.id) for r in rows]),
    )
    return list((await session.scalars(q)).all())


async def _maybe_award(session: AsyncSession, fp: FootprintRow) -> None:
    """1 point for the first location-verified footprint per destination, capped daily.
    Owner decision 2026-12-17: footprint points are exclusive to active approved creators."""
    if not fp.location_verified:
        return
    if not await session.scalar(select(Creator.id).where(Creator.user_id == fp.user_id, Creator.status == "active")):
        return
    today = await session.scalar(
        select(func.count()).where(
            PointsLedgerEntry.user_id == fp.user_id,
            PointsLedgerEntry.reason == "qualifying_footprint",
            PointsLedgerEntry.created_at > utcnow() - timedelta(days=1),
        )
    )
    if (today or 0) >= DAILY_FOOTPRINT_POINT_CAP:
        return
    # A footprint moved here by a destination merge may already have earned this place's point under the old id.
    here = select(FootprintRow).where(
        FootprintRow.user_id == fp.user_id, FootprintRow.destination_id == fp.destination_id
    )
    if await _awards(session, list((await session.scalars(here)).all())):
        return
    await points.award(
        session,
        fp.user_id,
        points.FOOTPRINT_POINTS,
        "qualifying_footprint",
        "footprint",
        str(fp.id),
        f"footprint:{fp.user_id}:{fp.destination_id}",
    )


@router.post(
    "/footprints",
    status_code=201,
    response_model=Footprint,
    responses=E,
    operation_id="createFootprint",
    summary="Leave a footprint (location-verified check-in)",
)
async def create_footprint(
    body: FootprintCreate,
    p: CurrentUser,
    session: DB,
    request: Request,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> JSONResponse:
    """The device fix must be inside the destination's geofence (radius + accuracy, max 200 m accuracy) and at
    most 30 minutes old for `location_verified = true`; the fix is not stored. Sharing with the community
    requires `community_sharing` consent and a verified location."""

    async def handler() -> tuple[int, Footprint]:
        d = await _active_destination(session, body.destination_id)
        now = utcnow()
        max_age = timedelta(minutes=get_settings().footprint_verification_max_age_minutes)
        fresh = body.observed_at.tzinfo is not None and now - max_age <= body.observed_at <= now + timedelta(minutes=1)
        # The rule is in `visit_verification`. The docstring above is the published contract text and predates it.
        verified = fresh and await visit_verification.fix_is_inside(
            session, d.id, body.current_lat, body.current_lon, body.accuracy_m
        )
        if body.share_with_community:
            if not verified:
                raise ApiError(
                    422, "location_not_verified", "Only location-verified footprints can be shared with the community."
                )
            if not await has_consent(session, p.user_id, "community_sharing", lock=True):
                raise forbidden("consent_required", "Community sharing consent is required.")
        fp = FootprintRow(
            user_id=p.user_id,
            destination_id=d.id,
            visited_at=min(body.observed_at, now),
            location_verified=verified,
            visibility="community" if body.share_with_community else "private",
            experience_tags=list(dict.fromkeys(body.experience_tags)),
            review=body.review.strip() if body.review else None,
            sticker_id=body.sticker_id,
            photo_upload_id=await media.claim_for(session, body.photo_upload_id, p.user_id, "footprint"),
        )
        session.add(fp)
        await session.flush()
        await _maybe_award(session, fp)
        out = (await _footprint_out(session, [fp]))[0]
        await session.commit()
        return 201, out

    return await run_idempotent(request, session, str(p.user_id), idempotency_key, body, handler)


@router.get(
    "/footprints",
    response_model=FootprintPage,
    responses=E,
    operation_id="listMyFootprints",
    summary="My footprints, newest first",
)
async def my_footprints(p: CurrentUser, session: DB, limit: Limit = 20, cursor: str | None = None) -> FootprintPage:
    q = select(FootprintRow).where(FootprintRow.user_id == p.user_id)
    c = decode_cursor(cursor)
    if c:
        q = q.where(
            or_(
                FootprintRow.created_at < cursor_time(c),
                and_(FootprintRow.created_at == cursor_time(c), FootprintRow.id < cursor_uuid(c)),
            )
        )
    rows = list(
        (
            await session.scalars(q.order_by(FootprintRow.created_at.desc(), FootprintRow.id.desc()).limit(limit + 1))
        ).all()
    )
    nxt = None
    if len(rows) > limit:
        rows = rows[:limit]
        nxt = encode_cursor({"t": rows[-1].created_at.isoformat(), "id": str(rows[-1].id)})
    return FootprintPage(items=await _footprint_out(session, rows), next_cursor=nxt)


async def _own(session: AsyncSession, fid: uuid.UUID, user_id: uuid.UUID) -> FootprintRow:
    """The caller's footprint, locked: only the owner's edit and delete paths use this."""
    fp = await session.get(FootprintRow, fid, with_for_update=True)
    if fp is None or fp.user_id != user_id:
        raise not_found("footprint")
    return fp


@router.patch("/footprints/{footprint_id}", response_model=Footprint, responses=E, operation_id="updateFootprint")
async def update_footprint(footprint_id: uuid.UUID, body: FootprintUpdate, p: CurrentUser, session: DB) -> Footprint:
    # Consent is locked before any footprint row, the same order a revocation takes them in.
    consented = bool(body.share_with_community) and await has_consent(
        session, p.user_id, "community_sharing", lock=True
    )
    fp = await _own(session, footprint_id, p.user_id)
    old_photo = None
    if "photo_upload_id" in body.model_fields_set:
        new_photo = await media.claim_for(session, body.photo_upload_id, p.user_id, "footprint")
        if fp.photo_upload_id != new_photo:
            old_photo = await media.discard(session, fp.photo_upload_id, post_id=fp.id)
        fp.photo_upload_id = new_photo
    if body.experience_tags is not None:
        fp.experience_tags = list(dict.fromkeys(body.experience_tags))
    if "review" in body.model_fields_set:
        fp.review = body.review.strip() if body.review else None
    if body.share_with_community is not None:
        if body.share_with_community:
            if not fp.location_verified:
                raise ApiError(422, "location_not_verified", "Only verified footprints can be shared.")
            if not consented:
                raise forbidden("consent_required", "Community sharing consent is required.")
        fp.visibility = "community" if body.share_with_community else "private"
    await session.flush()
    out = (await _footprint_out(session, [fp]))[0]
    await session.commit()
    media.remove_file(old_photo)
    return out


@router.delete(
    "/footprints/{footprint_id}",
    status_code=204,
    responses=E,
    operation_id="deleteFootprint",
    summary="Delete my footprint (any point it earned is reversed)",
)
async def delete_footprint(footprint_id: uuid.UUID, p: CurrentUser, session: DB) -> Response:
    fp = await _own(session, footprint_id, p.user_id)
    # Lock order: footprint, then photo, then user. Creating a footprint share-locks the photo (`claim_for`) and
    # then takes KEY SHARE on the user row through its foreign key; reversing a point first (user FOR UPDATE)
    # and discarding the photo second would deadlock with it.
    photo = await media.discard(session, fp.photo_upload_id, post_id=fp.id)
    for entry in await _awards(session, [fp]):
        await points.reverse(session, entry.idempotency_key, "footprint deleted by user")
    await session.delete(fp)
    await session.commit()
    media.remove_file(photo)
    return Response(status_code=204)


# --- Community footprints --------------------------------------------------------------------


@router.get(
    "/footprints/community",
    response_model=CommunityFootprintPage,
    responses=E,
    operation_id="getCommunityFootprints",
    openapi_extra=OPTIONAL_AUTH_OPENAPI,
    summary="Anonymous community footprints near a place",
)
async def community(
    session: DB,
    p: OptionalUser,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lon: Annotated[float | None, Query(ge=-180, le=180)] = None,
    place_id: uuid.UUID | None = None,
    destination_id: uuid.UUID | None = None,
    radius_m: Annotated[int, Query(ge=500, le=50_000)] = 25_000,
    sort: Literal["nearby", "recent", "discoveries"] = "recent",
    limit: Limit = 20,
    cursor: str | None = None,
) -> CommunityFootprintPage:
    """`nearby` orders by distance from lat/lon; `recent` by newest; `discoveries` lists footprints at
    destinations with few community footprints (< 10) or tagged hidden_gem."""
    q = (
        select(FootprintRow)
        .join(Destination, Destination.id == FootprintRow.destination_id)
        .where(
            FootprintRow.visibility == "community",
            FootprintRow.moderation_status == "visible",
            publication.recommendable(),
        )
    )
    if destination_id:
        q = q.where(FootprintRow.destination_id == destination_id)
    elif place_id:
        pc = await discovery.place_center(session, place_id)
        if pc is None:
            raise not_found("place")
        lat, lon = pc[1], pc[2]
    if not destination_id:
        if lat is None or lon is None:
            raise ApiError(422, "location_required", "Provide destination_id, place_id or lat/lon.")
        q = q.where(within_radius(Destination.location, lat, lon, radius_m))
    if sort == "discoveries":
        few = (
            select(FootprintRow.destination_id)
            .where(FootprintRow.visibility == "community")
            .group_by(FootprintRow.destination_id)
            .having(func.count() < 10)
        )
        q = q.where(
            or_(FootprintRow.destination_id.in_(few), literal("hidden_gem") == any_(FootprintRow.experience_tags))
        )
    c = decode_cursor(cursor)
    offset = cursor_int(c, "o") if c else 0
    if sort == "nearby" and lat is not None and lon is not None:
        q = q.order_by(distance_m(Destination.location, lat, lon), FootprintRow.id)
    else:
        q = q.order_by(FootprintRow.created_at.desc(), FootprintRow.id.desc())
    rows = list((await session.scalars(q.offset(offset).limit(limit + 1))).all())
    more = len(rows) > limit
    rows = rows[:limit]
    sums = await _summaries(session, list({r.destination_id for r in rows}))
    photos = await media.uploads_by_id(session, {r.photo_upload_id for r in rows})
    mine: dict[uuid.UUID, list[str]] = {}
    if p and rows:
        for fid, kind in (
            await session.execute(
                select(FootprintReaction.footprint_id, FootprintReaction.kind).where(
                    FootprintReaction.user_id == p.user_id, FootprintReaction.footprint_id.in_([r.id for r in rows])
                )
            )
        ).all():
            mine.setdefault(fid, []).append(kind)
    items = [
        CommunityFootprint(
            id=r.id,
            destination=sums[r.destination_id],
            experience_tags=r.experience_tags,
            review=r.review,
            sticker_id=r.sticker_id,
            photo_url=media.photo_url(photos.get(r.photo_upload_id), p.user_id if p else None),
            verified=r.location_verified,
            visited_on=r.visited_at.date(),
            same_experience_count=r.same_experience_count,
            helpful_count=r.helpful_count,
            my_reactions=sorted(mine.get(r.id, [])),
        )
        for r in rows
        if r.destination_id in sums  # deactivated since the query above: never publish it from history
    ]
    return CommunityFootprintPage(
        items=items,
        next_cursor=encode_cursor({"o": offset + limit}) if more else None,
        freshness=discovery.freshness(rows[0].created_at if rows else None, 120),
    )


@router.get(
    "/footprints/community/summary",
    response_model=CommunitySummary,
    responses=E,
    operation_id="getCommunityFootprintSummary",
    summary="Aggregated experience tags for a destination",
)
async def community_summary(destination_id: uuid.UUID, session: DB) -> CommunitySummary:
    k = get_settings().community_min_cohort
    if publication.publication_filter_enabled() and not await publication.is_eligible(session, destination_id):
        return CommunitySummary(destination_id=destination_id, footprint_count=None, tags=[], suppressed=True)
    base = (
        select(FootprintRow)
        .where(
            FootprintRow.destination_id == destination_id,
            FootprintRow.visibility == "community",
            FootprintRow.moderation_status == "visible",
        )
        .subquery()
    )
    total = int(await session.scalar(select(func.count(func.distinct(base.c.user_id)))) or 0)
    if total < k:
        return CommunitySummary(destination_id=destination_id, footprint_count=None, tags=[], suppressed=True)
    tag = func.unnest(base.c.experience_tags).label("tag")
    t = select(base.c.user_id, tag).subquery()
    rows = (
        await session.execute(
            select(t.c.tag, func.count(func.distinct(t.c.user_id)))
            .group_by(t.c.tag)
            .having(func.count(func.distinct(t.c.user_id)) >= k)
        )
    ).all()
    return CommunitySummary(
        destination_id=destination_id,
        footprint_count=total,
        suppressed=False,
        tags=sorted([TagCount(tag=r[0], count=int(r[1])) for r in rows], key=lambda x: -x.count),
    )


async def _react(session: AsyncSession, fid: uuid.UUID, user_id: uuid.UUID, kind: str, add: bool) -> ReactionCounts:
    fp = await session.get(FootprintRow, fid, with_for_update=True)
    if fp is None or fp.visibility != "community" or fp.moderation_status != "visible":
        raise not_found("footprint")
    if fp.user_id == user_id:
        raise forbidden("cannot_react_own", "You cannot react to your own footprint.")
    if add:
        await session.execute(
            insert(FootprintReaction).values(footprint_id=fid, user_id=user_id, kind=kind).on_conflict_do_nothing()
        )
    else:
        await session.execute(
            delete(FootprintReaction).where(
                FootprintReaction.footprint_id == fid,
                FootprintReaction.user_id == user_id,
                FootprintReaction.kind == kind,
            )
        )
    counts = dict(
        (
            await session.execute(
                select(FootprintReaction.kind, func.count())
                .where(FootprintReaction.footprint_id == fid)
                .group_by(FootprintReaction.kind)
            )
        ).all()
    )
    fp.same_experience_count = int(counts.get("same_experience", 0))
    fp.helpful_count = int(counts.get("helpful", 0))
    mine = sorted(
        (
            await session.scalars(
                select(FootprintReaction.kind).where(
                    FootprintReaction.footprint_id == fid, FootprintReaction.user_id == user_id
                )
            )
        ).all()
    )
    await session.commit()
    return ReactionCounts(
        same_experience_count=fp.same_experience_count, helpful_count=fp.helpful_count, my_reactions=mine
    )


@router.put(
    "/footprints/{footprint_id}/reactions/{kind}",
    response_model=ReactionCounts,
    responses=E,
    operation_id="addFootprintReaction",
    summary="'Same experience' or 'Helpful' (idempotent)",
)
async def add_reaction(
    footprint_id: uuid.UUID, kind: Literal["same_experience", "helpful"], p: CurrentUser, session: DB
) -> ReactionCounts:
    return await _react(session, footprint_id, p.user_id, kind, True)


@router.delete(
    "/footprints/{footprint_id}/reactions/{kind}",
    response_model=ReactionCounts,
    responses=E,
    operation_id="removeFootprintReaction",
)
async def remove_reaction(
    footprint_id: uuid.UUID, kind: Literal["same_experience", "helpful"], p: CurrentUser, session: DB
) -> ReactionCounts:
    return await _react(session, footprint_id, p.user_id, kind, False)


FLAGS_TO_HIDE = 3


@router.post(
    "/footprints/{footprint_id}/flags",
    status_code=204,
    responses=E,
    operation_id="flagFootprint",
    summary="Report a community footprint (or its photo) for review",
)
async def flag_footprint(footprint_id: uuid.UUID, body: FootprintFlagRequest, p: CurrentUser, session: DB) -> Response:
    fp = await session.get(FootprintRow, footprint_id, with_for_update=True)
    if fp is None or fp.visibility != "community" or fp.moderation_status != "visible":
        raise not_found("footprint")
    res = await session.execute(
        insert(FootprintFlag)
        .values(footprint_id=fp.id, user_id=p.user_id, reason=body.reason)
        .on_conflict_do_nothing()
        .returning(FootprintFlag.user_id)
    )
    if res.scalar_one_or_none() is not None:
        fp.flag_count += 1
        if body.reason == "inappropriate_photo":
            await media.hide_for_review(session, fp.photo_upload_id)
        if fp.flag_count >= FLAGS_TO_HIDE:
            fp.moderation_status = "hidden_pending_review"
    await session.commit()
    return Response(status_code=204)
