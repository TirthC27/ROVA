"""FINDING-1001: a user's footprints and saved places survive the destination's deactivation and merge."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.domains.creators.models import Creator, CreatorApplication
from app.domains.creators.points import balance
from app.domains.discovery.models import Destination
from app.domains.engagement.service import reassign_destination
from tests import factories as f
from tests.conftest import consent, sign_in
from tests.test_engagement import COLA, fix


async def _footprint(client, user, dest: uuid.UUID, **extra) -> dict:
    body = {"destination_id": str(dest), **fix(), **extra}
    r = await client.post("/api/v1/footprints", json=body, headers=user["headers"])
    assert r.status_code == 201, r.text
    return r.json()


async def _get(client, user, path: str, **params) -> dict:
    r = await client.get(f"/api/v1/{path}", headers=user["headers"], params=params)
    assert r.status_code == 200, r.text
    return r.json()


async def _deactivate(session, dest: uuid.UUID, reason: str | None = None) -> None:
    await f.raw(session, "update destinations set status='inactive', inactive_reason=:r where id=:d", d=dest, r=reason)
    await session.commit()


@pytest.mark.parametrize("reason", [None, "source_removed", "merged"])
async def test_footprint_stays_readable_after_deactivation(client, session, reason):
    u = await sign_in(client, "fp")
    gone = await f.destination(session, "Gone", *COLA, hidden_gem=True, photo=True)
    other = await f.destination(session, "Other", *COLA, photo=True)
    made = await _footprint(client, u, gone, review="was here")
    await _footprint(client, u, other)
    for d in (gone, other):
        assert (await client.put(f"/api/v1/wishlist/{d}", headers=u["headers"])).status_code == 200
    before = {i["destination"]["id"]: i for i in (await _get(client, u, "footprints"))["items"]}

    await _deactivate(session, gone, reason)
    items = {i["destination"]["id"]: i for i in (await _get(client, u, "footprints"))["items"]}
    assert set(items) == {str(gone), str(other)}
    old = items[str(gone)]
    assert (old["id"], old["review"]) == (made["id"], "was here")
    d = old["destination"]
    assert (d["name"], d["location"]) == ("TEST Gone", before[str(gone)]["destination"]["location"])
    assert (d["primary_photo"], d["crowd"], d["is_hidden_gem"], d["boundary_type"]) == (None, None, False, "none")
    assert old["destination_available"] is False and items[str(other)]["destination_available"] is True
    # The unrelated active destination is represented as before (crowd carries request-time stamps).
    active, was = items[str(other)]["destination"], before[str(other)]["destination"]
    assert {**active, "crowd": None} == {**was, "crowd": None}
    assert active["primary_photo"] and active["crowd"]

    saved = {i["destination_id"]: i for i in (await _get(client, u, "wishlist"))["items"]}
    assert saved[str(gone)]["saved"] and saved[str(gone)]["destination"]["primary_photo"] is None
    assert saved[str(other)]["destination"]["primary_photo"]
    assert saved[str(gone)]["destination_available"] is False and saved[str(other)]["destination_available"] is True
    assert saved[str(gone)]["destination"]["id"] == str(gone) and saved[str(gone)]["destination"]["crowd"] is None
    await _get(client, u, "me/export")

    r = await client.patch(f"/api/v1/footprints/{made['id']}", json={"review": "x"}, headers=u["headers"])
    assert r.status_code == 200 and r.json()["destination"]["id"] == str(gone)
    assert (await client.delete(f"/api/v1/footprints/{made['id']}", headers=u["headers"])).status_code == 204
    # The user can still remove the unavailable saved place; the other one stays.
    assert (await client.delete(f"/api/v1/wishlist/{gone}", headers=u["headers"])).status_code == 204
    assert [i["destination_id"] for i in (await _get(client, u, "wishlist"))["items"]] == [str(other)]


async def test_mixed_active_and_inactive_footprints_paginate(client, session):
    u = await sign_in(client, "page")
    dests = [await f.destination(session, f"P{i}", *COLA) for i in range(5)]
    made = [(await _footprint(client, u, d))["id"] for d in dests]
    for d in dests[::2]:
        await _deactivate(session, d)
    seen, cursor = [], None
    while True:
        page = await _get(client, u, "footprints", limit=2, **({"cursor": cursor} if cursor else {}))
        assert len(page["items"]) <= 2
        seen += [i["id"] for i in page["items"]]
        if not (cursor := page["next_cursor"]):
            break
    assert seen == made[::-1]


async def test_history_is_not_public(client, session):
    owner, other = await sign_in(client, "own"), await sign_in(client, "oth")
    await consent(client, owner, "community_sharing")
    d = await f.destination(session, "Restricted", *COLA, photo=True)
    await _footprint(client, owner, d, share_with_community=True)
    await _deactivate(session, d)

    for params in ({"destination_id": str(d)}, {"lat": COLA[0], "lon": COLA[1]}):
        assert (await client.get("/api/v1/footprints/community", params=params)).json()["items"] == []
    assert (await _get(client, other, "footprints"))["items"] == []
    assert (await _get(client, other, "wishlist"))["items"] == []
    assert (await client.get(f"/api/v1/destinations/{d}")).status_code == 404
    assert (await client.put(f"/api/v1/wishlist/{d}", headers=other["headers"])).status_code == 404
    r = await client.post("/api/v1/footprints", json={"destination_id": str(d), **fix()}, headers=other["headers"])
    assert r.status_code == 404


async def test_merge_moves_records_and_keeps_wishlist_unique(client, session):
    both, only, removed = [await sign_in(client, s) for s in ("both", "only", "removed")]
    old = await f.destination(session, "Duplicate", *COLA)
    new = await f.destination(session, "Survivor", *COLA)
    made = await _footprint(client, both, old)
    for user, d in ((both, old), (both, new), (only, old), (removed, old), (removed, new)):
        assert (await client.put(f"/api/v1/wishlist/{d}", headers=user["headers"])).status_code == 200
    await client.delete(f"/api/v1/wishlist/{new}", headers=removed["headers"])
    token = (await _get(client, only, "wishlist"))["sync_token"]

    await _deactivate(session, old, "merged")
    await reassign_destination(session, old, new)
    await reassign_destination(session, old, new)  # idempotent
    await session.commit()

    items = (await _get(client, both, "footprints"))["items"]
    assert [(i["id"], i["destination"]["id"]) for i in items] == [(made["id"], str(new))]
    for user in (both, only, removed):
        assert [i["destination_id"] for i in (await _get(client, user, "wishlist"))["items"]] == [str(new)]
    delta = (await _get(client, only, "wishlist", since=token))["items"]
    assert {(i["destination_id"], i["saved"]) for i in delta} == {(str(old), False), (str(new), True)}


async def test_merge_requires_a_recorded_merge_and_an_active_survivor(session):
    a = await f.destination(session, "A", *COLA)
    b = await f.destination(session, "B", *COLA)
    for setup, args in ((None, (a, b)), ("source_removed", (a, b)), ("merged", (a, a)), ("merged", (a, uuid.uuid4()))):
        if setup:
            await _deactivate(session, a, setup)
        with pytest.raises(ValueError):
            await reassign_destination(session, *args)
    await _deactivate(session, b)
    with pytest.raises(ValueError):
        await reassign_destination(session, a, b)
    assert await session.scalar(select(Destination.status).where(Destination.id == b)) == "inactive"


async def test_merge_keeps_the_earned_point_and_does_not_award_it_twice(client, session):
    u = await sign_in(client, "creator")
    uid = uuid.UUID(u["user"]["id"])
    application = CreatorApplication(
        user_id=uid,
        full_name="TEST",
        contact_email="t@example.test",
        x_handle="t",
        audience_range="under_1k",
        terms_version="t",
        status="approved",
    )
    session.add(application)
    await session.flush()
    session.add(Creator(user_id=uid, application_id=application.id, referral_code="TEST-CODE-1"))
    await session.commit()
    old = await f.destination(session, "Duplicate", *COLA)
    new = await f.destination(session, "Survivor", *COLA)
    made = await _footprint(client, u, old)
    assert made["points_awarded"] == 1

    await _deactivate(session, old, "merged")
    await reassign_destination(session, old, new)
    await session.commit()
    assert (await _get(client, u, "footprints"))["items"][0]["points_awarded"] == 1
    assert (await _footprint(client, u, new))["points_awarded"] == 0
    assert await balance(session, uid) == 1
    assert (await client.delete(f"/api/v1/footprints/{made['id']}", headers=u["headers"])).status_code == 204
    assert await balance(session, uid) == 0
