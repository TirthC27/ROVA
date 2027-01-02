"""Production configuration validation (batch 3, brief §10)."""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pytest
from pydantic import SecretStr

from app.core import config_check, mode
from app.core.config import Settings, get_settings
from app.core.config_check import ConfigError, check, check_database, enforce_startup

BACKEND = Path(__file__).resolve().parents[1]
PROXY = {"FORWARDED_ALLOW_IPS": "172.30.0.0/24"}
SECRET_FIELDS = ("jwt_signing_key", "download_signing_key", "contributor_hash_secret")


def production(**overrides: object) -> Settings:
    """A complete synthetic production configuration, then the overrides (unvalidated, like a bad deployment)."""
    values: dict = {
        "environment": "production",
        "mode": "live",
        "api_base_url": "https://api.rova-synthetic.app",
        "database_url": "postgresql+asyncpg://app:Zk9pQ2mVb7Lr4TnW@db:5432/rova_live",
        "db_max_connections": 100,
        "google_oauth_client_ids": ["123456-abc.apps.googleusercontent.com"],
        "terms_url": "https://rova-synthetic.app/terms",
        "terms_version": "2027-01",
        "terms_effective_date": "2027-01-01",
        "privacy_url": "https://rova-synthetic.app/privacy",
        "privacy_version": "2027-01",
        "privacy_effective_date": "2027-01-01",
        "location_disclosure_version": "location-v1",
        "local_storage_dir": "/var/lib/rova/storage",
        "backup_dir": "/var/lib/rova/backups",
        "backup_offsite_dir": "/mnt/offsite/rova",
        "deletion_ledger_mirror_dir": "/mnt/ledger",
        "independent_storage_id": "rova-synthetic-storage-7f3c",
        "legacy_coordinate_observations_enabled": False,
        "cors_allow_origins": [],
        "google_play_package_name": None,
        "entitlement_signing_key_pem": "",
        **{name: f"{i}" * 48 for i, name in enumerate(SECRET_FIELDS, start=1)},
    }
    base = Settings(_env_file=None, **values)
    secrets = {k: SecretStr(v) for k, v in overrides.items() if isinstance(getattr(base, k), SecretStr)}
    return base.model_copy(update={**overrides, **secrets})


def fatal(problems: list) -> set[tuple[str, str]]:
    return {(p.key, p.code) for p in problems if p.severity == "fatal"}


