"""Account deletion, recovery and permanent cleanup (Batch 2, spec sections 9 and 10). The 30-day lifecycle is
driven by the controllable clock: the request is placed in the past so that the deadline is "now"."""

from __future__ import annotations

import asyncio
import io
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from PIL import Image
from sqlalchemy import text

from app.core import jobs
from app.core.db import get_sessionmaker, set_clock
from app.core.storage import local_path
from app.domains.media import service as media
from app.domains.notifications.service import create_notification
from app.domains.users import deletion
from app.workers.scheduler import SCHEDULE
from tests import factories as f
from tests.conftest import consent, google_token, sign_in
from tests.test_batch1_migrations import db  # noqa: F401  (scratch database fixture)
from tests.test_geofences import venue
from tests.test_presence import URL as PRESENCE_URL
from tests.test_presence import adult, clock, counts, event, post, version_of  # noqa: F401

RESTORE = "/api/v1/auth/account/restore"
COLA = (15.0469, 73.9750)
SECOND = timedelta(seconds=1)


@pytest.fixture(autouse=True)
def auto_approve(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "media_auto_approve", True)


def at(moment: datetime) -> None:
    set_clock(lambda: moment)


async def request_deletion(client, user: dict, *, days_ago: int = 30) -> datetime:
    """Delete through the API `days_ago` days ago on the controlled clock. By default the deadline is about now."""
    requested = datetime.now(UTC).replace(microsecond=0) - timedelta(days=days_ago)
    at(requested)
    r = await client.post("/api/v1/me/delete", json={"confirm": "DELETE"}, headers=user["headers"])
    set_clock(None)
    assert r.status_code == 200, r.text
    deadline = datetime.fromisoformat(r.json()["recovery_deadline"])
    assert datetime.fromisoformat(r.json()["requested_at"]) == requested
    assert deadline == requested + timedelta(days=30)
    return deadline


async def restore(client, sub: str):  # noqa: ANN201
    return await client.post(RESTORE, json={"id_token": google_token(sub), "confirm": "RESTORE"})


async def cleanup() -> tuple[int, int]:
    async with get_sessionmaker()() as s:
        return await deletion.cleanup_due(s)


async def remove_files() -> None:
    while await jobs.run_one("test", ["media_file_delete"]):
        pass


async def finish_deletion() -> None:
    """Let the recovery period pass and run the cleanup, for tests that need the account to be gone."""
    at(datetime.now(UTC) + timedelta(days=30, minutes=1))
    assert (await cleanup())[1] == 0
    await remove_files()
    set_clock(None)


async def status_of(session, user: dict) -> str | None:
    rows = await f.raw(session, "select status from users where id = :i", i=user["user"]["id"])
    await session.rollback()
    return rows[0][0] if rows else None


async def count(session, table: str, where: str = "true", **params) -> int:
    [(n,)] = await f.raw(session, f"select count(*) from {table} where {where}", **params)  # noqa: S608
    await session.rollback()
    return n


