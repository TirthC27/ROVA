from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from tests import factories as f
from tests.conftest import consent, sign_in

COLA = (15.0469, 73.9750)


def fix(lat=COLA[0], lon=COLA[1], minutes_ago=1, acc=20) -> dict:
    return {
        "current_lat": lat,
        "current_lon": lon,
        "accuracy_m": acc,
        "observed_at": (datetime.now(UTC) - timedelta(minutes=minutes_ago)).isoformat(),
    }


async def test_wishlist_sync_with_tombstones(client, session):
    a = await f.destination(session, "A", *COLA)
    b = await f.destination(session, "B", COLA[0] + 0.01, COLA[1])
    u = await sign_in(client, "w1")
    h = u["headers"]
    assert (await client.put(f"/api/v1/wishlist/{a}", headers=h)).status_code == 200
    assert (await client.put(f"/api/v1/wishlist/{a}", headers=h)).status_code == 200  # idempotent
    await client.put(f"/api/v1/wishlist/{b}", headers=h)
    page = (await client.get("/api/v1/wishlist", headers=h)).json()
    assert {i["destination_id"] for i in page["items"]} == {str(a), str(b)}
    token = page["sync_token"]
    assert (await client.delete(f"/api/v1/wishlist/{a}", headers=h)).status_code == 204
    delta = (await client.get("/api/v1/wishlist", params={"since": token}, headers=h)).json()
    assert [(i["destination_id"], i["saved"], i["destination"]) for i in delta["items"]] == [(str(a), False, None)]
    assert (await client.put(f"/api/v1/wishlist/{uuid.uuid4()}", headers=h)).status_code == 404


async def test_wishlist_is_user_scoped(client, session):
    a = await f.destination(session, "A", *COLA)
    u1, u2 = await sign_in(client, "w2"), await sign_in(client, "w3")
    await client.put(f"/api/v1/wishlist/{a}", headers=u1["headers"])
    assert (await client.get("/api/v1/wishlist", headers=u2["headers"])).json()["items"] == []
    await client.delete(f"/api/v1/wishlist/{a}", headers=u2["headers"])  # cannot affect u1
    assert len((await client.get("/api/v1/wishlist", headers=u1["headers"])).json()["items"]) == 1


async def test_footprint_verification_and_privacy(client, session):
    d = await f.destination(session, "Cola", *COLA)
    u = await sign_in(client, "fp1")
    h = u["headers"]
    far = await client.post("/api/v1/footprints", json={"destination_id": str(d), **fix(15.2, 74.2)}, headers=h)
    assert far.status_code == 201 and far.json()["location_verified"] is False
    old = await client.post("/api/v1/footprints", json={"destination_id": str(d), **fix(minutes_ago=90)}, headers=h)
    assert old.json()["location_verified"] is False
    body = {
        "destination_id": str(d),
        **fix(),
        "experience_tags": ["peaceful", "beautiful_views"],
        "review": "Peaceful at sunset.",
        "share_with_community": True,
    }
    r = await client.post("/api/v1/footprints", json=body, headers=h)
    assert r.status_code == 403 and r.json()["code"] == "consent_required"
    await consent(client, u, "community_sharing")
    r = await client.post("/api/v1/footprints", json=body, headers=h)
    assert r.status_code == 201 and r.json()["visibility"] == "community" and r.json()["location_verified"]
    r2 = await client.post("/api/v1/footprints", json={**body, **fix(15.2, 74.2)}, headers=h)
    assert r2.status_code == 422 and r2.json()["code"] == "location_not_verified"
    for invalid in ({"sticker_id": "not_in_registry"}, {"review": "x" * 101}):
        assert (await client.post("/api/v1/footprints", json={**body, **invalid}, headers=h)).status_code == 422
    bad = await client.post("/api/v1/footprints", json={**body, "experience_tags": ["group_trip"]}, headers=h)
    assert bad.status_code == 422
    cols = {
        c[0]
        for c in await f.raw(
            session, "select column_name from information_schema.columns where table_name='footprints'"
        )
    }
    assert cols.isdisjoint({"lat", "lon", "location", "current_lat"})