BUDGET = {
    "besttime_forecast_daily_limit": 1,
    "besttime_forecast_monthly_limit": 1,
    "besttime_query_daily_limit": 1,
    "besttime_query_monthly_limit": 1,
    "besttime_total_monthly_limit": 1,
}
ENABLED = {"besttime_enabled": True, "besttime_api_key_private": "pri_k", "besttime_api_key_public": "pub_k", **BUDGET}
DEV_DB = "postgresql+asyncpg://rova:rova@localhost:5432/rova"
CASES = [
    ({"mode": "demo"}, "ROVA_MODE", "demo_mode"),
    ({"database_url": "sqlite:///x"}, "ROVA_DATABASE_URL", "database_url_invalid"),
    ({"database_url": "not a url"}, "ROVA_DATABASE_URL", "database_url_invalid"),
    ({"database_url": DEV_DB}, "ROVA_DATABASE_URL", "database_dev_credentials"),
    ({"database_url": "postgresql+asyncpg://a:changeme@db/rova"}, "ROVA_DATABASE_URL", "database_password_placeholder"),
    ({"database_url": "postgresql+asyncpg://a:Zk9pQ2mV@db/rova_demo"}, "ROVA_DATABASE_URL", "database_demo"),
    ({"api_workers": 8}, "ROVA_DB_POOL_SIZE", "database_pool_exceeds_max_connections"),
    ({"jwt_signing_key": ""}, "ROVA_JWT_SIGNING_KEY", "secret_missing"),
    ({"jwt_signing_key": "short"}, "ROVA_JWT_SIGNING_KEY", "secret_too_short"),
    ({"jwt_signing_key": "replace-me-" + "a" * 40}, "ROVA_JWT_SIGNING_KEY", "secret_placeholder"),
    ({"download_signing_key": ""}, "ROVA_DOWNLOAD_SIGNING_KEY", "secret_missing"),
    ({"contributor_hash_secret": "test-" + "a" * 40}, "ROVA_CONTRIBUTOR_HASH_SECRET", "secret_placeholder"),
    ({"fcm_service_account_json": "<paste json>"}, "ROVA_FCM_SERVICE_ACCOUNT_JSON", "secret_placeholder"),
    ({"google_oauth_client_ids": []}, "ROVA_GOOGLE_OAUTH_CLIENT_IDS", "oauth_missing"),
    ({"google_oauth_client_ids": ["your-client-id"]}, "ROVA_GOOGLE_OAUTH_CLIENT_IDS", "oauth_placeholder"),
    ({"google_jwks_url": "http://keys.internal/certs"}, "ROVA_GOOGLE_JWKS_URL", "auth_keys_insecure"),
    ({"api_base_url": "http://api.rova-synthetic.app"}, "ROVA_API_BASE_URL", "api_url_not_https"),
    ({"api_base_url": "https://localhost:8000"}, "ROVA_API_BASE_URL", "api_url_placeholder"),
    ({"cors_allow_origins": ["*"]}, "ROVA_CORS_ALLOW_ORIGINS", "cors_wildcard"),
    ({"rate_limit_enabled": False}, "ROVA_RATE_LIMIT_ENABLED", "rate_limit_disabled"),
    ({"terms_url": None}, "ROVA_TERMS_URL", "policy_missing"),
    ({"terms_version": None}, "ROVA_TERMS_VERSION", "policy_missing"),
    ({"privacy_effective_date": None}, "ROVA_PRIVACY_EFFECTIVE_DATE", "policy_missing"),
    ({"privacy_url": "https://example.com/privacy"}, "ROVA_PRIVACY_URL", "policy_url_placeholder"),
    ({"privacy_version": "<version>"}, "ROVA_PRIVACY_VERSION", "policy_version_placeholder"),
    ({"location_disclosure_version": None}, "ROVA_LOCATION_DISCLOSURE_VERSION", "disclosure_missing"),
    ({"location_disclosure_version": "pending"}, "ROVA_LOCATION_DISCLOSURE_VERSION", "disclosure_placeholder"),
    ({"referral_link_base_url": "https://example.org"}, "ROVA_REFERRAL_LINK_BASE_URL", "referral_link_placeholder"),
    ({"media_auto_approve": True}, "ROVA_MEDIA_AUTO_APPROVE", "media_auto_approve"),
    ({"storage_backend": "s3"}, "ROVA_S3_BUCKET", "storage_s3_incomplete"),
    ({"backup_dir": None}, "ROVA_BACKUP_DIR", "recovery_missing"),
    ({"backup_offsite_dir": None}, "ROVA_BACKUP_OFFSITE_DIR", "recovery_missing"),
    ({"deletion_ledger_mirror_dir": None}, "ROVA_DELETION_LEDGER_MIRROR_DIR", "recovery_missing"),
    ({"backup_offsite_dir": "/var/lib/rova/backups/off"}, "ROVA_BACKUP_OFFSITE_DIR", "recovery_not_independent"),
    (
        {"deletion_ledger_mirror_dir": "/var/lib/rova/storage"},
        "ROVA_DELETION_LEDGER_MIRROR_DIR",
        "recovery_not_independent",
    ),
    ({**ENABLED, "besttime_api_key_private": ""}, "ROVA_BESTTIME_API_KEY_PRIVATE", "besttime_keys_missing"),
    ({**ENABLED, "besttime_base_url": "http://besttime.invalid"}, "ROVA_BESTTIME_BASE_URL", "besttime_url_insecure"),
    (
        {**ENABLED, "besttime_query_daily_limit": None},
        "ROVA_BESTTIME_QUERY_DAILY_LIMIT",
        "besttime_budget_unconfigured",
    ),
    (
        {"besttime_proactive_live_enabled": True},
        "ROVA_BESTTIME_TOTAL_MONTHLY_LIMIT",
        "besttime_budget_unconfigured",
    ),
]


def test_complete_configuration_has_no_fatal_problem():
    assert fatal(check(production(), PROXY)) == set()
    assert fatal(check(production(**ENABLED), PROXY)) == set()


@pytest.mark.parametrize(("overrides", "key", "code"), CASES, ids=[f"{c[2]}-{i}" for i, c in enumerate(CASES)])
def test_each_fatal_problem(overrides, key, code):
    assert (key, code) in fatal(check(production(**overrides), PROXY))


@pytest.mark.parametrize("value", ["*", "0.0.0.0/0", "10.0.0.1, *"])
def test_trusting_every_proxy_is_fatal(value):
    assert ("FORWARDED_ALLOW_IPS", "proxy_trusts_everyone") in fatal(
        check(production(), {"FORWARDED_ALLOW_IPS": value})
    )


def test_optional_provider_unconfigured_is_warning_only(tmp_path):
    problems = check(production(), {})
    assert fatal(problems) == set()
    codes = {p.code for p in problems}
    assert {
        "billing_not_configured",
        "push_not_configured",
        "entitlements_not_configured",
        "support_not_configured",
        "open_data_url_not_configured",
        "proxy_not_trusted",
    } <= codes
    # BestTime disabled and unbudgeted: nothing to report, and it stays disabled.
    assert not any(p.key.startswith("ROVA_BESTTIME") for p in problems)
    # Startup also checks the mounted mirror (review NB-2): a real, identified, separate-device-exempt directory.
    mirror = tmp_path / "ledger"
    mirror.mkdir()
    (mirror / ".rova-storage-id").write_text("rova-synthetic-storage-7f3c\n")
    settings = production(
        deletion_ledger_mirror_dir=str(mirror),
        local_storage_dir=str(tmp_path / "storage"),
        independent_storage_require_separate_device=False,
    )
    assert enforce_startup(settings, "api")


