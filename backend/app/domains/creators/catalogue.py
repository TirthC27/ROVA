"""Authenticated catalogue and reservations. The order table is the manual fulfilment queue."""

import base64
import calendar
import hashlib
import io
import json
from datetime import UTC, date, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, Response
from PIL import Image
from pydantic import ConfigDict, Field
from sqlalchemy import select, text

from app.core.deps import DB, AdminUser, CurrentUser
from app.core.errors import ApiError, conflict, not_found
from app.core.schemas import ApiModel
from app.domains.billing.models import Entitlement
from app.domains.creators import points

router = APIRouter(prefix="/rewards")
admin_router = APIRouter(prefix="/internal/admin/rewards", tags=["internal-admin"])
TERMINAL = {"fulfilled", "cancelled", "failed"}


class Item(ApiModel):
    code: str
    title: str
    price: int
    conditions: str
    available: bool


class History(ApiModel):
    id: UUID
    title: str
    status: str
    price: int
    created_at: datetime


class Catalogue(ApiModel):
    balance: int
    reserved: int
    items: list[Item]
    history: list[History]


class RequestOrder(ApiModel):
    model_config = ConfigDict(extra="forbid")
    code: Literal["plus", "bag", "book", "hotel"]
    price: int = Field(gt=0)
    conditions: str
    shipping: str | None = Field(default=None, max_length=600)
    pages: list[list[str]] | None = Field(default=None, max_length=25)


class Update(ApiModel):
    status: Literal["pending_confirmation", "confirmed", "processing", "fulfilled", "cancelled", "failed"]


def offer_terms(offer: dict | None) -> str | None:
    if not offer:
        return None
    try:
        if (
            date.fromisoformat(offer["date"]) <= datetime.now(UTC).date()
            or not offer["property"]
            or int(offer["occupancy"]) < 1
            or int(offer["max_inr"]) < 1
        ):
            return None
        return f"{offer['property']} · {offer['date']} · {offer['occupancy']} guests · up to INR {offer['max_inr']}"
    except (KeyError, ValueError, TypeError):
        return None


def check_pages(pages: list[list[str]] | None) -> None:
    if not pages or any(not page for page in pages) or sum(len(p) for p in pages) > 100:
        raise ApiError(422, "invalid_layout", "Choose 1–25 populated pages and up to 100 photos.")
    if sum(len(pic) for page in pages for pic in page) > 16_000_000:
        raise ApiError(413, "book_too_large", "Reduce the book size.")
    for page in pages:
        for photo in page:
            try:
                with Image.open(io.BytesIO(base64.b64decode(photo, validate=True)), formats=["JPEG"]) as image:
                    if image.format != "JPEG" or image.width * image.height > 12_000_000:
                        raise ValueError
                    image.verify()
            except (ValueError, OSError, Image.DecompressionBombError) as exc:
                raise ApiError(422, "invalid_photo", "Invalid book photograph.") from exc


async def snapshot(session: DB, uid: UUID) -> Catalogue:
    history = (
        (
            await session.execute(
                text("""
        SELECT o.id,c.title,o.price,o.status,o.created_at FROM reward_orders o
        JOIN reward_catalogue c USING(code) WHERE user_id=:uid ORDER BY o.created_at DESC
    """),
                {"uid": uid},
            )
        )
        .mappings()
        .all()
    )
    active = (
        await session.execute(
            text("""
        SELECT count(*) AS grants, count(*) FILTER (WHERE ends_at IS NULL) AS permanent
        FROM entitlements WHERE user_id=:uid AND status IN ('active','grace')
        AND (ends_at IS NULL OR ends_at>now())
    """),
            {"uid": uid},
        )
    ).one()
    items = []
    rows = await session.execute(
        text("""
        SELECT c.*, (SELECT count(*) FROM reward_orders o WHERE o.code=c.code AND user_id=:uid
                     AND status NOT IN ('failed','cancelled')) AS used FROM reward_catalogue c ORDER BY price
    """),
        {"uid": uid},
    )
    for row in rows:
        available = row.enabled and (row.per_user is None or row.used < row.per_user)
        terms = row.conditions
        if row.code == "plus":
            available &= not active.permanent and (row.policy == "append" or not active.grants)
        if row.code != "plus" or row.stock is not None:
            available &= bool(row.stock)
        if row.code == "hotel":
            offer = offer_terms(row.hotel_offer)
            available &= offer is not None
            if offer:
                terms += " " + offer
        items.append(Item(code=row.code, title=row.title, price=row.price, conditions=terms, available=available))
    return Catalogue(
        balance=max(0, await points.balance(session, uid)),
        reserved=sum(r.price for r in history if r.status not in TERMINAL),
        items=items,
        history=[History.model_validate(r) for r in history],
    )


@router.get("/catalogue", operation_id="getRewardCatalogue")
async def catalogue(p: CurrentUser, session: DB) -> Catalogue:
    return await snapshot(session, p.user_id)


async def lock_user(session: DB, uid: UUID) -> None:
    await session.execute(text("SELECT id FROM users WHERE id=:uid FOR UPDATE"), {"uid": uid})


async def event(session: DB, oid: UUID, actor: UUID, status: str) -> None:
    await session.execute(
        text("INSERT INTO reward_events(order_id,actor,status) VALUES(:id,:actor,:status)"),
        {"id": oid, "actor": actor, "status": status},
    )


