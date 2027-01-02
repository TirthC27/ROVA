from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel, Attribution, Freshness, GeoPoint, Latitude, Longitude, Photo, attributions_field

CrowdLevel = Literal["low", "moderate", "high"]
Confidence = Literal["low", "medium", "high"]


class TypicalNow(ApiModel):
    """The provider's usual pattern for the current venue-local hour. Never a current reading."""

    level: CrowdLevel
    relative_busyness: int = Field(
        ge=1,
        le=100,
        description="Typical busyness as a percentage of this venue's own busiest typical hour. Not a visitor count.",
    )
    hour_start: datetime = Field(description="Start of the venue-local hour, in UTC.")
    valid_until: datetime = Field(description="End of that hour.")
    retrieved_at: datetime = Field(description="When ROVA retrieved the typical week.")


class CrowdCondition(ApiModel):
    """Crowd contract. `unavailable` means *no reliable evidence*; it never means quiet or zero visitors."""

    destination_id: uuid.UUID
    status: Literal["observed", "estimated", "predicted", "unavailable"] = Field(
        description="observed = authorized source count; estimated = current relative busyness (from opted-in ROVA "
        "contributors, or live provider data when `basis` is provider_live); predicted = model forecast (Plus); "
        "unavailable = insufficient evidence."
    )
    level: CrowdLevel | None = Field(description="Null when status is unavailable.")
    basis: (
        Literal["authorized_source", "rova_contributor_sample", "historical_model", "simulated", "provider_live"] | None
    ) = Field(
        description="'simulated' appears only in the demo environment (synthetic contributors). 'provider_live' = "
        "BestTime live foot traffic for the current local hour (venue-relative; see `relative_busyness`)."
    )
    estimated_visitors: int | None = Field(
        description="Only present for `observed` data from an authorized source with a real count. ROVA never "
        "extrapolates whole-venue attendance from contributor devices."
    )
    confidence: Confidence | None
    reason: str | None = Field(
        description="Why data is unavailable, e.g. insufficient_sample, no_recent_data, insufficient_history, stale. "
        "closed = the provider's live reading says closed; typically_closed = the typical week shows the venue "
        "closed at this hour (usual pattern, not a current state)."
    )
    as_of: datetime | None
    valid_until: datetime | None
    source: Literal["rova", "besttime"] | None = Field(
        default=None,
        description="Who produced this condition. Set for typical and provider-derived unavailable states. Null for "
        "older responses and for unavailable states with no provider data.",
    )
    relative_busyness: int | None = Field(
        default=None,
        description="provider_live only: current busyness as a percentage of this venue's own busiest typical "
        "hour (can exceed 100). Not a visitor count, not a share of capacity, not comparable between venues.",
    )
    retrieved_at: datetime | None = Field(
        default=None,
        description="When ROVA retrieved the provider data: live readings, and closed or unavailable states "
        "derived from provider data. `as_of` = start of the provider's hourly observation window (provider_live).",
    )
    typical: TypicalNow | None = Field(
        default=None,
        description="The usual pattern for this hour, only when status is unavailable. Never present it as current.",
    )


class ObservationIn(ApiModel):
    lat: Latitude
    lon: Longitude
    accuracy_m: float = Field(gt=0, le=100, description="Horizontal accuracy; fixes worse than 100 m are refused.")
    observed_at: datetime = Field(description="Device fix time (UTC). Must be within the last 10 minutes.")


class ObservationBatch(ApiModel):
    observations: list[ObservationIn] = Field(min_length=1, max_length=20)


class ObservationResult(ApiModel):
    accepted: int = Field(description="Observations matched to a destination and counted.")
    discarded: int = Field(description="Observations not near any destination, duplicate or invalid; not stored.")


class PresenceEventIn(ApiModel):
    """A minimized venue presence observation. It has no coordinate or device identifier fields, and unknown
    fields are rejected."""

    model_config = ConfigDict(extra="forbid")

    venue_id: uuid.UUID
    event_id: uuid.UUID = Field(description="Random UUID per event; reuse it when retrying the same event.")
    boundary_version: str = Field(pattern=r"^[0-9a-f]{16}$")
    event_type: Literal["confirmed_presence", "presence_heartbeat"] = Field(
        description="confirmed_presence: first confirmation of a visit. presence_heartbeat: a later reconfirmation."
    )
    observation_window: datetime = Field(
        description="UTC time of the confirmation, floored to `policy.observation_bucket_seconds` (300). Correct the "
        "device clock before flooring, preferably with `server_time` from a presence response. Never derive the offset "
        "from a cached geofence cell response or from the `Date` header of a response carrying `Age`."
    )
    accuracy_band: Literal["high", "medium"] = Field(description="high: fix accuracy <= 20 m. medium: <= 50 m.")
    consent_generation: int | None = Field(
        default=None,
        ge=1,
        description="`consent_generation` of the authorization under which the observation was made; keep it with the "
        "queued event and never update it. An event with any other value than the current one is `stale`. Omitted "
        "counts as 1, so an account that has ever withdrawn must send it. Since 0.12.0.",
    )


