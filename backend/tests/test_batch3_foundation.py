"""Batch 3 foundation: new settings, the startup configuration hook and the operational status files."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.core import config_check
from app.core.config import Settings
from app.ops import status

LIMITS = (
    "besttime_forecast_daily_limit",
    "besttime_forecast_monthly_limit",
    "besttime_query_daily_limit",
    "besttime_query_monthly_limit",
    "besttime_total_monthly_limit",
)


def make(**kw: object) -> Settings:
    return Settings(_env_file=None, **kw)  # type: ignore[call-arg]


def test_defaults_are_safe() -> None:
    s = make()
    assert all(getattr(s, k) is None for k in LIMITS)
    assert s.besttime_paid_calls_suspended is False
    assert s.besttime_enabled is False
    assert s.besttime_budget_timezone == "UTC"
    assert s.besttime_budget_warning_thresholds == [50, 75, 90, 100]
    assert (
        s.besttime_cost_forecast_new,
        s.besttime_cost_forecast_refresh,
        s.besttime_cost_live,
        s.besttime_cost_query_week,
        s.besttime_cost_forecast_unsuccessful,
    ) == (2, 2, 1, 1, 1)
    assert s.besttime_subscription_price_minor is None and s.besttime_subscription_currency is None
    assert (s.api_workers, s.worker_processes, s.db_max_connections, s.db_reserved_connections) == (1, 1, None, 10)
    assert s.backup_dir is None and s.backup_offsite_dir is None and s.deletion_ledger_mirror_dir is None
    assert s.backup_pg_command_prefix == "" and s.backup_pg_host is None
    assert (s.backup_retention_days, s.backup_min_free_disk_percent) == (14, 15)
    assert s.recovery_restricted is False


def test_default_costs_match_the_ledger() -> None:
    from app.domains.crowds.besttime import credits

    s = make()
    assert credits.COSTS["forecast_new"].reserve == s.besttime_cost_forecast_new
    assert credits.COSTS["forecast_refresh"].reserve == s.besttime_cost_forecast_refresh
    assert credits.COSTS["live"].reserve == s.besttime_cost_live
    assert credits.COSTS["query_week"].reserve == s.besttime_cost_query_week


def test_unconfigured_limits_block_every_pool(monkeypatch) -> None:  # noqa: ANN001
    from app.core.config import get_settings
    from app.domains.crowds.besttime import credits

    for k in LIMITS:
        monkeypatch.setattr(get_settings(), k, None)
    assert credits.limits() == {
        "day": {"forecast": 0, "query": 0},
        "month": {"forecast": 0, "query": 0, "total": 0},
    }


def test_environment_parsing(monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.setenv("ROVA_BESTTIME_BUDGET_WARNING_THRESHOLDS", "90, 50,90")
    monkeypatch.setenv("ROVA_BESTTIME_FORECAST_DAILY_LIMIT", "")
    monkeypatch.setenv("ROVA_BESTTIME_TOTAL_MONTHLY_LIMIT", "300")
    monkeypatch.setenv("ROVA_DB_MAX_CONNECTIONS", " ")
    monkeypatch.setenv("ROVA_BACKUP_DIR", "  ")
    monkeypatch.setenv("ROVA_DELETION_LEDGER_MIRROR_DIR", "")
    monkeypatch.setenv("ROVA_BESTTIME_BUDGET_TIMEZONE", "Asia/Kolkata")
    s = make()
    assert s.besttime_budget_warning_thresholds == [50, 90]
    assert s.besttime_forecast_daily_limit is None
    assert s.besttime_total_monthly_limit == 300
    assert s.db_max_connections is None
    assert s.backup_dir is None and s.deletion_ledger_mirror_dir is None
    assert s.besttime_budget_timezone == "Asia/Kolkata"


@pytest.mark.parametrize(
    "kw",
    [
        {"besttime_budget_timezone": "Mars/Olympus"},
        {"besttime_budget_timezone": ""},
        {"besttime_budget_warning_thresholds": "0,50"},
        {"besttime_budget_warning_thresholds": "50,101"},
        {"besttime_budget_warning_thresholds": ""},
        {"besttime_cost_forecast_unsuccessful": 3},
        {"besttime_cost_forecast_refresh": 1, "besttime_cost_forecast_unsuccessful": 2},
        {"besttime_subscription_currency": "inr"},
        {"besttime_forecast_daily_limit": -1},
        {"db_max_connections": 5},
        {"api_workers": 0},
    ],
)
def test_invalid_values_are_rejected(kw: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        make(**kw)


def test_missing_dependencies_lists_unset_limits_only_when_enabled() -> None:
    assert "besttime" not in make().missing_dependencies()
    s = make(
        besttime_enabled=True,
        besttime_api_key_private="pri_" + "a" * 32,
        besttime_api_key_public="pub_" + "b" * 32,
        besttime_query_daily_limit=10,
    )
    assert s.missing_dependencies()["besttime"] == [
        "ROVA_BESTTIME_FORECAST_DAILY_LIMIT",
        "ROVA_BESTTIME_FORECAST_MONTHLY_LIMIT",
        "ROVA_BESTTIME_QUERY_MONTHLY_LIMIT",
        "ROVA_BESTTIME_TOTAL_MONTHLY_LIMIT",
    ]
    full = make(
        besttime_enabled=True,
        besttime_api_key_private="pri_" + "a" * 32,
        besttime_api_key_public="pub_" + "b" * 32,
        **{k: 0 for k in LIMITS},
    )
    assert "besttime" not in full.missing_dependencies()


FATAL = config_check.Problem("ROVA_JWT_SIGNING_KEY", "fatal", "missing", "secret-looking-value-never-logged")
WARN = config_check.Problem("ROVA_DB_MAX_CONNECTIONS", "warning", "unset", "m")


def test_enforce_startup_raises_only_in_production_with_a_fatal_problem(monkeypatch, caplog) -> None:  # noqa: ANN001
    monkeypatch.setattr(config_check, "check", lambda settings, environ=None: [FATAL, WARN])
    caplog.set_level(logging.WARNING, logger="rova.config")
    assert config_check.enforce_startup(make(environment="staging"), "api") == [FATAL, WARN]
    with pytest.raises(config_check.ConfigError):
        config_check.enforce_startup(make(environment="production"), "worker")
    assert "ROVA_JWT_SIGNING_KEY" in caplog.text and "missing" in caplog.text
    assert "secret-looking-value-never-logged" not in caplog.text

    monkeypatch.setattr(config_check, "check", lambda settings, environ=None: [WARN])
    assert config_check.enforce_startup(make(environment="production"), "api") == [WARN]


def test_check_outside_production_only_warns() -> None:
    assert all(p.severity == "warning" for p in config_check.check(make(), {}))


def test_status_files_round_trip(tmp_path) -> None:  # noqa: ANN001
    s = make(local_storage_dir=str(tmp_path / "storage"), backup_dir=str(tmp_path / "backups"))
    assert status.read_backup_status(s) is None
    assert status.read_ledger_status(s) is None
    assert status.read_recovery_state(s) == {"restricted": False, "reason": None, "since": None, "forced": False}

    t0, t1 = datetime(2027, 1, 1, tzinfo=UTC), datetime(2027, 1, 1, 0, 5, tzinfo=UTC)
    status.write_backup_status(
        s, status="ok", backup_id="b1", started_at=t0, finished_at=t1, offsite_copied=True, error_code=None
    )
    assert status.backup_status_path(s) == tmp_path / "backups" / "last-backup.json"
    assert status.read_backup_status(s) == {
        "status": "ok",
        "backup_id": "b1",
        "started_at": t0.isoformat(),
        "finished_at": t1.isoformat(),
        "offsite_copied": True,
        "error_code": None,
    }

    status.write_ledger_status(s, ok=False, entries=4, corrupt=1, missing_sources=0, checked_at=t1)
    assert status.ledger_status_path(s) == tmp_path / "storage" / "ops" / "ledger-status.json"
    assert status.read_ledger_status(s) == {
        "ok": False,
        "entries": 4,
        "corrupt": 1,
        "missing_sources": 0,
        "checked_at": t1.isoformat(),
    }

    status.write_recovery_marker(s, "restore_pending", {"entries": 4})
    state = status.read_recovery_state(s)
    assert state["restricted"] is True and state["reason"] == "restore_pending" and state["forced"] is False
    assert state["since"]
    status.clear_recovery_marker(s)
    status.clear_recovery_marker(s)  # idempotent
    assert status.read_recovery_state(s)["restricted"] is False
    assert not list((tmp_path / "storage" / "ops").glob("*.tmp"))


def test_status_reads_are_tolerant_and_recovery_fails_closed(tmp_path) -> None:  # noqa: ANN001
    s = make(local_storage_dir=str(tmp_path), backup_dir=str(tmp_path / "b"))
    assert status.backup_status_path(make(local_storage_dir=str(tmp_path))) is None
    assert status.read_backup_status(make(local_storage_dir=str(tmp_path))) is None
    for path in (status.backup_status_path(s), status.ledger_status_path(s), status.recovery_marker_path(s)):
        assert path is not None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{not json")
    assert status.read_backup_status(s) == {"status": "unreadable"}
    assert status.read_ledger_status(s) == {"status": "unreadable"}
    assert status.read_recovery_state(s)["restricted"] is True

    status.clear_recovery_marker(s)
    forced = make(local_storage_dir=str(tmp_path), recovery_restricted=True)
    assert status.read_recovery_state(forced) == {"restricted": True, "reason": "forced", "since": None, "forced": True}
