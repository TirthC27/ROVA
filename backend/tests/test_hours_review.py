"""T07 / FINDING-1006: imported hours nobody reviewed are served as unknown; reviewed hours stay verified.
Synthetic TEST data only."""

from __future__ import annotations

import importlib.util
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from app.domains.discovery import service
from app.domains.discovery.models import Destination
from app.domains.discovery.osm_ingestion import parse_opening_hours
from tests import factories as f

BACKEND = Path(__file__).resolve().parents[1]
MONDAY_NOON_UTC = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)
ALL_WEEK = [{"day": d, "open": "00:00", "close": "24:00"} for d in range(7)]


def place(hours: list | None, tz: str | None = "UTC", reviewed: bool = True) -> Destination:
    return Destination(timezone=tz, opening_hours=hours, hours_verified_at=MONDAY_NOON_UTC if reviewed else None)


def test_unreviewed_hours_are_unknown() -> None:
    d = place(ALL_WEEK, reviewed=False)
    served = service.opening_hours(d, "x", MONDAY_NOON_UTC)
    assert (served.status, served.open_now, served.weekly, served.source_name) == ("unknown", None, [], None)
    assert service.open_now(d, MONDAY_NOON_UTC) is None


@pytest.mark.parametrize(
    "period",
    [
        {"day": 0, "open": "10:00", "close": "10:00"},  # would otherwise read as open around the clock
        {"day": 0, "open": "24:00", "close": "02:00"},
        {"day": 0, "open": "10:00", "close": "24:30"},
        {"day": 7, "open": "10:00", "close": "18:00"},
        {"day": 0, "open": "9:00", "close": "18:00"},
        {"day": 0, "open": "09:00"},
    ],
)
def test_one_invalid_period_makes_the_hours_unknown(period: dict) -> None:
    d = place([{"day": 0, "open": "09:00", "close": "17:00"}, period])
    assert service.opening_hours(d, "x", MONDAY_NOON_UTC).status == "unknown"
    assert service.open_now(d, MONDAY_NOON_UTC) is None


def test_open_now_uses_the_destination_time_zone_closed_days_and_overnight_periods() -> None:
    evening = [{"day": 0, "open": "17:00", "close": "18:00"}]
    assert service.open_now(place(evening, "Asia/Kolkata"), MONDAY_NOON_UTC) is True  # 17:30 in India
    assert service.open_now(place(evening, "UTC"), MONDAY_NOON_UTC) is False
    assert service.open_now(place([{"day": 1, "open": "00:00", "close": "24:00"}]), MONDAY_NOON_UTC) is False  # closed
    sunday_night = [{"day": 6, "open": "22:00", "close": "13:00"}]
    assert service.open_now(place(sunday_night), MONDAY_NOON_UTC) is True
    assert service.open_now(place(ALL_WEEK, "Not/AZone"), MONDAY_NOON_UTC) is None
    assert service.open_now(place(ALL_WEEK, None), MONDAY_NOON_UTC) is None


def test_parser_rejects_times_that_are_not_times_of_day() -> None:
    assert parse_opening_hours("Mo-Su 10:00-24:30") is None
    assert parse_opening_hours("Mo-Su 24:00-02:00") is None
    assert parse_opening_hours("Mo-Su 10:00-24:00") is not None


def _migration_sql() -> str:
    path = BACKEND / "migrations/versions/20270101_rd04_content.py"
    spec = importlib.util.spec_from_file_location("rd04", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.UNREVIEWED_HOURS_SQL


def test_restore_runs_the_later_migrations_on_the_loaded_rows() -> None:
    script = (BACKEND / "scripts/restore_catalogue.sh").read_text()
    assert script.index("migrate 0017") < script.index("pg_restore -h") < script.index("migrate head")


async def test_migration_unverifies_stored_imported_hours_only(
    client: httpx.AsyncClient,
    session,  # noqa: ANN001
) -> None:
    """rd04: OSM hours lose their date and read as unknown; reviewed hours keep it."""
    ids = {}
    for key in ("osm-destinations", "rova-editorial-hours"):
        source = await f.source(session, key, "destinations" if key.startswith("osm") else "hours")
        ids[key] = await f.destination(session, key, 19.0, 72.8, hours=ALL_WEEK)
        await f.raw(session, "UPDATE destinations SET hours_source_id = :src WHERE id = :i", src=source, i=ids[key])
    await f.raw(session, _migration_sql())
    await session.commit()

    served = {}
    for key, dest in ids.items():
        served[key] = (await client.get(f"/api/v1/destinations/{dest}")).json()["opening_hours"]
    imported, reviewed = served["osm-destinations"], served["rova-editorial-hours"]
    assert (imported["status"], imported["open_now"], imported["weekly"]) == ("unknown", None, [])
    assert (reviewed["status"], reviewed["open_now"]) == ("verified", True) and reviewed["verified_at"]
    stored = await f.raw(session, "SELECT count(*) FROM destinations WHERE opening_hours IS NOT NULL")
    assert stored == [(2,)]  # the values are kept for review


async def test_pipeline_imports_and_refreshes_hours_as_unreviewed(
    client: httpx.AsyncClient,
    session,  # noqa: ANN001
    tmp_path: Path,
) -> None:
    pytest.importorskip("osmium")
    from tests.test_editorial_refresh_paths import world
    from tests.test_venue_pipeline import run as refresh

    query = (
        "SELECT id, opening_hours IS NOT NULL, hours_verified_at FROM destinations WHERE name LIKE 'TEST Plain Spot%'"
    )
    for version in (1, 2):  # a first import, then an update of the same record
        assert (await refresh(tmp_path, world(version), f"h{version}"))["status"] == "succeeded"
        ((ident, has_hours, verified_at),) = await f.raw(session, query)
        assert has_hours and verified_at is None
        body = (await client.get(f"/api/v1/destinations/{ident}")).json()
        assert body["opening_hours"]["status"] == "unknown" and body["opening_hours"]["open_now"] is None
        await session.commit()
