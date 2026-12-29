"""Migration 0016: the trigger-maintained `week_hours` column equals the Python reference for every shape of
stored week, and `week_hour` answers the same from either source. The stored `week` JSON is never modified."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text

from app.domains.crowds.besttime import read
from app.domains.crowds.besttime.models import BestTimeVenue
from tests.besttime.test_service import FIX

BASE = json.loads((FIX / "forecast_ok.json").read_text())


def _week(**day0) -> dict:
    from app.domains.crowds.besttime import client as bt_client
    from app.domains.crowds.besttime.service import week_to_json

    v = bt_client.parse_venue(BASE["venue_info"])
    w = week_to_json(bt_client.parse_week(BASE["analysis"], v.timezone))
    w["days"][0].update(day0)
    return json.loads(json.dumps(w))  # as stored: lists, not tuples


SHAPES = {
    "fixture": _week(),
    "closed_hours": _week(hours=[None] * 6 + [40] * 18),
    "open_24h_null": _week(hours=[None] * 6 + [40] * 18, open_24h=True),
    "all_null_day": _week(hours=[None] * 24),
    "short_day": _week(hours=[10] * 23),
    "zeros": _week(hours=[0] * 24),
    "float_and_bounds": _week(hours=[12.6, -5, 40000] + [1] * 21),
    "string_cell": _week(hours=["x"] + [1] * 23),
    "open_24h_not_boolean": _week(hours=[None] * 6 + [40] * 18, open_24h="yes"),
    "day_not_object": {"days": [7] + list(_week()["days"][1:])},
    "six_days": {"days": _week()["days"][:6]},
    "no_days": {"timezone": "Asia/Kolkata"},
    "days_not_list": {"days": {"a": 1}},
}


@pytest.mark.parametrize("name", sorted(SHAPES))
async def test_sql_function_matches_python_reference(session, name):
    week = SHAPES[name]
    got = (
        await session.execute(text("select besttime_week_hours(cast(:w as jsonb))"), {"w": json.dumps(week)})
    ).scalar()
    assert got == read.week_hours_from_json(week)
    if got is not None:
        assert len(got) == 168


async def test_trigger_column_follows_week_and_keeps_source(session):
    week = SHAPES["closed_hours"]
    session.add(
        BestTimeVenue(
            venue_id="ven_WH",
            timezone="Asia/Kolkata",
            forecast_status="ok",
            week=week,
            week_fetched_at=datetime.now(UTC),
        )
    )
    await session.commit()
    q = select(BestTimeVenue).where(BestTimeVenue.venue_id == "ven_WH").execution_options(populate_existing=True)
    v = await session.scalar(q)
    assert v.week == week and v.week_hours == read.week_hours_from_json(week)
    await session.execute(text("update besttime_venues set week = null where venue_id = 'ven_WH'"))
    await session.commit()
    assert (await session.scalar(text("select week_hours from besttime_venues where venue_id = 'ven_WH'"))) is None


@pytest.mark.parametrize("name", sorted(SHAPES))
async def test_week_hour_is_the_same_from_column_and_from_json(name):
    week = SHAPES[name]
    now = datetime(2026, 12, 28, 3, 30, tzinfo=UTC)  # a Monday, 09:00 in Kolkata

    class V:
        timezone, forecast_status, week_fetched_at = "Asia/Kolkata", "ok", now - timedelta(days=1)

    from_json, from_column = V(), V()
    from_json.week, from_json.week_hours = week, None
    from_column.week_hours = read.week_hours_from_json(week)
    for hour in range(0, 168, 5):
        t = now + timedelta(hours=hour)
        a, b = read.week_hour(from_json, t), read.week_hour(from_column, t)
        assert (a is None) == (b is None) and (a is None or a.value == b.value)
