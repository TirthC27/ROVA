"""The single-VM bundle (deploy/single-vm): supervision, limits, exposure and the env templates."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from app.core.config import Settings

DEPLOY = Path(__file__).resolve().parents[2] / "deploy" / "single-vm"
COMPOSE = yaml.safe_load((DEPLOY / "compose.yml").read_text("utf-8"))
SERVICES = COMPOSE["services"]
CADDYFILE = "\n".join(
    line for line in (DEPLOY / "Caddyfile").read_text("utf-8").splitlines() if not line.strip().startswith("#")
)
# Keys of the templates that compose itself reads; everything else with the prefix must be an application setting.
COMPOSE_ONLY = {
    "ROVA_IMAGE",
    "ROVA_ENV_FILE",
    "ROVA_DOMAIN",
    "ROVA_PROXY_MAX_BODY",
    "ROVA_LOG_MAX_SIZE",
    "ROVA_LOG_MAX_FILES",
    "ROVA_POSTGRES_PASSWORD",
}


def env_file(name: str) -> dict[str, str]:
    lines = (DEPLOY / name).read_text("utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))


def test_long_running_services_are_supervised_and_bounded():
    assert set(SERVICES) == {"db", "migrate", "api", "worker", "caddy"}
    for name, service in SERVICES.items():
        assert service["logging"]["options"].keys() == {"max-size", "max-file"}, name
        if name == "migrate":
            assert service["restart"] == "no" and service["command"] == ["alembic", "upgrade", "head"]
            continue
        assert service["restart"] == "unless-stopped", name
        assert service["healthcheck"]["test"], name
        assert service["stop_grace_period"], name
    for name in ("api", "worker"):
        assert SERVICES[name]["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
    assert "/readyz" in " ".join(SERVICES["api"]["healthcheck"]["test"])
    assert SERVICES["worker"]["healthcheck"]["test"][-1] == "app.workers.health"
    assert "--timeout-graceful-shutdown=25" in SERVICES["api"]["command"]
    assert SERVICES["api"]["stop_grace_period"] == "30s"


def test_only_the_proxy_is_exposed_and_forwarded_headers_are_restricted():
    assert [n for n, s in SERVICES.items() if "ports" in s] == ["caddy"]
    assert re.fullmatch(r"caddy:2\.\d+\.\d+-alpine", SERVICES["caddy"]["image"])
    trusted = SERVICES["api"]["environment"]["FORWARDED_ALLOW_IPS"]
    assert trusted != "*" and trusted == COMPOSE["networks"]["edge"]["ipam"]["config"][0]["subnet"]
    assert (
        SERVICES["db"]["networks"]["data"]["ipv4_address"] in env_file("backup-host.env.example")["ROVA_DATABASE_URL"]
    )


def test_caddy_terminates_tls_without_compressing_and_allows_uploads():
    assert "{$ROVA_DOMAIN} {" in CADDYFILE and "http://{$ROVA_DOMAIN}" not in CADDYFILE
    assert not re.search(r"^\s*encode\b", CADDYFILE, re.M) and not re.search(r"^\s*log\b", CADDYFILE, re.M)
    limit = re.search(r"max_size \{\$ROVA_PROXY_MAX_BODY:(\d+)MB\}", CADDYFILE)
    assert limit and int(limit[1]) * 1_000_000 >= Settings.model_fields["media_max_bytes"].default
    assert "read_timeout 35s" in CADDYFILE and "write_timeout 35s" in CADDYFILE


def test_env_templates_name_real_settings_and_hold_no_secrets():
    fields = {f"ROVA_{name.upper()}" for name in Settings.model_fields}
    for name in ("rova.env.example", "backup-host.env.example"):
        values = env_file(name)
        assert {k for k in values if k.startswith("ROVA_")} - fields - COMPOSE_ONLY == set(), name
        for key, value in values.items():
            if re.search(r"KEY|SECRET|PASSWORD|TOKEN", key):
                assert value.startswith("<"), key
            password = re.search(r"://[^:/]+:([^@]+)@", value)
            assert password is None or password[1].startswith("<"), key


def test_default_sizing_fits_the_database_connection_limit():
    v = env_file("rova.env.example")
    processes = int(v["ROVA_API_WORKERS"]) + int(v["ROVA_WORKER_PROCESSES"])
    per_process = int(v["ROVA_DB_POOL_SIZE"]) + int(v["ROVA_DB_MAX_OVERFLOW"])
    needed = processes * per_process + int(v["ROVA_DB_RESERVED_CONNECTIONS"])
    assert needed == 50 <= int(v["ROVA_DB_MAX_CONNECTIONS"])


def test_backups_are_scheduled():
    units = DEPLOY / "systemd"
    assert "app.ops.backup create" in (units / "rova-backup.service").read_text()
    assert "app.ops.backup ledger-sync" in (units / "rova-ledger-sync.service").read_text()
    for timer in ("rova-backup.timer", "rova-ledger-sync.timer"):
        assert "Persistent=true" in (units / timer).read_text()


def test_docker_compose_accepts_the_file(tmp_path):
    docker = shutil.which("docker")
    if not docker or subprocess.run([docker, "compose", "version"], capture_output=True).returncode != 0:  # noqa: S603
        pytest.skip("docker compose is not available")
    env = tmp_path / "rova.env"
    env.write_text(
        "ROVA_IMAGE=rova:test\nROVA_DOMAIN=api.example.test\nROVA_POSTGRES_PASSWORD=synthetic\n"
        f"ROVA_ENV_FILE={env}\nROVA_DELETION_LEDGER_MIRROR_DIR=/mnt/x\n"
    )
    r = subprocess.run(  # noqa: S603
        [docker, "compose", "--env-file", str(env), "-f", str(DEPLOY / "compose.yml"), "config", "-q"],
        capture_output=True,
        text=True,
        env={"PATH": os.environ["PATH"], "HOME": str(tmp_path)},
    )
    assert r.returncode == 0, r.stderr
