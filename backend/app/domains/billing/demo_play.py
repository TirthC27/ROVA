"""Demo-mode payment provider. Implements the same PlayClient protocol so the real verification, entitlement,
Trip Pass stacking and referral code paths run unchanged. Only reachable when ROVA_MODE=demo.

Purchase token format (created by the demo APK's simulated checkout popup):
    demo:<billing_account_id>:<product_id>:<quantity>:<nonce>
A nonce starting with `fail` simulates a declined payment (Play would not recognise the token), `pending`
simulates a pending payment.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from app.core.errors import ApiError
from app.domains.billing.google_play import ProductState, SubscriptionState

TOKEN = re.compile(r"^demo:([0-9a-f]{64}):([A-Za-z0-9._-]{1,150}):(\d{1,3}):([A-Za-z0-9_-]{6,64})$")


def _parse(token: str) -> tuple[str, str, int, str]:
    m = TOKEN.match(token)
    if not m:
        raise ApiError(422, "purchase_not_found", "Demo payment token is not valid.")
    account, product, qty, nonce = m.groups()
    if int(qty) < 1:
        raise ApiError(422, "trip_pass_duration_invalid", "Quantity must be at least 1 (Trip Pass minimum is 3 days).")
    if nonce.startswith("fail"):
        raise ApiError(422, "purchase_not_found", "Simulated payment was declined.")
    return account, product, int(qty), nonce


class DemoPlayClient:
    async def get_subscription(self, token: str) -> SubscriptionState:
        account, product, _, nonce = _parse(token)
        now = datetime.now(UTC)
        return SubscriptionState(
            state="SUBSCRIPTION_STATE_PENDING" if nonce.startswith("pending") else "SUBSCRIPTION_STATE_ACTIVE",
            product_id=product,
            base_plan_id="monthly",
            expiry=now + timedelta(days=30),
            start=now,
            auto_renewing=True,
            acknowledged=False,
            order_id=f"DEMO.{nonce}",
            region_code=None,
            linked_purchase_token=None,
            obfuscated_account_id=account,
            is_test=False,
            is_free_trial=False,
        )

    async def get_product(self, product_id: str, token: str) -> ProductState:
        account, product, qty, nonce = _parse(token)
        if product != product_id:
            raise ApiError(422, "product_mismatch", "Purchase token belongs to a different product.")
        return ProductState(
            purchase_state=2 if nonce.startswith("pending") else 0,
            consumed=False,
            acknowledged=False,
            order_id=f"DEMO.{nonce}",
            quantity=qty,
            region_code=None,
            purchase_time=datetime.now(UTC),
            obfuscated_account_id=account,
            is_test=False,
        )

    async def acknowledge_subscription(self, product_id: str, token: str) -> None:
        return None

    async def consume_product(self, product_id: str, token: str) -> None:
        return None
