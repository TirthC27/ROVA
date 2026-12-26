"""Idempotent withdrawal, the withdrawal/ingestion race and contributor-secret rotation (synthetic secrets only)."""

# ruff: noqa: F811  (pytest fixtures imported from test_presence)

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import uuid

import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.core.errors import ApiError
from app.domains.crowds import presence
from app.domains.users import location
from tests import factories as f
from tests.conftest import BACKEND, authorize_location, sign_in
from tests.test_geofences import LAT, LON, venue
from tests.test_presence import (  # noqa: F401
    AUTH,
    URL,
    _account,
    _hold_commit,
    _wait_for_blocked_lock,
    adult,
    clock,
    counts,
    event,
    post,
    version_of,
)

OLD = os.environ["ROVA_CONTRIBUTOR_HASH_SECRET"]
NEW = "test-rotated-contributor-secret-" + "n" * 20


def use(monkeypatch, secret: str) -> None:
    """The secret of the process serving the next calls."""
    monkeypatch.setattr(get_settings(), "contributor_hash_secret", SecretStr(secret))


async def rotate() -> dict[str, int]:
    async with get_sessionmaker()() as s:
        purged = await location.rotate_contributor_secret(s)
        await s.commit()
    return purged


@pytest.mark.parametrize("ever_granted", [True, False])
async def test_repeated_withdrawal_returns_the_same_response(client, session, ever_granted):
    u = await (adult if ever_granted else sign_in)(client, "w-repeat")
    first = await authorize_location(client, u, granted=False)
    assert first["status"] == "revoked" and first["adult_confirmed"] is False
    assert first["crowd_contribution_active"] is False
    for version in ("test-location-v1", "test-location-v0"):
        assert await authorize_location(client, u, granted=False, version=version) == first
    await session.rollback()
    [(n,)] = await f.raw(
        session,
        "select count(*) from audit_events where action = 'location_authorization.updated' "
        "and details->>'granted' = 'false'",
    )
    assert n == 1


async def test_concurrent_ingestion_and_repeated_withdrawals_leave_nothing(client, session, clock):
    d = await venue(session)
    version = await version_of(session, d)
    u = await adult(client, "w-storm")
    await post(client, u, event(d, version, clock.window()))

    def ingest():
        return client.post(URL, json=event(d, version, clock.window()), headers=u["headers"])

    def withdraw():
        body = {"granted": False, "disclosure_version": "test-location-v1"}
        return client.put(AUTH, json=body, headers=u["headers"])

    calls = [ingest(), ingest(), withdraw(), ingest(), ingest(), withdraw(), ingest()]
    responses = await asyncio.gather(*calls)
    assert {r.status_code for r in responses} <= {200, 403}, [r.text for r in responses]
    assert responses[2].status_code == 200 and responses[2].json() == responses[5].json()
    assert await counts(session) == (0, 0)


async def test_rotation_purges_and_refuses_the_obsolete_secret(client, session, clock, monkeypatch):
    d = await venue(session)
    version = await version_of(session, d)
    u = await adult(client, "r-user")
    await post(client, u, event(d, version, clock.window()))
    obs = {"lat": LAT, "lon": LON, "accuracy_m": 10, "observed_at": clock.now.isoformat()}
    r = await client.post("/api/v1/crowds/observations", json={"observations": [obs]}, headers=u["headers"])
    assert r.status_code == 200 and r.json()["accepted"] == 1, r.text

    # The new secret before the rotation script has run: refused, so no second hash for the account appears.
    use(monkeypatch, NEW)
    r = await client.post(URL, json=event(d, version, clock.window()), headers=u["headers"])
    assert r.status_code == 503 and r.json()["code"] == "crowd_contributions_not_configured"
    assert await rotate() == {"venue_presence": 1, "presence_events": 1, "crowd_observations": 1}

    # A process that still has the old secret cannot recreate records, on either route.
    use(monkeypatch, OLD)
    r = await client.post(URL, json=event(d, version, clock.window()), headers=u["headers"])
    assert r.status_code == 503, r.text
    r = await client.post("/api/v1/crowds/observations", json={"observations": [obs]}, headers=u["headers"])
    assert r.status_code == 503, r.text
    assert await counts(session) == (0, 0)

    use(monkeypatch, NEW)
    assert (await post(client, u, event(d, version, clock.window())))["status"] == "accepted"
    assert await counts(session) == (1, 1)
    await authorize_location(client, u, granted=False)
    assert await counts(session) == (0, 0)


