"""Sprint 4.5 end-to-end harness: the real FastAPI application as a separate uvicorn process, a mock BestTime HTTP
provider as a second one, and an isolated PostgreSQL database. Everything is synthetic; no external request is made.

Run from backend/ inside scripts/with_local_pg.sh (which starts and stops PostgreSQL around the command):

  scripts/with_local_pg.sh .venv/bin/python scripts/sprint4_5_harness.py run -- <command>
      reset the database, start both processes, run <command> (ROVA_E2E_URL, ROVA_E2E_PROVIDER_URL set), stop.
  scripts/with_local_pg.sh bash -c '.venv/bin/python scripts/sprint4_5_harness.py start; ...;
                                    .venv/bin/python scripts/sprint4_5_harness.py stop'
  ... reset      stop the processes and recreate the database from the template
  ... status     report whether the processes answer

Options: --mode live|demo, --db NAME (must not be `rova`), --template NAME (default rova; `empty` = migrate an empty
database), --workdir DIR (state and logs, outside git), --secret-tag (synthetic contributor secret variant).

Imported by the journey and security scripts as `Harness`.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

BACKEND = Path(__file__).resolve().parents[1]
# Not the preserved validation evidence directory: state and logs of new runs go here (Sprint 4.5 final).
DEFAULT_WORKDIR = Path(
    os.environ.get("ROVA_HARNESS_WORKDIR", "/projects/sandbox/.agents/tasks/rova-sprint4-5-fix/harness")
)  # noqa: E501
PROTECTED = {"rova", "postgres", "template0", "template1", "rova_test"}
PG_HOST = "127.0.0.1"
PG_PORT = int(os.environ.get("ROVA_PG_PORT", "55432"))
CLIENT_ID = "sprint45-client.apps.googleusercontent.com"
DISCLOSURE = "sprint45-location-v1"


def secret(tag: str) -> str:
    return f"sprint45-synthetic-contributor-secret-{tag}-" + "s" * 16


class Harness:
    def __init__(
        self,
        workdir: Path = DEFAULT_WORKDIR,
        db: str = "rova_s45",
        template: str = "rova",
        mode: str = "live",
        port: int = 8765,
        provider_port: int = 8766,
    ) -> None:
        if db in PROTECTED:
            raise SystemExit(f"refusing to use database '{db}'")
        self.workdir, self.db, self.template, self.mode = Path(workdir), db, template, mode
        self.port, self.provider_port = port, provider_port
        self.url = f"http://{PG_HOST}:{port}"
        self.provider_url = f"http://{PG_HOST}:{provider_port}"
        self.dsn = f"postgresql://rova@{PG_HOST}:{PG_PORT}/{db}"
        self.state = self.workdir / f"harness-{port}.json"
        self.storage = self.workdir / "storage"
        self.log = self.workdir / f"api-{port}.log"

    # --- environment ----------------------------------------------------------------------------------------------

    def env(self, secret_tag: str = "a", extra: dict[str, str] | None = None) -> dict[str, str]:  # noqa: S107 - a label
        """A clean environment: nothing of the caller's ROVA_* variables reaches the server."""
        pem = (
            ed25519.Ed25519PrivateKey.generate()
            .private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
            .decode()
        )
        env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG") if k in os.environ}
        env.update(
            {
                "ROVA_ENVIRONMENT": "test",
                "ROVA_MODE": self.mode,
                "ROVA_DATABASE_URL": f"postgresql+asyncpg://rova@{PG_HOST}:{PG_PORT}/{self.db}",
                "ROVA_API_BASE_URL": self.url,
                "ROVA_LOG_LEVEL": "INFO",
                "ROVA_JWT_SIGNING_KEY": "sprint45-synthetic-signing-key-" + "x" * 32,
                "ROVA_GOOGLE_OAUTH_CLIENT_IDS": CLIENT_ID,
                "ROVA_CONTRIBUTOR_HASH_SECRET": secret(secret_tag),
                "ROVA_DOWNLOAD_SIGNING_KEY": "sprint45-synthetic-download-key-" + "z" * 24,
                "ROVA_ENTITLEMENT_SIGNING_KEY_PEM": pem,
                "ROVA_LOCAL_STORAGE_DIR": str(self.storage),
                "ROVA_BESTTIME_ENABLED": "true",
                "ROVA_BESTTIME_API_KEY_PRIVATE": "pri_" + "a" * 32,  # synthetic
                "ROVA_BESTTIME_API_KEY_PUBLIC": "pub_" + "b" * 32,  # synthetic
                "ROVA_BESTTIME_BASE_URL": f"{self.provider_url}/api/v1",
                "ROVA_BESTTIME_TIMEOUT_SECONDS": "3",
                "SPRINT45_DSN": self.dsn,
                # Synthetic policy configuration, not legal documents.
                "ROVA_TERMS_URL": "https://example.test/terms",
                "ROVA_TERMS_VERSION": "test-terms-v1",
                "ROVA_PRIVACY_URL": "https://example.test/privacy",
                "ROVA_PRIVACY_VERSION": "test-privacy-v1",
            }
        )
        if self.mode == "live":
            env["ROVA_LOCATION_DISCLOSURE_VERSION"] = DISCLOSURE
        env.update(extra or {})
        return env

    # --- database ---------------------------------------------------------------------------------------------------

    def psql(self, sql: str, db: str = "postgres") -> str:
        r = subprocess.run(
            ["psql", "-h", PG_HOST, "-p", str(PG_PORT), "-U", "rova", "-d", db, "-v", "ON_ERROR_STOP=1", "-tAc", sql],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            raise RuntimeError(f"psql failed: {r.stderr.strip()[:300]}")
        return r.stdout.strip()

    def reset_db(self) -> None:
        self.psql(f'drop database if exists "{self.db}" with (force)')
        if self.template == "empty":
            self.psql(f'create database "{self.db}"')
            subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=BACKEND,
                env=self.env(),
                check=True,
                capture_output=True,
            )
        else:
            self.psql(f'create database "{self.db}" template "{self.template}"')
            # The template is at migration head 0013; the clone is brought to this checkout's head (0014, DEF-04).
            subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=BACKEND,
                env=self.env(),
                check=True,
                capture_output=True,
            )

    # --- processes ----------------------------------------------------------------------------------------------------

    def _spawn(self, target: str, port: int, env: dict[str, str], log: Path) -> int:
        with log.open("ab") as out:
            proc = subprocess.Popen(
                [
                    sys.executable, "-m", "uvicorn", "--app-dir", "scripts", f"sprint4_5_server:{target}",
                    "--host", PG_HOST, "--port", str(port), "--loop", "asyncio", "--workers", "1",
                ],
                cwd=BACKEND,
                env=env,
                stdout=out,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )  # fmt: skip
        return proc.pid

    def _answers(self, url: str) -> bool:
        try:
            return httpx.get(url, timeout=2).status_code < 500
        except httpx.HTTPError:
            return False

    def start(self, secret_tag: str = "a", extra: dict[str, str] | None = None) -> None:  # noqa: S107 - a label
        if self._answers(f"{self.url}/healthz"):
            raise SystemExit(f"port {self.port} already answers; run stop first")
        self.workdir.mkdir(parents=True, exist_ok=True)
        env = self.env(secret_tag, extra)
        pids = [self._spawn("app", self.port, env, self.log)]
        if not self._answers(f"{self.provider_url}/__control__"):
            pids.append(self._spawn("provider", self.provider_port, env, self.workdir / "provider.log"))
        self.state.write_text(json.dumps({"pids": pids, "db": self.db}))
        for _ in range(120):
            if self._answers(f"{self.url}/readyz") and self._answers(f"{self.provider_url}/__control__"):
                return
            time.sleep(0.25)
        self.stop()
        raise SystemExit(f"harness did not become ready; see {self.log}")

    def stop(self) -> None:
        if not self.state.exists():
            return
        pids = json.loads(self.state.read_text())["pids"]
        for pid in pids:
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                continue
        deadline = time.time() + 15
        for pid in pids:
            while time.time() < deadline:
                try:
                    if os.waitpid(pid, os.WNOHANG)[0] == pid:
                        break
                except ChildProcessError:
                    if not Path(f"/proc/{pid}").exists():
                        break
                time.sleep(0.1)
            else:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        self.state.unlink(missing_ok=True)

    def status(self) -> dict[str, bool]:
        return {
            "api": self._answers(f"{self.url}/readyz"),
            "provider": self._answers(f"{self.provider_url}/__control__"),
        }


