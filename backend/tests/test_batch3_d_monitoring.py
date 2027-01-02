"""Operating signals of GET /internal/admin/metrics (batch 3, brief §11) and what they must never contain."""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.core import db, metrics
from app.core.config import get_settings
from app.core.db import utcnow
from app.core.models import AccountDeletion, Job
from app.domains.crowds.besttime.models import BestTimeCounter, BestTimeUsage
from app.ops import status
from tests import factories as f
from tests.conftest import sign_in

URL = "/api/v1/internal/admin/metrics"
LIMITS = (
    "besttime_forecast_daily_limit",
    "besttime_forecast_monthly_limit",
    "besttime_query_daily_limit",
    "besttime_query_monthly_limit",
    "besttime_total_monthly_limit",
)


@pytest.fixture(autouse=True)
def ops_dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path / "storage"))
    monkeypatch.setattr(get_settings(), "backup_dir", str(tmp_path / "backups"))


@pytest.fixture
async def admin(client, session):
    user = await sign_in(client, "monitoring-admin")
    await f.make_role(session, user["user"]["id"])
    return user


async def read(client, admin) -> dict:
    r = await client.get(URL, headers=admin["headers"])
    assert r.status_code == 200, r.text
    return r.json()


def job(kind: str, state: str, **values: object) -> Job:
    return Job(kind=kind, status=state, payload=values.pop("payload", {}), **values)


def usage(state: str, **values: object) -> BestTimeUsage:
    values = {"reserved_credits": 1, "charged_credits": 1, **values}
    return BestTimeUsage(operation="live", bucket="forecast", trigger="admin_test", status=state, **values)


async def test_availability_latency_and_api_errors(client, admin):
    metrics.registry.reset()
    await client.get("/api/v1/destinations/00000000-0000-0000-0000-000000000000")
    metrics.registry.request("GET", "/x", 503, 40.0)
    body = await read(client, admin)
    assert body["availability"]["ready"] is True and body["availability"]["migration"]
    assert body["process"]["requests"]["p95_ms"] is not None
    assert body["process"]["statuses"]["4xx"] >= 1 and body["process"]["statuses"]["5xx"] == 1
    assert body["process"]["counters"]["http_503"] == 1


async def test_connection_utilisation(client, admin):
    database = (await read(client, admin))["database"]
    assert database["max_connections"] > 0 and database["total_connections"] >= 1
    assert 0 < database["utilisation"] <= 1
    assert database["pool"]["size"] == get_settings().db_pool_size


async def test_connection_failures_are_counted(client, admin, monkeypatch):
    metrics.registry.reset()
    await db.dispose_engine()
    with monkeypatch.context() as mp:
        mp.setattr(get_settings(), "database_url", "postgresql+asyncpg://rova:rova@127.0.0.1:1/rova")
        with pytest.raises(OperationalError):
            async with db.get_sessionmaker()() as s:
                await s.execute(text("select 1"))
        await db.dispose_engine()
    assert metrics.registry.counters["db_connect_errors"] == 1
    assert (await read(client, admin))["database"]["connect_errors"] == 1


async def test_worker_availability(client, admin, session):
    assert (await read(client, admin))["workers"] == {"active_last_15m": 0, "last_job_finished_at": None}
    now = utcnow()
    session.add_all(
        [
            job("housekeeping", "succeeded", locked_by="host:1", locked_at=now, finished_at=now),
            job("housekeeping", "succeeded", locked_by="host:1", locked_at=now, finished_at=now),
            job("housekeeping", "succeeded", locked_by="host:2", locked_at=now - timedelta(hours=1)),
        ]
    )
    await session.commit()
    workers = (await read(client, admin))["workers"]
    assert workers["active_last_15m"] == 1 and workers["last_job_finished_at"]


async def test_job_failures_pending_age_and_media_cleanup(client, admin, session):
    session.add_all(
        [
            job("media_file_delete", "dead", last_error="RuntimeError: x"),
            job("crowd_train", "queued", last_error="RuntimeError: x", run_at=utcnow() + timedelta(hours=1)),
            job("crowd_purge", "queued", run_at=utcnow() - timedelta(minutes=20)),
        ]
    )
    await session.commit()
    jobs = (await read(client, admin))["jobs"]
    assert jobs["failures_by_kind"] == {
        "media_file_delete": {"dead": 1, "failed": 0, "retrying": 0},
        "crowd_train": {"dead": 0, "failed": 0, "retrying": 1},
    }
    assert jobs["media_cleanup_dead"] == 1
    assert jobs["oldest_queued_age_seconds"] >= 1190


async def test_failed_account_deletions(client, admin, session):
    now = utcnow()
    session.add(
        AccountDeletion(
            user_id=uuid.uuid4(),
            requested_at=now - timedelta(days=31),
            deadline_at=now - timedelta(hours=2),
            previous_status="active",
            attempts=3,
        )
    )
    await session.commit()
    accounts = (await read(client, admin))["accounts"]
    assert accounts["failed_deletions"] == 1 and accounts["overdue_deletions"] == 1
    assert accounts["oldest_overdue_age_seconds"] >= 7190


