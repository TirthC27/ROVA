from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.core.schemas import (
    ApiModel,
    Attribution,  # defined in core so crowd responses can use it too (no discovery <-> crowds import cycle)
    Availability,
    Freshness,
    GeoPoint,
    Latitude,
    Longitude,
    attributions_field,
)
from app.core.stickers import StickerId
from app.domains.crowds.schemas import CrowdCondition


class Photo(ApiModel):
    id: uuid.UUID
    url: str
    thumbnail_url: str | None
    width: int | None
    height: int | None
    author: str
    attribution: Attribution


class PlaceRef(ApiModel):
    id: uuid.UUID
    name: str
    admin_name: str | None
    country_code: str
    kind: str


BoundaryType = Literal["mapped", "associated", "none"]
BOUNDARY_TYPE_DOC = (
    "mapped: the venue's own OpenStreetMap polygon (Type A). associated: a building or site outline linked to a "
    "point venue by containment plus name or building-type evidence (Type B). none: point only, no reliable "
    "boundary (Type C). A boundary is mapped data, not a verified entrance, operating perimeter or geofence."
)


class DestinationSummary(ApiModel):
    id: uuid.UUID
    name: str
    category: str
    category_label: str
    subcategory: str | None = Field(default=None, description="Finer type from the source, e.g. temple, church.")
    boundary_type: BoundaryType = Field(default="none", description=BOUNDARY_TYPE_DOC)
    location: GeoPoint
    place: PlaceRef | None
    country_code: str
    distance_m: float | None = Field(description="Distance from the supplied coordinate; null if none supplied.")
    primary_photo: Photo | None = Field(description="Null when no genuine licensed photo is available.")
    is_hidden_gem: bool
    crowd: CrowdCondition | None = Field(
        description="Current crowd condition (free). Null only when crowd lookup was not requested."
    )


class WeeklyHours(ApiModel):
    day: int = Field(ge=0, le=6, description="0 = Monday")
    open: str = Field(pattern=r"^\d{2}:\d{2}$")
    close: str = Field(pattern=r"^\d{2}:\d{2}$")


class OpeningHours(ApiModel):
    status: Literal["verified", "unknown"]
    timezone: str | None
    weekly: list[WeeklyHours]
    open_now: bool | None = Field(description="Null when hours are unknown.")
    verified_at: datetime | None
    source_name: str | None


class Navigation(ApiModel):
    destination: GeoPoint
    geo_uri: str = Field(description="Android geo: URI for handing off to an installed navigation app.")
    offline_routing_available: Literal[False] = Field(
        default=False, description="ROVA does not provide offline turn-by-turn routing."
    )


class BoundaryInfo(ApiModel):
    type: BoundaryType = Field(description=BOUNDARY_TYPE_DOC)
    confidence: Literal["high", "medium", "low"] | None = Field(
        description="high: valid mapped polygon used as-is. medium: mapped polygon repaired or with several parts, "
        "or associated by name. low: associated by building type only. Null when type is none."
    )
    source_ref: str | None = Field(description="OSM object the geometry comes from, e.g. way/123.")
    source_url: str | None
    area_m2: float | None
    flags: list[str] = Field(description="Validation notes, e.g. repaired, multi_component, oversized.")
    updated_at: datetime | None = Field(description="When the stored geometry last changed.")


class OsmObjectRef(ApiModel):
    osm_type: Literal["node", "way", "relation"]
    osm_id: int
    role: Literal["primary", "merged"] = Field(description="merged: a duplicate OSM object folded into this venue.")
    url: str


class VenueInfo(ApiModel):
    """Normalized venue catalogue fields. Values come from the source as mapped; missing values are null."""

    subcategory: str | None
    alt_names: list[str]
    localized_names: dict[str, str] = Field(description="Language code -> name, e.g. {'hi': '…'}.")
    admin_region: str | None = Field(description="State or region from OSM boundaries; null if not resolved.")
    locality: str | None = Field(description="City or locality from OSM boundaries or the venue's address.")
    website: str | None
    opening_hours_raw: str | None = Field(
        description="OSM opening_hours value as mapped, unverified. See opening_hours for parsed, verified hours."
    )
    osm: list[OsmObjectRef]
    boundary: BoundaryInfo
    source_updated_at: datetime | None = Field(description="Last edit of the primary OSM object.")
    last_synced_at: datetime | None = Field(description="Last import that confirmed this venue in the source.")


class DestinationBoundary(ApiModel):
    destination_id: uuid.UUID
    boundary: BoundaryInfo
    geometry: dict[str, Any] | None = Field(
        description="GeoJSON Polygon or MultiPolygon (WGS84). Null when boundary.type is none."
    )
    detail: Literal["simplified", "full"]
    tolerance_m: float | None = Field(description="Simplification tolerance applied (approximate metres).")
    vertex_count: int | None
    attribution: Attribution


class MonitoringCircle(ApiModel):
    """Coarse wake-up circle for a native geofence. Entering it is not evidence of a visit."""

    center: GeoPoint
    radius_m: int = Field(description="Covers the whole venue polygon.")


class GeofenceVenue(ApiModel):
    venue_id: uuid.UUID
    category: str
    location: GeoPoint = Field(description="Representative point of the venue.")
    geometry: dict[str, Any] = Field(
        description="GeoJSON Polygon or MultiPolygon (WGS84), holes included. May be simplified, but never covers "
        "ground outside the stored boundary."
    )
    boundary_type: Literal["mapped", "associated"]
    boundary_confidence: Literal["high", "medium"]
    boundary_version: str = Field(
        pattern=r"^[0-9a-f]{16}$", description="Changes when the stored geometry changes. Echoed in presence events."
    )
    contribution_eligible: bool
    monitoring: MonitoringCircle


