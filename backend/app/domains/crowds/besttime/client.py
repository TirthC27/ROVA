"""BestTime HTTP adapter (https://documentation.besttime.app/): one shared httpx client, bounded timeouts, error
mapping with credit attribution (`BestTimeError.charged`) and pure response parsers.

Behaviour verified with controlled real calls on 2026-12-25:
- keys travel as query parameters (api_key_private for POST /forecasts, POST /forecasts/live, GET /keys/{key},
  GET /venues/{id}; api_key_public for GET /forecasts/week). httpx logs full URLs, so this module installs a
  redacting logging filter on the `httpx`/`httpcore` loggers; keys never reach messages, logs or returned objects.
- a BestTime "day" runs 06:00-05:59; `parse_week` moves hours 0-5 to the next calendar day.
- 401/429/5xx are not billed; unsuccessful forecasts (4xx) are. The only retry is one repeat after a connect
  failure (the request never reached BestTime), so a billable request is never sent twice.

Credit accounting, rate limiting and circuit breaking belong to the calling service, not to this adapter.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time as _time
from datetime import UTC, date, datetime, timedelta
from datetime import time as dtime
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from app.domains.crowds.besttime.types import (
    BestTimeError,
    DayProfile,
    ForecastQuery,
    ForecastResult,
    KeyStatus,
    LiveReading,
    OpeningPeriod,
    Peak,
    ProviderVenue,
    WeekProfile,
)

log = logging.getLogger("rova.besttime")

USER_AGENT = "ROVA-backend (+besttime integration)"
CONNECT_TIMEOUT_S = 5.0
CLOSED = 999  # hour_analysis.intensity_nr for a closed hour
LIVE_CLOSED_MAX = timedelta(hours=12)  # cap for valid_until while a venue is closed
_NAME_MAX = 256  # BestTime input limits
_ADDRESS_MAX = 1024
_VENUE_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_REDACTED = "[REDACTED]"
_MESSAGE_MAX = 300

# --- secret redaction -------------------------------------------------------------------------------------------

_SECRETS: set[str] = set()
_LOGGERS = (
    "httpx",
    "httpcore",
    "httpcore.connection",
    "httpcore.http11",
    "httpcore.http2",
    "httpcore.proxy",
    "httpcore.socks",
)


def redact(text: str) -> str:
    """Remove every registered BestTime key from `text`."""
    for s in _SECRETS:
        if s in text:
            text = text.replace(s, _REDACTED)
    return text


class _RedactKeys(logging.Filter):
    """Rewrites log records of the HTTP libraries so request URLs never carry BestTime keys. Logger filters only
    see records logged on that exact logger, hence one instance on each httpx/httpcore logger."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not _SECRETS:
            return True
        try:
            msg = record.getMessage()
        except Exception:  # a broken record must not break logging
            return True
        clean = redact(msg)
        if clean != msg:
            record.msg, record.args = clean, None
        return True


_FILTER = _RedactKeys()


def _install_redaction(*keys: str) -> None:
    for k in keys:
        if k:
            _SECRETS.add(k)
    for name in _LOGGERS:
        lg = logging.getLogger(name)
        if _FILTER not in lg.filters:
            lg.addFilter(_FILTER)


