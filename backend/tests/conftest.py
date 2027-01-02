"""Test harness: real PostgreSQL + PostGIS (never SQLite), migrations applied with Alembic, tables truncated
between tests (reference data from migrations is preserved). Every external provider is replaced only through
explicit test hooks (set_jwks / set_play_client / set_sender); none of these exist in release code paths."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa

BACKEND = Path(__file__).resolve().parents[1]
TEST_DB = os.environ.get("ROVA_TEST_DATABASE_URL", "postgresql+asyncpg://rova:rova@127.0.0.1:5432/rova_test")
_ed = ed25519.Ed25519PrivateKey.generate()
STORAGE = BACKEND / "var" / "test-storage"

os.environ.update(
    {
        "ROVA_ENVIRONMENT": "test",
        "ROVA_DATABASE_URL": TEST_DB,
        "ROVA_JWT_SIGNING_KEY": "test-signing-key-" + "x" * 40,
        "ROVA_GOOGLE_OAUTH_CLIENT_IDS": "rova-test-client.apps.googleusercontent.com",
        "ROVA_CONTRIBUTOR_HASH_SECRET": "test-contributor-secret-" + "y" * 20,
        "ROVA_DOWNLOAD_SIGNING_KEY": "test-download-key-" + "z" * 30,
        "ROVA_ENTITLEMENT_SIGNING_KEY_PEM": _ed.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        ).decode(),
        "ROVA_GOOGLE_PLAY_PACKAGE_NAME": "app.rova.test",
        "ROVA_GOOGLE_PUBSUB_PUSH_AUDIENCE": "https://api.rova.test/api/v1/billing/webhooks/google_play",
        "ROVA_GOOGLE_PUBSUB_PUSH_SERVICE_ACCOUNT": "rtdn-push@rova-test.iam.gserviceaccount.com",
        "ROVA_LOCAL_STORAGE_DIR": str(STORAGE),
        "ROVA_API_BASE_URL": "http://test",
        "ROVA_LOG_LEVEL": "WARNING",
        "ROVA_CROWD_MIN_BASELINE_WINDOWS": "12",
        "ROVA_LOCATION_DISCLOSURE_VERSION": "test-location-v1",
        # Synthetic policy configuration, not legal documents.
        "ROVA_TERMS_URL": "https://example.test/terms",
        "ROVA_TERMS_VERSION": "test-terms-v1",
        "ROVA_TERMS_EFFECTIVE_DATE": "2026-01-01",
        "ROVA_PRIVACY_URL": "https://example.test/privacy",
        "ROVA_PRIVACY_VERSION": "test-privacy-v1",
        "ROVA_PRIVACY_EFFECTIVE_DATE": "2026-01-01",
        # Off by default; the tests of the deprecated POST /crowds/observations route need it.
        "ROVA_LEGACY_COORDINATE_OBSERVATIONS_ENABLED": "true",
        # Real provider keys in the developer environment never reach a test.
        "ROVA_BESTTIME_API_KEY_PRIVATE": "",
        "ROVA_BESTTIME_API_KEY_PUBLIC": "",
    }
)

import httpx  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core import ratelimit, refcache  # noqa: E402
from app.core.db import dispose_engine, get_sessionmaker, set_clock  # noqa: E402
from app.domains.auth import google  # noqa: E402
from app.domains.discovery import service as discovery_service  # noqa: E402

GOOGLE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
GOOGLE_KID = "test-google-kid"
CLIENT_ID = "rova-test-client.apps.googleusercontent.com"
KEEP = {
    "reward_catalogue",
    "alembic_version",
    "plans",
    "destination_categories",
    "local_awareness_categories",
    "creator_programme",
    "spatial_ref_sys",
}


class StaticJwks(google.JwksCache):
    def __init__(self, key: rsa.RSAPrivateKey, kid: str) -> None:
        super().__init__("test://jwks")
        self._key = jwt.PyJWK.from_dict(
            {**jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True), "kid": kid, "alg": "RS256"}
        )
        self._kid = kid

    async def get(self, kid: str) -> jwt.PyJWK:
        from app.core.errors import unauthorized

        if kid != self._kid:
            raise unauthorized("invalid_id_token", "unknown kid")
        return self._key


def google_token(
    sub: str = "google-sub-1",
    *,
    aud: str = CLIENT_ID,
    iss: str = "https://accounts.google.com",
    exp_in: int = 3600,
    key: rsa.RSAPrivateKey | None = None,
    kid: str = GOOGLE_KID,
    extra: dict[str, Any] | None = None,
    drop: tuple[str, ...] = (),
) -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "iss": iss,
        "aud": aud,
        "sub": sub,
        "iat": now,
        "exp": now + exp_in,
        "email": f"{sub}@example.test",
        "email_verified": True,
        "nonce_salt": uuid.uuid4().hex,
        **(extra or {}),
    }
    for k in drop:
        claims.pop(k, None)
    return jwt.encode(claims, key or GOOGLE_KEY, algorithm="RS256", headers={"kid": kid})


def pubsub_token(
    *,
    email: str = "rtdn-push@rova-test.iam.gserviceaccount.com",
    aud: str = "https://api.rova.test/api/v1/billing/webhooks/google_play",
    key: rsa.RSAPrivateKey | None = None,
) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "iss": "https://accounts.google.com",
            "aud": aud,
            "email": email,
            "email_verified": True,
            "iat": now,
            "exp": now + 600,
            "sub": "1234",
        },
        key or GOOGLE_KEY,
        algorithm="RS256",
        headers={"kid": GOOGLE_KID},
    )


@pytest.fixture(scope="session", autouse=True)
def migrated_db() -> None:
    env = {**os.environ, "ROVA_DATABASE_URL": TEST_DB}
    subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "base"], cwd=BACKEND, env=env, check=False, capture_output=True
    )
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env, capture_output=True, text=True
    )
    assert r.returncode == 0, r.stderr
    STORAGE.mkdir(parents=True, exist_ok=True)


@pytest.fixture(autouse=True)
async def clean_db() -> AsyncIterator[None]:
    google.set_jwks(StaticJwks(GOOGLE_KEY, GOOGLE_KID))
    ratelimit.reset_memory_store()
    refcache.cache.reset()  # tables are truncated between tests
    discovery_service.reset_search_cache()
    yield
    set_clock(None)
    refcache.cache.reset()
    discovery_service.reset_search_cache()
    async with get_sessionmaker()() as s:
        rows = (
            await s.execute(
                text("select schemaname||'.'||tablename from pg_tables where schemaname in ('public','sensitive')")
            )
        ).scalars()
        tables = [t for t in rows if t.split(".")[1] not in KEEP]
        await s.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))
        await s.execute(text("UPDATE creator_programme SET capacity = 100, terms_version = NULL, terms_url = NULL"))
        await s.commit()
    from app.domains.billing.google_play import set_play_client
    from app.domains.notifications.fcm import set_sender

    set_play_client(None)
    set_sender(None)


@pytest.fixture(autouse=True)
def besttime_network():  # noqa: ANN201
    """Every test fails if anything tries to reach BestTime over the network. Tests replace the client
    (`service.set_client`) or give it an in-memory transport, so a recorded attempt means a real call escaped.

    It uses its own MonkeyPatch, not the `monkeypatch` fixture: autouse fixtures start in name order, so requesting
    `monkeypatch` here would undo every test's patches only after `clean_db` has torn down."""
    attempts: list[str] = []
    real_getaddrinfo = socket.getaddrinfo
    real_send = httpx.AsyncHTTPTransport.handle_async_request
    real_sync_send = httpx.HTTPTransport.handle_request

    def blocked(host: object) -> bool:
        name = host.decode(errors="replace") if isinstance(host, bytes) else str(host)
        if "besttime" not in name.lower():
            return False
        attempts.append(name)
        return True

    def getaddrinfo(host, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003, ANN202
        if blocked(host):
            raise OSError("real BestTime traffic is blocked in tests")
        return real_getaddrinfo(host, *args, **kwargs)

    async def send(self, request):  # noqa: ANN001, ANN202
        if blocked(request.url.host):
            raise httpx.ConnectError("real BestTime traffic is blocked in tests", request=request)
        return await real_send(self, request)

    def sync_send(self, request):  # noqa: ANN001, ANN202
        if blocked(request.url.host):
            raise httpx.ConnectError("real BestTime traffic is blocked in tests", request=request)
        return real_sync_send(self, request)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(socket, "getaddrinfo", getaddrinfo)
        mp.setattr(httpx.AsyncHTTPTransport, "handle_async_request", send)
        mp.setattr(httpx.HTTPTransport, "handle_request", sync_send)
        yield attempts
    assert not attempts, f"{len(attempts)} real BestTime network call(s) attempted"


@pytest.fixture(scope="session", autouse=True)
async def _dispose() -> AsyncIterator[None]:
    yield
    await dispose_engine()


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    from app.main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def session():  # noqa: ANN201
    async with get_sessionmaker()() as s:
        yield s


# Synthetic registration of an adult; ignored by the server for an existing account.
REGISTRATION = {"date_of_birth": "1990-01-01", "terms_version": "test-terms-v1", "privacy_version": "test-privacy-v1"}


async def sign_in(client: httpx.AsyncClient, sub: str = "google-sub-1", name: str | None = "Test User") -> dict:
    r = await client.post("/api/v1/auth/google", json={"id_token": google_token(sub), "registration": REGISTRATION})
    assert r.status_code == 200, r.text
    body = r.json()
    body["headers"] = {"Authorization": f"Bearer {body['access_token']}"}
    if name:
        r2 = await client.patch("/api/v1/me", json={"display_name": name}, headers=body["headers"])
        assert r2.status_code == 200
    return body


async def consent(client: httpx.AsyncClient, user: dict, purpose: str, granted: bool = True) -> None:
    r = await client.put(
        f"/api/v1/me/consents/{purpose}", json={"granted": granted, "policy_version": "test-1"}, headers=user["headers"]
    )
    assert r.status_code == 200, r.text


async def authorize_location(
    client: httpx.AsyncClient, user: dict, granted: bool = True, version: str = "test-location-v1"
) -> dict:
    r = await client.put(
        "/api/v1/me/location-authorization",
        json={"granted": granted, "disclosure_version": version},
        headers=user["headers"],
    )
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def ed_key() -> ed25519.Ed25519PrivateKey:
    return _ed