class PresenceEventResult(ApiModel):
    event_id: uuid.UUID
    status: Literal["accepted", "duplicate", "too_soon", "stale", "superseded"] = Field(
        description="accepted: presence recorded or refreshed. duplicate: event_id already processed. too_soon: "
        "refreshed too recently, record unchanged. stale: older than the queue expiry or made "
        "under an earlier consent_generation, discard. superseded: a "
        "newer confirmation at another venue exists, discard. All are final: never retry."
    )
    expires_at: datetime | None = Field(description="When the current record for this venue stops counting.")
    next_heartbeat_seconds: int
    server_time: datetime
    consent_generation: int = Field(
        default=1,
        description="The account's current generation. When it differs from the queued events', drop them and stamp "
        "new observations with it.",
    )


class CommunityPresence(ApiModel):
    """Participating ROVA users only. Not the number of people at the venue, and never evidence that it is quiet."""

    destination_id: uuid.UUID
    status: Literal["available", "insufficient_data"]
    reason: Literal["display_disabled", "below_threshold"] | None
    contributor_band: Literal["10-24", "25-99", "100+"] | None
    freshness: Literal["fresh", "recent"] | None = Field(
        description="fresh: enough contributors confirmed within the fresh window to meet the threshold alone."
    )
    window_seconds: int = Field(description="Observation window: how long a confirmation can count.")
    as_of: datetime | None = Field(description="Floored to the observation bucket.")


class ConditionsResponse(ApiModel):
    items: list[CrowdCondition]
    freshness: Freshness
    attributions: list[Attribution] = Field(
        default_factory=list, description="Attribution for third-party crowd data in `items` (e.g. BestTime.app)."
    )


class PredictionWindow(ApiModel):
    window_start: datetime
    window_end: datetime
    level: CrowdLevel
    confidence: Confidence


class BestTime(ApiModel):
    start: datetime
    end: datetime
    level: CrowdLevel


class PredictionResponse(ApiModel):
    destination_id: uuid.UUID
    status: Literal["predicted", "unavailable"]
    reason: str | None
    method: str | None
    holdout_accuracy: float | None = Field(description="Share of held-out historical windows predicted correctly.")
    windows: list[PredictionWindow]
    best_time: BestTime | None
    trained_at: datetime | None
    disclaimer: str = "Forecast based on past ROVA contributor patterns; estimates may change."


class QuietReason(ApiModel):
    code: Literal["less_crowded", "nearby", "similar_category", "matches_theme", "open_now", "unverified_crowd"]
    text: str


class QuietAlternative(ApiModel):
    destination_id: uuid.UUID
    name: str
    category: str
    location: GeoPoint
    distance_m: float = Field(
        description="Straight-line (not travel) distance in metres from the `lat`/`lon` of the request; from the "
        "origin destination when the request sent no position."
    )
    distance_from_origin_m: float | None = Field(
        description="Straight-line (not travel) distance in metres from the origin destination; null without one."
    )
    crowd: CrowdCondition
    verification: Literal["verified_quieter", "verified_low", "unverified"] = Field(
        description="verified_quieter: both the origin and this place have current authorized-source readings and "
        "this one is lower. verified_low: nothing comparable for the origin, but this place currently has evidence "
        "of a low crowd (BestTime and ROVA contributor levels are relative to each place's own history and are never "
        "compared between places). unverified: no current crowd evidence; offered as a discovery alternative "
        "only, with no claim that it is quieter."
    )
    reasons: list[QuietReason]
    score: float
    primary_photo_url: str | None = Field(
        description="Thumbnail (or full) URL of the primary photo, without attribution. Kept for clients before "
        "0.13.0; prefer `primary_photo`."
    )
    primary_photo: Photo | None = Field(
        default=None,
        description="Since 0.13.0: the destination's primary photo with its licence attribution, the same object "
        "`GET /destinations/{id}` returns as `primary_photo`. Null when the place has no photo. Show the attribution "
        "with the image. No provider call is made for it.",
    )


