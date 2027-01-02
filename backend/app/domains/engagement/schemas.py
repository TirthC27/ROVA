from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.core.schemas import ApiModel, Freshness, Latitude, Longitude
from app.core.stickers import StickerId
from app.domains.discovery.schemas import DestinationSummary

ExperienceTag = Literal[
    "peaceful", "hidden_gem", "worth_visiting", "overcrowded", "difficult_to_reach", "beautiful_views"
]


class WishlistEntry(ApiModel):
    destination_id: uuid.UUID
    saved: bool = Field(description="False = tombstone (removed); only returned in `since` sync responses.")
    updated_at: datetime
    destination: DestinationSummary | None = Field(description="Null for tombstones.")
    destination_available: bool = Field(
        description="False when the API no longer serves this destination (withdrawn or deactivated with no "
        "replacement) and for tombstones. `destination` is then a historical summary with `primary_photo` and "
        "`crowd` null, `is_hidden_gem` false and `boundary_type` `none`; its detail page returns 404. It can still be "
        "removed with DELETE /wishlist/{destination_id}."
    )


class WishlistPage(ApiModel):
    items: list[WishlistEntry]
    next_cursor: str | None
    sync_token: datetime = Field(description="Pass as `since` on the next sync to receive only changes.")


class FootprintCreate(ApiModel):
    destination_id: uuid.UUID
    current_lat: Latitude = Field(description="Device fix used to verify presence; never stored.")
    current_lon: Longitude
    accuracy_m: float = Field(gt=0, le=200)
    observed_at: datetime = Field(description="Time of the device fix (UTC).")
    experience_tags: list[ExperienceTag] = Field(default_factory=list, max_length=6)
    review: str | None = Field(default=None, max_length=100)
    share_with_community: bool = False
    sticker_id: StickerId | None = None
    photo_upload_id: uuid.UUID | None = Field(default=None, description="From POST /media (purpose footprint)")


class FootprintUpdate(ApiModel):
    photo_upload_id: uuid.UUID | None = Field(default=None, description="Set to attach; send null to remove.")
    experience_tags: list[ExperienceTag] | None = Field(default=None, max_length=6)
    review: str | None = Field(default=None, max_length=200)
    share_with_community: bool | None = None


class Footprint(ApiModel):
    id: uuid.UUID
    destination: DestinationSummary
    destination_available: bool = Field(
        description="False when the API no longer serves this destination (withdrawn or deactivated with no "
        "replacement). `destination` is then a historical summary with `primary_photo` and `crowd` null, "
        "`is_hidden_gem` false and `boundary_type` `none`; its detail page returns 404."
    )
    visited_at: datetime
    location_verified: bool
    visibility: Literal["private", "community"]
    experience_tags: list[ExperienceTag]
    review: str | None
    sticker_id: str | None = None
    photo_url: str | None
    points_awarded: int = Field(description="Points credited for this footprint (0 or 1).")
    same_experience_count: int
    helpful_count: int
    created_at: datetime


class FootprintPage(ApiModel):
    items: list[Footprint]
    next_cursor: str | None


class CommunityFootprint(ApiModel):
    """Anonymous: no author identity, and only the visit date (not time) is exposed."""

    id: uuid.UUID
    destination: DestinationSummary
    experience_tags: list[ExperienceTag]
    review: str | None
    sticker_id: str | None = None
    photo_url: str | None
    verified: bool
    visited_on: date
    same_experience_count: int
    helpful_count: int
    my_reactions: list[Literal["same_experience", "helpful"]]


class CommunityFootprintPage(ApiModel):
    items: list[CommunityFootprint]
    next_cursor: str | None
    freshness: Freshness


class TagCount(ApiModel):
    tag: ExperienceTag
    count: int


class CommunitySummary(ApiModel):
    destination_id: uuid.UUID
    footprint_count: int | None = Field(description="Null when fewer than the minimum cohort (suppressed).")
    tags: list[TagCount] = Field(description="Only tags reported by at least the minimum cohort.")
    suppressed: bool


class ReactionCounts(ApiModel):
    same_experience_count: int
    helpful_count: int
    my_reactions: list[Literal["same_experience", "helpful"]]


class FootprintFlagRequest(ApiModel):
    reason: Literal["inaccurate", "offensive", "spam", "personal_info", "inappropriate_photo", "other"] = Field(
        description="'inappropriate_photo' hides the photo immediately pending moderator review."
    )
