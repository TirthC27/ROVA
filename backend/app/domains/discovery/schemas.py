from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.core.schemas import ApiModel, Availability, Freshness, GeoPoint, Latitude, Longitude
from app.core.stickers import StickerId
from app.domains.crowds.schemas import CrowdCondition


class Attribution(ApiModel):
    source_name: str
    license_name: str
    license_url: str | None
    text: str = Field(description="Attribution text that must be displayed with the content.")
    source_url: str | None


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


class DestinationSummary(ApiModel):
    id: uuid.UUID
    name: str
    category: str
    category_label: str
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


class DestinationPage(ApiModel):
    items: list[DestinationSummary]
    next_cursor: str | None
    freshness: Freshness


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
