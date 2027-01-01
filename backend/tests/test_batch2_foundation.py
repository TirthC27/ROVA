"""Batch 2 shared pieces: account lifecycle states, the controllable clock and the registration referral hand-off."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select, text

from app.core.db import set_clock, utcnow
from app.core.errors import ApiError
from app.domains.creators.referrals import RegistrationReferral, apply_at_registration
from app.domains.users import lifecycle
from app.domains.users.models import User
from tests.conftest import google_token, sign_in
from tests.test_batch1_migrations import db  # noqa: F401  (scratch database fixture)


async def set_status(session, user_id: str, status: str) -> None:
    await session.execute(text("UPDATE users SET status = :s WHERE id = :i"), {"s": status, "i": user_id})
    await session.commit()


@pytest.mark.parametrize("status", lifecycle.DELETION_STATES)
async def test_deletion_states_have_no_ordinary_access(client, session, status):
    u = await sign_in(client, "leaving")
    await set_status(session, u["user"]["id"], status)

    r = await client.get("/api/v1/me", headers=u["headers"])
    assert (r.status_code, r.json()["code"]) == (403, "account_pending_deletion")
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]})
    assert (r.status_code, r.json()["code"]) == (401, "account_pending_deletion")
    token = google_token("leaving")
    r = await client.post("/api/v1/auth/google", json={"id_token": token})
    assert (r.status_code, r.json()["code"]) == (403, "account_pending_deletion")
    assert await session.scalar(text("SELECT count(*) FROM auth_sessions")) == 1
    # The refused sign-in rolled back, so the same ID token is still usable (for recovery).
    assert await session.scalar(text("SELECT count(*) FROM used_id_tokens")) == 1


async def test_suspended_accounts_behave_as_before(client, session):
    u = await sign_in(client, "suspended")
    await set_status(session, u["user"]["id"], lifecycle.SUSPENDED)

    r = await client.get("/api/v1/me", headers=u["headers"])
    assert (r.status_code, r.json()["code"]) == (403, "account_suspended")
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]})
    assert (r.status_code, r.json()["code"]) == (401, "account_suspended")
    r = await client.post("/api/v1/auth/google", json={"id_token": google_token("suspended")})
    assert r.status_code == 200


async def test_require_active_and_status_predicate(client, session):
    uid = uuid.UUID((await sign_in(client, "state"))["user"]["id"])
    await lifecycle.require_active(session, uid)
    await session.rollback()
    with pytest.raises(ApiError) as missing:
        await lifecycle.require_active(session, uuid.uuid4())
    assert missing.value.status == 404
    await set_status(session, str(uid), lifecycle.PENDING_DELETION)
    with pytest.raises(ApiError) as blocked:
        await lifecycle.require_active(session, uid)
    assert blocked.value.code == "account_pending_deletion"
    ids = select(User.id)
    assert (await session.scalars(ids.where(lifecycle.user_has_status(User.id, lifecycle.ACTIVE)))).all() == []
    assert (await session.scalars(ids.where(lifecycle.user_has_status(User.id, *lifecycle.DELETION_STATES)))).all() == [
        uid
    ]


def test_clock_can_be_controlled():
    frozen = datetime(2030, 1, 1, tzinfo=UTC)
    set_clock(lambda: frozen)
    assert utcnow() == frozen
    set_clock(None)
    assert utcnow() != frozen


async def test_registration_referral_stub_attributes_nothing(session):
    uid = uuid.uuid4()
    assert await apply_at_registration(session, uid, None, request_id=None) is None
    assert await apply_at_registration(session, uid, RegistrationReferral(), request_id=None) is None
    out = await apply_at_registration(session, uid, RegistrationReferral(manual_code="x" * 100), request_id=None)
    assert out is not None and out.status == "unavailable"


async def test_0018_downgrade_never_restores_access_and_upgrades_again(db):  # noqa: F811
    db.alembic("upgrade", "head")
    await db.sql("INSERT INTO users (id, status) VALUES (gen_random_uuid(), 'pending_deletion')")
    await db.sql("INSERT INTO users (id, status) VALUES (gen_random_uuid(), 'active')")
    db.alembic("downgrade", "0017")
    assert [r[0] for r in await db.sql("SELECT status FROM users ORDER BY status")] == ["active", "suspended"]
    db.alembic("upgrade", "head")
    db.alembic("check")
