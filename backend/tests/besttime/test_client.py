"""BestTime adapter against httpx.MockTransport and synthetic fixtures (real schema, fake values). No network."""

from __future__ import annotations

import copy
import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from app.domains.crowds.besttime.client import BestTimeClient, parse_live, parse_venue, parse_week
from app.domains.crowds.besttime.types import BestTimeError, ForecastQuery

FIXTURES = Path(__file__).parent / "fixtures"
PRIVATE = "pri_0123456789abcdef0123456789abcdef"
PUBLIC = "pub_fedcba9876543210fedcba9876543210"
BASE = "https://besttime.test/api/v1"


def fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text())


class Recorder:
    """MockTransport handler returning queued responses (or raising queued exceptions) and recording requests."""

    def __init__(self, *items: httpx.Response | Exception | Callable[[httpx.Request], httpx.Response]) -> None:
        self.items = list(items)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        item = self.items.pop(0) if len(self.items) > 1 else self.items[0]
        if isinstance(item, Exception):
            raise item
        if callable(item) and not isinstance(item, httpx.Response):
            return item(request)
        return item


def make(*items: Any) -> tuple[BestTimeClient, Recorder]:
    rec = Recorder(*items)
    return BestTimeClient(PRIVATE, PUBLIC, BASE, 10.0, transport=httpx.MockTransport(rec)), rec


def js(status: int, body: Any, headers: dict[str, str] | None = None) -> httpx.Response:
    return httpx.Response(status, json=body, headers=headers)


# --- forecasts --------------------------------------------------------------------------------------------------


async def test_forecast_new_ok_parses_and_sends_expected_request() -> None:
    client, rec = make(js(200, fixture("forecast_ok.json")))
    res = await client.forecast_new(ForecastQuery(name="Fort Test", address="Testville, Goa, India"))
    await client.aclose()

    req = rec.requests[0]
    assert req.method == "POST" and req.url.path == "/api/v1/forecasts"
    assert dict(req.url.params) == {
        "api_key_private": PRIVATE, "venue_name": "Fort Test", "venue_address": "Testville, Goa, India",
    }  # fmt: skip
    assert req.headers["user-agent"] == "ROVA-backend (+besttime integration)"

    assert res.outcome == "ok" and res.http_status == 200 and res.latency_ms >= 0
    v = res.venue
    assert v is not None and v.venue_id == "ven_TEST_FORT_0001" and v.name == "Fort Test"
    assert (v.lat, v.lon, v.timezone) == (15.492, 73.774, "Asia/Calcutta")
    assert v.venue_type == "TOURIST_DESTINATION" and v.venue_types == ("fortress", "tourist_attraction")
    assert (v.dwell_min, v.dwell_max, v.dwell_avg) == (25, 60, 42)

    week = res.week
    assert week is not None and week.timezone == "Asia/Calcutta" and [d.day for d in week.days] == list(range(7))
    mon = week.days[0]
    assert mon.hours[9:12] == (42, 54, 66)  # day_raw index 3 = 09:00
    assert mon.hours[6:9] == (None, None, None)  # intensity_nr 999 = closed
    assert all(h is None for h in mon.hours[18:]) and all(h is None for h in mon.hours[:6])
    assert mon.busy_hours == (12, 13, 14) and mon.quiet_hours == ()
    assert [(p.start, p.max, p.end, p.intensity) for p in mon.peaks] == [(11, 13, 15, 4)]
    assert [(o.opens, o.closes) for o in mon.opening] == [("09:00", "18:00")]
    assert mon.open_24h is False and (mon.day_mean, mon.day_max) == (63, 90)


def _night_variant() -> dict[str, Any]:
    """forecast_crosses_midnight.json with distinguishable values in BestTime Thursday's after-midnight hours."""
    body = copy.deepcopy(fixture("forecast_crosses_midnight.json"))
    thu = body["analysis"][3]
    thu["day_raw"][18], thu["day_raw"][19] = 61, 62  # 00:00 and 01:00 of calendar Friday
    for h in thu["hour_analysis"]:
        if h["hour"] in (0, 1):
            h["intensity_nr"], h["intensity_txt"] = 1, "Above average"
    thu["quiet_hours"] = [2]
    thu["peak_hours"].append({"peak_start": 0, "peak_max": 1, "peak_end": 2, "peak_intensity": 2})
    thu["day_info"]["venue_open_close_v2"]["24h"].append(
        {"opens": 3, "closes": 5, "opens_minutes": 15, "closes_minutes": 0}
    )
    return body


