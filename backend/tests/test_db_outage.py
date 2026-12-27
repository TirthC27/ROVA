"""Database outages and stalls (Sprint 4.5 E-04 timeouts, E-05 controlled 503)."""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, OperationalError

from app.core import db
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


@pytest.mark.parametrize("failure", ["connection_refused", "command_timeout", "statement_timeout"])
async def test_real_driver_failure_returns_503(failure, monkeypatch):
    """Through the application's own engine: these do not all arrive as SQLAlchemy OperationalError by themselves."""
    from app.main import app

    settings = get_settings()
    bad = {
        "connection_refused": {"database_url": "postgresql+asyncpg://rova:rova@127.0.0.1:1/rova"},
        "command_timeout": {"db_command_timeout_seconds": 0.00001},
        "statement_timeout": {"db_statement_timeout_ms": 1},
    }[failure]
    await db.dispose_engine()
    for key, value in bad.items():
        monkeypatch.setattr(settings, key, value)
    try:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            r = await c.get("/api/v1/destinations", params={"lat": COLA[0], "lon": COLA[1]})
        assert r.status_code == 503, r.text
        assert r.json()["code"] == "database_unavailable"
        assert r.headers.get("connection") == "close"
    finally:
        await db.dispose_engine()
        monkeypatch.undo()


async def test_database_error_text_hides_bound_parameters(session):
    with pytest.raises(DBAPIError) as caught:
        await session.execute(text("SELECT 1 / (length(:v) - length(:v))"), {"v": "private-user-text"})
    assert "private-user-text" not in str(caught.value)
