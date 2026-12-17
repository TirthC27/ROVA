"""Google Play Developer API (androidpublisher v3) client and Pub/Sub push authentication.

Only server-fetched purchase state is trusted. Android success flags, prices and expiry are ignored.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

import httpx
import jwt

from app.core.config import get_settings
from app.core.errors import ApiError, not_configured, unauthorized

API = "https://androidpublisher.googleapis.com/androidpublisher/v3/applications"


@dataclass(frozen=True)
class SubscriptionState:
    state: str  # SUBSCRIPTION_STATE_*
    product_id: str
    base_plan_id: str
    expiry: datetime | None
    start: datetime | None
    auto_renewing: bool | None
    acknowledged: bool
    order_id: str | None
    region_code: str | None
    linked_purchase_token: str | None
    obfuscated_account_id: str | None
    is_test: bool
    is_free_trial: bool


@dataclass(frozen=True)
class ProductState:
    purchase_state: int  # 0 purchased, 1 canceled, 2 pending
    consumed: bool
    acknowledged: bool
    order_id: str | None
    quantity: int
    region_code: str | None
    purchase_time: datetime | None
    obfuscated_account_id: str | None
    is_test: bool


class PlayClient(Protocol):
    async def get_subscription(self, token: str) -> SubscriptionState: ...
    async def get_product(self, product_id: str, token: str) -> ProductState: ...
    async def acknowledge_subscription(self, product_id: str, token: str) -> None: ...
    async def consume_product(self, product_id: str, token: str) -> None: ...


def _ts(v: str | None) -> datetime | None:
    if not v:
        return None
    return datetime.fromisoformat(v.replace("Z", "+00:00"))


def _ms(v: str | int | None) -> datetime | None:
    return datetime.fromtimestamp(int(v) / 1000, UTC) if v not in (None, "") else None


def parse_subscription(d: dict[str, Any]) -> SubscriptionState:
    items = d.get("lineItems") or [{}]
    li = max(items, key=lambda x: x.get("expiryTime", ""))
    phase = li.get("offerPhase") or {}
    return SubscriptionState(
        state=d.get("subscriptionState", "SUBSCRIPTION_STATE_UNSPECIFIED"),
        product_id=li.get("productId", ""),
        base_plan_id=(li.get("offerDetails") or {}).get("basePlanId", ""),
        expiry=_ts(li.get("expiryTime")),
        start=_ts(d.get("startTime")),
        auto_renewing=(li.get("autoRenewingPlan") or {}).get("autoRenewEnabled"),
        acknowledged=d.get("acknowledgementState") == "ACKNOWLEDGEMENT_STATE_ACKNOWLEDGED",
        order_id=d.get("latestOrderId"),
        region_code=d.get("regionCode"),
        linked_purchase_token=d.get("linkedPurchaseToken"),
        obfuscated_account_id=(d.get("externalAccountIdentifiers") or {}).get("obfuscatedExternalAccountId"),
        is_test="testPurchase" in d,
        is_free_trial="freeTrial" in phase,
    )


def parse_product(d: dict[str, Any]) -> ProductState:
    return ProductState(
        purchase_state=int(d.get("purchaseState", 2)),
        consumed=int(d.get("consumptionState", 0)) == 1,
        acknowledged=int(d.get("acknowledgementState", 0)) == 1,
        order_id=d.get("orderId"),
        quantity=int(d.get("quantity") or 1),
        region_code=d.get("regionCode"),
        purchase_time=_ms(d.get("purchaseTimeMillis")),
        obfuscated_account_id=d.get("obfuscatedExternalAccountId"),
        is_test=int(d.get("purchaseType", -1)) == 0,
    )


class GooglePlayClient:
    SCOPE = "https://www.googleapis.com/auth/androidpublisher"

    def __init__(self, package: str, service_account_info: dict[str, Any]) -> None:
        from google.oauth2 import service_account

        self.package = package
        self._creds = service_account.Credentials.from_service_account_info(service_account_info, scopes=[self.SCOPE])

    async def _headers(self) -> dict[str, str]:
        if not self._creds.valid:
            from google.auth.transport.requests import Request

            await asyncio.to_thread(self._creds.refresh, Request())
        return {"Authorization": f"Bearer {self._creds.token}"}

    async def _call(self, method: str, url: str) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                r = await c.request(method, url, headers=await self._headers())
        except httpx.HTTPError as exc:
            raise ApiError(503, "billing_provider_unavailable", "Google Play could not be reached.") from exc
        if r.status_code in (400, 404, 410):
            raise ApiError(422, "purchase_not_found", "Google Play does not recognise this purchase.")
        if r.status_code >= 400:
            raise ApiError(503, "billing_provider_unavailable", f"Google Play returned {r.status_code}.")
        return r.json() if r.content else {}

    async def get_subscription(self, token: str) -> SubscriptionState:
        return parse_subscription(
            await self._call("GET", f"{API}/{self.package}/purchases/subscriptionsv2/tokens/{token}")
        )

    async def get_product(self, product_id: str, token: str) -> ProductState:
        return parse_product(
            await self._call("GET", f"{API}/{self.package}/purchases/products/{product_id}/tokens/{token}")
        )

    async def acknowledge_subscription(self, product_id: str, token: str) -> None:
        await self._call(
            "POST", f"{API}/{self.package}/purchases/subscriptions/{product_id}/tokens/{token}:acknowledge"
        )

    async def consume_product(self, product_id: str, token: str) -> None:
        await self._call("POST", f"{API}/{self.package}/purchases/products/{product_id}/tokens/{token}:consume")


_client: PlayClient | None = None


def get_play_client(provider: str = "google_play") -> PlayClient:
    global _client
    if provider == "demo":
        from app.core.errors import forbidden
        from app.domains.billing.demo_play import DemoPlayClient

        if not get_settings().is_demo:
            raise forbidden("demo_provider_disabled", "Simulated payments are only available in the demo environment.")
        return DemoPlayClient()
    if _client is None:
        s = get_settings()
        raw = s.google_play_service_account_json.get_secret_value()
        if not (s.google_play_package_name and raw):
            raise not_configured("billing_provider")
        _client = GooglePlayClient(s.google_play_package_name, json.loads(raw))
    return _client


def set_play_client(c: PlayClient | None) -> None:
    """Test hook."""
    global _client
    _client = c


async def verify_pubsub_push(authorization: str | None) -> None:
    """Pub/Sub push OIDC token: Google-signed, aud = configured audience, email = configured push SA."""
    from app.domains.auth.google import get_jwks

    s = get_settings()
    if not (s.google_pubsub_push_audience and s.google_pubsub_push_service_account):
        raise not_configured("billing_webhook")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise unauthorized("invalid_webhook_signature", "Missing push authentication.")
    token = authorization.split(" ", 1)[1]
    try:
        header = jwt.get_unverified_header(token)
        key = await get_jwks().get(header.get("kid", ""))
        claims = jwt.decode(
            token,
            key=key,
            algorithms=["RS256"],
            audience=s.google_pubsub_push_audience,
            options={"require": ["iss", "aud", "exp", "iat", "email"]},
            leeway=60,
        )
    except (jwt.PyJWTError, ApiError) as exc:
        raise unauthorized("invalid_webhook_signature", "Push authentication failed.") from exc
    if (
        claims.get("iss") not in ("https://accounts.google.com", "accounts.google.com")
        or claims.get("email") != s.google_pubsub_push_service_account
        or claims.get("email_verified") is not True
    ):
        raise unauthorized("invalid_webhook_signature", "Push authentication failed.")
