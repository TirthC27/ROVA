"""Concurrent Google sign-in. Every request has its own database session. The first one is held inside its
transaction until PostgreSQL reports the others waiting on its locks, so each interleaving is the same on every run."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from datetime import timedelta

import pytest
from sqlalchemy import text

from app.core.db import get_sessionmaker, utcnow
from app.domains.auth import service as auth_service
from app.domains.users import deletion, eligibility, location
from tests import factories as f
from tests.conftest import REGISTRATION, google_token, sign_in
from tests.test_batch2_referrals import make_creator

GOOGLE = "/api/v1/auth/google"
RESTORE = "/api/v1/auth/account/restore"
UNDERAGE = {**REGISTRATION, "date_of_birth": "2020-01-01"}


async def until_blocked(count: int) -> None:
    query = text(
        "select count(*) from pg_stat_activity where datname = current_database() and wait_event_type = 'Lock'"
    )
    async with asyncio.timeout(10):
        while True:
            async with get_sessionmaker()() as s:
                if await s.scalar(query) >= count:
                    return
            await asyncio.sleep(0.01)


def hold_first_call(monkeypatch, module: object, name: str) -> tuple[asyncio.Event, asyncio.Event]:
    """Pause the first caller of `module.name` until `release` is set; later callers pass straight through."""
    real = getattr(module, name)
    entered, release = asyncio.Event(), asyncio.Event()

    async def held(*args: object, **kwargs: object) -> object:
        if not entered.is_set():
            entered.set()
            await release.wait()
        return await real(*args, **kwargs)

    monkeypatch.setattr(module, name, held)
    return entered, release


async def race(first: Callable[[], Awaitable], others: list[Callable[[], Awaitable]], held: tuple) -> list:
    entered, release = held
    tasks = [asyncio.create_task(first())]
    try:
        async with asyncio.timeout(10):
            await entered.wait()
        tasks += [asyncio.create_task(other()) for other in others]
        await until_blocked(len(others))
    finally:
        release.set()
    return await asyncio.wait_for(asyncio.gather(*tasks), 20)


def post(client, sub: str, url: str = GOOGLE, token: str | None = None, **body: object):  # noqa: ANN201
    token = token or google_token(sub)
    return lambda: client.post(url, json={"id_token": token, **body})


async def counts(session, *tables: str) -> list[int]:
    await session.rollback()
    return [(await f.raw(session, f"select count(*) from {t}"))[0][0] for t in tables]  # noqa: S608


async def test_concurrent_first_sign_ins_create_one_account(client, session, monkeypatch):
    _, code = await make_creator(session)
    accounts_before = await counts(session, "users", "auth_identities", "account_eligibility", "auth_sessions")
    registration = {**REGISTRATION, "referral": {"manual_code": code}}
    held = hold_first_call(monkeypatch, eligibility, "complete_registration")
    attempt = [post(client, "twin", registration=registration) for _ in range(5)]
    results = await race(attempt[0], attempt[1:], held)

    assert [r.status_code for r in results] == [200] * 5, [r.text for r in results]
    bodies = [r.json() for r in results]
    assert sorted(b["is_new_user"] for b in bodies) == [False, False, False, False, True]
    assert len({b["user"]["id"] for b in bodies}) == 1
    assert not any(b["registration_required"] for b in bodies)
    assert [b["referral"] for b in bodies if b["referral"]] == [{"status": "attributed"}]
    after = await counts(session, "users", "auth_identities", "account_eligibility", "auth_sessions")
    assert [a - b for a, b in zip(after, accounts_before, strict=True)] == [1, 1, 1, 5]
    uid = bodies[0]["user"]["id"]
    assert await f.raw(
        session, "select document, action from policy_records where user_id = :u order by document", u=uid
    ) == [("privacy", "presented"), ("terms", "accepted")]
    assert await f.raw(session, "select referred_user_id from referral_attributions") == [(uuid.UUID(uid),)]
    assert await counts(session, "points_ledger", "creator_reward_eligibility") == [0, 0]


@pytest.mark.parametrize(
    "second,status,code",
    [
        (REGISTRATION, 200, None),
        (UNDERAGE, 403, "age_requirement_not_met"),
        (None, 422, "registration_required"),
    ],
)
async def test_a_refused_first_request_does_not_excuse_the_waiting_one(
    client, session, monkeypatch, second, status, code
):
    held = hold_first_call(monkeypatch, eligibility, "complete_registration")
    refused, waiting = await race(
        post(client, "refused", registration=UNDERAGE), [post(client, "refused", registration=second)], held
    )
    assert (refused.status_code, refused.json()["code"]) == (403, "age_requirement_not_met")
    assert (waiting.status_code, waiting.json().get("code")) == (status, code), waiting.text
    created = int(status == 200)
    tables = ("users", "auth_identities", "account_eligibility", "auth_sessions", "used_id_tokens")
    assert await counts(session, *tables) == [created] * 5
    assert await counts(session, "policy_records") == [2 * created]


async def test_one_id_token_sent_twice_at_once_is_accepted_once(client, session, monkeypatch):
    held = hold_first_call(monkeypatch, eligibility, "complete_registration")
    attempt = post(client, "replay", token=google_token("replay"), registration=REGISTRATION)
    first, second = await race(attempt, [attempt], held)
    assert first.status_code == 200, first.text
    assert (second.status_code, second.json()["code"]) == (401, "id_token_replayed")
    assert await counts(session, "users", "auth_sessions") == [1, 1]


async def leaving_account(client, session, sub: str, requested_days_ago: int) -> str:
    uid = (await sign_in(client, sub))["user"]["id"]
    await deletion.request_deletion(
        session, uuid.UUID(uid), None, requested_at=utcnow() - timedelta(days=requested_days_ago)
    )
    await session.commit()
    return uid


async def test_sign_in_during_restoration_waits_for_it(client, session, monkeypatch):
    uid = await leaving_account(client, session, "restoring", 1)
    r = await post(client, "restoring", registration=REGISTRATION)()
    assert (r.status_code, r.json()["code"]) == (403, "account_pending_deletion")

    held = hold_first_call(monkeypatch, auth_service, "create_session")
    restore, signed_in = await race(
        post(client, "restoring", url=RESTORE, confirm="RESTORE"), [post(client, "restoring")], held
    )
    assert restore.status_code == 200 and restore.json()["restored"] is True, restore.text
    assert signed_in.status_code == 200, signed_in.text
    assert signed_in.json()["user"]["id"] == uid and signed_in.json()["is_new_user"] is False
    assert await counts(session, "users", "auth_identities") == [1, 1]


async def test_sign_in_during_permanent_cleanup_waits_for_it(client, session, monkeypatch):
    old = await leaving_account(client, session, "erasing", 31)
    held = hold_first_call(monkeypatch, location, "purge_presence")

    async def cleanup() -> tuple[int, int]:
        async with get_sessionmaker()() as s:
            return await deletion.cleanup_due(s)

    cleaned, signed_in = await race(cleanup, [post(client, "erasing", registration=REGISTRATION)], held)
    assert cleaned == (1, 0)
    # The old account is gone, so this is an ordinary new registration with none of its records.
    assert signed_in.status_code == 200, signed_in.text
    assert signed_in.json()["is_new_user"] is True and signed_in.json()["user"]["id"] != old
    assert await counts(session, "users", "auth_identities", "account_eligibility") == [1, 1, 1]
