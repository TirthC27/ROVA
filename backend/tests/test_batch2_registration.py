"""Batch 2: 18+ eligibility, Terms and Privacy records, unresolved existing accounts, optional access and sign-out.
All dates of birth are synthetic."""

from __future__ import annotations

import io
import logging
import uuid
from datetime import UTC, date, datetime

import pytest
from PIL import Image
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.db import set_clock
from app.domains.auth import router as auth_router
from app.domains.creators.referrals import ReferralOutcome
from app.domains.users import eligibility
from tests import factories as f
from tests.conftest import REGISTRATION, authorize_location, consent, google_token, sign_in
from tests.test_batch1_migrations import db  # noqa: F401  (scratch database fixture)

GOOGLE = "/api/v1/auth/google"
STATUS = "/api/v1/auth/registration"
COLA = (15.0469, 73.9750)
# 12:00 UTC on 15 June 2026 (17:30 the same day in India).
NOON = datetime(2026, 6, 15, 12, tzinfo=UTC)


def at(moment: datetime) -> None:
    set_clock(lambda: moment)


async def register(client, sub: str, token: str | None = None, **changes: object):  # noqa: ANN201
    details = {k: v for k, v in {**REGISTRATION, **changes}.items() if v is not None}
    return await client.post(GOOGLE, json={"id_token": token or google_token(sub), "registration": details})


async def count(session, table: str) -> int:
    return (await f.raw(session, f"select count(*) from {table}"))[0][0]  # noqa: S608


async def assert_nothing_created(session) -> None:
    await session.rollback()
    for table in ("users", "auth_identities", "auth_sessions", "used_id_tokens", "account_eligibility"):
        assert await count(session, table) == 0, table
    assert await count(session, "policy_records") == 0


async def legacy_account(client, session, sub: str) -> dict:
    """An account as it was before this check: no eligibility and no policy records."""
    u = await sign_in(client, sub)
    for table in ("account_eligibility", "policy_records"):
        await f.raw(session, f"delete from {table} where user_id = :u", u=u["user"]["id"])  # noqa: S608
    await session.commit()
    return u


# --- age ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "born,on,years",
    [
        (date(2008, 6, 15), date(2026, 6, 14), 17),
        (date(2008, 6, 15), date(2026, 6, 15), 18),
        (date(2008, 6, 15), date(2026, 6, 16), 18),
        (date(2008, 2, 29), date(2026, 2, 28), 17),
        (date(2008, 2, 29), date(2026, 3, 1), 18),
        (date(2008, 2, 29), date(2028, 2, 28), 19),
        (date(2008, 2, 29), date(2028, 2, 29), 20),
        (date(2008, 12, 31), date(2026, 1, 1), 17),
    ],
)
def test_completed_calendar_years(born, on, years):
    assert eligibility.completed_years(born, on) == years


@pytest.mark.parametrize(
    "born,moment,eligible",
    [
        ("2008-06-15", NOON, True),  # 18th birthday
        ("2008-06-16", NOON, False),  # one day short
        ("2008-06-14", NOON, True),  # one day after
        ("2008-02-29", datetime(2026, 2, 28, 12, tzinfo=UTC), False),
        ("2008-02-29", datetime(2026, 3, 1, 12, tzinfo=UTC), True),
        # The date is India's: the birthday starts at 18:30 UTC the day before.
        ("2008-06-15", datetime(2026, 6, 14, 18, 29, 59, tzinfo=UTC), False),
        ("2008-06-15", datetime(2026, 6, 14, 18, 30, tzinfo=UTC), True),
    ],
)
async def test_eighteenth_birthday_on_the_server_clock(client, session, born, moment, eligible):
    at(moment)
    r = await register(client, "boundary", date_of_birth=born)
    if eligible:
        assert r.status_code == 200, r.text
        assert r.json()["registration_required"] is False
    else:
        assert (r.status_code, r.json()["code"]) == (403, "age_requirement_not_met"), r.text
        await assert_nothing_created(session)