async def test_forecast_crossing_midnight_is_remapped_to_calendar_days() -> None:
    client, _ = make(js(200, _night_variant()))
    res = await client.forecast_refresh("ven_TEST_NIGHT_0002")
    await client.aclose()
    assert res.week is not None
    thu, fri = res.week.days[3], res.week.days[4]
    assert fri.hours[0:2] == (61, 62)  # from BestTime Thursday indices 18-19
    assert thu.hours[0:2] == (None, None)  # BestTime Wednesday's after-midnight hours are closed
    assert thu.hours[18:24] == (50, 50, 50, 50, 80, 80)  # Thursday evening stays on Thursday
    assert thu.busy_hours == (22, 23)
    assert thu.quiet_hours == (1,) and fri.quiet_hours == (2,)  # BestTime Wednesday 01:00 / Thursday 02:00
    assert [p.start for p in thu.peaks] == [21] and [p.start for p in fri.peaks] == [0, 21]
    assert [(o.opens, o.closes) for o in thu.opening] == [("18:00", "02:00")]
    assert ("03:15", "05:00") in [(o.opens, o.closes) for o in fri.opening]
    assert (thu.day_mean, thu.day_max) == (68, 90)


async def test_forecast_crossing_midnight_fixture_closed_hours_are_none() -> None:
    week = parse_week(fixture("forecast_crosses_midnight.json")["analysis"], "Asia/Calcutta")
    fri = week.days[4]
    assert fri.hours[0:2] == (None, None)  # BestTime Thursday 00:00/01:00 report intensity_nr 999
    assert fri.hours[18:24] == (50, 50, 50, 50, 80, 80)
    assert all(h is None for h in fri.hours[6:18])


def test_missing_hour_analysis_keeps_day_raw() -> None:
    analysis = copy.deepcopy(fixture("forecast_ok.json")["analysis"])
    for day in analysis:
        day["hour_analysis"] = []
    week = parse_week(analysis, None)
    assert week.days[0].hours[6] == 0 and week.days[0].hours[9] == 42


async def test_forecast_unavailable_404() -> None:
    client, _ = make(js(404, fixture("forecast_unavailable_404.json")))
    res = await client.forecast_new(ForecastQuery(name="Test Beach", address="Goa, India"))
    await client.aclose()
    assert res.outcome == "forecast_unavailable" and res.http_status == 404 and res.week is None
    assert res.venue is not None and res.venue.venue_id == "ven_TEST_BEACH_0003"
    assert res.venue.name == "Test Beach" and res.venue.address == "Goa, India" and res.venue.lat is None


async def test_forecast_not_found_404() -> None:
    client, _ = make(js(404, {"status": "Error", "message": "Venue not found"}))
    res = await client.forecast_new(ForecastQuery(name="Nowhere", address="Goa, India"))
    await client.aclose()
    assert res.outcome == "not_found" and res.venue is None and res.message == "Venue not found"


async def test_query_week_uses_public_key_get() -> None:
    client, rec = make(js(200, fixture("forecast_ok.json")))
    res = await client.query_week("ven_TEST_FORT_0001")
    await client.aclose()
    req = rec.requests[0]
    assert req.method == "GET" and req.url.path == "/api/v1/forecasts/week"
    assert dict(req.url.params) == {"api_key_public": PUBLIC, "venue_id": "ven_TEST_FORT_0001"}
    assert res.outcome == "ok" and res.week is not None


async def test_key_status_and_get_venue() -> None:
    client, rec = make(
        js(200, {"status": "OK", "valid": True, "active": True, "credits_forecast": 9990, "credits_query": 9995,
                 "api_key_private": PRIVATE, "api_key_public": PUBLIC}),
        js(200, {"status": "OK", "venue_info": {"venue_id": "ven_TEST_FORT_0001", "venue_name": "Fort Test",
                                                "venue_lat": 15.0, "venue_lng": 73.0}}),
        js(404, {"status": "Error", "message": "Venue not found"}),
    )  # fmt: skip
    ks = await client.key_status()
    assert (ks.valid, ks.active, ks.credits_forecast, ks.credits_query) == (True, True, 9990, 9995)
    assert PRIVATE not in repr(ks) and PUBLIC not in repr(ks)
    assert rec.requests[0].url.path == f"/api/v1/keys/{PRIVATE}"
    v = await client.get_venue("ven_TEST_FORT_0001")
    assert v is not None and (v.lat, v.lon) == (15.0, 73.0)  # venue_lng accepted
    assert dict(rec.requests[1].url.params) == {"api_key_private": PRIVATE}
    assert await client.get_venue("ven_UNKNOWN") is None
    await client.aclose()