def test_unstated_max_connections_and_flags_are_warnings():
    problems = check(production(db_max_connections=None, legacy_coordinate_observations_enabled=True), PROXY)
    assert fatal(problems) == set()
    assert {"max_connections_unknown", "feature_flag_on"} <= {p.code for p in problems}


def test_pool_math_against_max_connections():
    # (1 + 1) x (10 + 10) + 10 = 50
    assert not fatal(check(production(db_max_connections=50), PROXY))
    assert fatal(check(production(db_max_connections=49), PROXY)) == {
        ("ROVA_DB_POOL_SIZE", "database_pool_exceeds_max_connections")
    }


def test_development_never_fails_startup():
    settings = production(environment="development", jwt_signing_key="", database_url=DEV_DB, backup_dir=None)
    problems = enforce_startup(settings, "api")
    assert problems and {p.severity for p in problems} == {"warning"}


async def test_production_startup_refuses_fatal_config(monkeypatch):
    from app.main import app, lifespan
    from app.workers import run

    monkeypatch.setattr(get_settings(), "environment", "production")  # the test config is not production-safe
    with pytest.raises(ConfigError, match="ROVA_API_BASE_URL"):
        async with lifespan(app):
            pass
    monkeypatch.setattr(run, "configure_logging", lambda level: None)
    with pytest.raises(ConfigError):
        await run.main(once=True)


def test_output_never_contains_secret_values(monkeypatch, capsys, caplog):
    marker = "S3CRETmarker"
    env = {
        "ROVA_ENVIRONMENT": "production",
        "ROVA_DATABASE_URL": f"postgresql+asyncpg://{marker}:changeme-{marker}@db/rova_live",
        "ROVA_JWT_SIGNING_KEY": f"replace-{marker}",
        "ROVA_GOOGLE_OAUTH_CLIENT_IDS": f"your-{marker}",
        "ROVA_TERMS_URL": f"https://{marker}.example.com/terms",
        "ROVA_BESTTIME_API_KEY_PRIVATE": f"<{marker}>",
        "FORWARDED_ALLOW_IPS": f"{marker},*",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    assert config_check.main([]) == 1
    with caplog.at_level(logging.WARNING, logger="rova.config"), pytest.raises(ConfigError) as raised:
        enforce_startup(Settings(), "api")
    printed = capsys.readouterr()
    text = printed.out + printed.err + caplog.text + str(raised.value)
    assert "ROVA_JWT_SIGNING_KEY" in text
    assert marker.lower() not in text.lower()


@pytest.mark.parametrize("name", ["ROVA_DB_POOL_SIZE", "ROVA_BESTTIME_BUDGET_TIMEZONE", "ROVA_TERMS_URL"])
def test_unparsable_settings_name_the_key_without_the_value(monkeypatch, capsys, name):
    monkeypatch.setenv(name, "S3CRETmarker")
    assert config_check.main([]) == 1
    out = capsys.readouterr().out
    assert name in out and "S3CRET" not in out


async def test_connect_reports_unreachable_db():
    url = "postgresql+asyncpg://app:S3CRETpw@127.0.0.1:1/rova"
    problems = await check_database(production(environment="development", database_url=url))
    assert [(p.severity, p.code) for p in problems] == [("fatal", "database_unreachable")]
    assert "S3CRET" not in repr(problems)


async def test_connect_checks_max_connections_and_demo_artefacts(monkeypatch):
    settings = production(database_url=get_settings().database_url, db_pool_size=5000, db_max_connections=None)
    assert {p.code for p in await check_database(settings)} == {"database_pool_exceeds_max_connections"}

    async def artefacts(session):
        return {"demo_identities": 1}

    monkeypatch.setattr(mode, "demo_artefacts", artefacts)
    settings = production(database_url=get_settings().database_url)
    assert {p.code for p in await check_database(settings)} == {"demo_artefacts"}


@pytest.mark.parametrize("template", [".env.example", ".env.demo.example"])
def test_templates_are_sanitised_and_name_real_settings(template):
    secret = re.compile(r"(KEY|SECRET|TOKEN|PASSWORD|_JSON|_PEM)")
    for line in (BACKEND / template).read_text("utf-8").splitlines():
        if not line.startswith("ROVA_"):
            continue
        name, value = line.split("=", 1)
        assert name.removeprefix("ROVA_").lower() in Settings.model_fields, name
        if secret.search(name) and not name.endswith(("_TTL_SECONDS", "_TTL_DAYS")):
            assert not value.split("#")[0].strip(), name
