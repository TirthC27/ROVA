"""Referral attribution and lifecycle (Batch 2, FINDING-2002): manual and install codes, the registration hand-off,
integrity under retries, concurrency and account lifecycle states, and migration 0021."""

from __future__ import annotations

import asyncio
import re
import uuid

import pytest
from sqlalchemy import text

from app.core.db import get_sessionmaker
from app.domains.creators import service
from app.domains.creators.referrals import RegistrationReferral, apply_at_registration
from app.domains.users import lifecycle
from tests import factories as f
from tests.conftest import sign_in
from tests.test_batch1_migrations import db  # noqa: F401  (scratch database fixture)

REFERRALS = "/api/v1/creators/referrals"


async def make_creator(session, code: str | None = None) -> tuple[uuid.UUID, str]:
    """An approved creator, directly in the database. Returns (user id, code)."""
    uid, application = uuid.uuid4(), uuid.uuid4()
    code = code or service.new_referral_code()
    await f.raw(session, "insert into users (id) values (:u)", u=uid)
    await f.raw(
        session,
        "insert into creator_applications (id, user_id, full_name, contact_email, instagram_handle, audience_range,"
        " terms_version, status) values (:a, :u, 'C', 'c@example.test', 'h', 'under_1k', 't', 'approved')",
        a=application,
        u=uid,
    )
    await f.raw(
        session,
        "insert into creators (id, user_id, application_id, referral_code) values (gen_random_uuid(), :u, :a, :c)",
        u=uid,
        a=application,
        c=code,
    )
    await session.commit()
    return uid, code


async def new_user(session) -> uuid.UUID:
    uid = uuid.uuid4()
    await f.raw(session, "insert into users (id) values (:u)", u=uid)
    await session.commit()
    return uid


async def set_status(session, user_id, status: str) -> None:
    await f.raw(session, "update users set status = :st where id = :u", st=status, u=user_id)
    await session.commit()


async def attributions(session) -> list[tuple]:
    rows = await f.raw(
        session,
        "select c.referral_code, a.source, a.status from referral_attributions a"
        " join creators c on c.id = a.creator_id",
    )
    await session.rollback()
    return [tuple(r) for r in rows]


async def register(session, user_id, **codes) -> str | None:
    out = await apply_at_registration(session, user_id, RegistrationReferral(**codes), request_id="r")
    await session.commit()
    return out.status if out else None


# --- Registration hand-off -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("codes", "source"),
    [
        ({"manual_code": "  rova-abc234 "}, "manual"),
        ({"install_code": "ROVA-ABC234"}, "install"),
        ({"manual_code": "rova-abc234", "install_code": "ROVA-ABC234"}, "install"),
        ({"manual_code": "ROVA-ABC234", "install_code": "utm_source=google-play&utm_medium=organic"}, "manual"),
    ],
)
async def test_registration_attributes_valid_code(session, codes, source):
    await make_creator(session, "ROVA-ABC234")
    assert await register(session, await new_user(session), **codes) == "attributed"
    assert await attributions(session) == [("ROVA-ABC234", source, "joined")]


@pytest.mark.parametrize(
    "codes", [{}, {"manual_code": "  "}, {"install_code": ""}, {"manual_code": None, "selected": "manual"}]
)
async def test_registration_without_a_code_reports_nothing(session, codes):
    assert await register(session, await new_user(session), **codes) is None
    assert await attributions(session) == []


@pytest.mark.parametrize("code", ["ROVA-NOPE00", "x" * 512, "no", "ROVA'; drop table users;--"])
async def test_registration_survives_an_invalid_code(session, code):
    uid = await new_user(session)
    out = await apply_at_registration(session, uid, RegistrationReferral(manual_code=code), request_id=None)
    assert out is not None and out.status == "invalid_code"
    await f.raw(session, "update users set display_name = 'Registered' where id = :u", u=uid)
    await session.commit()  # the caller's transaction is still usable
    assert await attributions(session) == []


