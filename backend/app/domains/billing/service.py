"""Entitlements and purchase reconciliation (state-based, so out-of-order notifications are harmless)."""

from __future__ import annotations

import base64
import hashlib
import uuid
from datetime import datetime, timedelta

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import and_, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import audit
from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import ApiError, conflict, not_configured
from app.core.security import keyed_hash, sha256
from app.domains.billing.google_play import PlayClient, ProductState, SubscriptionState
from app.domains.billing.models import BillingEvent, Entitlement, Plan, PlanProviderProduct, Purchase
from app.domains.billing.schemas import EntitlementOut, EntitlementsResponse, Features, Jwk

ACCESS_STATUSES = ("active", "grace")
SUB_STATE = {
    "SUBSCRIPTION_STATE_ACTIVE": "active",
    "SUBSCRIPTION_STATE_CANCELED": "canceled",
    "SUBSCRIPTION_STATE_IN_GRACE_PERIOD": "in_grace",
    "SUBSCRIPTION_STATE_ON_HOLD": "on_hold",
    "SUBSCRIPTION_STATE_PAUSED": "paused",
    "SUBSCRIPTION_STATE_EXPIRED": "expired",
    "SUBSCRIPTION_STATE_PENDING": "pending",
    "SUBSCRIPTION_STATE_PENDING_PURCHASE_CANCELED": "expired",
}
STICKY = ("refunded", "revoked")


def current_clause(now: datetime):  # noqa: ANN201
    return and_(
        Entitlement.status.in_(ACCESS_STATUSES),
        Entitlement.starts_at <= now,
        or_(Entitlement.ends_at.is_(None), Entitlement.ends_at > now),
    )


async def has_active_plus(session: AsyncSession, user_id: uuid.UUID) -> bool:
    return bool(
        await session.scalar(
            select(Entitlement.id).where(Entitlement.user_id == user_id, current_clause(utcnow())).limit(1)
        )
    )


def billing_account_id(user_id: uuid.UUID) -> str:
    """Stable obfuscated account id (no PII) that Android passes to Play Billing."""
    secret = get_settings().jwt_signing_key.get_secret_value() or "unset"
    return keyed_hash(secret, "play-account", str(user_id)).hex()[:64]


# --- Offline entitlement proof -----------------------------------------------------------------


