"""Agent G (end-to-end integration) audit harness helpers. NOT application code.

Runs inside TMP/tools/audit_run.sh G (cwd = snapshot export of backend/, providers disabled, disposable database
rova_audit_c on 127.0.0.1:55443 in the Investigation C copy). Starts the real FastAPI app with uvicorn on 127.0.0.1 only and drives it over real
HTTP with the request shapes the Android client sends (android/core/network/.../service/Services.kt).

Secrets: every signing key and token is generated per run, kept under /tmp/rova-audit/g/work (destroyed when the tool
call ends) and redacted from every capture. Nothing secret is printed.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import signal
import subprocess
import sys
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa

PORT = 18436
BASE = f"http://127.0.0.1:{PORT}"
P = "/api/v1"
WORK = Path("/tmp/rova-c/g/work")  # Investigation C copy
TMP = Path(os.environ["AUDIT_TMP"])
OUT = TMP / "G" / os.environ["AUDIT_LABEL"]  # Investigation C: one directory per backend ref
HARNESS = TMP / "harness" / "G"
CLIENT_ID = "audit-g-client.apps.googleusercontent.com"
KID = "audit-g-kid"
UA = "ROVA-Android/0.1.0-audit-g (Android 16)"

SECRET_KEYS = {
    "access_token", "refresh_token", "id_token", "offline_proof", "billing_account_id", "email", "contact_email",
    "token", "purchase_token", "support_email", "travel_agency_email", "code", "referral_code",
}
# "code" is also the error-code key; keep error codes readable (they are not secrets).
ERROR_CODE_SAFE = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)+$")


def clean(v: Any, key: str = "") -> Any:
    if isinstance(v, dict):
        return {k: clean(x, k) for k, x in v.items()}
    if isinstance(v, list):
        return [clean(x, key) for x in v]
    if isinstance(v, str):
        if key in SECRET_KEYS and not (key == "code" and ERROR_CODE_SAFE.match(v)):
            return "[REDACTED]"
        v = re.sub(r"(/maps/files/)[^\"?]+", r"\1REDACTED", v)
        v = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "redacted@example.invalid", v)
        v = re.sub(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9._-]+", "[REDACTED-JWT]", v)
        return v
    return v


class Keys:
    """Per-run synthetic keys. Never logged."""

    def __init__(self) -> None:
        WORK.mkdir(parents=True, exist_ok=True)
        self.google = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.jwt_signing = "audit-g-" + secrets.token_urlsafe(40)
        ed = ed25519.Ed25519PrivateKey.generate()
        self.entitlement_pem = ed.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        ).decode()
        self.contributor = "audit-g-" + secrets.token_urlsafe(24)
        self.download = "audit-g-" + secrets.token_urlsafe(32)
        jwk = {**jwt.algorithms.RSAAlgorithm.to_jwk(self.google.public_key(), as_dict=True), "kid": KID, "alg": "RS256"}
        self.jwks_path = WORK / "jwks.json"
        self.jwks_path.write_text(json.dumps(jwk))
        os.chmod(self.jwks_path, 0o600)

    def google_token(self, sub: str) -> str:
        now = int(time.time())
        claims = {
            "iss": "https://accounts.google.com", "aud": CLIENT_ID, "sub": sub, "iat": now, "exp": now + 3600,
            "email": f"{sub}@example.test", "email_verified": True, "nonce_salt": uuid.uuid4().hex,
        }
        return jwt.encode(claims, self.google, algorithm="RS256", headers={"kid": KID})

    def expired_access(self, user_id: str, sid: str | None = None) -> str:
        """An access token signed with this run's synthetic key whose exp is in the past (journey 22)."""
        sys.path.insert(0, os.getcwd())
        from app.core import security

        now = datetime.now(UTC)
        claims = {
            "sub": user_id, "sid": sid or str(uuid.uuid4()), "iat": int((now - timedelta(hours=2)).timestamp()),
            "exp": int((now - timedelta(hours=1)).timestamp()), "aud": security.ACCESS_AUDIENCE,
            "iss": security.ACCESS_ISSUER, "jti": uuid.uuid4().hex,
        }
        return jwt.encode(claims, self.jwt_signing, algorithm="HS256")


