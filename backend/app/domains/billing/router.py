from __future__ import annotations

import base64
import binascii
import json
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Header, Request, Response
from fastapi.responses import JSONResponse
from pydantic import Field
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import DB, OPTIONAL_AUTH_OPENAPI, CurrentUser, OptionalUser
from app.core.errors import ApiError, ErrorResponse, not_found
from app.core.idempotency import run_idempotent
from app.core.ratelimit import Limit, enforce
from app.core.schemas import ApiModel, Money
from app.domains.billing import service
from app.domains.billing.google_play import get_play_client, verify_pubsub_push
from app.domains.billing.models import BillingEvent, Plan, PlanProviderProduct, Purchase
from app.domains.billing.schemas import (
    EntitlementsResponse,
    Jwks,
    PlanOut,
    PlansResponse,
    ProviderProduct,
    VerifyPurchaseRequest,
    VerifyPurchaseResponse,
)
from app.domains.users.models import User

router = APIRouter(tags=["subscriptions"])
E = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}


@router.get(
    "/plans",
    response_model=PlansResponse,
    responses=E,
    operation_id="listPlans",
    openapi_extra=OPTIONAL_AUTH_OPENAPI,
    summary="ROVA Plus plan catalogue for a market",
)
async def plans(session: DB, p: OptionalUser, market: Literal["IN", "INTL"] | None = None) -> PlansResponse:
    """`market` should come from the Play Billing country (IN -> India pricing, anything else -> INTL).
    Trip Pass is offered only where an approved price exists (currently India)."""
    if market is None and p:
        market = await session.scalar(select(User.market).where(User.id == p.user_id))
    market = market or "INTL"
    rows = (
        await session.scalars(
            select(Plan).where(Plan.active, Plan.market == market).order_by(Plan.sort_order, Plan.code)
        )
    ).all()
    out = []
    for pl in rows:
        prods = (await session.scalars(select(PlanProviderProduct).where(PlanProviderProduct.plan_id == pl.id))).all()
        out.append(
            PlanOut(
                code=pl.code,
                name=pl.name,
                kind=pl.kind,
                market=pl.market,
                price=Money(amount_minor=pl.price_minor, currency=pl.currency),
                billing_period=pl.billing_period,
                unit=pl.unit,
                min_units=pl.min_units,
                max_units=pl.max_units,
                purchasable=bool(prods),
                unavailable_reason=None if prods else "billing_not_configured",
                provider_products=[
                    ProviderProduct(provider=x.provider, product_id=x.product_id, base_plan_id=x.base_plan_id or None)
                    for x in prods
                ],
            )
        )
    return PlansResponse(
        market=market, plans=out, billing_account_id=service.billing_account_id(p.user_id) if p else None
    )


@router.get(
    "/entitlements",
    response_model=EntitlementsResponse,
    responses=E,
    operation_id="getEntitlements",
    summary="Server-authoritative tier, Plus features and offline entitlement proof",
)
async def entitlements(p: CurrentUser, session: DB) -> EntitlementsResponse:
    return await service.entitlements_view(session, p.user_id)


@router.get(
    "/entitlements/keys",
    response_model=Jwks,
    operation_id="getEntitlementKeys",
    summary="Public keys (JWKS) for verifying offline entitlement proofs",
)
async def entitlement_keys() -> Jwks:
    return Jwks(keys=service.public_jwks())