@pytest.mark.parametrize(
    "value,code",
    [
        (None, "date_of_birth_required"),
        ("", "date_of_birth_required"),
        ("2000-02-30", "date_of_birth_invalid"),
        ("2001-02-29", "date_of_birth_invalid"),
        ("2000-13-01", "date_of_birth_invalid"),
        ("0000-01-01", "date_of_birth_invalid"),
        ("15/06/2000", "date_of_birth_invalid"),
        ("20000615", "date_of_birth_invalid"),
        ("2000-6-15", "date_of_birth_invalid"),
        ("2000-06-15T00:00:00Z", "date_of_birth_invalid"),
        (" 2000-06-15", "date_of_birth_invalid"),
        ("1800-01-01", "date_of_birth_invalid"),
        ("2027-01-01", "date_of_birth_in_future"),
        ("2026-06-16", "date_of_birth_in_future"),
    ],
)
async def test_unusable_dates_of_birth(client, session, value, code):
    at(NOON)
    body = {k: v for k, v in REGISTRATION.items() if k != "date_of_birth"}
    if value is not None:
        body["date_of_birth"] = value
    r = await client.post(GOOGLE, json={"id_token": google_token("dob"), "registration": body})
    assert (r.status_code, r.json()["code"]) == (422, code), r.text
    assert r.json()["field_errors"][0]["field"] == "date_of_birth"
    await assert_nothing_created(session)


async def test_client_age_claims_are_ignored(client, session):
    at(NOON)
    r = await register(client, "claims", date_of_birth="2012-01-01", age=30, is_adult=True, age_18_or_over=True)
    assert (r.status_code, r.json()["code"]) == (403, "age_requirement_not_met")
    await assert_nothing_created(session)
    r = await register(client, "claims", date_of_birth=20000101)
    assert (r.status_code, r.json()["code"]) == (422, "validation_failed")
    await assert_nothing_created(session)


async def test_refusal_creates_nothing_and_reaches_no_referral(client, session, monkeypatch):
    calls = []

    async def hook(*args: object, **kwargs: object) -> None:
        calls.append(args)

    monkeypatch.setattr(auth_router, "apply_at_registration", hook)
    token = google_token("young")
    r = await register(client, "young", token, date_of_birth="2015-01-01", referral={"manual_code": "ROVA-SOMEONE"})
    assert (r.status_code, r.json()["code"]) == (403, "age_requirement_not_met")
    assert "2015" not in r.text and "access_token" not in r.text
    await assert_nothing_created(session)
    assert calls == []
    # Nothing was consumed, so the same ID token can be used again.
    assert (await register(client, "young", token)).status_code == 200


async def test_date_of_birth_is_not_stored_logged_or_returned(client, session, caplog):
    caplog.set_level(logging.DEBUG)
    born = "1987-03-23"
    r = await register(client, "private-dob", date_of_birth=born)
    assert r.status_code == 200 and born not in r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    for url in ("/api/v1/me", "/api/v1/me/export", STATUS):
        got = await client.get(url, headers=headers)
        assert got.status_code == 200 and born not in got.text, url
    tables = await f.raw(
        session,
        "select table_schema||'.'||table_name from information_schema.tables "
        "where table_schema in ('public','sensitive') and table_type = 'BASE TABLE' "
        "and table_name <> 'spatial_ref_sys'",
    )
    for (table,) in tables:
        hits = await f.raw(session, f"select count(*) from {table} t where t::text like :v", v=f"%{born}%")  # noqa: S608
        assert hits == [(0,)], table
    assert born not in caplog.text


# --- registration, Terms and Privacy --------------------------------------------------------------------------


async def test_new_account_needs_registration_details(client, session):
    token = google_token("bare")
    r = await client.post(GOOGLE, json={"id_token": token})
    assert (r.status_code, r.json()["code"]) == (422, "registration_required")
    await assert_nothing_created(session)
    r = await register(client, "bare", token)
    assert r.status_code == 200 and r.json()["is_new_user"] is True


@pytest.mark.parametrize(
    "changes,code",
    [
        ({"terms_version": None}, "terms_version_required"),
        ({"terms_version": "test-terms-v0"}, "terms_version_outdated"),
        ({"terms_version": "pending-b13"}, "terms_version_outdated"),
        ({"privacy_version": None}, "privacy_version_required"),
        ({"privacy_version": "test-privacy-v0"}, "privacy_version_outdated"),
    ],
)
async def test_policy_versions_must_be_the_current_ones(client, session, changes, code):
    r = await register(client, "versions", **changes)
    assert (r.status_code, r.json()["code"]) == (422, code), r.text
    await assert_nothing_created(session)