class PresencePolicy(ApiModel):
    """Server-configured presence parameters. Devices use these instead of their built-in defaults."""

    min_dwell_seconds: int
    heartbeat_interval_seconds: int
    fresh_window_seconds: int
    expiry_grace_seconds: int
    queue_expiry_seconds: int = Field(description="Discard a queued event this long after its observation window.")
    observation_bucket_seconds: int = Field(description="`observation_window` is UTC floored to this many seconds.")
    max_accuracy_m: int = Field(description="Fixes less accurate than this never confirm presence.")


class GeofenceCellResponse(ApiModel):
    cell: str = Field(description="Requested cell id.")
    venues: list[GeofenceVenue] = Field(description="Venues eligible for presence observations in this cell.")
    truncated: bool = Field(description="True when the cell holds more eligible venues than the server returns.")
    policy: PresencePolicy
    attributions: list[Attribution]


class DestinationDetail(DestinationSummary):
    description: str | None
    description_attribution: Attribution | None
    photos: list[Photo]
    opening_hours: OpeningHours
    provenance: Attribution
    related: list[DestinationSummary]
    navigation: Navigation
    in_wishlist: bool | None = Field(description="Null for anonymous requests.")
    updated_at: datetime
    venue: VenueInfo | None = Field(
        default=None, description="Venue catalogue fields (OpenStreetMap-derived venues and linked destinations)."
    )
    attributions: list[Attribution] = attributions_field()


class DestinationPage(ApiModel):
    items: list[DestinationSummary]
    next_cursor: str | None
    freshness: Freshness
    attributions: list[Attribution] = attributions_field()


class ExploreSection(ApiModel):
    key: Literal["nearby_favourites", "discover"]
    title: str
    ranking_basis: Literal["community_favourites", "distance", "theme_then_distance"]
    availability: Availability
    items: list[DestinationSummary]


class ExploreResponse(ApiModel):
    origin: GeoPoint | None
    place: PlaceRef | None
    sections: list[ExploreSection]
    hidden_gems: Literal["available", "plus_required"] = Field(
        description="Whether GET /explore/hidden-gems is available to this caller."
    )
    freshness: Freshness
    attributions: list[Attribution] = attributions_field()


class SearchResult(ApiModel):
    type: Literal["place", "destination"]
    place: PlaceRef | None = None
    destination: DestinationSummary | None = None
    location: GeoPoint
    score: float


class SearchResponse(ApiModel):
    query: str
    items: list[SearchResult]
    next_cursor: str | None
    attributions: list[Attribution] = attributions_field()


# --- Local Awareness -------------------------------------------------------------------------

LocalAwarenessCategoryCode = Literal["transport", "expenses", "food"]


class LocalAwarenessCategory(ApiModel):
    code: LocalAwarenessCategoryCode
    label: str


class LocalAwarenessAuthor(ApiModel):
    display_name: str | None = Field(description="Contributor's chosen display name; null if not set.")


class LocalAwarenessVotes(ApiModel):
    up: int
    down: int
    my_vote: Literal[-1, 1] | None


class LocalAwarenessItem(ApiModel):
    id: uuid.UUID
    category: LocalAwarenessCategoryCode
    category_label: str
    title: str
    body: str
    location_label: str
    location: GeoPoint = Field(description="Subject location, coarsened to ~110 m.")
    place: PlaceRef | None
    destination_id: uuid.UUID | None
    sticker_id: str | None = None
    photo_url: str | None
    author: LocalAwarenessAuthor
    location_verified: bool = Field(description="Author's device was near the subject when posting.")
    votes: LocalAwarenessVotes
    created_at: datetime
    valid_until: datetime
    is_mine: bool


class LocalAwarenessFeed(ApiModel):
    categories: list[LocalAwarenessCategory]
    items: list[LocalAwarenessItem]
    next_cursor: str | None
    coverage: Literal["community_reports"] = Field(
        default="community_reports", description="Items are community contributions, not an official or live feed."
    )
    freshness: Freshness


class LocalAwarenessCreate(ApiModel):
    category: LocalAwarenessCategoryCode
    title: str = Field(min_length=3, max_length=60)
    body: str = Field(min_length=3, max_length=80)
    location_label: str = Field(min_length=2, max_length=80, description="e.g. 'Margao station'")
    lat: Latitude = Field(description="Location of the subject of the report.")
    lon: Longitude
    current_lat: Latitude = Field(
        description="Author's current device location; used only for verification and never stored."
    )
    current_lon: Longitude
    current_accuracy_m: float = Field(gt=0, le=500)
    place_id: uuid.UUID | None = None
    destination_id: uuid.UUID | None = None
    sticker_id: StickerId | None = None
    photo_upload_id: uuid.UUID | None = Field(default=None, description="From POST /media (purpose local_awareness)")


class VoteRequest(ApiModel):
    value: Literal[-1, 1]


class FlagRequest(ApiModel):
    reason: Literal["inaccurate", "outdated", "offensive", "spam", "personal_info", "inappropriate_photo", "other"] = (
        Field(description="'inappropriate_photo' hides the photo immediately pending moderator review.")
    )