def _clip(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return redact(value.strip())[:_MESSAGE_MAX]


# --- small validators -------------------------------------------------------------------------------------------


def _int(v: Any) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _float(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, int | float):
        return None
    return float(v)


def _str(v: Any) -> str | None:
    return v.strip() if isinstance(v, str) and v.strip() else None


def _malformed(what: str, latency_ms: int = 0, http_status: int | None = 200) -> BestTimeError:
    return BestTimeError(
        "malformed", f"BestTime response malformed: {what}", http_status=http_status, charged=True,
        latency_ms=latency_ms,
    )  # fmt: skip


def _zone(name: str | None) -> ZoneInfo | None:
    if not name:
        return None
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None


# --- parsers ----------------------------------------------------------------------------------------------------


def parse_venue(info: dict[str, Any]) -> ProviderVenue:
    """`venue_info` -> ProviderVenue. Accepts venue_lon and venue_lng, venue_address and address; dwell 0 -> None."""
    if not isinstance(info, dict):
        raise _malformed("venue_info")
    venue_id = _str(info.get("venue_id"))
    if venue_id is None:
        raise _malformed("venue_info.venue_id")
    lat = _float(info.get("venue_lat"))
    lon = _float(info.get("venue_lon"))
    if lon is None:
        lon = _float(info.get("venue_lng"))
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        lat = lon = None
    types = info.get("venue_types")
    venue_types = tuple(t for t in types if isinstance(t, str) and t) if isinstance(types, list) else ()

    def dwell(key: str) -> int | None:
        v = _int(info.get(key))
        return v if v is not None and v > 0 else None

    return ProviderVenue(
        venue_id=venue_id,
        name=_str(info.get("venue_name")),
        address=_str(info.get("venue_address")) or _str(info.get("address")),
        lat=lat,
        lon=lon,
        timezone=_str(info.get("venue_timezone")),
        venue_type=_str(info.get("venue_type")),
        venue_types=venue_types,
        dwell_min=dwell("venue_dwell_time_min"),
        dwell_max=dwell("venue_dwell_time_max"),
        dwell_avg=dwell("venue_dwell_time_avg"),
    )


def _cal_day(bt_day: int, hour: int) -> int:
    """Calendar weekday of `hour` (0-23) inside BestTime day `bt_day` (which runs 06:00-05:59)."""
    return bt_day if hour >= 6 else (bt_day + 1) % 7


def _hhmm(hour: Any, minute: Any) -> str | None:
    h, m = _int(hour), _int(minute) if minute is not None else 0
    if h is None or m is None or not (0 <= h <= 47 and 0 <= m <= 59):
        return None
    return f"{h % 24:02d}:{m:02d}"


def parse_week(analysis: Any, timezone: str | None) -> WeekProfile:
    """BestTime `analysis` (7 BestTime days, day_raw index 0 = 06:00) -> 7 venue-local calendar days, Monday first.
    Hours 0-5 of BestTime day d, and lists/peaks/opening periods starting then, move to calendar day d+1."""
    if not isinstance(analysis, list) or len(analysis) != 7:
        raise _malformed("analysis must list 7 days")
    hours: list[list[int | None]] = [[None] * 24 for _ in range(7)]
    busy: list[list[int]] = [[] for _ in range(7)]
    quiet: list[list[int]] = [[] for _ in range(7)]
    peaks: list[list[Peak]] = [[] for _ in range(7)]
    opening: list[list[OpeningPeriod]] = [[] for _ in range(7)]
    open24 = [False] * 7
    mean: list[int | None] = [None] * 7
    peak_max: list[int | None] = [None] * 7
    seen: set[int] = set()

    for item in analysis:
        if not isinstance(item, dict) or not isinstance(item.get("day_info"), dict):
            raise _malformed("analysis day")
        info = item["day_info"]
        d = _int(info.get("day_int"))
        if d is None or not 0 <= d <= 6 or d in seen:
            raise _malformed("analysis day_int")
        seen.add(d)
        raw = item.get("day_raw")
        if not isinstance(raw, list) or len(raw) != 24 or any(_int(v) is None or not 0 <= v <= 100 for v in raw):
            raise _malformed("analysis day_raw")
        closed: dict[int, bool] = {}
        ha = item.get("hour_analysis")
        if isinstance(ha, list):
            for h in ha:
                if isinstance(h, dict) and _int(h.get("hour")) is not None and _int(h.get("intensity_nr")) is not None:
                    closed[h["hour"] % 24] = h["intensity_nr"] == CLOSED
        for i, v in enumerate(raw):
            clock = (6 + i) % 24
            hours[_cal_day(d, clock)][clock] = None if closed.get(clock, False) else v

        for src, dst in ((item.get("busy_hours"), busy), (item.get("quiet_hours"), quiet)):
            if isinstance(src, list):
                for h in src:
                    if _int(h) is not None and 0 <= h <= 23:
                        dst[_cal_day(d, h)].append(h)
        if isinstance(item.get("peak_hours"), list):
            for p in item["peak_hours"]:
                if not isinstance(p, dict):
                    continue
                vals = [_int(p.get(k)) for k in ("peak_start", "peak_max", "peak_end", "peak_intensity")]
                if any(v is None for v in vals) or not all(0 <= v <= 23 for v in vals[:3]):
                    continue
                start, pmax, end, intensity = vals
                peaks[_cal_day(d, start)].append(Peak(start=start, max=pmax, end=end, intensity=intensity))
        v2 = info.get("venue_open_close_v2")
        if isinstance(v2, dict):
            open24[d] = v2.get("open_24h") is True
            if isinstance(v2.get("24h"), list):
                for period in v2["24h"]:
                    if not isinstance(period, dict):
                        continue
                    opens = _hhmm(period.get("opens"), period.get("opens_minutes"))
                    closes = _hhmm(period.get("closes"), period.get("closes_minutes"))
                    if opens is None or closes is None:
                        continue
                    opening[_cal_day(d, int(opens[:2]))].append(OpeningPeriod(opens=opens, closes=closes))
        mean[d] = _int(info.get("day_mean"))
        peak_max[d] = _int(info.get("day_max"))

    days = tuple(
        DayProfile(
            day=c,
            hours=tuple(hours[c]),
            busy_hours=tuple(sorted(set(busy[c]))),
            quiet_hours=tuple(sorted(set(quiet[c]))),
            peaks=tuple(sorted(peaks[c], key=lambda p: p.start)),
            opening=tuple(sorted(opening[c], key=lambda o: o.opens)),
            open_24h=open24[c],
            day_mean=mean[c],
            day_max=peak_max[c],
        )
        for c in range(7)
    )
    return WeekProfile(days=days, timezone=timezone)


_LOCALTIME_FORMATS = ("%A %Y-%m-%d %I:%M%p", "%Y-%m-%d %I:%M%p", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S")


def _parse_localtime(value: Any) -> datetime | None:
    """BestTime `venue_current_localtime` ('Friday 2026-12-25 03:40PM') as a naive local datetime."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    for fmt in _LOCALTIME_FORMATS:
        try:
            return datetime.strptime(text, fmt)  # naive wall-clock time; zone applied by the caller
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text).replace(tzinfo=None)
    except ValueError:
        return None


def _hour_window(tz: ZoneInfo, local_now: datetime | None, hour_start: int | None, now: datetime) -> datetime:
    """UTC start of the venue's current local clock hour. DST-safe: an ambiguous wall time (fall back) resolves to
    the interpretation that contains `now`, else the earlier one (shorter cache); hours are added in UTC."""
    if local_now is None:
        local_now = now.astimezone(tz).replace(tzinfo=None)
    h = hour_start if hour_start is not None and 0 <= hour_start <= 23 else local_now.hour
    day: date = local_now.date()
    if h - local_now.hour > 12:  # e.g. local 00:05 while BestTime still reports hour 23 of the previous day
        day -= timedelta(days=1)
    elif local_now.hour - h > 12:
        day += timedelta(days=1)
    naive = datetime.combine(day, dtime(h))
    starts = sorted({naive.replace(tzinfo=tz, fold=f).astimezone(UTC) for f in (0, 1)})
    for s in starts:
        if s <= now < s + timedelta(hours=1):
            return s
    return starts[0]


def _aware_utc(now: datetime | None) -> datetime:
    if now is None:
        return datetime.now(UTC)
    return now.replace(tzinfo=UTC) if now.tzinfo is None else now.astimezone(UTC)


def parse_live(payload: Any, http_status: int, latency_ms: int, now: datetime) -> LiveReading:
    """POST /forecasts/live response -> LiveReading. `forecasted_busyness` never fills `live_busyness`."""
    now = _aware_utc(now)
    if http_status == 404:
        info = payload.get("venue_info") if isinstance(payload, dict) else None
        return LiveReading(
            available=False, reason="venue_not_found", live_busyness=None, forecasted_busyness=None, delta=None,
            hour_start=None, hour_end=None, valid_until=now + timedelta(hours=1), venue_open=None, next_open=None,
            timezone=None, venue=_venue_or_none(info), http_status=http_status,
            message=_clip(payload.get("message")) if isinstance(payload, dict) else None, latency_ms=latency_ms,
        )  # fmt: skip
    if not isinstance(payload, dict):
        raise _malformed("live payload", latency_ms)
    status = payload.get("status")
    analysis = payload.get("analysis")
    info = payload.get("venue_info") if isinstance(payload.get("venue_info"), dict) else {}
    if status == "OK" and not isinstance(analysis, dict):
        raise _malformed("live analysis", latency_ms)
    analysis = analysis if isinstance(analysis, dict) else {}
    flag = analysis.get("venue_live_busyness_available")
    if flag is not None and not isinstance(flag, bool):
        raise _malformed("venue_live_busyness_available", latency_ms)
    available = flag is True
    live = _int(analysis.get("venue_live_busyness"))
    if available and (live is None or live < 0):
        raise _malformed("venue_live_busyness", latency_ms)

    tz_name = _str(info.get("venue_timezone"))
    tz = _zone(tz_name)
    open_txt = _str(info.get("venue_open"))
    venue_open = {"open": True, "closed": False}.get(open_txt.casefold()) if open_txt else None
    next_open: datetime | None = None
    if isinstance(info.get("venue_next_open"), str):
        try:
            parsed = datetime.fromisoformat(info["venue_next_open"])
            if parsed.tzinfo is None and tz is not None:
                parsed = parsed.replace(tzinfo=tz)
            next_open = parsed.astimezone(UTC) if parsed.tzinfo is not None else None
        except ValueError:
            next_open = None

    hour_start = hour_end = None
    if tz is None:
        tz_name = None
        end_of_hour = now + timedelta(minutes=60)
    else:
        local_now = _parse_localtime(info.get("venue_current_localtime")) or _parse_localtime(
            info.get("venue_current_localtime_iso")
        )
        start = _hour_window(tz, local_now, _int(analysis.get("hour_start")), now)
        end_of_hour = start + timedelta(hours=1)
        if available:
            hour_start, hour_end = start, end_of_hour

    if available:
        reason, valid_until = None, end_of_hour
    elif venue_open is False:
        reason = "closed"
        valid_until = min(next_open, now + LIVE_CLOSED_MAX) if next_open and next_open > now else end_of_hour
    elif status == "OK" or venue_open is True or analysis:
        reason, valid_until = "live_unavailable", end_of_hour
    else:
        reason, valid_until = "no_data", end_of_hour

    return LiveReading(
        available=available,
        reason=reason,
        live_busyness=live if available else None,
        forecasted_busyness=_int(analysis.get("venue_forecasted_busyness")),
        delta=_int(analysis.get("venue_live_forecasted_delta")) if available else None,
        hour_start=hour_start,
        hour_end=hour_end,
        valid_until=valid_until,
        venue_open=venue_open,
        next_open=next_open,
        timezone=tz_name,
        venue=_venue_or_none(info),
        http_status=http_status,
        message=_clip(payload.get("message")),
        latency_ms=latency_ms,
    )


def _venue_or_none(info: Any) -> ProviderVenue | None:
    if not isinstance(info, dict) or _str(info.get("venue_id")) is None:
        return None
    return parse_venue(info)


def _resolution_code(body: Any) -> str | None:
    ri = body.get("resolution_info") if isinstance(body, dict) else None
    return _str(ri.get("code")) if isinstance(ri, dict) else None


def _retry_after(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return max(0, int(value.strip()))
    except ValueError:
        return None


# --- client -----------------------------------------------------------------------------------------------------


class BestTimeClient:
    """Async BestTime adapter. Create once per process and share; call `aclose()` on shutdown."""

    def __init__(
        self,
        private_key: str,
        public_key: str,
        base_url: str,
        timeout_s: float,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.__private = private_key or ""
        self.__public = public_key or ""
        _install_redaction(self.__private, self.__public)
        self._timeout_s = float(timeout_s)
        self._http = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=httpx.Timeout(self._timeout_s, connect=min(CONNECT_TIMEOUT_S, self._timeout_s)),
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            transport=transport,
            follow_redirects=False,
        )

    def __repr__(self) -> str:
        return f"BestTimeClient(base_url={str(self._http.base_url)!r}, timeout_s={self._timeout_s})"

    async def aclose(self) -> None:
        await self._http.aclose()

    # -- transport ---------------------------------------------------------------------------------------------

    def _key(self, kind: str) -> str:
        key = self.__private if kind == "private" else self.__public
        if not key:
            raise BestTimeError("not_configured", f"BestTime {kind} API key is not configured", charged=False)
        return key

    async def _call(self, op: str, method: str, path: str, params: dict[str, str]) -> tuple[int, Any, int]:
        """Send one request (one extra attempt only after a connect failure). Returns (status, json|None, ms) for
        2xx/4xx except 401/403/429; raises BestTimeError for those, 5xx and transport failures."""
        started = _time.perf_counter()

        def ms() -> int:
            return int((_time.perf_counter() - started) * 1000)

        response: httpx.Response | None = None
        deadline = asyncio.get_running_loop().time() + self._timeout_s  # total budget, both attempts included
        for attempt in (1, 2):
            try:
                async with asyncio.timeout_at(deadline):
                    response = await self._http.request(method, path, params=params)
                break
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                if attempt == 1:
                    log.warning("besttime %s connect failed (%s), retrying once", op, type(exc).__name__)
                    continue
                raise BestTimeError(
                    "network", f"BestTime unreachable: {type(exc).__name__}", charged=False, latency_ms=ms()
                ) from None
            except (httpx.TimeoutException, TimeoutError) as exc:
                charged = False if isinstance(exc, httpx.PoolTimeout) else None
                raise BestTimeError(
                    "timeout", f"BestTime timed out: {type(exc).__name__}", charged=charged, latency_ms=ms()
                ) from None
            except httpx.HTTPError as exc:
                raise BestTimeError(
                    "network", f"BestTime transport error: {type(exc).__name__}: {redact(str(exc))[:200]}",
                    charged=None, latency_ms=ms(),
                ) from None  # fmt: skip
        assert response is not None
        latency = ms()
        status = response.status_code
        log.info("besttime %s http_status=%d latency_ms=%d", op, status, latency)
        try:
            body: Any = response.json()
        except ValueError:
            body = None
        message = _clip(body.get("message")) if isinstance(body, dict) else None
        detail = f" ({message})" if message else ""
        if status in (401, 403):
            raise BestTimeError(
                "auth", f"BestTime rejected the API key: HTTP {status}{detail}", http_status=status, charged=False,
                latency_ms=latency,
            )  # fmt: skip
        if status == 429:
            raise BestTimeError(
                "rate_limited", "BestTime rate limit reached (HTTP 429)", http_status=status, charged=False,
                retry_after_s=_retry_after(response.headers.get("Retry-After")), latency_ms=latency,
            )  # fmt: skip
        if status >= 500:
            raise BestTimeError(
                "server", f"BestTime server error: HTTP {status}", http_status=status, charged=False, latency_ms=latency
            )
        if status == 200 and not isinstance(body, dict):
            raise _malformed("non-JSON body", latency)
        if status >= 300 and status != 404:
            raise BestTimeError(
                "bad_request", f"BestTime rejected the request: HTTP {status}{detail}", http_status=status,
                charged=True, latency_ms=latency,
            )  # fmt: skip
        return status, body, latency

    @staticmethod
    def _bad_status(status: int, body: Any, latency: int) -> BestTimeError:
        message = _clip(body.get("message")) if isinstance(body, dict) else None
        return BestTimeError(
            "bad_request", f"BestTime unexpected response: HTTP {status}" + (f" ({message})" if message else ""),
            http_status=status, charged=True, latency_ms=latency,
        )  # fmt: skip

    @staticmethod
    def _venue_id(venue_id: str) -> str:
        if not isinstance(venue_id, str) or not _VENUE_ID.match(venue_id):
            raise BestTimeError("bad_request", "invalid BestTime venue_id", charged=False)
        return venue_id

    # -- operations --------------------------------------------------------------------------------------------

    async def key_status(self) -> KeyStatus:
        """GET /keys/{private key}: validity and remaining credits (free of charge)."""
        key = self._key("private")
        status, body, latency = await self._call("key_status", "GET", f"/keys/{quote(key, safe='')}", {})
        if status != 200:
            raise self._bad_status(status, body, latency)
        valid, active = body.get("valid"), body.get("active")
        if not isinstance(valid, bool) or not isinstance(active, bool):
            raise _malformed("key status", latency)
        return KeyStatus(
            valid=valid,
            active=active,
            credits_forecast=_int(body.get("credits_forecast")),
            credits_query=_int(body.get("credits_query")),
        )

    async def forecast_new(self, query: ForecastQuery) -> ForecastResult:
        """POST /forecasts by name + address (forecast credits; billed even when unsuccessful)."""
        name, address = (query.name or "").strip(), (query.address or "").strip()
        if not name or not address:
            raise BestTimeError("bad_request", "venue name and address are required", charged=False)
        params = {"api_key_private": self._key("private"), "venue_name": name[:_NAME_MAX]}
        params["venue_address"] = address[:_ADDRESS_MAX]
        return self._forecast_result(*await self._call("forecast_new", "POST", "/forecasts", params))

    async def forecast_refresh(self, venue_id: str) -> ForecastResult:
        """POST /forecasts by venue_id: a new forecast for an already known venue (forecast credits)."""
        params = {"api_key_private": self._key("private"), "venue_id": self._venue_id(venue_id)}
        return self._forecast_result(*await self._call("forecast_refresh", "POST", "/forecasts", params))

    async def query_week(self, venue_id: str) -> ForecastResult:
        """GET /forecasts/week: the stored typical week of a forecasted venue (query credit)."""
        params = {"api_key_public": self._key("public"), "venue_id": self._venue_id(venue_id)}
        return self._forecast_result(*await self._call("query_week", "GET", "/forecasts/week", params))

    async def live(self, venue_id: str, now: datetime | None = None) -> LiveReading:
        """POST /forecasts/live by venue_id (forecast credit)."""
        params = {"api_key_private": self._key("private"), "venue_id": self._venue_id(venue_id)}
        status, body, latency = await self._call("live", "POST", "/forecasts/live", params)
        if status not in (200, 404):
            raise self._bad_status(status, body, latency)
        return parse_live(body, status, latency, _aware_utc(now))

    async def get_venue(self, venue_id: str) -> ProviderVenue | None:
        """GET /venues/{venue_id}: metadata of a previously registered venue; None when BestTime does not know it."""
        params = {"api_key_private": self._key("private")}
        path = f"/venues/{quote(self._venue_id(venue_id), safe='')}"
        status, body, latency = await self._call("get_venue", "GET", path, params)
        if status == 404:
            return None
        if status != 200:
            raise self._bad_status(status, body, latency)
        info = body.get("venue_info")
        if not isinstance(info, dict):
            raise _malformed("venue_info", latency)
        return _stamped(latency, parse_venue, info)

    def _forecast_result(self, status: int, body: Any, latency: int) -> ForecastResult:
        message = _clip(body.get("message")) if isinstance(body, dict) else None
        if _resolution_code(body) == "forecast_unavailable":
            return ForecastResult(
                outcome="forecast_unavailable", venue=_stamped(latency, _venue_or_none, body.get("venue_info")),
                week=None, http_status=status, message=message, latency_ms=latency,
            )  # fmt: skip
        if status == 404:
            return ForecastResult(
                outcome="not_found", venue=None, week=None, http_status=status, message=message, latency_ms=latency
            )
        if status != 200:
            raise self._bad_status(status, body, latency)
        if body.get("status") != "OK":
            raise _malformed("status is not OK", latency)
        venue = _stamped(latency, parse_venue, body.get("venue_info"))
        week = _stamped(latency, parse_week, body.get("analysis"), venue.timezone)
        return ForecastResult(
            outcome="ok", venue=venue, week=week, http_status=status, message=message, latency_ms=latency
        )


def _stamped(latency: int, fn: Any, *args: Any) -> Any:
    """Call a parser; a malformed-response error carries the measured latency of the call."""
    try:
        return fn(*args)
    except BestTimeError as exc:
        exc.latency_ms = latency
        raise
