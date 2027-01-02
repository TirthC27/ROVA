"""Batch 1, FINDING-7004: the consent-generation boundary, one test per regression scenario of the task spec.

Every scenario runs through POST /crowds/presence and PUT /me/location-authorization against PostgreSQL.
"""

from __future__ import annotations

import asyncio
import uuid

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.domains.crowds import presence
from app.domains.crowds.schemas import PresenceEventIn
from app.domains.users import location
from tests import factories as f
from tests.conftest import sign_in
from tests.test_batch2_deletion import finish_deletion
from tests.test_geofences import venue
from tests.test_presence import (
    AUTH,
    URL,
    _hold_commit,
    _wait_for_blocked_lock,
    adult,
    clock,  # noqa: F401 - fixture
    counts,
    event,
    post,
    put_auth,
    rows,
    version_of,
    withdraw_and_grant,
)


async def place(session) -> tuple[uuid.UUID, str]:
    d = await venue(session)
    return d, await version_of(session, d)


async def generation_of(client, user: dict) -> int:
    """The value the account reads, which must agree between the two places that return it."""
    auth = await client.get(AUTH, headers=user["headers"])
    me = await client.get("/api/v1/me", headers=user["headers"])
    assert auth.status_code == me.status_code == 200, (auth.text, me.text)
    assert me.json()["location_authorization"]["consent_generation"] == auth.json()["consent_generation"]
    return auth.json()["consent_generation"]


async def refused(client, user: dict, body: dict, code: str) -> None:
    r = await client.post(URL, json=body, headers=user["headers"])
    assert (r.status_code, r.json()["code"]) == (403, code), r.text


async def test_01_initial_grant_and_valid_event(client, session, clock):  # noqa: F811
    d, version = await place(session)
    u = await adult(client, "c7004-grant")
    generation = await generation_of(client, u)
    assert generation == 1
    out = await post(client, u, event(d, version, clock.window(), consent_generation=generation))
    assert (out["status"], out["consent_generation"]) == ("accepted", 1)
    assert await counts(session) == (1, 1)


async def test_02_withdrawal_then_old_queued_event(client, session, clock):  # noqa: F811
    d, version = await place(session)
    u = await adult(client, "c7004-withdraw")
    queued = event(d, version, clock.window(), consent_generation=1)
    assert (await put_auth(client, u, granted=False))["consent_generation"] == 2
    await refused(client, u, queued, "location_authorization_required")
    assert await counts(session) == (0, 0)


async def test_03_withdrawal_regrant_and_new_event(client, session, clock):  # noqa: F811
    d, version = await place(session)
    u = await adult(client, "c7004-regrant")
    queued = event(d, version, clock.window(), consent_generation=1)
    assert await withdraw_and_grant(client, u) == 2
    assert await generation_of(client, u) == 2
    out = await post(client, u, queued)
    # The response tells the client which generation to stamp next; the stale id is not consumed.
    assert (out["status"], out["consent_generation"], out["expires_at"]) == ("stale", 2, None)
    assert await counts(session) == (0, 0)
    out = await post(client, u, {**queued, "consent_generation": 2, "event_id": str(uuid.uuid4())})
    assert (out["status"], out["consent_generation"]) == ("accepted", 2)
    assert await counts(session) == (1, 1)


async def test_04_mixed_old_and_current_events_out_of_order(client, session, clock):  # noqa: F811
    d, version = await place(session)
    other = await venue(session, "Other", lat=12.98)
    other_version = await version_of(session, other)
    u = await adult(client, "c7004-mixed")
    old = event(d, version, clock.window(), consent_generation=1)
    assert await withdraw_and_grant(client, u) == 2
    clock.advance(900)

    assert (await post(client, u, event(d, version, clock.window(), consent_generation=2)))["status"] == "accepted"
    accepted = await rows(session)
    # Delivered after the current one: an old-generation event, a generation the server never issued, and older
    # current-generation events. None may change the record.
    for body, expected in (
        (old, "stale"),
        ({**event(d, version, clock.window(), consent_generation=3)}, "stale"),
        (event(other, other_version, clock.window(600), consent_generation=1), "stale"),
        (event(other, other_version, clock.window(600), consent_generation=2), "superseded"),
        (event(d, version, clock.window(600), consent_generation=2), "too_soon"),
    ):
        assert (await post(client, u, body))["status"] == expected, body
        assert await rows(session) == accepted


async def test_05_missing_generation_is_never_filled_in(client, session, clock):  # noqa: F811
    d, version = await place(session)
    never_withdrew, withdrew = await adult(client, "c7004-legacy-a"), await adult(client, "c7004-legacy-b")
    # A client that predates the field keeps working until the account's first withdrawal.
    assert (await post(client, never_withdrew, event(d, version, clock.window())))["status"] == "accepted"
    assert await withdraw_and_grant(client, withdrew) == 2
    for body in (event(d, version, clock.window()), event(d, version, clock.window(), consent_generation=None)):
        out = await post(client, withdrew, body)
        assert (out["status"], out["consent_generation"]) == ("stale", 2)
    assert await counts(session) == (1, 1)  # only the other account's
    r = await client.post(
        URL, json=event(d, version, clock.window(), consent_generation=0), headers=withdrew["headers"]
    )
    assert r.status_code == 422 and r.json()["code"] == "validation_failed"