async def test_conflicting_codes_wait_for_the_users_choice(client, session):
    await make_creator(session, "ROVA-TYPED2")
    await make_creator(session, "ROVA-LINK22")
    codes = {"manual_code": "ROVA-TYPED2", "install_code": "ROVA-LINK22"}
    u = await sign_in(client, "chooser")
    uid = uuid.UUID(u["user"]["id"])
    assert await register(session, uid, **codes) == "conflict"
    assert await attributions(session) == []
    r = await client.post(REFERRALS, json={"code": "ROVA-LINK22", "source": "install"}, headers=u["headers"])
    assert r.status_code == 201, r.text
    assert await attributions(session) == [("ROVA-LINK22", "install", "joined")]
    assert await register(session, await new_user(session), **codes, selected="manual") == "attributed"
    assert ("ROVA-TYPED2", "manual", "joined") in await attributions(session)


async def test_confirmed_referral_is_never_replaced(client, session):
    await make_creator(session, "ROVA-FIRST2")
    await make_creator(session, "ROVA-SECND2")
    u = await sign_in(client, "loyal")
    assert (await client.post(REFERRALS, json={"code": "rova-first2"}, headers=u["headers"])).status_code == 201
    # A lost response, a repeated install, a later login or a different code all answer the same.
    again = await sign_in(client, "loyal")
    for code in ("ROVA-FIRST2", "ROVA-SECND2", "ROVA-NOPE00"):
        r = await client.post(REFERRALS, json={"code": code, "source": "install"}, headers=again["headers"])
        assert (r.status_code, r.json()["code"]) == (409, "referral_already_applied")
    assert await register(session, uuid.UUID(u["user"]["id"]), install_code="ROVA-SECND2") == "already_attributed"
    assert await attributions(session) == [("ROVA-FIRST2", "manual", "joined")]


async def test_registration_reports_self_referral_and_ineligibility(session):
    creator, code = await make_creator(session)
    other, other_code = await make_creator(session)
    assert await register(session, creator, manual_code=code) == "self_referral"
    assert await register(session, creator, manual_code=other_code) == "not_eligible"
    late = await new_user(session)
    await f.raw(session, "update users set created_at = now() - interval '15 days' where id = :u", u=late)
    assert await register(session, late, manual_code=code) == "not_eligible"
    deleting = await new_user(session)
    await set_status(session, deleting, lifecycle.PENDING_DELETION)
    assert await register(session, deleting, manual_code=code) == "not_eligible"
    assert await attributions(session) == []


@pytest.mark.parametrize("status", [lifecycle.SUSPENDED, *lifecycle.DELETION_STATES])
async def test_code_of_an_unavailable_referrer_is_invalid(client, session, status):
    creator, code = await make_creator(session)
    await set_status(session, creator, status)
    assert await register(session, await new_user(session), install_code=code) == "invalid_code"
    u = await sign_in(client, "fan")
    r = await client.post(REFERRALS, json={"code": code}, headers=u["headers"])
    assert (r.status_code, r.json()["code"]) == (404, "invalid_referral_code")  # their status is not disclosed
    await set_status(session, creator, lifecycle.ACTIVE)  # recovered
    assert (await client.post(REFERRALS, json={"code": code}, headers=u["headers"])).status_code == 201


@pytest.mark.parametrize("how", ["update creators set status = 'revoked'", "delete from users"])
async def test_disabled_and_deleted_referrers(session, how):
    creator, code = await make_creator(session)
    await f.raw(session, how + (" where user_id = :u" if "creators" in how else " where id = :u"), u=creator)
    await session.commit()
    assert await register(session, await new_user(session), manual_code=code) == "invalid_code"


async def test_submission_during_pending_deletion(client, session):
    _, code = await make_creator(session)
    u = await sign_in(client, "leaver")
    await set_status(session, u["user"]["id"], lifecycle.PENDING_DELETION)
    r = await client.post(REFERRALS, json={"code": code}, headers=u["headers"])
    assert (r.status_code, r.json()["code"]) == (403, "account_pending_deletion")
    assert await attributions(session) == []


