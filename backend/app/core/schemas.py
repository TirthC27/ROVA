"""Shared contract primitives (see docs/api-conventions.md)."""

from __future__ import annotations

import base64
import json
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import ApiError

Latitude = Annotated[float, Field(ge=-90, le=90, description="WGS84 latitude, decimal degrees")]
Longitude = Annotated[float, Field(ge=-180, le=180, description="WGS84 longitude, decimal degrees")]


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class GeoPoint(ApiModel):
    lat: Latitude
    lon: Longitude


class BBox(ApiModel):
    min_lon: Longitude
    min_lat: Latitude
    max_lon: Longitude
    max_lat: Latitude


class Money(ApiModel):
    amount_minor: int = Field(description="Integer amount in the currency's minor unit (paise, cents).")
    currency: str = Field(pattern="^[A-Z]{3}$", description="ISO 4217 currency code")


class Freshness(ApiModel):
    """Cache freshness metadata. Clients may display cached data until `stale_after`, then mark it stale."""

    generated_at: datetime
    as_of: datetime | None = Field(description="Time the underlying data was observed/updated. Null if unknown.")
    stale_after: datetime | None
    max_age_seconds: int


class Availability(ApiModel):
    status: Literal["available", "unavailable", "partial"]
    reason: str | None = Field(default=None, description="Machine-readable reason when not available.")


def encode_cursor(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":"), default=str).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str | None) -> dict[str, Any] | None:
    if not cursor:
        return None
    try:
        pad = "=" * (-len(cursor) % 4)
        data = json.loads(base64.urlsafe_b64decode(cursor + pad))
        if not isinstance(data, dict):
            raise ValueError
        return data
    except (ValueError, json.JSONDecodeError) as exc:
        raise ApiError(400, "invalid_cursor", "The pagination cursor is invalid.") from exc
