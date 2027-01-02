"""Restricted recovery mode over HTTP and in the worker, graceful stop, and the worker health check."""

from __future__ import annotations

import asyncio
import os

import pytest

from app.core import jobs, recovery
from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.ops import status
from app.workers import health, run
from tests import factories as f


@pytest.fixture(autouse=True)
def own_storage(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path))
    recovery.reset_cache()
    yield
    recovery.reset_cache()


@pytest.mark.parametrize("how", ["marker", "forced"])
async def test_restricted_mode_serves_only_liveness(client, monkeypatch, how):
    if how == "marker":
        status.write_recovery_marker(get_settings(), "ledger_missing", {})
    else:
        monkeypatch.setattr(get_settings(), "recovery_restricted", True)
    recovery.reset_cache()
    for path in ("/api/v1/destinations", "/api/v1/auth/policies", "/api/v1/internal/admin/metrics", "/docs", "/nope"):
        r = await client.get(path)
        assert (r.status_code, r.json()["code"]) == (503, "service_in_recovery"), path
        assert set(r.json()) == {"code", "message", "request_id", "field_errors"}
    r = await client.post("/api/v1/auth/google", json={"id_token": "x"})
    assert r.status_code == 503
    assert (await client.get("/healthz")).status_code == 200
    r = await client.get("/readyz")
    assert (r.status_code, r.json()) == (503, {"status": "recovery_restricted"})

    status.clear_recovery_marker(get_settings())
    monkeypatch.setattr(get_settings(), "recovery_restricted", False)
    recovery.reset_cache()
    assert (await client.get("/readyz")).json()["status"] == "ready"
    assert (await client.get("/api/v1/auth/policies")).status_code == 200


async def test_an_unreadable_marker_keeps_the_service_closed(client):
    path = status.recovery_marker_path(get_settings())
    path.parent.mkdir(parents=True)
    path.write_text("{half")
    assert (await client.get("/readyz")).status_code == 503


async def enqueue(*kinds: str) -> None:
    async with get_sessionmaker()() as s:
        for kind in kinds:
            await jobs.enqueue(s, kind, {"keys": []})
        await s.commit()


async def statuses() -> dict[str, str]:
    async with get_sessionmaker()() as s:
        return dict(await f.raw(s, "select kind, status from jobs"))


async def test_restricted_worker_runs_only_the_deletion_cleanup(monkeypatch):
    ran: list[str] = []

    async def record(_s, _p):  # noqa: ANN001, ANN202
        ran.append("synthetic_send")

    monkeypatch.setitem(jobs.HANDLERS, "synthetic_send", record)
    await enqueue("synthetic_send", "account_cleanup", "media_file_delete")
    status.write_recovery_marker(get_settings(), "restore_in_progress", {})
    assert await run.drain("test") == 2
    assert await statuses() == {
        "synthetic_send": "queued",
        "account_cleanup": "succeeded",
        "media_file_delete": "succeeded",
    }
    status.clear_recovery_marker(get_settings())
    assert await run.drain("test") == 1
    assert ran == ["synthetic_send"]


async def test_a_stop_request_ends_the_drain_after_the_current_job(monkeypatch):
    stop = asyncio.Event()

    async def terminate(_s, _p):  # noqa: ANN001, ANN202
        stop.set()  # what the SIGTERM handler does while a job is running

    monkeypatch.setitem(jobs.HANDLERS, "synthetic_a", terminate)
    monkeypatch.setitem(jobs.HANDLERS, "synthetic_b", terminate)
    await enqueue("synthetic_a", "synthetic_b")
    assert await run.drain("test", stop=stop) == 1
    assert sorted((await statuses()).values()) == ["queued", "succeeded"]


def test_worker_health_follows_the_heartbeat(monkeypatch, tmp_path):
    monkeypatch.setattr(health, "HEARTBEAT", tmp_path / "beat")
    assert health.healthy() is False
    health.beat()
    assert health.healthy() is True
    old = health.HEARTBEAT.stat().st_mtime - health.MAX_AGE_SECONDS - 5
    os.utime(health.HEARTBEAT, (old, old))
    assert health.healthy() is False