@pytest.mark.parametrize("secret", [OLD, ""], ids=["obsolete", "missing"])
@pytest.mark.parametrize("how", ["withdraw", "delete"])
async def test_leaving_on_a_process_without_the_registered_secret_leaves_nothing(
    client, session, clock, monkeypatch, secret, how
):
    d = await venue(session)
    version = await version_of(session, d)
    use(monkeypatch, NEW)
    await rotate()
    u = await adult(client, "r-leave")
    await post(client, u, event(d, version, clock.window()))
    use(monkeypatch, secret)
    if how == "withdraw":
        await authorize_location(client, u, granted=False)
    else:
        r = await client.post("/api/v1/me/delete", json={"confirm": "DELETE"}, headers=u["headers"])
        assert r.status_code == 200, r.text
    assert await counts(session) == (0, 0)


async def test_rotation_waits_for_in_flight_ingestion_and_removes_its_rows(client, session, clock, monkeypatch):
    user_id, body = await _account(client, session, clock)
    async with get_sessionmaker()() as ingesting:
        reached, release = _hold_commit(ingesting)
        a = asyncio.create_task(presence.ingest(ingesting, user_id, body))
        await asyncio.wait_for(reached.wait(), 10)
        use(monkeypatch, NEW)  # the in-flight request already holds the old secret
        b = asyncio.create_task(rotate())
        await _wait_for_blocked_lock(location.SECRET_LOCK_NS)
        assert not b.done()
        release.set()
        assert (await asyncio.wait_for(a, 10)).status == "accepted"
        assert (await asyncio.wait_for(b, 10))["venue_presence"] == 1
    assert await counts(session) == (0, 0)


async def test_ingestion_arriving_during_rotation_is_refused(client, session, clock, monkeypatch):
    user_id, body = await _account(client, session, clock)
    async with get_sessionmaker()() as s:
        await presence.ingest(s, user_id, body.model_copy(update={"event_id": uuid.uuid4()}))
    async with get_sessionmaker()() as rotating, get_sessionmaker()() as ingesting:
        use(monkeypatch, NEW)
        await location.rotate_contributor_secret(rotating)
        use(monkeypatch, OLD)
        a = asyncio.create_task(presence.ingest(ingesting, user_id, body))
        await _wait_for_blocked_lock(location.SECRET_LOCK_NS)
        assert not a.done()
        await rotating.commit()
        with pytest.raises(ApiError) as err:
            await asyncio.wait_for(a, 10)
        assert err.value.code == "crowd_contributions_not_configured"
    assert await counts(session) == (0, 0)


async def test_rotation_script_checks_then_registers_without_printing_the_secret(client, session, clock):
    d = await venue(session)
    u = await adult(client, "r-script")
    await post(client, u, event(d, await version_of(session, d), clock.window()))
    await session.rollback()

    def script(mode: str, secret: str) -> subprocess.CompletedProcess:
        env = {**os.environ, "ROVA_CONTRIBUTOR_HASH_SECRET": secret}
        cmd = [sys.executable, "scripts/rotate_contributor_secret.py", mode]
        r = subprocess.run(cmd, cwd=BACKEND, env=env, capture_output=True, text=True, timeout=60)  # noqa: S603
        assert secret not in r.stdout + r.stderr
        return r

    r = await asyncio.to_thread(script, "--check", NEW)
    assert r.returncode == 1 and "registered secret: differs" in r.stdout, r.stderr
    assert await counts(session) == (1, 1)
    r = await asyncio.to_thread(script, "--confirm", NEW)
    assert r.returncode == 0 and "purged: venue_presence=1 presence_events=1" in r.stdout, r.stderr
    assert "registered secret: matches" in r.stdout
    assert await counts(session) == (0, 0)
