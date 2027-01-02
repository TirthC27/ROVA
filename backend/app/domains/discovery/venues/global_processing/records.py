"""The shared input record: one destination as read from the catalogue. Original values only, never altered."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True, slots=True, kw_only=True)
class InputRecord:
    id: uuid.UUID
    name: str
    category: str
    country_code: str
    lat: float | None  # destinations.location; None only for a record that cannot be read
    lon: float | None
    status: str = "active"
    inactive_reason: str | None = None
    subcategory: str | None = None
    alt_names: tuple[str, ...] = ()
    localized_names: dict[str, str] = field(default_factory=dict)
    admin_region: str | None = None
    locality: str | None = None
    place_id: uuid.UUID | None = None
    timezone: str | None = None
    description: str | None = None
    description_source_key: str | None = None
    website: str | None = None
    opening_hours: list[dict[str, Any]] | None = None
    opening_hours_raw: str | None = None
    hours_source_key: str | None = None
    hours_verified_at: datetime | None = None
    geofence_radius_m: int | None = 200
    crowd_contribution_eligible: bool = True
    boundary_type: str = "none"  # mapped | associated | none
    boundary_confidence: str | None = None
    boundary_source_ref: str | None = None
    boundary_flags: tuple[str, ...] = ()
    boundary_area_m2: float | None = None
    boundary_md5: str | None = None  # md5 of the stored geometry (EWKB): proves it was not changed
    osm_type: str | None = None
    osm_id: int | None = None
    osm_refs: tuple[str, ...] = ()  # "type/id:role" from destination_osm_refs, sorted
    source_key: str | None = None
    source_ref: str | None = None
    source_url: str | None = None
    source_updated_at: datetime | None = None
    content_hash: str | None = None
    editorial_fields: tuple[str, ...] = ()
    publication_status: str | None = None  # destination_publication; None = no row
    visitor_suitability: str | None = None  # existing manual review decision
    geo_checked: bool = False
    photo_count: int = 0
    photo_attribution_complete: bool = True
    provider_mapping_state: str | None = None  # besttime_venue_mappings.state
    provider_venue_id: str | None = None
    in_bengaluru_city: bool = False  # covered by places relation/19369533..19369537