async def test_attribution_waits_for_a_concurrent_deletion_request(session):
    creator, code = await make_creator(session)
    fan = await new_user(session)

    async def attribute():
        async with get_sessionmaker()() as s:
            return await register(s, fan, manual_code=code)

    async with get_sessionmaker()() as deletion:
        await deletion.execute(text("update users set status = 'pending_deletion' where id = :u"), {"u": creator})
        task = asyncio.create_task(attribute())
        await asyncio.sleep(0.3)
        assert not task.done()
        await deletion.commit()
    assert await task == "invalid_code"


# --- Concurrency -------------------------------------------------------------------------------


async def test_concurrent_duplicate_submissions_attribute_once(client, session):
    codes = [(await make_creator(session))[1] for _ in range(2)]
    u = await sign_in(client, "double-tap")
    results = await asyncio.gather(
        *(client.post(REFERRALS, json={"code": codes[i % 2]}, headers=u["headers"]) for i in range(5))
    )
    assert sorted(r.status_code for r in results) == [201, 409, 409, 409, 409], [r.text for r in results]
    assert len(await attributions(session)) == 1


async def test_concurrent_registration_retries_attribute_once(session):
    _, code = await make_creator(session)
    fan = await new_user(session)

    async def attempt():
        async with get_sessionmaker()() as s:
            return await register(s, fan, install_code=code)

    results = await asyncio.gather(*(attempt() for _ in range(6)))
    assert sorted(results) == ["already_attributed"] * 5 + ["attributed"]
    assert len(await attributions(session)) == 1


# --- Codes and links ---------------------------------------------------------------------------


def test_new_codes_are_url_safe_readable_and_random():
    codes = {service.new_referral_code() for _ in range(500)}
    assert len(codes) == 500
    assert all(re.fullmatch(r"ROVA-[2-9A-HJKMNP-Z]{6}", c) and service.REFERRAL_CODE.fullmatch(c) for c in codes)


async def test_approval_redraws_a_taken_code(session, monkeypatch):
    _, taken = await make_creator(session)
    draws = iter([taken, "ROVA-FRESH2"])
    monkeypatch.setattr(service, "new_referral_code", lambda: next(draws))
    uid = await new_user(session)
    app_id = uuid.uuid4()
    await f.raw(
        session,
        "insert into creator_applications (id, user_id, full_name, contact_email, instagram_handle, audience_range,"
        " terms_version) values (:a, :u, 'Priya Sharma', 'p@example.test', 'h', 'under_1k', 't')",
        a=app_id,
        u=uid,
    )
    creator = await service.approve(session, app_id, await new_user_uncommitted(session), None, None)
    assert creator.referral_code == "ROVA-FRESH2"
    await session.commit()


async def new_user_uncommitted(session) -> uuid.UUID:
    uid = uuid.uuid4()
    await f.raw(session, "insert into users (id) values (:u)", u=uid)
    return uid


async def test_existing_name_codes_keep_working_and_stats_carry_the_link(client, session):
    u = await sign_in(client, "veteran")
    _, code = await make_creator(session, "ROVA-PRIYA")
    await f.raw(session, "update creators set user_id = :u where referral_code = :c", u=u["user"]["id"], c=code)
    await session.commit()
    assert await register(session, await new_user(session), manual_code="rova-priya") == "attributed"
    stats = (await client.get(REFERRALS, headers=u["headers"])).json()
    assert stats["referral_code"] == "ROVA-PRIYA"
    assert stats["referral_link"] == "https://its-rova.app/r/ROVA-PRIYA"
    assert stats["joined"] == 1


# --- Rewards -----------------------------------------------------------------------------------