@router.post(
    "/billing/verify",
    response_model=VerifyPurchaseResponse,
    responses=E,
    operation_id="verifyPurchase",
    summary="Verify a Google Play purchase server-side and grant entitlements",
)
async def verify(
    body: VerifyPurchaseRequest,
    p: CurrentUser,
    session: DB,
    request: Request,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> JSONResponse:
    """Send the purchase token from Play Billing. The server fetches the authoritative state from Google Play,
    checks the obfuscated account id, acknowledges/consumes, and returns entitlements. Client-side success
    flags, prices and expiry are never used. Safe to retry (use Idempotency-Key)."""
    await enforce(Limit("billing_verify", 30, 3600), str(p.user_id))

    async def handler() -> tuple[int, VerifyPurchaseResponse]:
        client = get_play_client(body.provider)
        purchase = await service.verify_purchase(
            session,
            client,
            p.user_id,
            body.provider,
            body.kind,
            body.product_id,
            body.purchase_token,
            getattr(request.state, "request_id", None),
        )
        await session.commit()
        view = await service.entitlements_view(session, p.user_id)
        result = (
            "granted"
            if purchase.state in ("active", "in_grace")
            else "pending"
            if purchase.state == "pending"
            else "not_entitled"
        )
        return 200, VerifyPurchaseResponse(result=result, purchase_state=purchase.state, entitlements=view)

    return await run_idempotent(request, session, str(p.user_id), idempotency_key, body, handler)


class PubSubMessage(ApiModel):
    data: str
    message_id: str = Field(alias="messageId")
    publish_time: str | None = Field(default=None, alias="publishTime")
    attributes: dict[str, str] | None = None


class PubSubPush(ApiModel):
    message: PubSubMessage
    subscription: str


@router.post(
    "/billing/webhooks/{provider}",
    status_code=204,
    responses=E,
    tags=["billing-webhooks"],
    operation_id="billingWebhook",
    summary="Billing provider notifications (Google Play RTDN via Pub/Sub)",
)
async def webhook(
    provider: str, body: PubSubPush, session: DB, authorization: Annotated[str | None, Header()] = None
) -> Response:
    """Authenticated with the Pub/Sub push OIDC token. Each message id is processed once (replay-safe).
    Purchase state is always re-fetched from Google Play, so out-of-order delivery cannot regress state.
    Non-2xx makes Pub/Sub retry."""
    if provider != "google_play":
        raise not_found("provider")
    await verify_pubsub_push(authorization)
    try:
        data: dict[str, Any] = json.loads(base64.b64decode(body.message.data))
    except (binascii.Error, ValueError) as exc:
        raise ApiError(400, "invalid_payload", "Notification payload is not valid base64 JSON.") from exc
    if data.get("packageName") != get_settings().google_play_package_name:
        raise ApiError(400, "unknown_package", "Notification is for a different application.")
    event_id = f"pubsub:{body.message.message_id}"
    if await session.scalar(
        select(BillingEvent.id).where(BillingEvent.provider == provider, BillingEvent.provider_event_id == event_id)
    ):
        return Response(status_code=204)  # replay: already processed
    event_time = (
        datetime.fromtimestamp(int(data.get("eventTimeMillis", 0)) / 1000, UTC) if data.get("eventTimeMillis") else None
    )
    sub = data.get("subscriptionNotification")
    one = data.get("oneTimeProductNotification")
    void = data.get("voidedPurchaseNotification")
    token = (sub or one or void or {}).get("purchaseToken")
    etype = (
        "subscription"
        if sub
        else "one_time"
        if one
        else "voided"
        if void
        else "test"
        if data.get("testNotification")
        else "unknown"
    )
    purchase = None
    result = "ignored"
    if token:
        if void:
            purchase = await session.scalar(
                select(Purchase)
                .where(Purchase.provider == provider, Purchase.purchase_token == token)
                .with_for_update()
            )
            if purchase is not None:
                await service.mark_voided(session, purchase, f"refund_type_{void.get('refundType')}")
                result = "refunded"
            else:
                result = "unlinked"
        else:
            purchase = await service.reconcile_token(
                session, get_play_client(), provider, token, (one or {}).get("sku")
            )
            result = purchase.state if purchase else "unlinked"
    details = {"type": etype, "notification_type": (sub or one or {}).get("notificationType")}
    fresh = await service.record_event(
        session, provider, event_id, etype, purchase.id if purchase else None, event_time, details, result
    )
    if not fresh:
        await session.rollback()  # concurrent duplicate delivery; the other request applied it
        return Response(status_code=204)
    await session.commit()
    return Response(status_code=204)