async def test_06_repeated_withdrawal_moves_the_generation_once(client, session, clock):  # noqa: F811
    d, version = await place(session)
    u = await adult(client, "c7004-repeat")
    first = await put_auth(client, u, granted=False)
    again = await put_auth(client, u, granted=False)
    assert first["consent_generation"] == 2 and again == first
    assert (await put_auth(client, u, granted=True, age_18_or_over=True))["consent_generation"] == 2
    assert (await put_auth(client, u, granted=True))["consent_generation"] == 2
    assert (await post(client, u, event(d, version, clock.window(), consent_generation=2)))["status"] == "accepted"


async def test_07_duplicate_delivery_records_one_observation(client, session, clock):  # noqa: F811
    d, version = await place(session)
    u = await adult(client, "c7004-dup")
    assert await withdraw_and_grant(client, u) == 2
    body = event(d, version, clock.window(), consent_generation=2)
    assert (await post(client, u, body))["status"] == "accepted"
    recorded = await rows(session)
    for _ in range(3):
        assert (await post(client, u, body))["status"] == "duplicate"
    clock.advance(1800)  # past the heartbeat interval: a replay still cannot refresh the record
    assert (await post(client, u, body))["status"] == "duplicate"
    assert await rows(session) == recorded and await counts(session) == (1, 1)


async def test_08_event_waiting_on_a_withdrawal_and_regrant_is_stale(client, session, clock):  # noqa: F811
    """Two real connections. The event is submitted while the withdrawal and new grant are written but not yet
    committed: it must wait, then be judged against the new generation, not the one visible when it arrived."""
    d, version = await place(session)
    u = await adult(client, "c7004-race")
    user_id = uuid.UUID(u["user"]["id"])
    queued = PresenceEventIn(**event(d, version, clock.window(), consent_generation=1))
    disclosure = get_settings().location_disclosure_version
    async with get_sessionmaker()() as changing, get_sessionmaker()() as ingesting:
        reached, release = _hold_commit(changing)

        async def withdraw_then_grant() -> None:
            await location.set_authorization(changing, user_id, False, disclosure, None)
            await location.set_authorization(changing, user_id, True, disclosure, None, True)
            await changing.commit()

        change = asyncio.create_task(withdraw_then_grant())
        await asyncio.wait_for(reached.wait(), 10)
        submit = asyncio.create_task(presence.ingest(ingesting, user_id, queued))
        await _wait_for_blocked_lock()
        assert not submit.done()
        release.set()
        await asyncio.wait_for(change, 10)
        out = await asyncio.wait_for(submit, 10)
    assert (out.status, out.consent_generation) == ("stale", 2)
    assert await counts(session) == (0, 0)


async def test_09_account_change_keeps_generations_apart(client, session, clock):  # noqa: F811
    d, version = await place(session)
    a, b = await adult(client, "c7004-acct-a"), await adult(client, "c7004-acct-b")
    assert await withdraw_and_grant(client, a) == 2
    assert await generation_of(client, a) == 2
    assert await generation_of(client, b) == 1
    # A's queued event sent with B's token after the switch: not B's generation, so it does not count.
    queued_by_a = event(d, version, clock.window(), consent_generation=2)
    out = await post(client, b, queued_by_a)
    assert (out["status"], out["consent_generation"]) == ("stale", 1)
    assert await counts(session) == (0, 0)
    assert (await post(client, a, queued_by_a))["status"] == "accepted"

    # Delete and sign in again with the same Google identity: a new account, and the old token is dead.
    assert (await client.post("/api/v1/me/delete", json={"confirm": "DELETE"}, headers=a["headers"])).status_code == 200
    assert (await client.post(URL, json=queued_by_a, headers=a["headers"])).status_code == 401
    await finish_deletion()  # the same identity is a new account only after permanent deletion
    again = await sign_in(client, "c7004-acct-a")
    assert again["user"]["id"] != a["user"]["id"]
    await refused(client, again, queued_by_a, "location_authorization_required")
    await put_auth(client, again, granted=True, age_18_or_over=True)
    assert (await post(client, again, queued_by_a))["status"] == "stale"
    assert await counts(session) == (0, 0)


async def test_10_expired_or_revoked_consent_authorises_nothing(client, session, clock, monkeypatch):  # noqa: F811
    d, version = await place(session)
    never = await sign_in(client, "c7004-never")
    await refused(client, never, event(d, version, clock.window()), "location_authorization_required")

    u = await adult(client, "c7004-expired")
    body = event(d, version, clock.window(), consent_generation=1)
    # Older than the queue expiry: stale even under the current generation.
    out = await post(client, u, {**body, "observation_window": clock.window(2700)})
    assert out["status"] == "stale"

    monkeypatch.setattr(get_settings(), "location_disclosure_version", "test-location-v2")
    await refused(client, u, body, "location_authorization_required")  # granted under the old disclosure
    monkeypatch.setattr(get_settings(), "location_disclosure_version", "test-location-v1")

    assert (await put_auth(client, u, granted=True, age_18_or_over=False))["consent_generation"] == 2
    await refused(client, u, body, "age_confirmation_required")
    assert (await put_auth(client, u, granted=False))["consent_generation"] == 3
    await refused(client, u, body, "location_authorization_required")
    assert await counts(session) == (0, 0)
    assert await f.raw(session, "select count(*) from sensitive.venue_presence") == [(0,)]
