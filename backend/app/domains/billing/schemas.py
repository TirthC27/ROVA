from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.core.schemas import ApiModel, Money


class ProviderProduct(ApiModel):
    provider: Literal["google_play", "demo"] = Field(description="'demo' only exists in the demo environment.")
    product_id: str
    base_plan_id: str | None


class PlanOut(ApiModel):
    code: str
    name: str
    kind: Literal["subscription", "trip_pass"]
    market: Literal["IN", "INTL"]
    price: Money = Field(
        description="Server catalogue price. Google Play's localised price is authoritative "
        "at checkout; show the Play price when available."
    )
    billing_period: str | None = Field(description="ISO 8601 duration, e.g. P1M")
    unit: Literal["day"] | None
    min_units: int | None
    max_units: int | None = Field(description="Null = no product-defined maximum.")
    purchasable: bool
    unavailable_reason: str | None = Field(description="e.g. billing_not_configured")
    provider_products: list[ProviderProduct]


class PlansResponse(ApiModel):
    market: Literal["IN", "INTL"]
    plans: list[PlanOut]
    billing_account_id: str | None = Field(
        description="Pass to BillingFlowParams.setObfuscatedAccountId; purchases with a different value are "
        "rejected. Null when not signed in."
    )


class EntitlementOut(ApiModel):
    id: uuid.UUID
    source: Literal["subscription", "trip_pass", "creator_grant", "admin_grant"]
    status: Literal["active", "grace", "on_hold", "paused", "expired", "revoked", "refunded"]
    starts_at: datetime
    ends_at: datetime | None
    auto_renewing: bool | None
    plan_code: str | None


class Features(ApiModel):
    hidden_gems: bool
    terrain_3d: bool
    crowd_predictions: bool


class EntitlementsResponse(ApiModel):
    tier: Literal["free", "plus"]
    plus_until: datetime | None = Field(description="End of current Plus access; null if free or open-ended.")
    features: Features
    entitlements: list[EntitlementOut]
    offline_proof: str | None = Field(
        description="EdDSA-signed JWT for offline Plus checks; null when free or when the signing key is not "
        "configured. Verify with GET /entitlements/keys."
    )
    offline_valid_until: datetime | None
    simulated: bool = Field(description="True when any current entitlement comes from a simulated demo payment.")
    as_of: datetime


class VerifyPurchaseRequest(ApiModel):
    provider: Literal["google_play", "demo"] = Field(
        description="'demo' (simulated checkout) is accepted only in the demo environment; 403 in live."
    )
    kind: Literal["subscription", "trip_pass"]
    product_id: str = Field(min_length=1, max_length=150)
    purchase_token: str = Field(min_length=10, max_length=2048)


class VerifyPurchaseResponse(ApiModel):
    result: Literal["granted", "pending", "not_entitled", "already_processed"]
    purchase_state: str
    entitlements: EntitlementsResponse


class Jwk(ApiModel):
    kty: Literal["OKP"]
    crv: Literal["Ed25519"]
    x: str
    kid: str
    alg: Literal["EdDSA"]
    use: Literal["sig"]


class Jwks(ApiModel):
    keys: list[Jwk]