async def test_community_feed_is_anonymous_and_reactions(client, session):
    d = await f.destination(session, "Cola", *COLA)
    author, reader = await sign_in(client, "fp2", name="Secret Name"), await sign_in(client, "fp3")
    await consent(client, author, "community_sharing")
    r = await client.post(
        "/api/v1/footprints",
        json={
            "destination_id": str(d),
            **fix(),
            "share_with_community": True,
            "experience_tags": ["hidden_gem"],
            "sticker_id": "beach",
            "review": "x" * 100,
        },
        headers=author["headers"],
    )
    fid = r.json()["id"]
    feed = await client.get("/api/v1/footprints/community", params={"lat": COLA[0], "lon": COLA[1]})
    assert feed.status_code == 200
    txt = feed.text
    assert "Secret Name" not in txt and author["user"]["id"] not in txt
    item = feed.json()["items"][0]
    assert item["sticker_id"] == "beach" and len(item["review"]) == 100
    assert item["verified"] is True and len(item["visited_on"]) == 10  # date only
    disc = (
        await client.get("/api/v1/footprints/community", params={"lat": COLA[0], "lon": COLA[1], "sort": "discoveries"})
    ).json()
    assert len(disc["items"]) == 1
    for sort in ("nearby", "recent"):
        response = await client.get(
            "/api/v1/footprints/community", params={"lat": COLA[0], "lon": COLA[1], "sort": sort}
        )
        assert response.json()["items"][0]["id"] == fid
    same = f"/api/v1/footprints/{fid}/reactions/same_experience"
    for _ in range(2):
        assert (await client.put(same, headers=reader["headers"])).json()["same_experience_count"] == 1
    assert (await client.delete(same, headers=reader["headers"])).json()["same_experience_count"] == 0
    rr = await client.put(f"/api/v1/footprints/{fid}/reactions/helpful", headers=reader["headers"])
    assert rr.json() == {"same_experience_count": 0, "helpful_count": 1, "my_reactions": ["helpful"]}
    await client.put(f"/api/v1/footprints/{fid}/reactions/helpful", headers=reader["headers"])
    assert (
        await client.put(f"/api/v1/footprints/{fid}/reactions/helpful", headers=author["headers"])
    ).status_code == 403
    summary = (await client.get("/api/v1/footprints/community/summary", params={"destination_id": str(d)})).json()
    assert summary["suppressed"] is True and summary["footprint_count"] is None  # 1 < k=3


async def test_footprint_idor(client, session):
    d = await f.destination(session, "Cola", *COLA)
    owner, other = await sign_in(client, "fp4"), await sign_in(client, "fp5")
    fid = (
        await client.post("/api/v1/footprints", json={"destination_id": str(d), **fix()}, headers=owner["headers"])
    ).json()["id"]
    assert (await client.delete(f"/api/v1/footprints/{fid}", headers=other["headers"])).status_code == 404
    assert (
        await client.patch(f"/api/v1/footprints/{fid}", json={"review": "x"}, headers=other["headers"])
    ).status_code == 404
    assert (await client.get("/api/v1/footprints", headers=other["headers"])).json()["items"] == []


