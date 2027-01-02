"""Batch 3 cross-lane wiring: the deploy template (A) against config validation (D), and the status files written by
the backup and recovery tooling (A) as read by the recovery gate and GET /internal/admin/metrics (D)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.core import config_check, recovery
from app.core.config import Settings, get_settings
from app.domains.admin import router as admin_router
from app.ops import status
from tests import factories as f
from tests.conftest import sign_in

TEMPLATE = Path(__file__).resolve().parents[2] / "deploy" / "single-vm" / "rova.env.example"
COMPOSE_ONLY = {
    "ROVA_IMAGE",
    "ROVA_ENV_FILE",
    "ROVA_DOMAIN",
    "ROVA_PROXY_MAX_BODY",
    "ROVA_LOG_MAX_SIZE",
    "ROVA_LOG_MAX_FILES",
    "ROVA_POSTGRES_PASSWORD",
}
METRICS = "/api/v1/internal/admin/metrics"


def template() -> dict[str, str]:
    lines = TEMPLATE.read_text("utf-8").splitlines()
    pairs = dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))
    return {k: v for k, v in pairs.items() if k not in COMPOSE_ONLY}


@pytest.fixture(autouse=True)
def ops_dirs(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path / "storage"))
    monkeypatch.setattr(get_settings(), "backup_dir", str(tmp_path / "backups"))
    recovery.reset_cache()
    yield
    recovery.reset_cache()


def test_deploy_template_is_rejected_by_config_check_until_filled(monkeypatch, capsys):
    values = template()
    fields = {f"ROVA_{name.upper()}" for name in Settings.model_fields}
    assert set(values) - fields == set()
    assert values["ROVA_ENVIRONMENT"] == "production"

    # As copied: the CLI refuses it and names keys only, never the template values.
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    assert config_check.main([]) == 1
    out = capsys.readouterr().out
    assert "fatal" in out and "<" not in out

    # Past the type checks (real dates, example https URLs), every remaining placeholder is still fatal.
    for key in ("ROVA_TERMS_EFFECTIVE_DATE", "ROVA_PRIVACY_EFFECTIVE_DATE"):
        monkeypatch.setenv(key, "2027-01-01")
    monkeypatch.setenv("ROVA_TERMS_URL", "https://docs.example.org/terms")
    monkeypatch.setenv("ROVA_PRIVACY_URL", "https://docs.example.org/privacy")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.is_production
    fatal = {(p.key, p.code) for p in config_check.check(s, {}) if p.severity == "fatal"}
    assert {
        ("ROVA_DATABASE_URL", "database_password_placeholder"),
        ("ROVA_JWT_SIGNING_KEY", "secret_placeholder"),
        ("ROVA_DOWNLOAD_SIGNING_KEY", "secret_placeholder"),
        ("ROVA_CONTRIBUTOR_HASH_SECRET", "secret_placeholder"),
        ("ROVA_GOOGLE_OAUTH_CLIENT_IDS", "oauth_placeholder"),
        ("ROVA_API_BASE_URL", "api_url_placeholder"),
        ("ROVA_TERMS_URL", "policy_url_placeholder"),
        ("ROVA_PRIVACY_URL", "policy_url_placeholder"),
        ("ROVA_LOCATION_DISCLOSURE_VERSION", "disclosure_placeholder"),
    } <= fatal
    # The recovery settings the template does fill in pass.
    assert not {k for k, _ in fatal} & {"ROVA_BACKUP_DIR", "ROVA_BACKUP_OFFSITE_DIR", "ROVA_DELETION_LEDGER_MIRROR_DIR"}
    with pytest.raises(config_check.ConfigError):
        config_check.enforce_startup(s, "api")


@pytest.fixture
async def admin(client, session):
    user = await sign_in(client, "batch3-integration-admin")
    await f.make_role(session, user["user"]["id"])
    return user


async def test_recovery_marker_surfaces_in_admin_metrics_and_gate(client, admin):
    s = get_settings()
    status.write_recovery_marker(s, "ledger_missing", {"entries": 0})
    recovery.reset_cache()

    # The gate closes the API, admin metrics included; the signal D reports is the one A wrote.
    r = await client.get(METRICS, headers=admin["headers"])
    assert (r.status_code, r.json()["code"]) == (503, "service_in_recovery")
    signal = admin_router._deletion_ledger_signal()
    assert signal["recovery"]["restricted"] is True
    assert signal["recovery"]["reason"] == "ledger_missing"

    status.write_ledger_status(
        s, ok=True, entries=3, corrupt=0, missing_sources=0, checked_at=datetime.now(UTC) - timedelta(minutes=1)
    )
    status.clear_recovery_marker(s)
    recovery.reset_cache()
    r = await client.get(METRICS, headers=admin["headers"])
    assert r.status_code == 200, r.text
    ledger = r.json()["deletion_ledger"]
    assert ledger["recovery"] == {"restricted": False, "reason": None, "since": None, "forced": False}
    assert ledger["last_check"]["entries"] == 3 and ledger["last_check"]["ok"] is True


async def test_backup_status_surfaces_in_admin_metrics(client, admin):
    s = get_settings()
    finished = datetime.now(UTC) - timedelta(minutes=5)
    status.write_backup_status(
        s,
        status="ok",
        backup_id="synthetic-1",
        started_at=finished - timedelta(seconds=2),
        finished_at=finished,
        offsite_copied=True,
        error_code=None,
    )
    r = await client.get(METRICS, headers=admin["headers"])
    assert r.status_code == 200, r.text
    backup = r.json()["backup"]
    assert backup["configured"] is True
    assert backup["last"]["status"] == "ok" and backup["last"]["offsite_copied"] is True
    assert "backup_id" not in backup["last"]
    assert 240 <= backup["last_ok_age_seconds"] <= 3600