@router.post("/orders", operation_id="redeemReward")
async def redeem(
    body: RequestOrder, p: CurrentUser, session: DB, key: Annotated[UUID, Header(alias="Idempotency-Key")]
) -> Catalogue:
    uid = p.user_id
    digest = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
    await lock_user(session, uid)
    previous = await session.scalar(
        text("SELECT request_hash FROM reward_orders WHERE user_id=:uid AND request_key=:k"), {"uid": uid, "k": key}
    )
    if previous:
        if previous != digest:
            raise conflict("key_reused", "The request has changed.")
        return await snapshot(session, uid)
    row = (
        await session.execute(text("SELECT * FROM reward_catalogue WHERE code=:code FOR UPDATE"), {"code": body.code})
    ).one_or_none()
    if row is None:
        raise not_found("reward")
    state = await snapshot(session, uid)
    item = next(i for i in state.items if i.code == row.code)
    if not item.available or item.price != body.price or item.conditions != body.conditions:
        raise conflict("reward_changed", "Refresh the catalogue before redeeming.")
    if state.balance < item.price:
        raise conflict("insufficient_points", "Insufficient points.")
    shipping = (body.shipping or "").strip()
    if (item.code in {"book", "bag"}) != bool(shipping) or (item.code != "book" and body.pages is not None):
        raise ApiError(422, "invalid_shipping", "Check the delivery details.")
    if item.code == "book":
        check_pages(body.pages)
    oid = uuid4()
    debit = await points.award(
        session, uid, -row.price, "adjustment", "reward", str(oid), f"reward:{oid}", note=row.title
    )
    if debit is None:
        raise conflict("duplicate_reservation", "This reward has been reserved.")
    grant_id = None
    status = "requested"
    if row.code == "plus":
        now = datetime.now(UTC)
        periods = (
            await session.scalars(
                select(Entitlement)
                .where(
                    Entitlement.user_id == uid, Entitlement.status.in_(("active", "grace")), Entitlement.ends_at > now
                )
                .order_by(Entitlement.starts_at)
                .with_for_update()
            )
        ).all()
        start = now
        for period in periods:
            if period.starts_at <= start:
                start = max(start, period.ends_at)
        year, month = start.year + int(start.month == 12), start.month % 12 + 1
        end = start.replace(year=year, month=month, day=min(start.day, calendar.monthrange(year, month)[1]))
        grant_id = uuid4()
        session.add(
            Entitlement(
                id=grant_id,
                user_id=uid,
                source="admin_grant",
                status="active",
                is_paid=False,
                starts_at=start,
                ends_at=end,
            )
        )
        await session.flush()
        status = "fulfilled"
    await session.execute(
        text("""
        INSERT INTO reward_orders(id,user_id,request_key,request_hash,code,price,status,
                                  shipping,pages,hotel_offer,entitlement_id)
        VALUES (:id,:uid,:key,:digest,:code,:price,:status,:shipping,CAST(:pages AS jsonb),CAST(:offer AS jsonb),:grant)
    """),
        dict(
            id=oid,
            uid=uid,
            key=key,
            digest=digest,
            code=row.code,
            price=row.price,
            status=status,
            shipping=shipping or None,
            pages=json.dumps(body.pages) if body.pages else None,
            offer=json.dumps(row.hotel_offer) if row.hotel_offer else None,
            grant=grant_id,
        ),
    )
    await event(session, oid, uid, "requested")
    if status == "fulfilled":
        await event(session, oid, uid, status)
    await session.execute(text("UPDATE reward_catalogue SET stock=stock-1 WHERE code=:code"), {"code": row.code})
    result = await snapshot(session, uid)
    await session.commit()
    return result


@admin_router.get("/orders/{order_id}/production", operation_id="getRewardProductionDetails")
async def production_details(order_id: UUID, admin: AdminUser, session: DB, response: Response) -> dict:
    """Authorized manual fulfilment. Never return private content in the catalogue or ledger."""
    row = (
        (
            await session.execute(
                text("""
        SELECT code, status, shipping, pages, hotel_offer FROM reward_orders WHERE id=:id
    """),
                {"id": order_id},
            )
        )
        .mappings()
        .one_or_none()
    )
    if not row or row.status in TERMINAL:
        raise not_found("active reward order")
    response.headers["Cache-Control"] = "private, no-store"
    await event(session, order_id, admin.user_id, "production_access")
    await session.commit()
    return dict(row)


@admin_router.patch("/orders/{order_id}", operation_id="updateRewardFulfilment")
async def fulfil(order_id: UUID, body: Update, admin: AdminUser, session: DB) -> dict[str, str]:
    order = (
        await session.execute(text("SELECT * FROM reward_orders WHERE id=:id FOR UPDATE"), {"id": order_id})
    ).one_or_none()
    if not order:
        raise not_found("order")
    if order.status == body.status:
        return {"status": order.status}
    steps = {
        "requested": "pending_confirmation",
        "pending_confirmation": "confirmed",
        "confirmed": "processing",
        "processing": "fulfilled",
    }
    if order.status in TERMINAL or body.status not in {"cancelled", "failed", steps[order.status]}:
        raise conflict("invalid_transition", "Check the current order status.")
    if body.status in {"cancelled", "failed"}:
        await points.reverse(session, f"reward:{order.id}", body.status)
        await session.execute(text("UPDATE reward_catalogue SET stock=stock+1 WHERE code=:code"), {"code": order.code})
    await event(session, order_id, admin.user_id, body.status)
    await session.execute(
        text("""
        UPDATE reward_orders SET status=:status, shipping=CASE WHEN :clear THEN NULL ELSE shipping END,
        pages=CASE WHEN :clear THEN NULL ELSE pages END WHERE id=:id
    """),
        {"status": body.status, "clear": body.status in TERMINAL, "id": order_id},
    )
    await session.commit()
    return {"status": body.status}