async def test_notifications_and_push_tokens(client, session):
    from app.core import jobs
    from app.domains.notifications.fcm import SendResult, set_sender
    from app.domains.notifications.service import create_notification

    u, other = await sign_in(client, "n1"), await sign_in(client, "n2")
    uid = uuid.UUID(u["user"]["id"])
    await consent(client, u, "push_notifications")
    assert (
        await client.put("/api/v1/devices/push-token", json={"token": "fcm-token-" + "a" * 30}, headers=u["headers"])
    ).status_code == 204
    await client.put("/api/v1/devices/push-token", json={"token": "fcm-token-" + "b" * 30}, headers=u["headers"])

    sent: list[str] = []

    class Sender:
        async def send(self, token, title, body, data):
            sent.append(token)
            return (
                SendResult("invalid_token", error="UNREGISTERED")
                if token.endswith("b" * 30)
                else SendResult("sent", message_id="projects/x/messages/1")
            )

    set_sender(Sender())
    assert await create_notification(
        session, uid, "support", "Hello", "Body", deep_link="rova://notifications", dedupe_key="k1"
    )
    assert not await create_notification(session, uid, "support", "Hello", "Body", dedupe_key="k1")  # deduped
    await session.commit()
    assert await jobs.run_one("test-worker")
    assert sorted(sent) == sorted(["fcm-token-" + "a" * 30, "fcm-token-" + "b" * 30])
    statuses = sorted(r[0] for r in await f.raw(session, "select status from push_deliveries"))
    assert statuses == ["invalid_token", "sent"]
    invalid = await f.raw(session, "select count(*) from push_tokens where invalidated_at is not null")
    assert invalid == [(1,)]

    page = (await client.get("/api/v1/notifications", headers=u["headers"])).json()
    nid = page["items"][0]["id"]
    assert page["unread_count"] == 1
    assert (await client.post(f"/api/v1/notifications/{nid}/read", headers=other["headers"])).status_code == 404
    assert (await client.post(f"/api/v1/notifications/{nid}/read", headers=u["headers"])).status_code == 204
    assert (await client.get("/api/v1/notifications", headers=u["headers"])).json()["unread_count"] == 0

    # logout invalidates that session's push tokens
    await client.post("/api/v1/auth/logout", headers=u["headers"])
    assert await f.raw(session, "select count(*) from push_tokens where invalidated_at is null") == [(0,)]


async def test_push_skipped_when_not_configured(client, session):
    from app.core import jobs
    from app.domains.notifications.service import create_notification

    u = await sign_in(client, "n3")
    await consent(client, u, "push_notifications")
    await client.put("/api/v1/devices/push-token", json={"token": "fcm-token-" + "c" * 30}, headers=u["headers"])
    await create_notification(session, uuid.UUID(u["user"]["id"]), "support", "Hi", "There")
    await session.commit()
    await jobs.run_one("w")
    assert await f.raw(session, "select status, last_error from push_deliveries") == [
        ("skipped", "push_not_configured")
    ]


async def test_notification_preferences_and_deeplink_validation(client, session):
    import pytest

    from app.domains.notifications.service import create_notification

    u = await sign_in(client, "n4")
    r = await client.patch(
        "/api/v1/notifications/preferences",
        json={"community_activity": False, "quiet_hours_start": "22:00"},
        headers=u["headers"],
    )
    assert r.status_code == 200 and r.json()["community_activity"] is False
    assert (
        await client.patch(
            "/api/v1/notifications/preferences", json={"quiet_hours_start": "25:00"}, headers=u["headers"]
        )
    ).status_code == 422
    with pytest.raises(ValueError):
        await create_notification(
            session, uuid.UUID(u["user"]["id"]), "support", "x", "y", deep_link="https://evil.example"
        )
    assert not await create_notification(
        session, uuid.UUID(u["user"]["id"]), "community", "x", "y", preference="community_activity"
    )


async def test_support_contact_and_requests(client):
    c = (await client.get("/api/v1/support/contact")).json()
    assert c["travel_agency_email"] is None  # owner has not supplied it; never invented
    r = await client.post(
        "/api/v1/support", json={"category": "maps", "subject": "Download", "message": "Map download stalls at 40%."}
    )
    assert r.status_code == 422 and r.json()["field_errors"][0]["field"] == "contact_email"
    r = await client.post(
        "/api/v1/support",
        json={
            "category": "maps",
            "subject": "Download",
            "message": "Map download stalls at 40%.",
            "contact_email": "me@example.com",
        },
    )
    assert r.status_code == 201