async def test_provider_consumption_and_failure_rate(client, admin, session, monkeypatch):
    for name in LIMITS:
        monkeypatch.setattr(get_settings(), name, 100)
    session.add_all(
        [
            usage("completed"),
            usage("completed"),
            usage("failed", charged_credits=0),
            usage("unknown"),
            usage("reserved", charged_credits=None),
        ]
    )
    await session.commit()
    besttime = (await read(client, admin))["besttime"]
    assert besttime["budget"]["day"]["forecast"] == {"used": 4, "limit": 100}
    assert besttime["provider_calls_24h"] == {"finished": 4, "failed": 1, "unknown": 1, "failure_rate": 0.5}
    assert besttime["exhausted_scopes"] == [] and besttime["unconfigured_scopes"] == []


async def test_budget_exhaustion_and_unconfigured_budget(client, admin, session, monkeypatch):
    for name in LIMITS:
        monkeypatch.setattr(get_settings(), name, None)
    besttime = (await read(client, admin))["besttime"]
    assert len(besttime["exhausted_scopes"]) == 5 and len(besttime["unconfigured_scopes"]) == 5
    assert besttime["provider_calls_24h"]["failure_rate"] is None

    for name in LIMITS:
        monkeypatch.setattr(get_settings(), name, 10)
    monkeypatch.setattr(get_settings(), "besttime_forecast_daily_limit", 1)
    session.add(usage("completed"))
    session.add(BestTimeCounter(day=utcnow().date(), operation="live", blocked_budget=3))
    await session.commit()
    besttime = (await read(client, admin))["besttime"]
    assert besttime["exhausted_scopes"] == ["day.forecast"] and besttime["unconfigured_scopes"] == []
    assert besttime["blocked_today"] == {"blocked_budget": 3, "blocked_cooldown": 0, "blocked_circuit": 0}


async def test_backup_failures(client, admin):
    assert (await read(client, admin))["backup"]["last"] is None
    now = utcnow()

    def write(state: str, error: str | None) -> None:
        status.write_backup_status(
            get_settings(),
            status=state,
            backup_id="b1",
            started_at=now - timedelta(hours=1),
            finished_at=now - timedelta(hours=1),
            offsite_copied=state == "ok",
            error_code=error,
        )

    write("failed", "pg_dump_failed")
    backup = (await read(client, admin))["backup"]
    assert backup["last"]["status"] == "failed" and backup["last"]["error_code"] == "pg_dump_failed"
    assert backup["last_ok_age_seconds"] is None
    write("ok", None)
    assert (await read(client, admin))["backup"]["last_ok_age_seconds"] >= 3590
    status.backup_status_path(get_settings()).write_text("{broken", "utf-8")
    assert (await read(client, admin))["backup"]["last"]["status"] == "unreadable"


async def test_ledger_reconciliation_failures(client, admin, monkeypatch):
    status.write_ledger_status(get_settings(), ok=False, entries=4, corrupt=1, missing_sources=1, checked_at=utcnow())
    ledger = (await read(client, admin))["deletion_ledger"]
    assert ledger["last_check"]["ok"] is False and ledger["last_check"]["corrupt"] == 1
    assert ledger["recovery"]["restricted"] is False
    # The gate (Lane A) would block this request, so the state reader is checked on its own marker.
    status.write_recovery_marker(get_settings(), "ledger_missing", {"entries": 0})
    from app.domains.admin.router import _deletion_ledger_signal

    assert _deletion_ledger_signal()["recovery"]["reason"] == "ledger_missing"
    status.clear_recovery_marker(get_settings())


async def test_metrics_output_has_no_sensitive_values(client, admin, session, caplog):
    private = ["someone@example.test", "1990-01-01", "15.046912", "tok_SECRETVALUE", "pri_SECRETKEY"]
    joined = " ".join(private)
    deleted = uuid.uuid4()
    now = utcnow()
    session.add_all(
        [
            job("media_file_delete", "dead", payload={"keys": private}, last_error=joined, locked_by="secret-host:1"),
            AccountDeletion(
                user_id=deleted,
                requested_at=now,
                deadline_at=now,
                previous_status="active",
                attempts=1,
                last_error="SECRETVALUE",
            ),
            usage("failed", failure_reason=joined, provider_venue_id="ven_SECRETVENUE"),
        ]
    )
    await session.commit()
    r = await client.get(URL, headers=admin["headers"])
    logged = str(metrics.registry.snapshot(metrics.process_gauges()))
    for value in [*private, "SECRET", "secret-host", str(deleted), admin["user"]["id"]]:
        assert value not in r.text and value not in logged, value


async def test_admin_metrics_requires_admin(client):
    assert (await client.get(URL)).status_code == 401
    user = await sign_in(client, "monitoring-user")
    assert (await client.get(URL, headers=user["headers"])).status_code == 403