async def test_registration_records_terms_acceptance_and_privacy_presentation(client, session):
    at(NOON)
    r = await register(client, "terms")
    assert r.status_code == 200, r.text
    uid = uuid.UUID(r.json()["user"]["id"])
    rows = await f.raw(
        session,
        "select user_id, document, version, action, recorded_at, flow, mechanism, policy_url "
        "from policy_records order by document desc",
    )
    assert rows == [
        (
            uid,
            "terms",
            "test-terms-v1",
            "accepted",
            NOON,
            "google_sign_up",
            "account_creation_notice",
            "https://example.test/terms",
        ),
        (
            uid,
            "privacy",
            "test-privacy-v1",
            "presented",
            NOON,
            "google_sign_up",
            "account_creation_notice",
            "https://example.test/privacy",
        ),
    ]
    assert await f.raw(session, "select minimum_age, reference_time_zone, confirmed_at from account_eligibility") == [
        (18, "Asia/Kolkata", NOON)
    ]


async def test_registration_grants_no_permission_or_consent(client, session):
    me = (await register(client, "clean")).json()["user"]
    assert not any(c["granted"] for c in me["consents"])
    assert me["location_authorization"]["status"] == "not_granted"
    assert me["location_authorization"]["adult_confirmed"] is False
    assert await count(session, "user_consents") == 0


async def test_returning_users_are_not_asked_again(client, session, monkeypatch):
    assert (await register(client, "again")).status_code == 200
    before = await f.raw(session, "select * from policy_records order by document")
    monkeypatch.setattr(get_settings(), "terms_version", "test-terms-v2")
    await session.rollback()
    for body in ({}, {"registration": {"date_of_birth": "2020-01-01", "terms_version": "nonsense"}}):
        r = await client.post(GOOGLE, json={"id_token": google_token("again"), **body})
        assert r.status_code == 200, r.text
        assert r.json()["is_new_user"] is False and r.json()["registration_required"] is False
        assert r.json()["referral"] is None
    assert await f.raw(session, "select * from policy_records order by document") == before


async def test_referral_hand_off_happens_once_for_a_new_account(client, monkeypatch):
    calls = []

    async def hook(session, user_id, referral, *, request_id):  # noqa: ANN001, ANN202
        calls.append((user_id, referral.manual_code if referral else None, request_id))
        return ReferralOutcome(status="invalid_code") if referral else None

    monkeypatch.setattr(auth_router, "apply_at_registration", hook)
    r = await register(client, "referred", referral={"manual_code": "NOT-A-CODE"})
    assert r.status_code == 200 and r.json()["referral"] == {"status": "invalid_code"}
    assert str(calls[0][0]) == r.json()["user"]["id"] and calls[0][1] == "NOT-A-CODE" and calls[0][2]
    r = await register(client, "referred", referral={"manual_code": "NOT-A-CODE"})
    assert r.status_code == 200 and r.json()["referral"] is None and len(calls) == 1


async def test_sign_up_policies_are_public(client):
    r = await client.get("/api/v1/auth/policies")
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["terms"] == {
        "version": "test-terms-v1",
        "url": "https://example.test/terms",
        "effective_date": "2026-01-01",
    }
    assert b["privacy"]["version"] == "test-privacy-v1"
    assert (b["minimum_age"], b["age_reference_time_zone"]) == (18, "Asia/Kolkata")
    assert b["acceptance_mechanism"] == "account_creation_notice"
    assert b["notice"] == (
        "By creating an account, you agree to ROVA's Terms & Conditions and acknowledge our Privacy Policy."
    )


async def test_unconfigured_policies_block_new_accounts_only(client, session, monkeypatch):
    await sign_in(client, "existing")
    s = get_settings()
    monkeypatch.setattr(s, "terms_version", None)
    assert {"ROVA_TERMS_VERSION"} <= set(s.missing_dependencies()["auth"])
    for r in (await client.get("/api/v1/auth/policies"), await register(client, "newbie")):
        assert (r.status_code, r.json()["code"]) == (503, "registration_policy_not_configured"), r.text
    r = await client.post(GOOGLE, json={"id_token": google_token("newbie")})
    assert r.json()["code"] == "registration_policy_not_configured"
    assert (await client.post(GOOGLE, json={"id_token": google_token("existing")})).status_code == 200
    await session.rollback()
    assert await count(session, "users") == 1


