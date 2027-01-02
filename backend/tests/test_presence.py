"""Venue presence: ingestion, deduplication, expiry, aggregation, consent/deletion and lock ordering."""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.core.errors import ApiError
from app.domains.crowds import presence
from app.domains.crowds.schemas import PresenceEventIn
from app.domains.users import location, service
from tests import factories as f
from tests.conftest import authorize_location, sign_in
from tests.test_geofences import LAT, LON, venue

URL = "/api/v1/crowds/presence"
AUTH = "/api/v1/me/location-authorization"


class Clock:
    def __init__(self) -> None:
        t = datetime.now(UTC)
        self.now = t.replace(minute=t.minute - t.minute % 5, second=30, microsecond=0)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: int) -> None:
        self.now += timedelta(seconds=seconds)

    def window(self, ago: int = 0) -> str:
        return datetime.fromtimestamp((int(self.now.timestamp()) - ago) // 300 * 300, UTC).isoformat()


@pytest.fixture
def clock(monkeypatch) -> Clock:
    c = Clock()
    monkeypatch.setattr(presence, "utcnow", c)
    return c


async def adult(client, sub: str) -> dict:
    u = await sign_in(client, sub)
    r = await client.put(
        AUTH,
        json={"granted": True, "disclosure_version": "test-location-v1", "age_18_or_over": True},
        headers=u["headers"],
    )
    assert r.status_code == 200 and r.json()["adult_confirmed"] is True, r.text
    return u


async def version_of(session, venue_id: uuid.UUID) -> str:
    [(v,)] = await f.raw(
        session, "select left(md5(ST_AsBinary(boundary)), 16) from destinations where id = :id", id=venue_id
    )
    return v


def event(venue_id: uuid.UUID, version: str, window: str, **over) -> dict:
    return {
        "venue_id": str(venue_id),
        "event_id": str(uuid.uuid4()),
        "boundary_version": version,
        "event_type": "confirmed_presence",
        "observation_window": window,
        "accuracy_band": "high",
        **over,
    }


async def post(client, user: dict, body: dict) -> dict:
    r = await client.post(URL, json=body, headers=user["headers"])
    assert r.status_code == 200, r.text
    return r.json()


async def rows(session) -> list:
    await session.rollback()
    return await f.raw(
        session, "select destination_id, confirmed_at, expires_at from sensitive.venue_presence order by confirmed_at"
    )


async def counts(session) -> tuple[int, int]:
    await session.rollback()
    [row] = await f.raw(
        session,
        "select (select count(*) from sensitive.venue_presence), (select count(*) from sensitive.presence_events)",
    )
    return tuple(row)


async def test_requires_authentication_authorization_and_adult_declaration(client, session, clock, monkeypatch):
    d = await venue(session)
    body = event(d, await version_of(session, d), clock.window())
    assert (await client.post(URL, json=body)).status_code == 401
    u = await sign_in(client, "p-auth")
    r = await client.post(URL, json=body, headers=u["headers"])
    assert r.status_code == 403 and r.json()["code"] == "location_authorization_required"
    await authorize_location(client, u)  # no age declaration
    r = await client.post(URL, json=body, headers=u["headers"])
    assert r.status_code == 403 and r.json()["code"] == "age_confirmation_required"
    assert await counts(session) == (0, 0)

    async def put(**kw) -> bool:
        payload = {"granted": True, "disclosure_version": "test-location-v1", **kw}
        r = await client.put(AUTH, json=payload, headers=u["headers"])
        assert r.status_code == 200, r.text
        return r.json()["adult_confirmed"]

    assert await put(age_18_or_over=True) is True
    assert await put() is True  # omitted: kept under the same disclosure
    assert (await post(client, u, body))["status"] == "accepted"
    assert await put(age_18_or_over=False) is False
    assert await counts(session) == (0, 0)
    assert await put(age_18_or_over=True) is True
    assert await put(granted=False) is False
    assert await put() is False  # cleared by the withdrawal
    assert await put(age_18_or_over=True) is True
    monkeypatch.setattr(get_settings(), "location_disclosure_version", "test-location-v2")
    r = await client.post(URL, json=body, headers=u["headers"])
    assert r.status_code == 403 and r.json()["code"] == "location_authorization_required"
    assert await put(disclosure_version="test-location-v2") is False  # a new disclosure needs a new declaration


async def test_validation_errors_store_nothing_and_leave_the_event_id_usable(client, session, clock, monkeypatch):
    d = await venue(session)
    version = await version_of(session, d)
    point = await venue(session, "Point", boundary_type="none")
    u = await adult(client, "p-val")
    good = event(d, version, clock.window())

    cases = [
        ({**good, "lat": LAT, "lon": LON}, 422, "validation_failed"),
        ({**good, "device_id": "x"}, 422, "validation_failed"),
        ({**good, "accuracy_band": "low"}, 422, "validation_failed"),
        ({**good, "observation_window": clock.window(-600)}, 422, "observation_time_invalid"),
        ({**good, "observation_window": (clock.now - timedelta(seconds=30, minutes=1)).isoformat()}, 422,
         "observation_time_invalid"),
        ({**good, "observation_window": clock.window().replace("+00:00", "")}, 422, "observation_time_invalid"),
        ({**good, "venue_id": str(uuid.uuid4())}, 404, "not_found"),
        ({**good, "venue_id": str(point)}, 422, "venue_not_eligible"),
        ({**good, "boundary_version": "0" * 16}, 409, "boundary_version_mismatch"),
    ]  # fmt: skip
    for body, status, code in cases:
        r = await client.post(URL, json=body, headers=u["headers"])
        assert (r.status_code, r.json()["code"]) == (status, code), body
    assert await counts(session) == (0, 0)

    monkeypatch.setattr(get_settings(), "presence_disabled_venue_ids", [d])
    r = await client.post(URL, json=good, headers=u["headers"])
    assert r.status_code == 422 and r.json()["code"] == "venue_not_eligible"
    monkeypatch.setattr(get_settings(), "presence_disabled_venue_ids", [])
    assert (await post(client, u, good))["status"] == "accepted"

    secret = get_settings().contributor_hash_secret
    monkeypatch.setattr(get_settings(), "contributor_hash_secret", type(secret)("short"))
    r = await client.post(URL, json=good, headers=u["headers"])
    assert r.status_code == 503 and r.json()["code"] == "crowd_contributions_not_configured"


async def test_heartbeats_update_one_record_and_replays_do_nothing(client, session, clock):
    d = await venue(session)
    version = await version_of(session, d)
    u = await adult(client, "p-hb")

    first = event(d, version, clock.window())
    out = await post(client, u, first)
    assert out["status"] == "accepted" and out["next_heartbeat_seconds"] == 1800
    [(dest, confirmed, expires)] = await rows(session)
    assert dest == d and expires - confirmed == timedelta(minutes=45)
    assert datetime.fromisoformat(out["expires_at"]) == expires
    assert (await post(client, u, first))["status"] == "duplicate"

    clock.advance(300)
    early = await post(client, u, event(d, version, clock.window(), event_type="presence_heartbeat"))
    assert early["status"] == "too_soon" and await rows(session) == [(d, confirmed, expires)]

    for _ in range(4):  # two hours inside: still one record, one contributor
        clock.advance(1800)
        beat = event(d, version, clock.window(), event_type="presence_heartbeat")
        assert (await post(client, u, beat))["status"] == "accepted"
    [(_, later, later_expiry)] = await rows(session)
    assert later > confirmed and later_expiry - later == timedelta(minutes=45)

    # A second device of the same account updates the same record.
    other_device = await sign_in(client, "p-hb")
    clock.advance(1800)
    assert (await post(client, other_device, event(d, version, clock.window())))["status"] == "accepted"
    assert len(await rows(session)) == 1
    # A replay of the very first event is still refused.
    assert (await post(client, u, first))["status"] == "stale"


async def test_stale_delayed_and_superseded_events(client, session, clock):
    a = await venue(session, "A")
    b = await venue(session, "B", lat=LAT + 0.01)
    va, vb = await version_of(session, a), await version_of(session, b)
    u = await adult(client, "p-switch")

    assert (await post(client, u, event(a, va, clock.window(2400))))["status"] == "stale"
    assert await counts(session) == (0, 0)
    # A queued event delivered late but inside the queue expiry is accepted.
    assert (await post(client, u, event(a, va, clock.window(1500))))["status"] == "accepted"
    out = await post(client, u, event(b, vb, clock.window()))
    assert out["status"] == "accepted" and [r[0] for r in await rows(session)] == [b]
    late = await post(client, u, event(a, va, clock.window(900)))
    assert late["status"] == "superseded" and late["expires_at"] is None
    older_same = await post(client, u, event(b, vb, clock.window(900)))
    assert older_same["status"] == "too_soon" and [r[0] for r in await rows(session)] == [b]


async def test_concurrent_requests_count_the_account_once(client, session, clock):
    d = await venue(session)
    version = await version_of(session, d)
    u = await adult(client, "p-conc")
    same = event(d, version, clock.window())
    statuses = sorted(r["status"] for r in await asyncio.gather(*[post(client, u, same) for _ in range(5)]))
    assert statuses == ["accepted", *["duplicate"] * 4]
    clock.advance(1800)
    window = clock.window()
    distinct = await asyncio.gather(*[post(client, u, event(d, version, window)) for _ in range(5)])
    assert sorted(r["status"] for r in distinct) == ["accepted", *["too_soon"] * 4]
    assert len(await rows(session)) == 1


async def test_rate_limit_and_no_audit_or_aggregate_trail(client, session, clock, monkeypatch):
    d = await venue(session)
    u = await adult(client, "p-rate")
    audit_before = await f.raw(session, "select count(*) from audit_events")
    monkeypatch.setattr(get_settings(), "presence_rate_per_hour", 1)
    body = event(d, await version_of(session, d), clock.window())
    await post(client, u, body)
    r = await client.post(URL, json=body, headers=u["headers"])
    assert r.status_code == 429 and r.headers["retry-after"] == "3600"
    await session.rollback()
    assert await f.raw(session, "select count(*) from audit_events") == audit_before
    assert await f.raw(
        session, "select (select count(*) from crowd_aggregates), (select count(*) from crowd_conditions)"
    ) == [(0, 0)]


async def _contributors(session, venue_id: uuid.UUID, n: int, confirmed: datetime) -> None:
    for _ in range(n):
        await f.raw(
            session,
            "insert into sensitive.venue_presence values (:h, :d, :c, :e, 'high')",
            h=uuid.uuid4().bytes * 2,
            d=venue_id,
            c=confirmed,
            e=confirmed + timedelta(minutes=45),
        )
    await session.commit()


async def test_community_presence_is_thresholded_banded_and_expires(client, session, clock, monkeypatch):
    d = await venue(session)

    async def read() -> dict:
        r = await client.get(URL, params={"destination_id": str(d)})
        assert r.status_code == 200, r.text
        return r.json()

    await _contributors(session, d, 9, clock.now)
    out = await read()
    assert (out["status"], out["reason"], out["contributor_band"]) == ("insufficient_data", "display_disabled", None)
    monkeypatch.setattr(get_settings(), "presence_public_enabled", True)
    out = await read()
    assert (out["status"], out["reason"], out["as_of"]) == ("insufficient_data", "below_threshold", None)
    await _contributors(session, d, 1, clock.now)
    out = await read()
    assert (out["status"], out["contributor_band"], out["freshness"]) == ("available", "10-24", "fresh")
    assert out["window_seconds"] == 2700 and datetime.fromisoformat(out["as_of"]).timestamp() % 300 == 0
    await _contributors(session, d, 15, clock.now)
    assert (await read())["contributor_band"] == "25-99"

    clock.advance(1900)  # past the fresh window, inside the grace period
    assert (await read())["freshness"] == "recent"
    clock.advance(900)  # everything expired; still in the table until the purge
    assert (await read())["reason"] == "below_threshold"

    await f.raw(
        session,
        "insert into sensitive.presence_events values (:a, :a, :old), (:b, :b, :new)",
        a=b"a" * 32,
        b=b"b" * 32,
        old=clock.now - timedelta(hours=49),
        new=clock.now - timedelta(hours=47),
    )
    await presence.purge_expired(session, clock.now)
    await session.commit()
    assert await counts(session) == (0, 1)

    monkeypatch.setattr(get_settings(), "presence_read_rate_per_hour", 1)
    assert (await client.get(URL, params={"destination_id": str(d)})).status_code == 429


async def test_withdrawal_and_account_deletion_remove_presence(client, session, clock):
    d = await venue(session)
    version = await version_of(session, d)
    keep = await adult(client, "p-keep")
    await post(client, keep, event(d, version, clock.window()))
    for sub, leave in (("p-withdraw", "withdraw"), ("p-delete", "delete")):
        u = await adult(client, sub)
        body = event(d, version, clock.window())
        await post(client, u, body)
        assert await counts(session) == (2, 2)
        if leave == "withdraw":
            await authorize_location(client, u, granted=False)
            r = await client.post(URL, json=body, headers=u["headers"])
            assert r.status_code == 403 and r.json()["code"] == "location_authorization_required"
        else:
            r = await client.post("/api/v1/me/delete", json={"confirm": "DELETE"}, headers=u["headers"])
            assert r.status_code == 200, r.text
        assert await counts(session) == (1, 1)


async def test_coordinate_observations_are_off_by_default(client, session, monkeypatch):
    from app.core.config import Settings

    assert Settings.model_fields["legacy_coordinate_observations_enabled"].default is False
    monkeypatch.setattr(get_settings(), "legacy_coordinate_observations_enabled", False)
    u = await adult(client, "p-legacy")
    obs = {"lat": LAT, "lon": LON, "accuracy_m": 10, "observed_at": datetime.now(UTC).isoformat()}
    r = await client.post("/api/v1/crowds/observations", json={"observations": [obs]}, headers=u["headers"])
    assert r.status_code == 503 and r.json()["code"] == "coordinate_observations_not_configured"


# --- Per-account lock ordering (contract AC-16a..d): two real connections, order forced by lock state ---------


async def _wait_for_blocked_lock(ns: int = location.PRESENCE_LOCK_NS) -> None:
    """Return once another connection is waiting on an advisory lock of namespace `ns` (observed in pg_locks)."""
    async with get_sessionmaker()() as observer:
        async with asyncio.timeout(10):
            while True:
                [(waiting,)] = await f.raw(
                    observer,
                    "select count(*) from pg_locks where locktype = 'advisory' and not granted "
                    "and classid::bigint = :ns",
                    ns=ns,
                )
                if waiting:
                    return
                await asyncio.sleep(0.01)


def _hold_commit(session) -> tuple[asyncio.Event, asyncio.Event]:
    """Pause the session just before COMMIT, with its writes done and its transaction lock still held."""
    reached, release = asyncio.Event(), asyncio.Event()
    commit = session.commit

    async def held() -> None:
        reached.set()
        await release.wait()
        await commit()

    session.commit = held
    return reached, release


async def _leave(session, user_id: uuid.UUID, how: str) -> None:
    if how == "withdraw":
        await location.set_authorization(session, user_id, False, "test-location-v1", None)
        await session.commit()
    else:
        await service.delete_account(session, user_id, None)


async def _account(client, session, clock) -> tuple[uuid.UUID, PresenceEventIn]:
    d = await venue(session)
    u = await adult(client, "p-race")
    return uuid.UUID(u["user"]["id"]), PresenceEventIn(**event(d, await version_of(session, d), clock.window()))


@pytest.mark.parametrize("how", ["withdraw", "delete"])
async def test_ingestion_first_then_withdrawal_or_deletion_leaves_nothing(client, session, clock, how):
    user_id, body = await _account(client, session, clock)
    async with get_sessionmaker()() as ingesting, get_sessionmaker()() as leaving:
        reached, release = _hold_commit(ingesting)
        a = asyncio.create_task(presence.ingest(ingesting, user_id, body))
        await asyncio.wait_for(reached.wait(), 10)
        b = asyncio.create_task(_leave(leaving, user_id, how))
        await _wait_for_blocked_lock()
        assert not b.done()
        release.set()
        assert (await asyncio.wait_for(a, 10)).status == "accepted"
        await asyncio.wait_for(b, 10)
    assert await counts(session) == (0, 0)


@pytest.mark.parametrize("how", ["withdraw", "delete"])
async def test_withdrawal_or_deletion_first_makes_waiting_ingestion_fail(client, session, clock, monkeypatch, how):
    user_id, body = await _account(client, session, clock)
    # An earlier event, so that the departing transaction has rows to delete.
    async with get_sessionmaker()() as s:
        await presence.ingest(s, user_id, body.model_copy(update={"event_id": uuid.uuid4()}))
    assert await counts(session) == (1, 1)

    checked = []
    authorize = location.require_presence_authorized

    async def spy(s, uid) -> None:
        checked.append(uid)
        await authorize(s, uid)

    monkeypatch.setattr(location, "require_presence_authorized", spy)
    async with get_sessionmaker()() as leaving, get_sessionmaker()() as ingesting:
        reached, release = _hold_commit(leaving)
        b = asyncio.create_task(_leave(leaving, user_id, how))
        await asyncio.wait_for(reached.wait(), 10)
        a = asyncio.create_task(presence.ingest(ingesting, user_id, body))
        await _wait_for_blocked_lock()
        assert not a.done() and checked == []  # waiting before its authorization check
        release.set()
        await asyncio.wait_for(b, 10)
        with pytest.raises(ApiError) as err:
            await asyncio.wait_for(a, 10)
        assert (err.value.status, err.value.code) == (403, "location_authorization_required")
    assert await counts(session) == (0, 0)


# --- Consent generation (DEF-04) -----------------------------------------------------------------------------


async def put_auth(client, user: dict, **body) -> dict:
    r = await client.put(AUTH, json={"disclosure_version": "test-location-v1", **body}, headers=user["headers"])
    assert r.status_code == 200, r.text
    return r.json()


async def withdraw_and_grant(client, user: dict) -> int:
    await put_auth(client, user, granted=False)
    return (await put_auth(client, user, granted=True, age_18_or_over=True))["consent_generation"]


async def test_events_from_before_a_withdrawal_never_count_again(client, session, clock):
    u = await adult(client, "regrant")
    vid = await venue(session, LAT, LON)
    version = await version_of(session, vid)
    sent = event(vid, version, clock.window(), consent_generation=1)
    unsent = event(vid, version, clock.window(), consent_generation=1)  # queued offline, never delivered
    legacy = event(vid, version, clock.window())  # a client that predates the field
    assert (await post(client, u, sent))["status"] == "accepted"

    assert await withdraw_and_grant(client, u) == 2
    clock.advance(600)
    forged = {**sent, "event_id": str(uuid.uuid4()), "observation_window": clock.window()}  # rewritten timestamp
    for old in (sent, unsent, legacy, forged):
        out = await post(client, u, old)
        assert (out["status"], out["consent_generation"]) == ("stale", 2), old
    assert await counts(session) == (0, 0)  # nothing recorded and no event id consumed

    # Offline synchronisation of the current authorization still works: observed 20 minutes before delivery.
    delayed = event(vid, version, clock.window(1200), consent_generation=2)
    assert (await post(client, u, delayed))["status"] == "accepted"


async def test_generation_moves_once_per_withdrawal_and_is_per_account(client, session, clock):
    a, b = await adult(client, "gen-a"), await adult(client, "gen-b")
    vid = await venue(session, LAT, LON)
    version = await version_of(session, vid)
    # A repeated grant (the OS permission callback) keeps the generation and so keeps the offline queue valid.
    assert (await put_auth(client, a, granted=True))["consent_generation"] == 1
    assert (await put_auth(client, a, granted=False))["consent_generation"] == 2
    assert (await put_auth(client, a, granted=False))["consent_generation"] == 2
    assert (await put_auth(client, a, granted=True, age_18_or_over=True))["consent_generation"] == 2
    # Taking back the 18+ declaration retires events too.
    assert (await put_auth(client, a, granted=True, age_18_or_over=False))["consent_generation"] == 3
    assert (await put_auth(client, a, granted=True, age_18_or_over=False))["consent_generation"] == 3
    await put_auth(client, a, granted=True, age_18_or_over=True)
    # Account switching: the other account is untouched, and A's queued event is not valid under B.
    assert (await post(client, b, event(vid, version, clock.window(), consent_generation=1)))["status"] == "accepted"
    clock.advance(600)
    assert (await post(client, b, event(vid, version, clock.window(), consent_generation=3)))["status"] == "stale"
    assert (await post(client, a, event(vid, version, clock.window(), consent_generation=1)))["status"] == "stale"
    assert (await post(client, a, event(vid, version, clock.window(), consent_generation=3)))["status"] == "accepted"

    # Deletion still removes the presence record, the event ids and the consent row, and ends the account's token.
    r = await client.post("/api/v1/me/delete", json={"confirm": "DELETE"}, headers=a["headers"])
    assert r.status_code == 200, r.text
    assert await counts(session) == (1, 1)  # only B's
    again = event(vid, version, clock.window(), consent_generation=3)
    assert (await client.post(URL, json=again, headers=a["headers"])).status_code == 401


async def test_concurrent_old_events_around_a_withdrawal_and_new_grant_leave_nothing(client, session, clock):
    u = await adult(client, "gen-concurrent")
    vid = await venue(session, LAT, LON)
    version = await version_of(session, vid)
    old = [event(vid, version, clock.window(), consent_generation=1) for _ in range(6)]

    async def send(body: dict) -> int:
        return (await client.post(URL, json=body, headers=u["headers"])).status_code

    codes = await asyncio.gather(*(send(e) for e in old[:3]), withdraw_and_grant(client, u), *map(send, old[3:]))
    assert set(codes[:3] + codes[4:]) <= {200, 403}  # accepted before, refused during, stale after
    for e in old:
        assert (await post(client, u, e))["status"] == "stale"
    assert await counts(session) == (0, 0)