async def test_invalid_venue_id_is_rejected_before_sending() -> None:
    client, rec = make(js(200, {}))
    with pytest.raises(BestTimeError) as e:
        await client.live("../keys/x")
    await client.aclose()
    assert e.value.kind == "bad_request" and e.value.charged is False and rec.requests == []


def test_parse_venue_dwell_zero_is_none() -> None:
    v = parse_venue({"venue_id": "ven_X", "venue_dwell_time_min": 0, "venue_dwell_time_max": 0, "venue_lat": 1.0})
    assert (v.dwell_min, v.dwell_max, v.dwell_avg) == (None, None, None) and v.lat is None and v.lon is None


# --- live -------------------------------------------------------------------------------------------------------


async def test_live_ok_valid_until_is_end_of_local_hour() -> None:
    client, rec = make(js(200, fixture("live_ok.json")))
    now = datetime(2026, 12, 25, 9, 40, tzinfo=UTC)
    r = await client.live("ven_TEST_FORT_0001", now=now)
    await client.aclose()
    assert rec.requests[0].method == "POST" and rec.requests[0].url.path == "/api/v1/forecasts/live"
    assert r.available and r.reason is None
    assert (r.live_busyness, r.forecasted_busyness, r.delta) == (52, 70, -18)
    # 15:00-16:00 IST (UTC+05:30) = 09:30-10:30 UTC
    assert r.hour_start == datetime(2026, 12, 25, 9, 30, tzinfo=UTC)
    assert r.hour_end == r.valid_until == datetime(2026, 12, 25, 10, 30, tzinfo=UTC)
    assert r.venue_open is True and r.timezone == "Asia/Calcutta" and r.venue is not None


async def test_live_closed_uses_next_open() -> None:
    client, _ = make(js(200, fixture("live_closed.json")))
    now = datetime(2026, 12, 25, 20, 35, tzinfo=UTC)
    r = await client.live("ven_TEST_FORT_0001", now=now)
    await client.aclose()
    assert not r.available and r.reason == "closed" and r.venue_open is False
    assert r.live_busyness is None and r.forecasted_busyness == 0 and r.delta is None
    assert r.next_open == datetime(2026, 12, 26, 4, 0, tzinfo=UTC)
    assert r.valid_until == r.next_open
    assert r.message is not None and "closed" in r.message


def test_live_closed_valid_until_capped_at_12h() -> None:
    payload = fixture("live_closed.json")
    payload["venue_info"]["venue_next_open"] = "2026-12-28T09:30:00+05:30"
    now = datetime(2026, 12, 25, 20, 35, tzinfo=UTC)
    assert parse_live(payload, 200, 5, now).valid_until == now + timedelta(hours=12)
    del payload["venue_info"]["venue_next_open"]
    # no next_open: end of the local hour (02:00-03:00 IST = 20:30-21:30 UTC)
    assert parse_live(payload, 200, 5, now).valid_until == datetime(2026, 12, 25, 21, 30, tzinfo=UTC)


def test_live_open_without_data_is_live_unavailable_and_never_uses_forecast() -> None:
    payload = fixture("live_ok.json")
    payload["status"] = "Error"
    payload["analysis"] = {"venue_live_busyness_available": False, "venue_forecasted_busyness": 70}
    r = parse_live(payload, 200, 5, datetime(2026, 12, 25, 9, 40, tzinfo=UTC))
    assert not r.available and r.reason == "live_unavailable" and r.live_busyness is None
    assert r.forecasted_busyness == 70 and r.valid_until == datetime(2026, 12, 25, 10, 30, tzinfo=UTC)


def test_live_unknown_timezone_falls_back_to_60_minutes() -> None:
    payload = fixture("live_ok.json")
    payload["venue_info"]["venue_timezone"] = "Mars/Olympus_Mons"
    now = datetime(2026, 12, 25, 9, 40, tzinfo=UTC)
    r = parse_live(payload, 200, 5, now)
    assert r.available and r.valid_until == now + timedelta(minutes=60) and r.timezone is None


def test_live_without_localtime_uses_now_in_venue_tz() -> None:
    payload = fixture("live_ok.json")
    del payload["venue_info"]["venue_current_localtime"]
    r = parse_live(payload, 200, 5, datetime(2026, 12, 25, 9, 40, tzinfo=UTC))
    assert r.valid_until == datetime(2026, 12, 25, 10, 30, tzinfo=UTC)


