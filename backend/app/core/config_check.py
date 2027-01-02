"""Startup validation of the runtime configuration.

`check()` returns the problems found in a `Settings` object (and optionally the raw environment). `enforce_startup()`
runs it when the API or a worker starts: every problem is logged by key and code only (never by value), and a
production process refuses to start while a fatal problem exists.

    python -m app.core.config_check            # exit 1 on a fatal problem
    python -m app.core.config_check --connect  # also reaches the database (max_connections, demo artefacts)

Fatal means the setting is essential: it is fatal only when ROVA_ENVIRONMENT=production, and a warning elsewhere.
Warnings are optional features that stay disabled. Required and optional keys are listed in
docs/backend/CREDENTIALS_SETUP.md. No message, log line or CLI line ever contains a configured value.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings

log = logging.getLogger("rova.config")

CONNECT_TIMEOUT_SECONDS = 10.0
LOCAL_HOSTS = {"", "localhost", "127.0.0.1", "::1", "0.0.0.0"}  # noqa: S104 - matched, never bound
# A value copied from a template or made up for development. Matching is by whole token (letters and digits between
# separators), never by substring, so a random secret is not rejected because "xxx" or "your-" happens to occur
# inside it (review NB-3). Template values use <...>; words below count only as a whole token; "test-" and "test_"
# count only as a prefix, and only for secrets.
_TEMPLATE = re.compile(r"<[^<>]*>")
_TOKEN_SPLIT = re.compile(r"[^a-z0-9]+")
PLACEHOLDER_TOKENS = frozenset({"changeme", "placeholder", "replace", "replaceme", "your", "todo", "tbd", "dummy"})
_PLACEHOLDER_PAIRS = frozenset({("change", "me"), ("set", "me"), ("fill", "me")})
_FILLER = re.compile(r"x{3,}")
# A token that starts with one of these is a template with a suffix ("changeme123", "placeholder2"). Long words,
# so a random secret practically never has a token starting with one.
_PLACEHOLDER_PREFIXES = ("changeme", "replaceme", "placeholder")
BUDGET_LIMITS = (
    "besttime_forecast_daily_limit",
    "besttime_forecast_monthly_limit",
    "besttime_query_daily_limit",
    "besttime_query_monthly_limit",
    "besttime_total_monthly_limit",
)


@dataclass(frozen=True)
class Problem:
    key: str
    severity: Literal["fatal", "warning"]
    code: str
    message: str


class ConfigError(RuntimeError):
    """A production process was started with a fatal configuration problem."""


def _env(field: str) -> str:
    return f"ROVA_{field.upper()}"


def _placeholder(value: str, *, secret: bool = False) -> bool:
    v = value.strip().lower()
    if not v or _TEMPLATE.search(v):
        return bool(v)
    tokens = [t for t in _TOKEN_SPLIT.split(v) if t]
    if any(t in PLACEHOLDER_TOKENS or _FILLER.fullmatch(t) or t.startswith(_PLACEHOLDER_PREFIXES) for t in tokens):
        return True
    if any(pair in _PLACEHOLDER_PAIRS for pair in zip(tokens, tokens[1:], strict=False)):
        return True
    return secret and v.startswith(("test-", "test_"))


def _leading_placeholder(value: str) -> bool:
    """For structured secrets (PEM, JSON), which legitimately contain arbitrary words: only a template or a
    placeholder word at the very start counts."""
    v = value.strip().lower()
    if v.startswith("<"):
        return True
    first = next((t for t in _TOKEN_SPLIT.split(v) if t), "")
    return (
        first in PLACEHOLDER_TOKENS
        or first == "change"
        or first.startswith(_PLACEHOLDER_PREFIXES)
        or bool(_FILLER.fullmatch(first))
    )


def _placeholder_host(host: str) -> bool:
    return (
        host in LOCAL_HOSTS
        or host.endswith((".test", ".invalid", ".localhost", ".example"))
        or _example(host)
        or _placeholder(host)
    )


def _example(host: str) -> bool:
    return any(host == d or host.endswith("." + d) for d in ("example.com", "example.org", "example.net"))


def _host(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def _pool_problem(s: Settings, max_connections: int) -> Problem | None:
    needed = (s.api_workers + s.worker_processes) * (s.db_pool_size + s.db_max_overflow) + s.db_reserved_connections
    if needed <= max_connections:
        return None
    return Problem(
        "ROVA_DB_POOL_SIZE",
        "fatal",
        "database_pool_exceeds_max_connections",
        "(API_WORKERS + WORKER_PROCESSES) x (DB_POOL_SIZE + DB_MAX_OVERFLOW) + DB_RESERVED_CONNECTIONS "
        "exceeds PostgreSQL max_connections",
    )


def _database_url(s: Settings) -> URL | None:
    try:
        url = make_url(s.database_url)
    except Exception:  # noqa: BLE001 - the parser error quotes the URL, which holds the password
        return None
    return url if url.drivername == "postgresql+asyncpg" and url.database else None


def _inside(path: str, parent: str) -> bool:
    p, q = Path(path).resolve(), Path(parent).resolve()
    return p == q or q in p.parents


def check(settings: Settings, environ: Mapping[str, str] | None = None) -> list[Problem]:
    """Configuration problems of `settings`. `environ` defaults to the process environment."""
    s = settings
    env = os.environ if environ is None else environ
    found: list[Problem] = []

    def fatal(key: str, code: str, message: str) -> None:
        found.append(Problem(key, "fatal", code, message))

    def warn(key: str, code: str, message: str) -> None:
        found.append(Problem(key, "warning", code, message))

    # --- Environment and mode ---------------------------------------------------------------------
    if s.mode == "demo":
        fatal("ROVA_MODE", "demo_mode", "Demo sign-in and simulated payments must not run in production")
    api = urlsplit(s.api_base_url)
    if not s.is_production and api.scheme == "https" and not _placeholder_host(_host(s.api_base_url)):
        warn("ROVA_ENVIRONMENT", "environment_not_production", "A public API URL without production enforcement")

    # --- Database ---------------------------------------------------------------------------------
    url = _database_url(s)
    if url is None:
        fatal("ROVA_DATABASE_URL", "database_url_invalid", "Not a postgresql+asyncpg URL with a database name")
    else:
        password = str(url.password or "")
        if (url.username == "rova" and password == "rova") or (url.host or "") in LOCAL_HOSTS:  # noqa: S105
            fatal("ROVA_DATABASE_URL", "database_dev_credentials", "Development credentials or a localhost database")
        elif password and _placeholder(password, secret=True):
            fatal("ROVA_DATABASE_URL", "database_password_placeholder", "The database password is a placeholder")
        if "demo" in (url.database or "").lower() and s.mode == "live":
            fatal("ROVA_DATABASE_URL", "database_demo", "Live mode points at a demo database")
    if s.db_max_connections is None:
        warn("ROVA_DB_MAX_CONNECTIONS", "max_connections_unknown", "Not stated; check it with --connect")
    elif problem := _pool_problem(s, s.db_max_connections):
        found.append(problem)

    # --- Secrets ----------------------------------------------------------------------------------
    for field in ("jwt_signing_key", "download_signing_key", "contributor_hash_secret"):
        value = getattr(s, field).get_secret_value()
        if not value:
            fatal(_env(field), "secret_missing", "Required secret is not set")
        elif _placeholder(value, secret=True):
            fatal(_env(field), "secret_placeholder", "The secret is a placeholder or test value")
        elif len(value.encode()) < 32:
            fatal(_env(field), "secret_too_short", "The secret needs at least 32 bytes")
    for field in (
        "entitlement_signing_key_pem",
        "google_play_service_account_json",
        "fcm_service_account_json",
        "s3_access_key_id",
        "s3_secret_access_key",
        "besttime_api_key_private",
        "besttime_api_key_public",
    ):
        value = getattr(s, field).get_secret_value()
        # Structured values (PEM, JSON) legitimately contain arbitrary words, so only a leading marker counts.
        if value and _leading_placeholder(value):
            fatal(_env(field), "secret_placeholder", "The secret is a placeholder")

    # --- Authentication ---------------------------------------------------------------------------
    if not s.google_oauth_client_ids:
        fatal("ROVA_GOOGLE_OAUTH_CLIENT_IDS", "oauth_missing", "Nobody can sign in without an OAuth client id")
    elif any(_placeholder(c) for c in s.google_oauth_client_ids):
        fatal("ROVA_GOOGLE_OAUTH_CLIENT_IDS", "oauth_placeholder", "An OAuth client id is a placeholder")
    if not s.google_jwks_url.startswith("https://"):
        fatal("ROVA_GOOGLE_JWKS_URL", "auth_keys_insecure", "Sign-in keys must be fetched over https")

    # --- Public URL, proxy, abuse protection ------------------------------------------------------
    if api.scheme != "https":
        fatal("ROVA_API_BASE_URL", "api_url_not_https", "The public API URL must be https")
    elif _placeholder_host(_host(s.api_base_url)):
        fatal("ROVA_API_BASE_URL", "api_url_placeholder", "The public API URL is a local or example host")
    if "*" in s.cors_allow_origins:
        fatal("ROVA_CORS_ALLOW_ORIGINS", "cors_wildcard", "CORS must not allow every origin")
    proxies = [p.strip() for p in env.get("FORWARDED_ALLOW_IPS", "").split(",") if p.strip()]
    if any(p in ("*", "0.0.0.0/0", "::/0") for p in proxies):
        fatal("FORWARDED_ALLOW_IPS", "proxy_trusts_everyone", "Any client could forge its address")
    elif not proxies:
        warn("FORWARDED_ALLOW_IPS", "proxy_not_trusted", "Behind a proxy, every client shares the proxy's rate limit")
    if not s.rate_limit_enabled:
        fatal("ROVA_RATE_LIMIT_ENABLED", "rate_limit_disabled", "Rate limiting must be on")

    # --- Terms, Privacy, disclosures, referral links ----------------------------------------------
    for document in ("terms", "privacy"):
        for field in ("url", "version", "effective_date"):
            if not getattr(s, f"{document}_{field}"):
                fatal(_env(f"{document}_{field}"), "policy_missing", "Accounts cannot be created without it")
        link = getattr(s, f"{document}_url")
        if link and (_placeholder(link) or _placeholder_host(_host(link))):
            fatal(_env(f"{document}_url"), "policy_url_placeholder", "Not a published document URL")
        version = getattr(s, f"{document}_version")
        if version and _placeholder(version):
            fatal(_env(f"{document}_version"), "policy_version_placeholder", "Not an approved version id")
    disclosure = (s.location_disclosure_version or "").strip()
    if not disclosure:
        fatal("ROVA_LOCATION_DISCLOSURE_VERSION", "disclosure_missing", "No location authorization can be granted")
    elif _placeholder(disclosure) or disclosure.lower().startswith(("pending", "demo")):
        fatal("ROVA_LOCATION_DISCLOSURE_VERSION", "disclosure_placeholder", "Not an approved disclosure version")
    if _placeholder_host(_host(s.referral_link_base_url)):
        fatal("ROVA_REFERRAL_LINK_BASE_URL", "referral_link_placeholder", "Referral links would not resolve")

    # --- Media and storage ------------------------------------------------------------------------
    if s.media_auto_approve:
        fatal("ROVA_MEDIA_AUTO_APPROVE", "media_auto_approve", "Uploads would be published without moderation")
    if s.storage_backend == "s3":
        for field in s.missing_dependencies().get("maps", []):
            if field.startswith("ROVA_S3_"):
                fatal(field, "storage_s3_incomplete", "Required by ROVA_STORAGE_BACKEND=s3")
    if not Path(s.local_storage_dir).is_absolute():
        warn("ROVA_LOCAL_STORAGE_DIR", "storage_dir_relative", "Media and the deletion ledger follow the working dir")

    # --- Backups and the deletion ledger ----------------------------------------------------------
    for field in ("backup_dir", "backup_offsite_dir", "deletion_ledger_mirror_dir"):
        if not getattr(s, field):
            fatal(_env(field), "recovery_missing", "Required to recover from loss of the server")
    for field in ("backup_offsite_dir", "deletion_ledger_mirror_dir"):
        value = getattr(s, field)
        if value and any(_inside(value, p) for p in (s.local_storage_dir, s.backup_dir) if p):
            fatal(_env(field), "recovery_not_independent", "Must be outside the storage and local backup directories")
    storage_id = (s.independent_storage_id or "").strip()
    if not storage_id:
        fatal(
            "ROVA_INDEPENDENT_STORAGE_ID",
            "independent_storage_id_missing",
            "Without it an unmounted off-VM directory cannot be told from the real storage",
        )
    elif _placeholder(storage_id):
        fatal("ROVA_INDEPENDENT_STORAGE_ID", "independent_storage_id_placeholder", "Not the id written on the storage")
    if not s.independent_storage_require_separate_device:
        warn(
            "ROVA_INDEPENDENT_STORAGE_REQUIRE_SEPARATE_DEVICE",
            "independent_storage_device_check_off",
            "Off-VM locations on the local filesystem are accepted",
        )
    if s.recovery_restricted:
        warn("ROVA_RECOVERY_RESTRICTED", "recovery_restricted_forced", "The public API answers 503")

    # --- BestTime (paid) --------------------------------------------------------------------------
    unconfigured = [f for f in BUDGET_LIMITS if getattr(s, f) is None]
    if s.besttime_enabled:
        for field in ("besttime_api_key_private", "besttime_api_key_public"):
            if not getattr(s, field).get_secret_value():
                fatal(_env(field), "besttime_keys_missing", "BestTime is enabled without its keys")
        if not s.besttime_base_url.startswith("https://"):
            fatal("ROVA_BESTTIME_BASE_URL", "besttime_url_insecure", "Provider keys would be sent in clear text")
    if s.besttime_enabled or s.besttime_proactive_live_enabled:
        for field in unconfigured:
            fatal(_env(field), "besttime_budget_unconfigured", "A paid service is on without its launch budget")

    # --- Optional features: stay disabled ---------------------------------------------------------
    missing = s.missing_dependencies()
    for group, code in (
        ("billing", "billing_not_configured"),
        ("push", "push_not_configured"),
        ("entitlements", "entitlements_not_configured"),
        ("support", "support_not_configured"),
        ("licensing", "open_data_url_not_configured"),
    ):
        for key in missing.get(group, []):
            warn(key, code, "Optional; the dependent feature stays unavailable")
    for field in (
        "legacy_coordinate_observations_enabled",
        "presence_associated_enabled",
        "wikidata_ingestion_enabled",
    ):
        if getattr(s, field):
            warn(_env(field), "feature_flag_on", "Off by default; confirm it is approved")

    if s.is_production:
        return found
    return [Problem(p.key, "warning", p.code, p.message) for p in found]


def check_storage(settings: Settings) -> list[Problem]:
    """The independent-storage checks that look at the filesystem (review NB-2). The API and worker see the ledger
    mirror; the off-site backup location is checked by the host backup tooling, which is the only one to mount it.
    Fatal in production only."""
    from app.ops import storage

    state = storage.mirror_state(settings)
    if state.usable or state.code == "not_configured":  # not configured is reported by check()
        return []
    severity: Literal["fatal", "warning"] = "fatal" if settings.is_production else "warning"
    return [
        Problem(
            "ROVA_DELETION_LEDGER_MIRROR_DIR",
            severity,
            f"ledger_mirror_{state.code}",
            "The ledger mirror is not the mounted independent storage; no copy is written to local disk instead",
        )
    ]


def enforce_startup(settings: Settings, component: Literal["api", "worker"]) -> list[Problem]:
    problems = check(settings) + check_storage(settings)
    for p in problems:
        level = logging.ERROR if p.severity == "fatal" else logging.WARNING
        log.log(level, "config problem (%s): %s %s %s", component, p.severity, p.key, p.code)
    fatal = [p for p in problems if p.severity == "fatal"]
    if settings.is_production and fatal:
        raise ConfigError(f"{len(fatal)} fatal configuration problem(s): " + ", ".join(sorted({p.key for p in fatal})))
    return problems


async def check_database(settings: Settings) -> list[Problem]:
    """The checks that need a connection. An unreachable database is fatal in every environment: it was asked for."""
    from app.core.mode import demo_artefacts

    if _database_url(settings) is None:
        return []  # reported by check()
    engine = None
    try:
        engine = create_async_engine(
            settings.database_url, poolclass=NullPool, connect_args={"timeout": CONNECT_TIMEOUT_SECONDS}
        )
        async with AsyncSession(engine) as session:
            max_connections = int(await session.scalar(text("SHOW max_connections")))
            found = [p] if (p := _pool_problem(settings, max_connections)) else []
            if settings.mode == "live" and await session.scalar(text("select to_regclass('deployment_marker')")):
                if any((await demo_artefacts(session)).values()):
                    found.append(
                        Problem("ROVA_DATABASE_URL", "fatal", "demo_artefacts", "Demo data in a live database")
                    )
    except Exception:  # noqa: BLE001 - driver messages name hosts and users
        return [Problem("ROVA_DATABASE_URL", "fatal", "database_unreachable", "Could not connect and query")]
    finally:
        if engine is not None:
            await engine.dispose()
    if settings.is_production:
        return found
    return [Problem(p.key, "warning", p.code, p.message) for p in found]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate the ROVA configuration (prints keys and codes, never values).")
    ap.add_argument("--connect", action="store_true", help="also connect to the database")
    args = ap.parse_args(argv)
    try:
        settings = Settings()
    except ValidationError as exc:
        for e in exc.errors(include_input=False, include_url=False, include_context=False):
            # Cross-field messages (no location) are ROVA's own fixed texts. Field messages are not printed.
            key = _env(str(e["loc"][0])) if e["loc"] else e["msg"]
            print(f"fatal {key} invalid_value")
        return 1
    except Exception as exc:  # noqa: BLE001 - the message may quote a value
        print(f"fatal settings {type(exc).__name__}")
        return 1
    problems = check(settings) + check_storage(settings)
    if args.connect:
        problems += [p for p in asyncio.run(check_database(settings)) if p not in problems]
    for p in problems:
        print(f"{p.severity} {p.key} {p.code}: {p.message}")
    fatal = sum(p.severity == "fatal" for p in problems)
    print(f"{fatal} fatal, {len(problems) - fatal} warning(s)")
    return 1 if fatal else 0


if __name__ == "__main__":
    sys.exit(main())
