from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.core.schemas import ApiModel, Attribution, Freshness, GeoPoint, Latitude, Longitude, attributions_field

CrowdLevel = Literal["low", "moderate", "high"]
Confidence = Literal["low", "medium", "high"]


class CrowdCondition(ApiModel):
    """Crowd contract. `unavailable` means *no reliable evidence*; it never means quiet or zero visitors."""

    destination_id: uuid.UUID
    status: Literal["observed", "estimated", "predicted", "unavailable"] = Field(
        description="observed = authorized source count; estimated = relative busyness from opted-in ROVA "
        "contributor sample; predicted = model forecast (Plus); unavailable = insufficient evidence."
    )
    level: CrowdLevel | None = Field(description="Null when status is unavailable.")
    basis: Literal["authorized_source", "rova_contributor_sample", "historical_model", "simulated"] | None = Field(
        description="'simulated' appears only in the demo environment (synthetic contributors)."
    )
    estimated_visitors: int | None = Field(
        description="Only present for `observed` data from an authorized source with a real count. ROVA never "
        "extrapolates whole-venue attendance from contributor devices."
    )
    confidence: Confidence | None
    reason: str | None = Field(
        description="Why data is unavailable, e.g. insufficient_sample, no_recent_data, insufficient_history, stale."
    )
    as_of: datetime | None
    valid_until: datetime | None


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


class ConditionsResponse(ApiModel):
    items: list[CrowdCondition]
    freshness: Freshness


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
    distance_m: float
    distance_from_origin_m: float | None
    crowd: CrowdCondition
    verification: Literal["verified_quieter", "verified_low", "unverified"] = Field(
        description="verified_quieter: both the origin and this place have current evidence and this one is "
        "lower. verified_low: no comparable origin evidence, but this place currently has evidence "
        "of a low crowd. unverified: no current crowd evidence; offered as a discovery alternative "
        "only, with no claim that it is quieter."
    )
    reasons: list[QuietReason]
    score: float
    primary_photo_url: str | None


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


class HeatmapResponse(ApiModel):
    cells: list[HeatCell] = Field(description="Venue-level aggregates only; never individual positions.")
    freshness: Freshness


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