def _forwarded_extra(value: str | None) -> dict[str, str] | None:
    return None if value is None else {"FORWARDED_ALLOW_IPS": value}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("action", choices=("start", "stop", "reset", "status", "run"))
    parser.add_argument("--mode", choices=("live", "demo"), default="live")
    parser.add_argument("--db", default="rova_s45")
    parser.add_argument("--template", default="rova")
    parser.add_argument("--workdir", type=Path, default=DEFAULT_WORKDIR)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--provider-port", type=int, default=8766)
    parser.add_argument("--secret-tag", default="a")
    parser.add_argument(
        "--forwarded-allow-ips",
        default=None,
        help="trusted proxy addresses for X-Forwarded-For (E-06 replay uses 127.0.0.1); unset keeps the DEF-03 default",
    )
    parser.add_argument("command", nargs="*")
    a = parser.parse_args()
    h = Harness(a.workdir, a.db, a.template, a.mode, a.port, a.provider_port)
    if a.action == "start":
        h.start(a.secret_tag, extra=_forwarded_extra(a.forwarded_allow_ips))
        print(f"started: {h.url} (provider {h.provider_url}), database {h.db}")
    elif a.action == "stop":
        h.stop()
        print("stopped")
    elif a.action == "reset":
        h.stop()
        h.reset_db()
        print(f"database {h.db} recreated from {h.template}")
    elif a.action == "status":
        print(json.dumps(h.status()))
    else:
        h.stop()
        h.reset_db()
        h.start(a.secret_tag)
        try:
            env = {**os.environ, "ROVA_E2E_URL": h.url, "ROVA_E2E_PROVIDER_URL": h.provider_url}
            return subprocess.run(a.command, cwd=BACKEND, env=env).returncode
        finally:
            h.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