def _live(tz: str, localtime: str, hour_start: int) -> dict[str, Any]:
    payload = fixture("live_ok.json")
    payload["venue_info"].update(venue_timezone=tz, venue_current_localtime=localtime)
    payload["analysis"].update(hour_start=hour_start, hour_end=(hour_start + 1) % 24)
    return payload


def test_live_dst_spring_forward_berlin() -> None:
    # 2026-03-29: 01:00-02:00 CET (UTC+1), then the clock jumps to 03:00 CEST. 01:30 CET = 00:30 UTC.
    r = parse_live(_live("Europe/Berlin", "Sunday 2026-03-29 01:30AM", 1), 200, 5,
                   datetime(2026, 3, 29, 0, 30, tzinfo=UTC))  # fmt: skip
    assert r.hour_start == datetime(2026, 3, 29, 0, 0, tzinfo=UTC)
    assert r.valid_until == datetime(2026, 3, 29, 1, 0, tzinfo=UTC)  # = 03:00 CEST


def test_live_dst_fall_back_new_york_ambiguous_hour() -> None:
    # 2026-11-01: 01:00-02:00 occurs twice (EDT UTC-4, then EST UTC-5).
    first = parse_live(_live("America/New_York", "Sunday 2026-11-01 01:30AM", 1), 200, 5,
                       datetime(2026, 11, 1, 5, 30, tzinfo=UTC))  # fmt: skip
    assert first.valid_until == datetime(2026, 11, 1, 6, 0, tzinfo=UTC)
    second = parse_live(_live("America/New_York", "Sunday 2026-11-01 01:30AM", 1), 200, 5,
                        datetime(2026, 11, 1, 6, 30, tzinfo=UTC))  # fmt: skip
    assert second.valid_until == datetime(2026, 11, 1, 7, 0, tzinfo=UTC)
    for r in (first, second):
        assert r.valid_until.tzinfo is UTC and r.hour_end - r.hour_start == timedelta(hours=1)  # type: ignore[operator]


async def test_live_404_is_venue_not_found() -> None:
    client, _ = make(js(404, {"status": "Error", "message": "Venue not found"}))
    r = await client.live("ven_UNKNOWN", now=datetime(2026, 12, 25, 9, 40, tzinfo=UTC))
    await client.aclose()
    assert not r.available and r.reason == "venue_not_found" and r.http_status == 404


# --- errors and retries -----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("response", "kind", "charged", "retry_after"),
    [
        (js(401, {"status": "Error", "message": "Unauthorized"}), "auth", False, None),
        (js(403, {"status": "Error"}), "auth", False, None),
        (js(429, {"status": "Error"}, {"Retry-After": "30"}), "rate_limited", False, 30),
        (js(500, {"status": "Error"}), "server", False, None),
        (httpx.Response(503, text="<html>down</html>"), "server", False, None),
        (js(400, {"status": "Error", "message": "Missing venue_address"}), "bad_request", True, None),
        (js(405, {"status": "Error"}), "bad_request", True, None),
        (httpx.Response(200, text="not json"), "malformed", True, None),
        (js(200, ["not", "an", "object"]), "malformed", True, None),
    ],
)
async def test_http_error_mapping(response: httpx.Response, kind: str, charged: bool, retry_after: int | None) -> None:
    client, rec = make(response)
    with pytest.raises(BestTimeError) as e:
        await client.forecast_refresh("ven_TEST_FORT_0001")
    await client.aclose()
    assert e.value.kind == kind and e.value.charged is charged and e.value.retry_after_s == retry_after
    assert e.value.http_status == response.status_code
    assert len(rec.requests) == 1  # never retried after a response


async def test_read_timeout_is_not_retried_and_charge_unknown() -> None:
    client, rec = make(httpx.ReadTimeout("timed out"))
    with pytest.raises(BestTimeError) as e:
        await client.live("ven_TEST_FORT_0001")
    await client.aclose()
    assert e.value.kind == "timeout" and e.value.charged is None and len(rec.requests) == 1


async def test_connect_error_retried_once_then_network_error() -> None:
    client, rec = make(httpx.ConnectError("connection refused"))
    with pytest.raises(BestTimeError) as e:
        await client.forecast_refresh("ven_TEST_FORT_0001")
    await client.aclose()
    assert e.value.kind == "network" and e.value.charged is False and len(rec.requests) == 2