def _signing_key() -> Ed25519PrivateKey | None:
    pem = get_settings().entitlement_signing_key_pem.get_secret_value()
    if not pem:
        return None
    key = serialization.load_pem_private_key(pem.encode(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise not_configured("entitlement_signing")
    return key


def _kid(key: Ed25519PrivateKey) -> tuple[str, str]:
    raw = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    x = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    return hashlib.sha256(raw).hexdigest()[:16], x


def public_jwks() -> list[Jwk]:
    key = _signing_key()
    if key is None:
        return []
    kid, x = _kid(key)
    return [Jwk(kty="OKP", crv="Ed25519", x=x, kid=kid, alg="EdDSA", use="sig")]


def offline_proof(user_id: uuid.UUID, plus_until: datetime | None, now: datetime) -> tuple[str | None, datetime | None]:
    key = _signing_key()
    if key is None:
        return None, None
    grace = now + timedelta(days=get_settings().entitlement_offline_grace_days)
    valid_until = min(grace, plus_until) if plus_until else grace
    kid, _ = _kid(key)
    token = jwt.encode(
        {
            "iss": "rova",
            "aud": "rova-android-offline",
            "sub": str(user_id),
            "tier": "plus",
            "features": ["hidden_gems", "terrain_3d", "crowd_predictions"],
            "iat": int(now.timestamp()),
            "exp": int(valid_until.timestamp()),
        },
        key,
        algorithm="EdDSA",
        headers={"kid": kid},
    )
    return token, valid_until


async def entitlements_view(session: AsyncSession, user_id: uuid.UUID) -> EntitlementsResponse:
    now = utcnow()
    rows = (
        await session.execute(
            select(Entitlement, Purchase.auto_renewing, Plan.code, Purchase.provider)
            .outerjoin(Purchase, Purchase.id == Entitlement.purchase_id)
            .outerjoin(Plan, Plan.id == Purchase.plan_id)
            .where(
                Entitlement.user_id == user_id,
                or_(current_clause(now), Entitlement.starts_at > now, Entitlement.status.in_(("on_hold", "paused"))),
            )
            .order_by(Entitlement.starts_at)
        )
    ).all()
    current = [
        e
        for e, *_ in rows
        if e.status in ACCESS_STATUSES and e.starts_at <= now and (e.ends_at is None or e.ends_at > now)
    ]
    plus = bool(current)
    plus_until = None
    if plus:
        if any(e.ends_at is None for e in current):
            plus_until = None
        else:
            # Contiguous coverage including stacked future Trip Passes.
            plus_until = max(e.ends_at for e in current if e.ends_at)
            for e, *_ in rows:
                if e.status in ACCESS_STATUSES and e.starts_at <= plus_until and e.ends_at and e.ends_at > plus_until:
                    plus_until = e.ends_at
    proof, proof_until = offline_proof(user_id, plus_until, now) if plus else (None, None)
    return EntitlementsResponse(
        tier="plus" if plus else "free",
        plus_until=plus_until,
        features=Features(hidden_gems=plus, terrain_3d=plus, crowd_predictions=plus),
        entitlements=[
            EntitlementOut(
                id=e.id,
                source=e.source,
                status=e.status,
                starts_at=e.starts_at,
                ends_at=e.ends_at,
                auto_renewing=ar,
                plan_code=code,
            )
            for e, ar, code, _ in rows
        ],
        offline_proof=proof,
        offline_valid_until=proof_until,
        simulated=any(prov == "demo" for *_, prov in rows),
        as_of=now,
    )


# --- Purchases ---------------------------------------------------------------------------------


async def resolve_plan(
    session: AsyncSession, provider: str, product_id: str, base_plan_id: str | None
) -> tuple[Plan, PlanProviderProduct]:
    q = (
        select(Plan, PlanProviderProduct)
        .join(PlanProviderProduct, PlanProviderProduct.plan_id == Plan.id)
        .where(PlanProviderProduct.provider == provider, PlanProviderProduct.product_id == product_id)
    )
    rows = (await session.execute(q)).all()
    if not rows:
        any_mapping = await session.scalar(select(PlanProviderProduct.id).limit(1))
        if any_mapping is None:
            raise not_configured("billing_products")
        raise ApiError(422, "unknown_product", "This product is not part of the ROVA plan catalogue.")
    for plan, ppp in rows:
        if base_plan_id is None or ppp.base_plan_id in ("", base_plan_id):
            return plan, ppp
    raise ApiError(422, "unknown_product", "This base plan is not part of the ROVA plan catalogue.")


async def record_event(
    session: AsyncSession,
    provider: str,
    event_id: str,
    event_type: str,
    purchase_id: uuid.UUID | None,
    event_time: datetime | None,
    details: dict,
    result: str,
) -> bool:
    res = await session.execute(
        insert(BillingEvent)
        .values(
            provider=provider,
            provider_event_id=event_id,
            event_type=event_type,
            purchase_id=purchase_id,
            event_time=event_time,
            details=details,
            result=result,
        )
        .on_conflict_do_nothing()
        .returning(BillingEvent.id)
    )
    return res.scalar_one_or_none() is not None


async def _upsert_entitlement(
    session: AsyncSession, purchase: Purchase, status: str | None, starts: datetime, ends: datetime | None
) -> None:
    ent = await session.scalar(select(Entitlement).where(Entitlement.purchase_id == purchase.id).with_for_update())
    if status is None:
        if ent is not None and ent.status in ACCESS_STATUSES:
            ent.status = "expired"
        return
    if purchase.user_id is None:
        return
    if ent is None:
        session.add(
            Entitlement(
                user_id=purchase.user_id,
                source=purchase.kind,
                purchase_id=purchase.id,
                status=status,
                is_paid=purchase.is_paid,
                starts_at=starts,
                ends_at=ends,
            )
        )
    elif ent.status not in STICKY:
        ent.status, ent.ends_at, ent.is_paid = status, ends, purchase.is_paid


async def apply_subscription(session: AsyncSession, purchase: Purchase, st: SubscriptionState) -> None:
    if purchase.state in STICKY:
        return
    purchase.state = SUB_STATE.get(st.state, "invalid")
    purchase.expires_at, purchase.started_at = st.expiry, st.start
    purchase.auto_renewing, purchase.acknowledged = st.auto_renewing, st.acknowledged
    purchase.order_id = purchase.order_id or st.order_id
    purchase.region_code, purchase.linked_purchase_token = st.region_code, st.linked_purchase_token
    purchase.is_paid = not (st.is_free_trial or st.is_test)
    purchase.last_verified_at = utcnow()
    ent_status = {
        "active": "active",
        "canceled": "active",
        "in_grace": "grace",
        "on_hold": "on_hold",
        "paused": "paused",
    }.get(purchase.state)
    if ent_status and (st.expiry is None or st.expiry <= utcnow()) and purchase.state in ("active", "canceled"):
        ent_status = None
    await _upsert_entitlement(session, purchase, ent_status, st.start or utcnow(), st.expiry)
    if st.linked_purchase_token:
        # Upgrade/resubscribe: the old token no longer grants access.
        old = await session.scalar(
            select(Purchase).where(
                Purchase.provider == purchase.provider, Purchase.purchase_token == st.linked_purchase_token
            )
        )
        if old is not None and old.id != purchase.id and old.state not in STICKY:
            old.state = "expired"
            await _upsert_entitlement(session, old, None, utcnow(), None)


async def apply_trip_pass(session: AsyncSession, purchase: Purchase, st: ProductState, plan: Plan) -> None:
    if purchase.state in STICKY:
        return
    purchase.quantity = max(1, st.quantity)  # DB requires >= 1; a 0 from any provider is still rejected below
    purchase.order_id = purchase.order_id or st.order_id
    purchase.region_code, purchase.acknowledged = st.region_code, st.acknowledged
    purchase.is_paid = not st.is_test
    purchase.last_verified_at = utcnow()
    if st.purchase_state == 2:
        purchase.state = "pending"
        return
    if st.purchase_state == 1:
        purchase.state = "canceled"
        await _upsert_entitlement(session, purchase, None, utcnow(), None)
        return
    if plan.min_units and st.quantity < plan.min_units or (plan.max_units and st.quantity > plan.max_units):
        purchase.state = "invalid"
        return
    existing = await session.scalar(select(Entitlement).where(Entitlement.purchase_id == purchase.id))
    purchase.state = "active"
    if existing is None:
        # Stack after any Trip Pass that is active or queued for this user.
        latest_end = await session.scalar(
            select(Entitlement.ends_at)
            .where(
                Entitlement.user_id == purchase.user_id,
                Entitlement.source == "trip_pass",
                Entitlement.status.in_(ACCESS_STATUSES),
                Entitlement.ends_at > utcnow(),
            )
            .order_by(Entitlement.ends_at.desc())
            .limit(1)
        )
        starts = max(utcnow(), latest_end) if latest_end else utcnow()
        purchase.started_at, purchase.expires_at = starts, starts + timedelta(days=st.quantity)
        await _upsert_entitlement(session, purchase, "active", starts, purchase.expires_at)


async def mark_voided(session: AsyncSession, purchase: Purchase, refund_reason: str) -> None:
    from app.domains.creators.service import on_purchase_revoked

    purchase.state = "refunded"
    await session.execute(update(Entitlement).where(Entitlement.purchase_id == purchase.id).values(status="refunded"))
    await on_purchase_revoked(session, purchase, refund_reason)


async def verify_purchase(
    session: AsyncSession,
    client: PlayClient,
    user_id: uuid.UUID,
    provider: str,
    kind: str,
    product_id: str,
    token: str,
    request_id: str | None,
) -> Purchase:
    from app.domains.creators.service import on_purchase_paid

    plan, ppp = await resolve_plan(session, provider, product_id, None)
    if plan.kind != kind:
        raise ApiError(422, "product_kind_mismatch", "Product does not match the requested purchase kind.")
    expected_account = billing_account_id(user_id)
    if kind == "subscription":
        sub = await client.get_subscription(token)
        if sub.product_id and sub.product_id != product_id:
            raise ApiError(422, "product_mismatch", "Purchase token belongs to a different product.")
        account = sub.obfuscated_account_id
    else:
        prod = await client.get_product(product_id, token)
        account = prod.obfuscated_account_id
    if account != expected_account:
        raise ApiError(403, "purchase_account_mismatch", "This purchase was not made for this ROVA account.")
    await session.execute(
        insert(Purchase)
        .values(
            user_id=user_id,
            provider=provider,
            purchase_token=token,
            plan_id=plan.id,
            product_id=product_id,
            kind=kind,
            state="pending",
        )
        .on_conflict_do_nothing(constraint="uq_purchase_token")
    )
    purchase = await session.scalar(
        select(Purchase).where(Purchase.provider == provider, Purchase.purchase_token == token).with_for_update()
    )
    assert purchase is not None
    if purchase.user_id is not None and purchase.user_id != user_id:
        audit.record(
            session,
            actor_type="user",
            actor_id=user_id,
            action="billing.token_reuse_blocked",
            target_type="purchase",
            target_id=purchase.id,
            request_id=request_id,
        )
        await session.commit()
        raise conflict("purchase_belongs_to_another_account", "This purchase is linked to another ROVA account.")
    purchase.user_id = user_id
    if kind == "subscription":
        await apply_subscription(session, purchase, sub)
        if purchase.state in ("active", "in_grace") and not sub.acknowledged:
            await client.acknowledge_subscription(product_id, token)
            purchase.acknowledged = True
    else:
        await apply_trip_pass(session, purchase, prod, plan)
        if purchase.state == "active" and not prod.consumed:
            await client.consume_product(product_id, token)
            purchase.acknowledged = True
    await record_event(
        session,
        provider,
        f"verify:{sha256(token).hex()[:32]}:{purchase.state}:{purchase.order_id}",
        "client_verify",
        purchase.id,
        utcnow(),
        {"state": purchase.state, "kind": kind},
        purchase.state,
    )
    if purchase.state in ("active", "in_grace") and purchase.is_paid:
        await on_purchase_paid(session, purchase)
    if purchase.state == "invalid":
        await session.commit()
        raise ApiError(
            422,
            "trip_pass_duration_invalid",
            f"Trip Pass requires at least {plan.min_units} days. Contact support for a refund.",
        )
    return purchase


async def reconcile_token(
    session: AsyncSession, client: PlayClient, provider: str, token: str, product_id: str | None
) -> Purchase | None:
    from app.domains.creators.service import on_purchase_paid, on_purchase_revoked

    purchase = await session.scalar(
        select(Purchase).where(Purchase.provider == provider, Purchase.purchase_token == token).with_for_update()
    )
    if purchase is None:
        return None
    before = purchase.state
    if purchase.kind == "subscription":
        await apply_subscription(session, purchase, await client.get_subscription(token))
    else:
        plan = await session.get(Plan, purchase.plan_id)
        assert plan is not None
        await apply_trip_pass(
            session, purchase, await client.get_product(product_id or purchase.product_id, token), plan
        )
    if purchase.state in ("active", "in_grace") and purchase.is_paid:
        await on_purchase_paid(session, purchase)
    elif before in ("active", "in_grace", "canceled") and purchase.state in ("revoked", "refunded"):
        await on_purchase_revoked(session, purchase, "provider_state")
    return purchase
