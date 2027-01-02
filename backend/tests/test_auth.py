from __future__ import annotations

import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.conftest import REGISTRATION, google_token, sign_in
from tests.test_batch2_deletion import finish_deletion

URL = "/api/v1/auth/google"


async def test_google_sign_in_creates_user_and_session(client):
    r = await client.post(
        URL, json={"id_token": google_token("alice"), "device_label": "Pixel", "registration": REGISTRATION}
    )
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["is_new_user"] is True
    assert b["user"]["setup_required"] is True
    assert b["user"]["email"] == "alice@example.test"
    assert b["token_type"] == "Bearer" and b["refresh_token"]
    me = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {b['access_token']}"})
    assert me.status_code == 200 and me.json()["id"] == b["user"]["id"]
    # second sign-in with a fresh token -> same account
    r2 = await client.post(URL, json={"id_token": google_token("alice")})
    assert r2.json()["is_new_user"] is False and r2.json()["user"]["id"] == b["user"]["id"]


@pytest.mark.parametrize(
    "kwargs,code",
    [
        ({"aud": "someone-else.apps.googleusercontent.com"}, "invalid_id_token"),
        ({"iss": "https://evil.example"}, "invalid_id_token"),
        ({"exp_in": -3600}, "id_token_expired"),
        ({"key": rsa.generate_private_key(public_exponent=65537, key_size=2048)}, "invalid_id_token"),
        ({"kid": "unknown-kid"}, "invalid_id_token"),
        ({"drop": ("sub",)}, "invalid_id_token"),
        ({"drop": ("iat",)}, "invalid_id_token"),
    ],
)
async def test_rejects_invalid_google_tokens(client, kwargs, code):
    r = await client.post(URL, json={"id_token": google_token("mallory", **kwargs)})
    assert r.status_code == 401
    assert r.json()["code"] == code
    assert r.json()["request_id"]


async def test_rejects_hs256_alg_confusion(client):
    now = int(time.time())
    forged = jwt.encode(
        {
            "iss": "https://accounts.google.com",
            "aud": "rova-test-client.apps.googleusercontent.com",
            "sub": "x",
            "iat": now,
            "exp": now + 600,
        },
        "secret-" * 6,
        algorithm="HS256",
        headers={"kid": "test-google-kid"},
    )
    r = await client.post(URL, json={"id_token": forged})
    assert r.status_code == 401


async def test_id_token_cannot_be_replayed(client):
    tok = google_token("bob")
    assert (await client.post(URL, json={"id_token": tok, "registration": REGISTRATION})).status_code == 200
    r = await client.post(URL, json={"id_token": tok})
    assert r.status_code == 401 and r.json()["code"] == "id_token_replayed"


async def test_refresh_rotation_and_reuse_detection(client):
    u = await sign_in(client, "carol")
    r1 = await client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]})
    assert r1.status_code == 200
    new = r1.json()
    assert new["refresh_token"] != u["refresh_token"]
    # reuse of the old (rotated) token revokes the whole session
    r2 = await client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]})
    assert r2.status_code == 401 and r2.json()["code"] == "refresh_token_reused"
    r3 = await client.post("/api/v1/auth/refresh", json={"refresh_token": new["refresh_token"]})
    assert r3.status_code == 401 and r3.json()["code"] == "session_revoked"
    me = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {new['access_token']}"})
    assert me.status_code == 401 and me.json()["code"] == "session_revoked"


async def test_logout_revokes_access_and_refresh(client):
    u = await sign_in(client, "dave")
    assert (await client.post("/api/v1/auth/logout", headers=u["headers"])).status_code == 204
    assert (await client.get("/api/v1/me", headers=u["headers"])).json()["code"] == "session_revoked"
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]})
    assert r.status_code == 401


