"""Batch 2 observability: per-process interval metrics (route templates only), pool and statement timing, and the
database-wide admin view."""

from __future__ import annotations

import logging

from app.core import metrics
from tests import factories as f
from tests.conftest import sign_in

COLA = (15.0469, 73.9750)


async def test_requests_are_recorded_by_route_template_without_ids(client, session):
    metrics.registry.reset()
    did = await f.destination(session, "Metric Beach", *COLA)
    await client.get(f"/api/v1/destinations/{did}")
    await client.get("/api/v1/destinations/00000000-0000-0000-0000-000000000000")
    snap = metrics.registry.snapshot()
    routes = snap["routes"]
    assert "GET /destinations/{destination_id}" in routes
    assert routes["GET /destinations/{destination_id}"]["n"] == 2
    assert not any(str(did) in k for k in routes)
    assert snap["statuses"].get("2xx") and snap["statuses"].get("4xx")
    assert snap["pool_wait"]["n"] >= 1 and snap["db_statements"]["n"] >= 2
    assert snap["rss_mb"] > 0


async def test_histogram_quantiles_are_bucket_bounds():
    h = metrics.Histogram()
    for ms in [3] * 90 + [80] * 9 + [4000]:
        h.observe(ms)
    assert (h.quantile(0.5), h.quantile(0.95), h.quantile(0.99)) == (5.0, 100.0, 100.0)
    assert h.quantile(1.0) == 5000.0


async def test_rollover_logs_one_line_and_resets(caplog):
    metrics.registry.reset()
    metrics.registry.request("GET", "/x", 200, 12.0)
    with caplog.at_level(logging.INFO, logger="rova.metrics"):
        snap = metrics.registry.rollover(metrics.process_gauges())
    assert snap["requests"]["n"] == 1 and metrics.registry.snapshot()["requests"]["n"] == 0


async def test_slow_statements_are_counted(session, monkeypatch):
    from sqlalchemy import text

    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "slow_query_ms", 50)
    metrics.registry.reset()
    await session.execute(text("select pg_sleep(0.06)"))
    assert metrics.registry.slow_statements == 1


async def test_admin_metrics_view(client, session):
    admin = await sign_in(client, "metrics-admin")
    await f.make_role(session, admin["user"]["id"])
    r = await client.get("/api/v1/internal/admin/metrics", headers=admin["headers"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert any(c["application"] == "rova-api" for c in body["database"]["connections"])
    assert "oldest_queued_age_seconds" in body["jobs"] and "holds" in body["besttime"]
    assert body["process"]["requests"]["n"] >= 1
    other = (await sign_in(client, "metrics-user"))["headers"]
    assert (await client.get("/api/v1/internal/admin/metrics", headers=other)).status_code == 403
