"""Agent I probes that need NO database: database unavailable, identity provider unreachable, missing configuration.

Run through audit_run.sh with --no-db (ROVA_DATABASE_URL then points at a closed local port). All values are synthetic;
providers are unreachable by construction (closed port 127.0.0.1:9). Writes booleans/counts to TMP/I/nodb_results.jsonl.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, os.getcwd())
os.environ.update(
    {
        "ROVA_ENVIRONMENT": "test",
        "ROVA_JWT_SIGNING_KEY": "audit-signing-key-" + "k" * 40,
        "ROVA_GOOGLE_OAUTH_CLIENT_IDS": "audit-client.apps.googleusercontent.com",
        "ROVA_LOG_LEVEL": "WARNING",
        "ROVA_API_BASE_URL": "http://test",
    }
)

import httpx  # noqa: E402
import jwt  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402

OUT = Path(os.environ["AUDIT_TMP"]) / "I" / "nodb_results.jsonl"
results: list[dict] = []


def record(probe: str, **data) -> None:
    results.append({"probe": probe, **data})


class Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.lines: list[str] = []

    def emit(self, rec: logging.LogRecord) -> None:
        from app.core.middleware import JsonFormatter

        self.lines.append(JsonFormatter().format(rec))


async def main() -> None:
    from app.core.config import get_settings
    from app.core.security import issue_access_token
    from app.domains.auth import google
    from app.main import app

    cap = Capture()
    logging.getLogger().addHandler(cap)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        # N1 database unavailable
        tok, _ = issue_access_token(uuid.uuid4(), uuid.uuid4())
        h = {"Authorization": f"Bearer {tok}"}
        me = await c.get("/api/v1/me", headers=h)
        dest = await c.get(f"/api/v1/destinations/{uuid.uuid4()}")
        explore = await c.get("/api/v1/explore", params={"lat": 15.0, "lon": 74.0})
        ready = await c.get("/readyz")
        health = await c.get("/healthz")
        env = await c.get("/api/v1/environment")
        logs = "\n".join(cap.lines)
        record(
            "n1 database unavailable",
            me=[me.status_code, me.json().get("code")],
            me_has_request_id_header="x-request-id" in me.headers,
            me_has_mode_header="x-rova-mode" in me.headers,
            me_retry_after=me.headers.get("retry-after"),
            destination_anonymous=[dest.status_code, dest.json().get("code")],
            explore_anonymous=[explore.status_code, explore.json().get("code")],
            readyz=[ready.status_code, ready.json()],
            healthz=health.status_code,
            environment=env.status_code,
            log_records=len(cap.lines),
            log_mentions_db_host_port=logs.count("127.0.0.1"),
            log_mentions_db_name=logs.count("no_database"),
            log_mentions_bearer_token=logs.count(tok),
        )
        cap.lines.clear()

        # N2 Google JWKS endpoint unreachable (identity provider failure)
        google.set_jwks(google.JwksCache("http://127.0.0.1:9/jwks"))
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = int(time.time())
        idt = jwt.encode(
            {"iss": "https://accounts.google.com", "aud": "audit-client.apps.googleusercontent.com", "sub": "n2",
             "iat": now, "exp": now + 600},
            key, algorithm="RS256", headers={"kid": "audit-kid"},
        )
        t0 = time.perf_counter()
        g = await c.post("/api/v1/auth/google", json={"id_token": idt})
        record("n2 identity provider unreachable", status=g.status_code, code=g.json().get("code"),
               message=g.json().get("message"), elapsed_s=round(time.perf_counter() - t0, 2))

        # N3 Google sign-in not configured
        os.environ["ROVA_GOOGLE_OAUTH_CLIENT_IDS"] = ""
        get_settings.cache_clear()
        g2 = await c.post("/api/v1/auth/google", json={"id_token": idt})
        record("n3 google sign-in not configured", status=g2.status_code, code=g2.json().get("code"))

        # N4 session signing key missing
        os.environ["ROVA_JWT_SIGNING_KEY"] = ""
        get_settings.cache_clear()
        m2 = await c.get("/api/v1/me", headers=h)
        m3 = await c.get("/api/v1/me")
        record("n4 signing key missing", with_token=[m2.status_code, m2.json().get("code")],
               without_token=[m3.status_code, m3.json().get("code")])
    logging.getLogger().removeHandler(cap)


asyncio.run(main())
OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("w") as fh:
    for r in results:
        fh.write(json.dumps(r, default=str) + "\n")
print(json.dumps(results, indent=1, default=str))
