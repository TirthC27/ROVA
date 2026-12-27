"""Database outages and stalls (Sprint 4.5 E-04 timeouts, E-05 controlled 503)."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.domains.discovery import service as discovery_service
from tests import factories as f

COLA = (15.0469, 73.9750)


async def test_statement_timeout_is_applied_to_sessions(session):
    shown = (await session.execute(text("SHOW statement_timeout"))).scalar_one()
    expected = get_settings().db_statement_timeout_ms
    assert shown.strip() in {f"{expected}ms", f"{expected // 1000}s"}, shown


async def test_database_outage_returns_controlled_503(client, session, monkeypatch):
    await f.destination(session, "Outage probe", *COLA)

    async def down(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(discovery_service, "nearby", down)
    r = await client.get("/api/v1/destinations", params={"lat": COLA[0], "lon": COLA[1], "radius_m": 5000})
    assert r.status_code == 503, r.text
    assert r.json()["code"] == "database_unavailable"
    assert r.headers.get("retry-after") == "5"
    assert r.headers.get("connection") == "close"
    assert "connection refused" not in r.text  # no driver detail reaches the client