def server_env(keys: Keys, mode: str, extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    env.update({
        "ROVA_MODE": mode,
        "ROVA_ENVIRONMENT": "development",
        "ROVA_API_BASE_URL": BASE,
        "ROVA_LOG_LEVEL": "WARNING",
        "ROVA_JWT_SIGNING_KEY": keys.jwt_signing,
        "ROVA_GOOGLE_OAUTH_CLIENT_IDS": CLIENT_ID,
        "ROVA_ENTITLEMENT_SIGNING_KEY_PEM": keys.entitlement_pem,
        "ROVA_CONTRIBUTOR_HASH_SECRET": keys.contributor,
        "ROVA_DOWNLOAD_SIGNING_KEY": keys.download,
        "ROVA_LOCAL_STORAGE_DIR": str(WORK / "storage"),
        "AUDIT_G_JWKS": str(keys.jwks_path),
        "AUDIT_G_PORT": str(PORT),
        "PYTHONPATH": os.getcwd(),
    })
    if mode == "demo":
        env["ROVA_MEDIA_AUTO_APPROVE"] = "true"
    env.update(extra or {})
    return env


class Server:
    def __init__(self, keys: Keys, mode: str, extra: dict[str, str] | None = None) -> None:
        self.env = server_env(keys, mode, extra)
        self.proc: subprocess.Popen | None = None
        self.starts = 0

    def start(self) -> None:
        log = open(WORK / f"server_{self.starts}.log", "w")
        self.proc = subprocess.Popen(
            [sys.executable, str(HARNESS / "serve.py")], env=self.env, stdout=log, stderr=subprocess.STDOUT
        )
        self.starts += 1
        deadline = time.time() + 60
        while time.time() < deadline:
            try:
                if httpx.get(f"{BASE}/healthz", timeout=1, trust_env=False).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            if self.proc.poll() is not None:
                break
            time.sleep(0.3)
        raise RuntimeError("API server did not start; see server log (not copied: may contain paths)")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            try:
                self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def restart(self) -> None:
        self.stop()
        self.start()


class Recorder:
    """Records every HTTP exchange of a journey (redacted) for the trace matrix."""

    def __init__(self, run: str) -> None:
        self.run = run
        self.client = httpx.Client(base_url=BASE, timeout=60, trust_env=False)
        self.records: list[dict] = []
        self.journey = ""
        self.step = 0
        self.checks: list[dict] = []

    def j(self, journey: str) -> None:
        self.journey = journey
        self.step = 0

    def call(self, method: str, path: str, *, note: str = "", token: str | None = None, params: Any = None,
             json_body: Any = None, headers: dict | None = None, expect: int | tuple | None = None,
             keep: bool = True) -> httpx.Response | None:
        self.step += 1
        h = {"User-Agent": UA, "X-Request-ID": uuid.uuid4().hex, "Accept": "application/json"}
        if token:
            h["Authorization"] = f"Bearer {token}"
        h.update(headers or {})
        t0 = time.time()
        err = None
        try:
            r = self.client.request(method, path, params=params, json=json_body, headers=h)
        except httpx.HTTPError as exc:
            r = None
            err = type(exc).__name__
        ct = r.headers.get("content-type", "") if r is not None else ""
        body: Any = None
        if r is not None and r.content:
            body = clean(r.json()) if "json" in ct else f"<{ct or 'binary'} {len(r.content)} bytes>"
            if not keep and r.status_code < 400:
                body = f"<omitted to keep the log small: {len(r.content)} bytes>"
        rec = {
            "run": self.run, "journey": self.journey, "step": self.step, "note": note, "method": method,
            "path": re.sub(r"(/maps/files/).+", r"\1REDACTED", path), "params": clean(params),
            "json": clean(json_body), "auth": bool(token),
            "status": r.status_code if r is not None else None, "transportError": err,
            "headers": {k: r.headers.get(k) for k in ("content-type", "cache-control", "etag", "x-rova-mode",
                                                       "retry-after", "www-authenticate") if r is not None and r.headers.get(k)},
            "elapsedMsSandbox": round((time.time() - t0) * 1000, 1),
            "response": body,
        }
        if expect is not None:
            ok = (r is not None) and (r.status_code in (expect if isinstance(expect, tuple) else (expect,)))
            rec["expectedStatus"] = expect
            rec["statusAsExpected"] = ok
        self.records.append(rec)
        return r

    def check(self, name: str, ok: bool, detail: Any = "") -> bool:
        self.checks.append({"run": self.run, "journey": self.journey, "check": name, "ok": bool(ok),
                            "detail": clean(detail) if not isinstance(detail, str) else detail})
        return bool(ok)

    def save(self, name: str, extra: dict | None = None) -> None:
        OUT.mkdir(parents=True, exist_ok=True)
        doc = {"agent": "G", "snapshotSha": os.environ["AUDIT_REF_SHA"], "label": os.environ["AUDIT_LABEL"], "run": self.run,
               "capturedAtUtc": datetime.now(UTC).isoformat(), "base": "http://127.0.0.1:<port>",
               "records": self.records, "checks": self.checks, **(extra or {})}
        (OUT / name).write_text(json.dumps(doc, indent=1, default=str))


def migrate() -> str:
    r = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("alembic upgrade failed: " + r.stderr[-800:])
    return "alembic upgrade head: exit 0"


def psql(sql: str, db: str = "rova_audit_c") -> str:
    r = subprocess.run(["psql", "-h", "127.0.0.1", "-p", "55443", "-U", "rova", "-d", db, "-Atqc", sql],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("psql failed: " + r.stderr[-400:])
    return r.stdout.strip()


def body(r: httpx.Response | None) -> Any:
    try:
        return r.json() if r is not None and r.content else None
    except ValueError:
        return None
