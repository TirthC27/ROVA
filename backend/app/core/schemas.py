"""Shared contract primitives (see docs/api-conventions.md)."""

from __future__ import annotations

import base64
import json
import uuid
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


class Attribution(ApiModel):
    # Defined here so discovery and crowd responses can share it (app.domains.discovery.schemas imports the crowd
    # schemas). The module name keeps the published component name `app__domains__discovery__schemas__Attribution`
    # (another `Attribution` exists in maps); app.domains.discovery.schemas re-exports the class.
    __module__ = "app.domains.discovery.schemas"

    source_name: str
    license_name: str
    license_url: str | None
    text: str = Field(description="Attribution text that must be displayed with the content.")
    source_url: str | None
    attribution_url: str | None = Field(
        default=None,
        description="Page to link from `text`, about the source and its licence "
        "(OpenStreetMap: https://www.openstreetmap.org/copyright).",
    )
    license_notice: str | None = Field(
        default=None,
        description="Only for content from an ODbL database (OpenStreetMap): the ODbL 4.3 notice that the content "
        "comes from that database and is available under the ODbL. Show it where the source and licence details "
        "are listed (e.g. 'Open data & licences').",
    )
    database_url: str | None = Field(
        default=None,
        description="Only for ODbL content: where ROVA offers its OpenStreetMap-derived database under the ODbL "
        "(ROVA-OpenData). Null until it is published.",
    )


ATTRIBUTIONS_DOC = (
    "Distinct data sources of the destinations and places in this response (e.g. OpenStreetMap, Wikidata), for "
    "the attribution line shown with the list. Photos carry their own `attribution`."
)


def attributions_field() -> Any:
    return Field(default_factory=list, description=ATTRIBUTIONS_DOC)


def encode_cursor(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, separators=(",", ":"), default=str).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _cursor_error() -> ApiError:
    return ApiError(400, "invalid_cursor", "The pagination cursor is invalid.")


def cursor_time(c: dict[str, Any], key: str = "t") -> datetime:
    """A timezone-aware ISO timestamp from a decoded cursor. Anything else is `invalid_cursor` (400)."""
    try:
        value = datetime.fromisoformat(c[key])
    except (KeyError, TypeError, ValueError) as exc:
        raise _cursor_error() from exc
    if value.tzinfo is None:
        raise _cursor_error()
    return value


def cursor_uuid(c: dict[str, Any], key: str = "id") -> uuid.UUID:
    try:
        return uuid.UUID(str(c[key]))
    except (KeyError, TypeError, ValueError) as exc:
        raise _cursor_error() from exc


def cursor_int(c: dict[str, Any], key: str) -> int:
    value = c.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value < 2**63:  # bigint
        raise _cursor_error()
    return value


def cursor_float(c: dict[str, Any], key: str) -> float:
    value = c.get(key)
    # The range test also refuses NaN, infinity and integers too large to convert to float.
    if isinstance(value, bool) or not isinstance(value, int | float) or not -1e18 <= value <= 1e18:
        raise _cursor_error()
    return float(value)


def cursor_text(c: dict[str, Any], key: str) -> str:
    value = c.get(key)
    if not isinstance(value, str) or "\x00" in value:  # PostgreSQL text cannot hold NUL
        raise _cursor_error()
    return value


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


class Photo(ApiModel):
    id: uuid.UUID
    url: str
    thumbnail_url: str | None
    width: int | None
    height: int | None
    author: str
    attribution: Attribution