class QuietNearbyResponse(ApiModel):
    origin: GeoPoint
    origin_destination_id: uuid.UUID | None
    origin_crowd: CrowdCondition | None
    alternatives: list[QuietAlternative]
    availability: Literal["available", "unverified_only", "no_candidates"]
    freshness: Freshness
    attributions: list[Attribution] = attributions_field()


class HeatCell(ApiModel):
    destination_id: uuid.UUID
    location: GeoPoint
    level: CrowdLevel
    status: Literal["observed", "estimated"]
    confidence: Confidence


class ProviderHeatCell(ApiModel):
    destination_id: uuid.UUID
    location: GeoPoint
    level: CrowdLevel
    relative_busyness: int = Field(description="Venue-relative live busyness (% of its busiest typical hour).")
    as_of: datetime | None
    valid_until: datetime


class HeatmapResponse(ApiModel):
    cells: list[HeatCell] = Field(description="Venue-level aggregates only; never individual positions.")
    freshness: Freshness
    provider_cells: list[ProviderHeatCell] = Field(
        default_factory=list,
        description="Cached BestTime live readings in the box (never fetched for the map). Venue-relative levels.",
    )
    attributions: list[Attribution] = Field(default_factory=list, description="Attribution for provider_cells.")


class TypicalHour(ApiModel):
    hour: int = Field(ge=0, le=23, description="Venue-local hour of the day.")
    relative_busyness: int | None = Field(
        description="Typical busyness, % of this venue's busiest typical hour of the week. Null = usually closed."
    )


class TypicalOpening(ApiModel):
    opens: str = Field(description="Local time HH:MM.")
    closes: str = Field(description="Local time HH:MM; earlier than `opens` when the period crosses midnight.")


class TypicalDay(ApiModel):
    day: int = Field(ge=0, le=6, description="0 = Monday ... 6 = Sunday (venue-local calendar day).")
    hours: list[TypicalHour]
    busy_hours: list[int]
    quiet_hours: list[int]
    quietest_open_hours: list[int] = Field(description="Computed by ROVA from `hours`: up to 3 lowest open hours.")
    busiest_hours: list[int] = Field(description="Computed by ROVA from `hours`: up to 3 highest hours.")
    opening: list[TypicalOpening]
    open_24h: bool


class TypicalWeekResponse(ApiModel):
    """Provider-generated typical week. Historical pattern, never current conditions."""

    destination_id: uuid.UUID
    status: Literal["available", "unavailable"]
    reason: str | None = Field(
        description="When unavailable: unsupported_venue, ambiguous_match, insufficient_information, "
        "provider_outage, budget_limited, request_limited, pending, provider_disabled, not_requested."
    )
    data_type: Literal["typical_week"] = "typical_week"
    source: Literal["besttime"] = "besttime"
    timezone: str | None
    retrieved_at: datetime | None = Field(description="When ROVA retrieved this week from the provider.")
    stale: bool = Field(description="True when the cached week is older than the configured staleness limit.")
    days: list[TypicalDay]
    today: int | None = Field(description="Venue-local weekday now (0 = Monday), to highlight in the UI.")
    dwell_time_minutes: dict[str, int] | None = Field(description="min / max / avg typical visit, when provided.")
    disclaimer: str = (
        "Typical busyness for this weekday and hour, based on past weeks (BestTime.app). Not live, not a visitor "
        "count; 100 = this venue's busiest typical hour."
    )
    attributions: list[Attribution] = Field(default_factory=list)


class AlertSubscription(ApiModel):
    id: uuid.UUID
    destination_id: uuid.UUID
    destination_name: str
    trigger_level: Literal["low", "high"]
    created_at: datetime
    last_notified_at: datetime | None


class AlertCreate(ApiModel):
    destination_id: uuid.UUID
    trigger_level: Literal["low", "high"] = Field(
        description="'low' = tell me when it becomes quiet; 'high' = warn me when it becomes busy."
    )


class SourceReadingIn(ApiModel):
    destination_id: uuid.UUID
    observed_at: datetime
    valid_for_minutes: int = Field(ge=5, le=240)
    visitor_count: int | None = Field(default=None, ge=0)
    capacity: int | None = Field(default=None, gt=0)
    level: CrowdLevel | None = None


class SourceReadingBatch(ApiModel):
    readings: list[SourceReadingIn] = Field(min_length=1, max_length=500)