async def test_connect_timeout_then_success_uses_single_retry() -> None:
    client, rec = make(httpx.ConnectTimeout("connect timeout"), js(200, fixture("live_ok.json")))
    r = await client.live("ven_TEST_FORT_0001", now=datetime(2026, 12, 25, 9, 40, tzinfo=UTC))
    await client.aclose()
    assert r.available and len(rec.requests) == 2


async def test_other_transport_error_after_send_is_not_retried() -> None:
    client, rec = make(httpx.RemoteProtocolError("peer closed"))
    with pytest.raises(BestTimeError) as e:
        await client.forecast_new(ForecastQuery(name="Fort Test", address="Goa, India"))
    await client.aclose()
    assert e.value.kind == "network" and e.value.charged is None and len(rec.requests) == 1


async def test_missing_key_is_not_configured() -> None:
    client = BestTimeClient("", PUBLIC, BASE, 10.0, transport=httpx.MockTransport(Recorder(js(200, {}))))
    with pytest.raises(BestTimeError) as e:
        await client.key_status()
    await client.aclose()
    assert e.value.kind == "not_configured" and e.value.charged is False


def _broken(mutate: Callable[[list[dict[str, Any]]], None]) -> list[dict[str, Any]]:
    analysis = copy.deepcopy(fixture("forecast_ok.json")["analysis"])
    mutate(analysis)
    return analysis


@pytest.mark.parametrize(
    "analysis",
    [
        _broken(lambda a: a.pop()),  # 6 days
        _broken(lambda a: a[1]["day_info"].update(day_int=0)),  # duplicate day_int
        _broken(lambda a: a[2]["day_info"].update(day_int=7)),
        _broken(lambda a: a[0]["day_raw"].pop()),  # 23 values
        _broken(lambda a: a[0]["day_raw"].__setitem__(5, 101)),
        _broken(lambda a: a[0]["day_raw"].__setitem__(5, "50")),
        _broken(lambda a: a[0].pop("day_info")),
        "not a list",
    ],
)
async def test_malformed_week_raises(analysis: Any) -> None:
    body = fixture("forecast_ok.json")
    body["analysis"] = analysis
    client, _ = make(js(200, body))
    with pytest.raises(BestTimeError) as e:
        await client.query_week("ven_TEST_FORT_0001")
    await client.aclose()
    assert e.value.kind == "malformed" and e.value.charged is True


async def test_malformed_live_raises() -> None:
    client, _ = make(js(200, {"status": "OK", "venue_info": {"venue_id": "ven_X"}}))
    with pytest.raises(BestTimeError) as e:
        await client.live("ven_X")
    await client.aclose()
    assert e.value.kind == "malformed" and e.value.charged is True
    with pytest.raises(BestTimeError):
        parse_live({"status": "OK", "analysis": {"venue_live_busyness_available": True}}, 200, 0, datetime.now(UTC))


# --- secrets ----------------------------------------------------------------------------------------------------


async def test_keys_never_leak_into_errors_repr_results_or_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    echo = f"Invalid key {PRIVATE} / {PUBLIC} at {BASE}/forecasts?api_key_private={PRIVATE}"
    client, _ = make(
        js(200, fixture("forecast_ok.json")),
        js(400, {"status": "Error", "message": echo}),
        httpx.ConnectError(f"cannot connect to {BASE}/keys/{PRIVATE}"),
        httpx.ConnectError(f"cannot connect to {BASE}/keys/{PRIVATE}"),
        httpx.RemoteProtocolError(f"broken {BASE}/forecasts/week?api_key_public={PUBLIC}"),
        js(404, {"status": "Error", "message": echo}),
    )
    seen: list[str] = [repr(client)]
    seen.append(repr(await client.forecast_refresh("ven_TEST_FORT_0001")))
    calls = (
        lambda: client.forecast_refresh("ven_TEST_FORT_0001"),
        client.key_status,
        lambda: client.query_week("ven_TEST_FORT_0001"),
    )
    for call in calls:
        with pytest.raises(BestTimeError) as e:
            await call()
        seen += [str(e.value), e.value.message, repr(e.value)]
    seen.append(repr(await client.forecast_refresh("ven_TEST_FORT_0001")))
    await client.aclose()

    records = [r.getMessage() for r in caplog.records]
    assert any(r.name == "httpx" and "[REDACTED]" in r.getMessage() for r in caplog.records)  # filter was active
    for text in seen + records:
        assert PRIVATE not in text and PUBLIC not in text, text
