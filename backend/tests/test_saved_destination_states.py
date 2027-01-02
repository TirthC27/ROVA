"""FINDING-1001: a saved entry outlives its destination's availability and says what that destination is now, and
nothing links to a destination that cannot be opened. Synthetic fixtures only."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.domains.crowds import engine
from app.domains.crowds.models import CrowdAlertSubscription
from app.domains.discovery.models import DestinationPublication
from app.domains.notifications.models import Notification
from tests import factories as f
from tests.conftest import consent, sign_in
from tests.test_publication_paths import current_condition

API = "/api/v1"
LAT, LON = 15.4909, 73.8278


async def saver(client, session, sub: str = "traveller") -> tuple[dict, str]:  # noqa: ANN001
    d = str(await f.destination(session, "Saved Beach", LAT, LON, photo=True, hidden_gem=True))
    u = await sign_in(client, sub)
    assert (await client.put(f"{API}/wishlist/{d}", headers=u["headers"])).status_code == 200
    return u, d


async def set_status(session, d: str, status: str, reason: str | None = None) -> None:  # noqa: ANN001
    await f.raw(
        session, "update destinations set status = :st, inactive_reason = :r where id = :id", st=status, r=reason, id=d
    )
    await session.commit()


async def review(session, d: str, status: str, suitability: str = "unreviewed") -> None:  # noqa: ANN001
    row = await session.get(DestinationPublication, uuid.UUID(d))
    if row is None:
        row = DestinationPublication(destination_id=uuid.UUID(d))
        session.add(row)
    row.status, row.visitor_suitability = status, suitability
    await session.commit()


async def entry(client, u: dict, **params: str) -> dict:  # noqa: ANN001
    r = await client.get(f"{API}/wishlist", params=params, headers=u["headers"])
    assert r.status_code == 200, r.text
    (item,) = r.json()["items"]
    return item


def identity_only(item: dict) -> None:
    s = item["destination"]
    assert s["name"] == "TEST Saved Beach"
    assert (s["primary_photo"], s["crowd"], s["is_hidden_gem"], s["boundary_type"]) == (None, None, False, "none")


@pytest.mark.parametrize(
    ("reason", "availability"),
    [("source_removed", "temporarily_unavailable"), (None, "withdrawn"), ("merged", "merged")],
)
async def test_an_inactive_destination_keeps_the_entry(client, session, reason, availability):  # noqa: ANN001
    u, d = await saver(client, session)
    before = await entry(client, u)
    assert (before["saved"], before["availability"]) == (True, "available")
    assert before["destination"]["primary_photo"] is not None and before["destination"]["is_hidden_gem"]

    await set_status(session, d, "inactive", reason)
    item = await entry(client, u)
    assert (item["destination_id"], item["saved"], item["availability"]) == (d, True, availability)
    identity_only(item)
    assert (await client.get(f"{API}/destinations/{d}")).status_code == 404

    await set_status(session, d, "active")  # the same entry, with nothing done by the user
    assert await entry(client, u) == before


@pytest.mark.parametrize(
    ("publication_status", "availability"),
    [
        (None, "temporarily_unavailable"),
        ("draft", "temporarily_unavailable"),
        ("in_review", "temporarily_unavailable"),
        ("unpublished", "withdrawn"),
        ("rejected", "withdrawn"),
        ("published", "available"),
    ],
)
async def test_publication_decides_the_state_with_the_filter_on(
    client,  # noqa: ANN001
    session,  # noqa: ANN001
    monkeypatch,  # noqa: ANN001
    publication_status,  # noqa: ANN001
    availability,  # noqa: ANN001
):
    u, d = await saver(client, session)
    if publication_status:
        await review(session, d, publication_status)
    monkeypatch.setattr(get_settings(), "publication_filter_enabled", True)
    item = await entry(client, u)
    assert (item["saved"], item["availability"]) == (True, availability)
    assert (item["destination"] is None) == (availability != "available")  # active but not served: no details


@pytest.mark.parametrize("status", ["active", "inactive"])
async def test_a_private_residence_keeps_the_entry_without_details(client, session, status):  # noqa: ANN001
    u, d = await saver(client, session)
    await review(session, d, "in_review", "private_residence")
    await set_status(session, d, status)
    item = await entry(client, u)
    assert (item["saved"], item["availability"], item["destination"]) == (True, "withdrawn", None)
    if status == "active":  # saving it again does not bring the details back either
        r = await client.put(f"{API}/wishlist/{d}", headers=u["headers"])
        assert (r.json()["availability"], r.json()["destination"]) == ("withdrawn", None)


async def test_only_removing_the_entry_makes_a_tombstone(client, session):  # noqa: ANN001
    u, d = await saver(client, session)
    token = (await client.get(f"{API}/wishlist", headers=u["headers"])).json()["sync_token"]
    await set_status(session, d, "inactive", "source_removed")
    # The delta holds entry changes only: a state change is read by a sync without `since`.
    r = await client.get(f"{API}/wishlist", params={"since": token}, headers=u["headers"])
    assert r.json()["items"] == []
    assert (await client.delete(f"{API}/wishlist/{d}", headers=u["headers"])).status_code == 204
    item = await entry(client, u, since=token)
    assert (item["saved"], item["destination"], item["availability"]) == (False, None, "temporarily_unavailable")
    assert (await client.get(f"{API}/wishlist", headers=u["headers"])).json()["items"] == []


@pytest.mark.parametrize("reason", ["source_removed", None, "merged"])
async def test_nothing_links_to_a_destination_that_cannot_be_opened(client, session, reason):  # noqa: ANN001
    d = str(await f.destination(session, "Linked Beach", LAT, LON))
    u = await sign_in(client, "traveller")
    for purpose in ("community_sharing", "crowd_alerts"):
        await consent(client, u, purpose)
    h = u["headers"]
    r = await client.post(f"{API}/crowd-alerts", json={"destination_id": d, "trigger_level": "low"}, headers=h)
    assert r.status_code == 201, r.text
    tip = {
        "category": "transport",
        "title": "Last bus",
        "body": "Leaves early",
        "location_label": "Harbour stop",
        "destination_id": d,
        "lat": LAT,
        "lon": LON,
        "current_lat": LAT,
        "current_lon": LON,
        "current_accuracy_m": 10,
    }
    assert (await client.post(f"{API}/local-awareness", json=tip, headers=h)).status_code == 201

    async def post() -> dict:
        r = await client.get(f"{API}/local-awareness", params={"lat": LAT, "lon": LON})
        (item,) = r.json()["items"]
        return item

    async def notification() -> dict:
        (item,) = (await client.get(f"{API}/notifications", headers=h)).json()["items"]
        return item

    await current_condition(session, d)
    assert await engine.evaluate_alerts(session) == 1
    await session.commit()
    link = f"rova://destinations/{d}"
    assert (await notification())["deep_link"] == link

    await set_status(session, d, "inactive", reason)
    await f.raw(session, "update crowd_alert_subscriptions set last_notified_at = null, last_notified_level = null")
    await f.raw(session, "update crowd_conditions set as_of = now()")
    await session.commit()
    assert await engine.evaluate_alerts(session) == 0
    sent = await notification()
    assert (sent["deep_link"], sent["title"]) == (None, "TEST Linked Beach is quiet right now")
    assert await session.scalar(select(Notification.deep_link)) == link  # the stored record is unchanged
    item = await post()
    assert (item["title"], item["destination_id"]) == ("Last bus", None)
    # The subscription stays on the same destination: listed, removable, and no other destination is followed.
    assert await session.scalar(select(CrowdAlertSubscription.destination_id)) == uuid.UUID(d)
    (sub,) = (await client.get(f"{API}/crowd-alerts", headers=h)).json()
    assert sub["destination_id"] == d

    await set_status(session, d, "active")
    assert (await notification())["deep_link"] == link
    assert (await post())["destination_id"] == d