def test_policy_configuration_validation(monkeypatch):
    for name in ("TERMS", "PRIVACY"):
        for field in ("URL", "VERSION", "EFFECTIVE_DATE"):
            monkeypatch.delenv(f"ROVA_{name}_{field}")
    bare = Settings(_env_file=None, mode="live")
    wanted = {f"ROVA_{n}_{x}" for n in ("TERMS", "PRIVACY") for x in ("URL", "VERSION", "EFFECTIVE_DATE")}
    assert wanted <= set(bare.missing_dependencies()["auth"])
    assert Settings(_env_file=None, terms_version="  ", terms_effective_date="").terms_version is None
    for bad in (
        {"terms_version": "pending-b13"},
        {"privacy_version": "PENDING"},
        {"terms_url": "http://example.test/terms"},
        {"mode": "live", "terms_version": "DEMO-TERMS-v1"},
    ):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, **bad)


# --- existing accounts without confirmed eligibility ----------------------------------------------------------


async def test_existing_account_is_unresolved_until_it_completes_registration(client, session):
    u = await legacy_account(client, session, "legacy")
    h = u["headers"]
    r = await client.post(GOOGLE, json={"id_token": google_token("legacy")})
    assert r.status_code == 200 and r.json()["registration_required"] is True
    assert await count(session, "policy_records") == 0  # signing in accepts nothing
    r = await client.get(STATUS, headers=h)
    assert r.json() == {
        "registration_required": True,
        "eligibility_confirmed_at": None,
        "terms_version_accepted": None,
        "terms_accepted_at": None,
    }
    r = await client.patch("/api/v1/me", json={"onboarding_completed": True}, headers=h)
    assert (r.status_code, r.json()["code"]) == (403, "eligibility_required")
    r = await client.post(STATUS, json={**REGISTRATION, "date_of_birth": "2020-01-01"}, headers=h)
    assert (r.status_code, r.json()["code"]) == (403, "age_requirement_not_met")
    await session.rollback()
    assert await count(session, "account_eligibility") == 0 and await count(session, "policy_records") == 0

    r = await client.post(STATUS, json=REGISTRATION, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["registration_required"] is False and r.json()["terms_version_accepted"] == "test-terms-v1"
    again = await client.post(STATUS, json={"date_of_birth": "2020-01-01"}, headers=h)
    assert again.status_code == 200 and again.json() == r.json()
    assert await f.raw(session, "select distinct flow from policy_records") == [("existing_account_completion",)]
    r = await client.patch("/api/v1/me", json={"onboarding_completed": True}, headers=h)
    assert r.status_code == 200 and r.json()["onboarding_completed_at"]


async def test_completion_needs_an_active_signed_in_account(client, session):
    assert (await client.post(STATUS, json=REGISTRATION)).status_code == 401
    u = await legacy_account(client, session, "leaving")
    await f.raw(session, "update users set status = 'pending_deletion' where id = :i", i=u["user"]["id"])
    await session.commit()
    r = await client.post(STATUS, json=REGISTRATION, headers=u["headers"])
    assert (r.status_code, r.json()["code"]) == (403, "account_pending_deletion")


async def test_records_go_with_the_account(client, session):
    u = await sign_in(client, "erase")
    await f.raw(session, "delete from users where id = :i", i=u["user"]["id"])
    await session.commit()
    assert await count(session, "account_eligibility") == 0 and await count(session, "policy_records") == 0


# --- optional access and sign-out -----------------------------------------------------------------------------


async def test_guest_and_signed_in_route_access(client, session):
    d = await f.destination(session, "Cola", *COLA)
    near = {"lat": COLA[0], "lon": COLA[1]}
    for url, params in (
        ("/api/v1/explore", near),
        ("/api/v1/destinations", near),
        (f"/api/v1/destinations/{d}", {}),
        ("/api/v1/search", {"q": "Cola"}),
        ("/api/v1/crowds/conditions", {"destination_id": str(d)}),
        ("/api/v1/crowds/typical-week", {"destination_id": str(d)}),
        ("/api/v1/quiet-nearby", {"destination_id": str(d)}),
        ("/api/v1/local-awareness", near),
        ("/api/v1/auth/policies", {}),
    ):
        r = await client.get(url, params=params)
        assert r.status_code == 200, f"{url}: {r.text}"
    for method, url in (
        ("GET", "/api/v1/me"),
        ("GET", "/api/v1/me/export"),
        ("PATCH", "/api/v1/me/preferences"),
        ("POST", "/api/v1/me/delete"),
        ("GET", "/api/v1/wishlist"),
        ("GET", "/api/v1/footprints"),
        ("POST", "/api/v1/footprints"),
        ("POST", "/api/v1/local-awareness"),
        ("POST", "/api/v1/media"),
        ("GET", "/api/v1/notifications"),
        ("GET", "/api/v1/creators/applications"),
        ("POST", "/api/v1/creators/referrals"),
        ("GET", STATUS),
    ):
        r = await client.request(method, url, json={} if method != "GET" else None)
        assert r.status_code == 401, f"{method} {url}: {r.status_code}"


async def test_sign_out_ends_the_session_and_keeps_private_data_private(client, session, monkeypatch):
    monkeypatch.setattr(get_settings(), "media_auto_approve", True)
    d = await f.destination(session, "Cola", *COLA)
    first = await sign_in(client, "first-owner")
    await consent(client, first, "community_sharing")
    await authorize_location(client, first)
    image = io.BytesIO()
    Image.new("RGB", (96, 96), "blue").save(image, format="JPEG")
    r = await client.post(
        "/api/v1/media",
        headers=first["headers"],
        data={"purpose": "footprint"},
        files={"file": ("p.jpg", image.getvalue(), "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    photo = r.json()["id"]
    r = await client.post(
        "/api/v1/footprints",
        headers=first["headers"],
        json={
            "destination_id": str(d),
            "current_lat": COLA[0],
            "current_lon": COLA[1],
            "accuracy_m": 10,
            "observed_at": datetime.now(UTC).isoformat(),
            "share_with_community": False,
            "photo_upload_id": photo,
        },
    )
    assert r.status_code == 201, r.text
    r = await client.put(
        "/api/v1/devices/push-token", json={"token": "fcm-token-" + "a" * 30}, headers=first["headers"]
    )
    assert r.status_code == 204, r.text
    url = f"/api/v1/media/{photo}"
    assert (await client.get(url, headers=first["headers"])).status_code == 200

    assert (await client.post("/api/v1/auth/logout", headers=first["headers"])).status_code == 204

    for path in (url, "/api/v1/me", "/api/v1/footprints", "/api/v1/explore"):
        r = await client.get(path, params={"lat": COLA[0], "lon": COLA[1]}, headers=first["headers"])
        assert (r.status_code, r.json()["code"]) == (401, "session_revoked"), path
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert (r.status_code, r.json()["code"]) == (401, "session_revoked")
    assert await f.raw(session, "select count(*) from push_tokens where invalidated_at is null") == [(0,)]
    assert (await client.get(url)).status_code == 404
    second = await sign_in(client, "second-owner")
    assert (await client.get(url, headers=second["headers"])).status_code == 404
    assert (await client.get("/api/v1/footprints", headers=second["headers"])).json()["items"] == []
    loc = (await client.get("/api/v1/me/location-authorization", headers=second["headers"])).json()
    assert loc["status"] == "not_granted"


# --- migration 0019 -------------------------------------------------------------------------------------------


async def test_0019_backfills_nothing_and_reverses(db):  # noqa: F811
    db.alembic("upgrade", "0018")
    await db.sql(
        "INSERT INTO users (id, display_name, onboarding_completed_at) VALUES (gen_random_uuid(), 'Synthetic', now())"
    )
    await db.sql(
        "INSERT INTO auth_identities (id, user_id, provider, subject) "
        "SELECT gen_random_uuid(), id, 'google', 'synthetic' FROM users"
    )
    before = await db.sql("SELECT id, display_name, status, onboarding_completed_at FROM users")
    db.alembic("upgrade", "0019")
    assert await db.scalar("SELECT count(*) FROM account_eligibility") == 0
    assert await db.scalar("SELECT count(*) FROM policy_records") == 0
    assert await db.sql("SELECT id, display_name, status, onboarding_completed_at FROM users") == before
    db.alembic("downgrade", "0018")
    assert await db.scalar("SELECT to_regclass('policy_records') IS NULL") is True
    assert await db.scalar("SELECT count(*) FROM auth_identities") == 1
    db.alembic("upgrade", "head")
    db.alembic("check")