async def _paid_purchase(session, user_id) -> object:
    from app.domains.billing.models import Purchase

    pid = (
        await f.raw(
            session,
            "insert into purchases (id, user_id, provider, purchase_token, plan_id, product_id, kind, state, is_paid)"
            " select gen_random_uuid(), :u, 'google_play', :t, id, 'p', 'subscription', 'active', true"
            " from plans where code = 'plus_monthly_in' returning id",
            u=user_id,
            t=f"tok-{uuid.uuid4().hex}",
        )
    )[0][0]
    await session.commit()
    return await session.get(Purchase, pid)


async def _points(session) -> list[int]:
    rows = await f.raw(session, "select delta from points_ledger order by id")
    await session.rollback()
    return [r[0] for r in rows]


@pytest.mark.parametrize("who", ["referrer", "referred"])
async def test_no_reward_while_deletion_pending_and_exactly_one_after_recovery(session, who):
    creator, code = await make_creator(session)
    fan = await new_user(session)
    assert await register(session, fan, manual_code=code) == "attributed"
    purchase = await _paid_purchase(session, fan)
    purchase_id, purchase_type = purchase.id, type(purchase)
    account = creator if who == "referrer" else fan
    await set_status(session, account, lifecycle.PENDING_DELETION)
    await service.on_purchase_paid(session, purchase)
    await session.commit()
    assert await _points(session) == [] and (await attributions(session))[0][2] == "joined"

    await set_status(session, account, lifecycle.ACTIVE)
    purchase = await session.get(purchase_type, purchase_id, populate_existing=True)
    for _ in range(2):  # provider retries
        await service.on_purchase_paid(session, purchase)
        await session.commit()
    assert await _points(session) == [10]
    assert await register(session, fan, manual_code=code) == "already_attributed"


async def test_concurrent_conversion_awards_once(session):
    _, code = await make_creator(session)
    fan = await new_user(session)
    await register(session, fan, manual_code=code)
    purchase = await _paid_purchase(session, fan)

    async def convert():
        async with get_sessionmaker()() as s:
            await service.on_purchase_paid(s, await s.get(type(purchase), purchase.id))
            await s.commit()

    await asyncio.gather(*(convert() for _ in range(4)))
    assert await _points(session) == [10]


async def test_no_trip_eligibility_for_a_creator_pending_deletion(session, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "creator_trip_threshold", 0)
    creator, _ = await make_creator(session)
    await set_status(session, creator, lifecycle.PENDING_DELETION)
    assert await service.evaluate_rewards(session) == 0


# --- Migration 0021 ----------------------------------------------------------------------------


async def test_0021_keeps_existing_attributions_and_round_trips(db):  # noqa: F811
    db.alembic("upgrade", "0020")
    await db.sql("INSERT INTO users (id) VALUES (:a), (:b)", params={"a": uuid.UUID(int=1), "b": uuid.UUID(int=2)})
    await db.sql(
        "INSERT INTO creator_applications (id, user_id, full_name, contact_email, instagram_handle, audience_range,"
        " terms_version) VALUES (:x, :a, 'C', 'c@example.test', 'h', 'under_1k', 't')",
        params={"x": uuid.UUID(int=3), "a": uuid.UUID(int=1)},
    )
    await db.sql(
        "INSERT INTO creators (id, user_id, application_id, referral_code) VALUES (:c, :a, :x, 'ROVA-PRIYA')",
        params={"c": uuid.UUID(int=4), "a": uuid.UUID(int=1), "x": uuid.UUID(int=3)},
    )
    await db.sql(
        "INSERT INTO referral_attributions (id, creator_id, referred_user_id) VALUES (gen_random_uuid(), :c, :b)",
        params={"c": uuid.UUID(int=4), "b": uuid.UUID(int=2)},
    )
    db.alembic("upgrade", "head")
    assert await db.scalar("SELECT source FROM referral_attributions") is None
    db.alembic("downgrade", "0020")
    db.alembic("upgrade", "head")
    db.alembic("check")
    assert await db.scalar("SELECT count(*) FROM referral_attributions") == 1