async def test_expired_and_tampered_access_tokens(client):
    u = await sign_in(client, "erin")
    claims = jwt.decode(u["access_token"], options={"verify_signature": False})
    claims["exp"] = int(time.time()) - 10
    expired = jwt.encode(claims, "test-signing-key-" + "x" * 40, algorithm="HS256")
    r = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401 and r.json()["code"] == "token_expired"
    claims["exp"] = int(time.time()) + 600
    tampered = jwt.encode(claims, "wrong-key-" + "q" * 40, algorithm="HS256")
    r = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {tampered}"})
    assert r.status_code == 401 and r.json()["code"] == "invalid_token"
    assert (await client.get("/api/v1/me")).status_code == 401


async def test_no_password_or_registration_routes(client):
    from app.main import app

    paths = app.openapi()["paths"]
    for banned in ("password", "register", "signup", "sign-up", "recover", "forgot"):
        assert not [p for p in paths if banned in p], banned


async def test_profile_preferences_and_setup(client):
    u = await sign_in(client, "fay", name=None)
    h = u["headers"]
    assert (await client.get("/api/v1/me", headers=h)).json()["setup_required"] is True
    r = await client.patch("/api/v1/me", json={"display_name": "  Fay   Q ", "onboarding_completed": True}, headers=h)
    assert r.json()["display_name"] == "Fay Q" and r.json()["setup_required"] is False
    r = await client.patch("/api/v1/me/preferences", json={"travel_theme": "mountain", "appearance": "dark"}, headers=h)
    assert r.status_code == 200 and r.json()["travel_theme"] == "mountain" and r.json()["appearance"] == "dark"
    r = await client.patch("/api/v1/me/preferences", json={"appearance": "neon"}, headers=h)
    assert r.status_code == 422 and r.json()["code"] == "validation_failed" and r.json()["field_errors"]


async def test_account_deletion_removes_personal_data(client, session):
    from tests.factories import raw

    u = await sign_in(client, "gina")
    r = await client.post("/api/v1/me/delete", json={"confirm": "DELETE"}, headers=u["headers"])
    assert r.status_code == 200 and r.json()["deleted"] is True
    assert (await client.get("/api/v1/me", headers=u["headers"])).status_code == 401  # at once
    await finish_deletion()  # the data goes after the recovery period
    assert await raw(session, "select 1 from users where id = :i", i=u["user"]["id"]) == []
    assert await raw(session, "select 1 from auth_identities") == []
    audit = await raw(session, "select action from audit_events where target_id = :i", i=u["user"]["id"])
    assert ("account.deleted",) in audit
    assert (await client.get("/api/v1/me", headers=u["headers"])).status_code == 401
    # the same Google account can sign up again as a brand-new user
    r = await client.post(URL, json={"id_token": google_token("gina"), "registration": REGISTRATION})
    assert r.json()["is_new_user"] is True


async def test_data_export(client):
    u = await sign_in(client, "hal")
    r = await client.get("/api/v1/me/export", headers=u["headers"])
    assert r.status_code == 200
    assert set(r.json()["data"]) >= {"profile", "wishlist", "footprints", "purchases", "points_ledger"}


async def test_authentication_is_one_query_with_roles(client, session):
    """Session state, account status and roles come from one statement per authenticated request."""
    from sqlalchemy import event as sa_event

    from app.core.db import get_engine
    from tests import factories as f

    user = await sign_in(client, "one-query-user")
    await f.make_role(session, user["user"]["id"], "reviewer")
    seen: list[str] = []

    def rec(conn, cursor, statement, *args):  # noqa: ANN001, ANN002
        seen.append(statement)

    sa_event.listen(get_engine().sync_engine, "before_cursor_execute", rec)
    try:
        r = await client.get("/api/v1/internal/admin/creators/applications", headers=user["headers"])
    finally:
        sa_event.remove(get_engine().sync_engine, "before_cursor_execute", rec)
    auth = [q for q in seen if "auth_sessions" in q]
    assert len(auth) == 1 and "user_roles" in auth[0]
    assert not [q for q in seen if q.lstrip().startswith("SELECT user_roles")]
    assert r.status_code == 200, r.text  # the reviewer role came from the same statement
