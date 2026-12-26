"""Shared value types of the BestTime integration (provider adapter, venue matching, service).

BestTime (https://documentation.besttime.app/) returns *relative* busyness: 0-100 % of the venue's own busiest hour
of the typical week (live values can exceed 100). It is never a visitor count, never a share of capacity and not
comparable across venues. Everything here is provider data and stays out of the public OpenData export.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

Bucket = Literal["forecast", "query"]
Operation = Literal["forecast_new", "forecast_refresh", "query_week", "live", "key_status"]


@dataclass(frozen=True)
class ProviderVenue:
    """`venue_info` of a BestTime response, reduced to what ROVA uses (no ratings, prices or reviews)."""

    venue_id: str
    name: str | None
    address: str | None
    lat: float | None
    lon: float | None
    timezone: str | None
    venue_type: str | None  # BestTime broad type, e.g. TOURIST_DESTINATION, PARK, RESTAURANT ("OTHER" when unknown)
    venue_types: tuple[str, ...] = ()  # detailed types, e.g. ("fortress", "tourist_attraction")
    dwell_min: int | None = None  # minutes; None when BestTime reports 0 (= not available)
    dwell_max: int | None = None
    dwell_avg: int | None = None


@dataclass(frozen=True)
class OpeningPeriod:
    opens: str  # "HH:MM" local time
    closes: str  # "HH:MM" local time; may be earlier than `opens` when the period crosses midnight


@dataclass(frozen=True)
class Peak:
    start: int  # hour 0-23, local
    max: int
    end: int
    intensity: int  # 1-5 (BestTime peak_intensity)


@dataclass(frozen=True)
class DayProfile:
    """One local *calendar* day (00:00-23:59). BestTime's own "day" runs 06:00-05:59 next morning; the adapter
    moves the 00:00-05:59 hours of BestTime day d to calendar day d+1 so every hour sits on its real weekday."""

    day: int  # 0 = Monday ... 6 = Sunday (calendar day, venue-local)
    hours: tuple[int | None, ...]  # 24 values for local hours 0..23: relative busyness 0-100, None = closed
    busy_hours: tuple[int, ...] = ()  # provider lists, remapped to this calendar day
    quiet_hours: tuple[int, ...] = ()
    peaks: tuple[Peak, ...] = ()
    opening: tuple[OpeningPeriod, ...] = ()  # periods that *start* on this calendar day
    open_24h: bool = False
    day_mean: int | None = None  # BestTime day_mean / day_max of the BestTime day that starts on this date
    day_max: int | None = None


@dataclass(frozen=True)
class WeekProfile:
    days: tuple[DayProfile, ...]  # exactly 7, Monday first
    timezone: str | None


@dataclass(frozen=True)
class ForecastResult:
    """Outcome of POST /forecasts (new, by name + address) or a refresh by venue_id.

    outcome:
      ok                    forecast created; `venue` and `week` set
      forecast_unavailable  BestTime found a venue but has no foot-traffic data (HTTP 404 resolution_info.code
                            forecast_unavailable); `venue` may carry only id and name
      not_found             no venue found for the input
    """

    outcome: Literal["ok", "forecast_unavailable", "not_found"]
    venue: ProviderVenue | None
    week: WeekProfile | None
    http_status: int
    message: str | None
    latency_ms: int


@dataclass(frozen=True)
class LiveReading:
    """Outcome of POST /forecasts/live for one venue at one moment.

    available=True only when BestTime says venue_live_busyness_available. `valid_until` is the end of the venue's
    current local clock hour (BestTime refreshes live data per clock hour), converted to UTC with zoneinfo so DST
    is handled. When the venue is closed and BestTime gives `venue_next_open`, valid_until is that time (capped by
    the caller). `forecasted_busyness` is the typical value for this hour and must never be shown as live.
    """

    available: bool
    reason: str | None  # None when available; otherwise e.g. closed, live_unavailable, no_data
    live_busyness: int | None
    forecasted_busyness: int | None
    delta: int | None
    hour_start: datetime | None  # aware, UTC
    hour_end: datetime | None  # aware, UTC
    valid_until: datetime  # aware, UTC
    venue_open: bool | None
    next_open: datetime | None  # aware, UTC
    timezone: str | None
    venue: ProviderVenue | None
    http_status: int
    message: str | None
    latency_ms: int


@dataclass(frozen=True)
class KeyStatus:
    """GET /keys/{private key}: free (verified 2026-12-25, balance unchanged across repeated calls)."""

    valid: bool
    active: bool
    credits_forecast: int | None
    credits_query: int | None


ErrorKind = Literal[
    "auth", "rate_limited", "server", "timeout", "network", "malformed", "bad_request", "not_configured"
]


class BestTimeError(Exception):
    """Provider failure. `charged` says whether credits may have been consumed:
    False = certainly not (no request sent, 401, 429), None = unknown (timeout, network after send, 5xx),
    True = BestTime bills it (4xx bad input)."""

    def __init__(
        self,
        kind: ErrorKind,
        message: str,
        *,
        http_status: int | None = None,
        retry_after_s: int | None = None,
        charged: bool | None = None,
        latency_ms: int = 0,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.http_status = http_status
        self.retry_after_s = retry_after_s
        self.charged = charged
        self.latency_ms = latency_ms


@dataclass(frozen=True)
class ForecastQuery:
    name: str
    address: str


@dataclass(frozen=True)
class RovaVenue:
    """The ROVA catalogue fields used to build a BestTime query and validate the returned venue."""

    destination_id: str
    name: str
    category: str
    lat: float
    lon: float
    country_code: str
    country_name: str
    alt_names: tuple[str, ...] = ()
    localized_names: dict[str, str] = field(default_factory=dict)
    subcategory: str | None = None
    admin_region: str | None = None
    locality: str | None = None
    has_boundary: bool = False
    boundary_area_m2: float | None = None


MatchState = Literal["matched", "ambiguous", "rejected"]


@dataclass(frozen=True)
class MatchDecision:
    state: MatchState
    score: float  # 0..1, informative only
    reasons: tuple[str, ...]  # machine-readable codes, e.g. name_match, too_far, incompatible_type
    checks: dict[str, object] = field(default_factory=dict)  # distance_m, name_similarity, type verdict, ...