async def upload(client, user: dict, purpose: str = "footprint") -> tuple[str, str]:
    buf = io.BytesIO()
    Image.new("RGB", (96, 96), "blue").save(buf, format="JPEG")
    r = await client.post(
        "/api/v1/media",
        headers=user["headers"],
        data={"purpose": purpose},
        files={"file": ("p.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"], f"/api/v1/media/{r.json()['id']}"


async def footprint(client, user: dict, dest: uuid.UUID, photo: str | None = None, share: bool = True) -> str:
    r = await client.post(
        "/api/v1/footprints",
        headers=user["headers"],
        json={
            "destination_id": str(dest),
            "current_lat": COLA[0],
            "current_lon": COLA[1],
            "accuracy_m": 10,
            "observed_at": datetime.now(UTC).isoformat(),
            "share_with_community": share,
            "photo_upload_id": photo,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def tip(client, user: dict, photo: str | None = None) -> str:
    r = await client.post(
        "/api/v1/local-awareness",
        headers=user["headers"],
        json={
            "category": "transport",
            "title": "Bus stop",
            "body": "The bus stops near the market.",
            "location_label": "Margao",
            "lat": COLA[0],
            "lon": COLA[1],
            "current_lat": COLA[0],
            "current_lon": COLA[1],
            "current_accuracy_m": 10,
            "photo_upload_id": photo,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def author(client, sub: str) -> dict:
    u = await sign_in(client, sub)
    await consent(client, u, "community_sharing")
    return u


async def community_ids(client, dest: uuid.UUID) -> list[str]:
    r = await client.get("/api/v1/footprints/community", params={"destination_id": str(dest)})
    assert r.status_code == 200, r.text
    return [i["id"] for i in r.json()["items"]]


async def tip_ids(client) -> list[str]:
    r = await client.get("/api/v1/local-awareness", params={"lat": COLA[0], "lon": COLA[1]})
    assert r.status_code == 200, r.text
    return [i["id"] for i in r.json()["items"]]


# --- Request --------------------------------------------------------------------------------------


async def test_request_deactivates_at_once_and_never_extends(client, session):
    u = await sign_in(client, "req")
    other_device = await sign_in(client, "req")
    await session.execute(
        text("insert into push_tokens (id, user_id, token, platform) values (gen_random_uuid(), :i, 't1', 'android')"),
        {"i": u["user"]["id"]},
    )
    await session.commit()

    deadline = await request_deletion(client, u)

    assert await status_of(session, u) == "pending_deletion"
    assert await count(session, "auth_sessions", "revoked_at is null") == 0
    assert await count(session, "push_tokens", "invalidated_at is null") == 0
    for device in (u, other_device):
        assert (await client.get("/api/v1/me", headers=device["headers"])).status_code == 401
        r = await client.post("/api/v1/auth/refresh", json={"refresh_token": device["refresh_token"]})
        assert r.status_code == 401
    # a repeated request (here: the service, as a concurrent request would reach it) keeps the first deadline
    async with get_sessionmaker()() as s:
        again = await deletion.request_deletion(s, uuid.UUID(u["user"]["id"]), None)
        await s.commit()
    assert again.deadline_at == deadline
    # signing in does not cancel it and issues nothing
    r = await client.post("/api/v1/auth/google", json={"id_token": google_token("req")})
    assert (r.status_code, r.json()["code"]) == (403, "account_pending_deletion")
    assert await status_of(session, u) == "pending_deletion"
    # no background notifications either
    async with get_sessionmaker()() as s:
        assert await create_notification(s, uuid.UUID(u["user"]["id"]), "support", "t", "b") is False


async def test_confirmation_is_required(client):
    u = await sign_in(client, "noconfirm")
    for body in ({}, {"confirm": "delete"}):
        assert (await client.post("/api/v1/me/delete", json=body, headers=u["headers"])).status_code == 422
    assert (await client.post("/api/v1/me/delete", json={"confirm": "DELETE"})).status_code == 401
    assert (await client.get("/api/v1/me", headers=u["headers"])).status_code == 200


# --- Restoration ----------------------------------------------------------------------------------


@pytest.mark.parametrize(("offset", "allowed"), [(-SECOND, True), (timedelta(0), False), (SECOND, False)])
async def test_restore_boundary(client, session, offset, allowed):
    u = await sign_in(client, "edge")
    deadline = await request_deletion(client, u)
    at(deadline + offset)
    r = await restore(client, "edge")
    if allowed:
        assert r.status_code == 200, r.text
        assert r.json()["restored"] is True and r.json()["user"]["id"] == u["user"]["id"]
        assert await status_of(session, u) == "active"
    else:
        assert (r.status_code, r.json()["code"]) == (403, "account_recovery_expired")
        assert await status_of(session, u) == "pending_deletion"
        assert await count(session, "auth_sessions", "revoked_at is null") == 0
        r = await client.post("/api/v1/auth/google", json={"id_token": google_token("edge")})
        assert r.status_code == 403  # no ordinary access either, although cleanup has not run


@pytest.mark.parametrize(("offset", "deleted"), [(-SECOND, 0), (timedelta(0), 1), (SECOND, 1)])
async def test_cleanup_boundary(client, session, offset, deleted):
    u = await sign_in(client, "edge2")
    deadline = await request_deletion(client, u)
    at(deadline + offset)
    assert await cleanup() == (deleted, 0)
    assert await status_of(session, u) == (None if deleted else "pending_deletion")


async def test_restore_proof_and_repeats(client, session):
    r = await client.post(RESTORE, json={"id_token": "x" * 200, "confirm": "RESTORE"})
    assert (r.status_code, r.json()["code"]) == (401, "invalid_id_token")
    r = await restore(client, "nobody")
    assert (r.status_code, r.json()["code"]) == (404, "account_not_found")
    assert await count(session, "users") == 0

    u = await sign_in(client, "repeat")
    await request_deletion(client, u)
    at(datetime.now(UTC) - timedelta(days=1))
    token = google_token("repeat")
    assert (await client.post(RESTORE, json={"id_token": token})).status_code == 422  # explicit confirmation
    first = await client.post(RESTORE, json={"id_token": token, "confirm": "RESTORE"})
    assert first.json()["restored"] is True
    r = await client.post(RESTORE, json={"id_token": token, "confirm": "RESTORE"})
    assert (r.status_code, r.json()["code"]) == (401, "id_token_replayed")
    set_clock(None)
    second = await restore(client, "repeat")
    assert second.status_code == 200 and second.json()["restored"] is False
    headers = {"Authorization": f"Bearer {second.json()['access_token']}"}
    assert (await client.get("/api/v1/me", headers=headers)).status_code == 200
    assert (await client.get("/api/v1/me", headers=u["headers"])).status_code == 401  # old sessions stay ended
    assert await count(session, "account_deletions") == 0
    # a new request after restoring gets a new deadline
    u["headers"] = headers
    deadline = await request_deletion(client, u)
    assert await count(session, "account_deletions", "deadline_at = :d", d=deadline) == 1


async def test_restore_keeps_a_suspension(client, session):
    u = await sign_in(client, "susp")
    uid = uuid.UUID(u["user"]["id"])
    await session.execute(text("update users set status = 'suspended' where id = :i"), {"i": uid})
    await session.commit()
    async with get_sessionmaker()() as s:
        await deletion.request_deletion(s, uid, None)
        await s.commit()
    r = await restore(client, "susp")
    assert r.status_code == 200, r.text
    assert await status_of(session, u) == "suspended"
    r = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert (r.status_code, r.json()["code"]) == (403, "account_suspended")


async def test_content_is_hidden_then_returns_with_its_previous_visibility(client, session):
    owner, viewer = await author(client, "hide"), await sign_in(client, "viewer")
    d = await f.destination(session, "Cola", *COLA)
    photo, url = await upload(client, owner)
    shared = await footprint(client, owner, d, photo)
    private_photo, private_url = await upload(client, owner)
    await footprint(client, owner, d, private_photo, share=False)
    gone_photo, gone_url = await upload(client, owner)
    gone = await footprint(client, owner, d, gone_photo)
    assert (await client.delete(f"/api/v1/footprints/{gone}", headers=owner["headers"])).status_code == 204
    report = await tip(client, owner)
    assert await community_ids(client, d) == [shared] and await tip_ids(client) == [report]
    assert (await client.get(url)).status_code == 200

    await request_deletion(client, owner, days_ago=1)

    assert await community_ids(client, d) == [] and await tip_ids(client) == []
    assert (await client.get(url)).status_code == 404
    for method, path, body in (
        ("put", f"/api/v1/footprints/{shared}/reactions/helpful", None),
        ("post", f"/api/v1/footprints/{shared}/flags", {"reason": "spam"}),
        ("put", f"/api/v1/local-awareness/{report}/vote", {"value": 1}),
        ("post", f"/api/v1/local-awareness/{report}/flags", {"reason": "spam"}),
    ):
        r = await client.request(method, path, json=body, headers=viewer["headers"])
        assert r.status_code == 404, f"{path}: {r.text}"
    from app.domains.discovery.service import favourite_counts

    assert await favourite_counts(session, [d], 1) == {}
    await session.rollback()

    r = await restore(client, "hide")
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert await community_ids(client, d) == [shared] and await tip_ids(client) == [report]
    assert (await client.get(url)).status_code == 200
    assert (await client.get(private_url)).status_code == 404  # still private
    assert (await client.get(private_url, headers=headers)).status_code == 200
    assert (await client.get(gone_url, headers=headers)).status_code == 404  # a deleted photo stays deleted
    assert await favourite_counts(session, [d], 1) == {d: 1}


async def test_location_is_withdrawn_and_not_restored(client, session, clock):  # noqa: F811
    d = await venue(session)
    version = await version_of(session, d)
    u = await adult(client, "loc")
    body = event(d, version, clock.window())
    await post(client, u, body)
    assert await counts(session) == (1, 1)
    await session.rollback()

    await request_deletion(client, u, days_ago=1)
    assert await counts(session) == (0, 0)
    await session.rollback()
    assert (await client.post(PRESENCE_URL, json=body, headers=u["headers"])).status_code == 401

    r = await restore(client, "loc")
    assert r.status_code == 200, r.text
    location = r.json()["user"]["location_authorization"]
    assert location["status"] == "revoked" and location["consent_generation"] == 2
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = await client.post(PRESENCE_URL, json=body, headers=headers)
    assert (r.status_code, r.json()["code"]) == (403, "location_authorization_required")


# --- Permanent cleanup ----------------------------------------------------------------------------


async def test_cleanup_removes_the_account_and_keeps_everyone_else(client, session):
    leaver, stays = await author(client, "leaver"), await author(client, "stays")
    uid, other = leaver["user"]["id"], stays["user"]["id"]
    d = await f.destination(session, "Cola", *COLA)
    photo, url = await upload(client, leaver)
    await footprint(client, leaver, d, photo)
    await tip(client, leaver)
    theirs_photo, theirs_url = await upload(client, stays)
    theirs = await footprint(client, stays, d, theirs_photo)
    their_tip = await tip(client, stays)
    for method, path, body in (
        ("put", f"/api/v1/footprints/{theirs}/reactions/helpful", None),
        ("put", f"/api/v1/local-awareness/{their_tip}/vote", {"value": 1}),
        ("put", f"/api/v1/wishlist/{d}", None),
    ):
        assert (await client.request(method, path, json=body, headers=leaver["headers"])).status_code == 200
    r = await client.post(
        "/api/v1/support",
        headers=leaver["headers"],
        json={
            "category": "privacy",
            "subject": "My data",
            "message": "Please check my data.",
            "contact_email": "a@b.co",
        },
    )
    assert r.status_code in (200, 201), r.text
    await session.execute(
        text(
            "insert into idempotency_keys (id, scope, key, method, path, request_hash) "
            "values (gen_random_uuid(), :u, 'key-12345678', 'POST', '/x', '\\x00')"
        ),
        {"u": uid},
    )
    await session.commit()
    keys = [k for (k,) in await f.raw(session, "select storage_key from media_uploads where owner_user_id = :i", i=uid)]
    destinations = await count(session, "destinations")
    await session.rollback()

    await request_deletion(client, leaver)
    assert await jobs.run_one("test", ["account_cleanup"]) is False
    async with get_sessionmaker()() as s:
        await jobs.enqueue(s, "account_cleanup")
        await s.commit()
    assert await jobs.run_one("test", ["account_cleanup"]) is True
    await remove_files()

    for table, column in (
        ("users", "id"),
        ("auth_identities", "user_id"),
        ("auth_sessions", "user_id"),
        ("user_consents", "user_id"),
        ("user_preferences", "user_id"),
        ("footprints", "user_id"),
        ("media_uploads", "owner_user_id"),
        ("wishlist_items", "user_id"),
        ("local_awareness_reports", "author_user_id"),
        ("notification_preferences", "user_id"),
    ):
        assert await count(session, table, f"{column} = :i", i=uid) == 0, table
    assert await count(session, "refresh_tokens") == 1  # only the other account's
    assert await count(session, "support_requests") == 0
    assert await count(session, "idempotency_keys", "scope = :i", i=uid) == 0
    assert keys and not any(local_path(k).exists() for k in keys)
    assert (await client.get(url)).status_code == 404

    assert await status_of(session, stays) == "active"
    assert await count(session, "footprints", "user_id = :i and helpful_count = 0", i=other) == 1
    assert await count(session, "local_awareness_reports", "author_user_id = :i and upvotes = 0", i=other) == 1
    assert (await client.get(theirs_url)).status_code == 200
    assert await count(session, "destinations") == destinations
    assert await count(session, "account_deletions", "completed_at is not null") == 1

    assert await cleanup() == (0, 0)  # repeatable
    r = await restore(client, "leaver")
    assert (r.status_code, r.json()["code"]) == (404, "account_not_found")
    again = await sign_in(client, "leaver")
    assert again["is_new_user"] is True and again["user"]["id"] != uid


async def test_cleanup_of_a_creator_keeps_billing_and_other_accounts(client, session):
    creator, referred = await sign_in(client, "creator"), await sign_in(client, "referred")
    uid, rid = creator["user"]["id"], referred["user"]["id"]
    await session.execute(
        text(
            "with app as (insert into creator_applications (id, user_id, full_name, contact_email, x_handle, "
            "audience_range, terms_version, status) values (gen_random_uuid(), :c, 'N', 'c@example.test', 'h', "
            "'under_1k', 'v1', 'approved') returning id), "
            "cr as (insert into creators (id, user_id, application_id, referral_code) "
            "select gen_random_uuid(), :c, id, 'ROVA-TEST' from app returning id) "
            "insert into referral_attributions (id, creator_id, referred_user_id) "
            "select gen_random_uuid(), id, :r from cr"
        ),
        {"c": uid, "r": rid},
    )
    await session.execute(
        text(
            "insert into points_ledger (user_id, delta, reason, source_type, source_id, idempotency_key) "
            "values (:c, 10, 'verified_referral', 'referral', 'x', 'k1')"
        ),
        {"c": uid},
    )
    await session.execute(
        text(
            "insert into purchases (id, user_id, provider, purchase_token, plan_id, product_id, kind, state, "
            "auto_renewing) select gen_random_uuid(), :c, 'google_play', 'tok', id, 'p', 'subscription', 'active', "
            "true from plans limit 1"
        ),
        {"c": uid},
    )
    await session.commit()
    at(datetime.now(UTC) - timedelta(days=30))
    r = await client.post("/api/v1/me/delete", json={"confirm": "DELETE"}, headers=creator["headers"])
    assert "Google Play" in r.json()["subscription_notice"]
    set_clock(None)

    assert await cleanup() == (1, 0)

    for table in ("creators", "creator_applications", "referral_attributions", "points_ledger"):
        assert await count(session, table) == 0, table
    assert await count(session, "purchases", "user_id is null") == 1
    assert await status_of(session, referred) == "active"


async def test_failed_file_removal_retries_without_restoring_access(client, session, monkeypatch):
    u = await author(client, "files")
    d = await f.destination(session, "Cola", *COLA)
    photo, url = await upload(client, u)
    await footprint(client, u, d, photo)
    [(key,)] = await f.raw(session, "select storage_key from media_uploads")
    await session.rollback()
    await request_deletion(client, u)
    assert await cleanup() == (1, 0)

    def fail(self, missing_ok=False):
        raise PermissionError("TEST")

    with monkeypatch.context() as m:
        m.setattr(Path, "unlink", fail)
        assert await jobs.run_one("test", ["media_file_delete"]) is True
    assert local_path(key).exists() and (await client.get(url)).status_code == 404
    assert await count(session, "jobs", "kind = 'media_file_delete' and status = 'queued' and attempts = 1") == 1
    at(datetime.now(UTC) + timedelta(hours=1))  # past the queue's backoff
    await remove_files()
    assert not local_path(key).exists()
    assert await count(session, "jobs", "kind = 'media_file_delete' and status = 'succeeded'") == 1
    assert media.remove_file(key) is True  # removing a missing file is not a failure


async def test_interrupted_cleanup_is_resumed_and_does_not_block_others(client, session, monkeypatch, caplog):
    first, second = await sign_in(client, "broken"), await sign_in(client, "fine")
    deadline = await request_deletion(client, first)
    await request_deletion(client, second)
    original = deletion.service.delete_account

    async def flaky(s, user_id, request_id):
        if str(user_id) == first["user"]["id"]:
            raise RuntimeError("TEST secret detail")
        return await original(s, user_id, request_id)

    with monkeypatch.context() as m:
        m.setattr(deletion.service, "delete_account", flaky)
        async with get_sessionmaker()() as s:
            await jobs.enqueue(s, "account_cleanup")
            await s.commit()
        assert await jobs.run_one("test", ["account_cleanup"]) is True

    assert await status_of(session, second) is None
    assert await status_of(session, first) == "deleting"  # claimed before the failure
    assert await count(session, "account_deletions", "attempts = 1 and last_error = 'RuntimeError'") == 1
    assert await count(session, "jobs", "kind = 'account_cleanup' and status = 'queued'") == 1  # reported, retried
    logged = " ".join(r.getMessage() + str(r.__dict__.get("error_code")) for r in caplog.records)
    assert "secret detail" not in logged and "broken@example.test" not in logged
    at(deadline - SECOND)  # even a clock behind the deadline cannot restore a claimed account
    r = await restore(client, "broken")
    assert (r.status_code, r.json()["code"]) == (403, "account_recovery_expired")
    set_clock(None)
    assert await cleanup() == (1, 0)
    assert await status_of(session, first) is None


async def test_concurrent_workers_delete_once(client, session):
    users = [await sign_in(client, f"w{i}") for i in range(4)]
    for u in users:
        await request_deletion(client, u)
    results = await asyncio.gather(cleanup(), cleanup())
    assert all(failed == 0 for _, failed in results)
    assert await count(session, "users") == 0
    assert await count(session, "audit_events", "action = 'account.deleted'") == 4


async def _wait_for_row_lock() -> None:
    async with get_sessionmaker()() as observer:
        async with asyncio.timeout(10):
            while not (await observer.execute(text("select count(*) from pg_locks where not granted"))).scalar():
                await observer.rollback()
                await asyncio.sleep(0.01)


def _hold_first_commit(monkeypatch, predicate) -> tuple[asyncio.Event, asyncio.Event]:
    from sqlalchemy.ext.asyncio import AsyncSession

    reached, release = asyncio.Event(), asyncio.Event()
    commit = AsyncSession.commit

    async def held(self) -> None:
        if not reached.is_set() and predicate():
            reached.set()
            await release.wait()
        await commit(self)

    monkeypatch.setattr(AsyncSession, "commit", held)
    return reached, release


async def test_restoration_in_flight_wins_over_cleanup(client, session, monkeypatch):
    u = await sign_in(client, "race-r")
    deadline = await request_deletion(client, u)
    at(deadline - SECOND)
    reached, release = _hold_first_commit(monkeypatch, lambda: True)
    restoring = asyncio.create_task(restore(client, "race-r"))
    await asyncio.wait_for(reached.wait(), 10)
    at(deadline)  # cleanup starts at the deadline while the restoration has not committed
    cleaning = asyncio.create_task(cleanup())
    await _wait_for_row_lock()
    release.set()
    assert (await restoring).status_code == 200
    assert await cleaning == (0, 0)
    assert await status_of(session, u) == "active"


async def test_cleanup_claim_in_flight_wins_over_restoration(client, session, monkeypatch):
    u = await sign_in(client, "race-c")
    deadline = await request_deletion(client, u)
    at(deadline)
    commits = []
    # the first commit of cleanup_due ends the due query; the second ends the claim
    reached, release = _hold_first_commit(monkeypatch, lambda: commits.append(1) or len(commits) == 2)
    cleaning = asyncio.create_task(cleanup())
    await asyncio.wait_for(reached.wait(), 10)
    at(deadline - SECOND)  # a restoring server whose clock is still before the deadline
    restoring = asyncio.create_task(restore(client, "race-c"))
    await _wait_for_row_lock()
    release.set()
    r = await restoring
    assert r.status_code in (403, 404), r.text  # deleting, or already gone
    assert await cleaning == (1, 0)
    assert await status_of(session, u) is None


# --- Operations -----------------------------------------------------------------------------------


async def test_cleanup_is_scheduled():
    from app.workers import tasks  # noqa: F401

    assert "account_cleanup" in SCHEDULE
    assert {"account_cleanup", "media_file_delete"} <= set(jobs.HANDLERS)


async def test_reconcile_after_a_backup_restore(client, session):
    u = await sign_in(client, "ledger")
    uid = uuid.UUID(u["user"]["id"])
    await request_deletion(client, u)
    assert await cleanup() == (1, 0)
    entries = await deletion.ledger(session)
    await session.rollback()
    assert entries[0]["completed_at"] and set(entries[0]) == {"user_id", "requested_at", "deadline_at", "completed_at"}
    # a backup taken before the request brings the account back as active, without any deletion record
    await session.execute(text("delete from account_deletions"))
    await session.execute(text("insert into users (id) values (:i)"), {"i": uid})
    await session.commit()
    pending = {**entries[0], "completed_at": None}
    assert await deletion.reconcile(session, [pending]) == 0
    assert await deletion.reconcile(session, entries) == 1
    assert await status_of(session, u) == "pending_deletion"
    assert await cleanup() == (1, 0)
    assert await status_of(session, u) is None


async def test_0020_downgrade_and_upgrade(db):  # noqa: F811
    db.alembic("upgrade", "head")
    await db.sql("INSERT INTO users (id, status) VALUES (gen_random_uuid(), 'pending_deletion')")
    db.alembic("downgrade", "0018")
    assert [r[0] for r in await db.sql("SELECT status FROM users")] == ["suspended"]
    assert await db.scalar("select to_regclass('account_deletions')") is None
    db.alembic("upgrade", "head")
    db.alembic("check")
