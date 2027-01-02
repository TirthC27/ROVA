"""Publication gate (T03): with ROVA_PUBLICATION_FILTER_ENABLED on, every public path serves published destinations
only; with it off, nothing changes. Synthetic venues on real PostGIS; the paid provider is a counting fake."""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.crowds import engine
from app.domains.crowds.besttime import service as bt
from app.domains.crowds.models import CrowdCondition, CrowdObservation, VenuePresence
from app.domains.discovery import service as discovery
from app.domains.discovery.models import Destination, DestinationPublication
from app.domains.engagement.models import WishlistItem
from tests import factories as f
from tests.besttime.test_service import GOA, PerVenueClient, _dest, fake  # noqa: F401  (fixture)
from tests.conftest import authorize_location, consent, sign_in
from tests.test_geofences import CELL, LAT, LON, cell, ids, venue
from tests.test_presence import URL as PRESENCE
from tests.test_presence import adult, event, version_of

API = "/api/v1"
BBOX = f"{LON - 0.05},{LAT - 0.05},{LON + 0.05},{LAT + 0.05}"


@pytest.fixture
def filter_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "publication_filter_enabled", True)


async def set_publication(session, destination_id: uuid.UUID, status: str = "published") -> None:  # noqa: ANN001
    """Writes the record directly: these tests are about reads (set_status has its own tests)."""
    row = await session.get(DestinationPublication, destination_id)
    if row is None:
        session.add(DestinationPublication(destination_id=destination_id, status=status))
    else:
        row.status = status
    await session.commit()


async def pair(session) -> tuple[str, str]:  # noqa: ANN001
    """A published venue and a draft one about 300 m away, same category."""
    shown = await venue(session, "Harbour Open Beach")
    hidden = await venue(session, "Harbour Draft Beach", lat=LAT + 0.003)
    await set_publication(session, shown)
    await set_publication(session, hidden, "draft")
    return str(shown), str(hidden)


async def current_condition(session, destination_id: str, level: str = "low") -> None:  # noqa: ANN001
    now = utcnow()
    session.add(
        CrowdCondition(
            destination_id=uuid.UUID(destination_id),
            status="estimated",
            level=level,
            basis="rova_contributor_sample",
            confidence="low",
            as_of=now,
            valid_until=now + timedelta(minutes=20),
            computed_at=now,
        )
    )
    await session.commit()


async def listed(client) -> set[str]:  # noqa: ANN001
    r = await client.get(f"{API}/destinations", params={"lat": LAT, "lon": LON, "radius_m": 5000})
    assert r.status_code == 200, r.text
    return {i["id"] for i in r.json()["items"]}


async def searched(client, q: str) -> set[str]:  # noqa: ANN001
    r = await client.get(f"{API}/search", params={"q": q, "type": "destination"})
    assert r.status_code == 200, r.text
    return {i["destination"]["id"] for i in r.json()["items"]}


async def test_filter_off_serves_unpublished_and_unrecorded_destinations(client, session):  # noqa: ANN001
    shown, hidden = await pair(session)
    unrecorded = str(await venue(session, "Harbour New Beach", lat=LAT - 0.003))
    everything = {shown, hidden, unrecorded}
    assert await listed(client) == everything
    assert await searched(client, "TEST Harbour") == everything
    assert ids(await cell(client)) == everything
    for d in everything:
        assert (await client.get(f"{API}/destinations/{d}")).status_code == 200
    r = await client.get(f"{API}/destinations/{hidden}/boundary")
    assert r.headers["cache-control"] == "public, max-age=3600"
    r = await client.get(f"{API}/geofences", params={"cell": CELL})
    assert r.headers["cache-control"] == "public, max-age=86400"


async def test_lists_details_related_and_search_serve_published_only(client, session, filter_on):  # noqa: ANN001
    shown, hidden = await pair(session)
    other = str(await venue(session, "Harbour Second Beach", lat=LAT - 0.003))
    await set_publication(session, uuid.UUID(other))
    unrecorded = str(await venue(session, "Harbour New Beach", lat=LAT - 0.006))  # no publication row at all

    assert await listed(client) == {shown, other}
    r = await client.get(f"{API}/destinations", params={"bbox": BBOX})
    assert {i["id"] for i in r.json()["items"]} == {shown, other}
    r = await client.get(f"{API}/explore", params={"lat": LAT, "lon": LON})
    assert {i["id"] for s in r.json()["sections"] for i in s["items"]} == {shown, other}
    gems = await discovery.nearby(session, LAT, LON, 5000, 20, hidden_gems_only=True)
    assert gems == []

    detail = await client.get(f"{API}/destinations/{shown}")
    assert [x["id"] for x in detail.json()["related"]] == [other]
    assert detail.headers["cache-control"] == "private, no-cache"
    boundary = await client.get(f"{API}/destinations/{shown}/boundary")
    assert boundary.status_code == 200 and boundary.headers["cache-control"] == "public, no-cache"
    for d in (hidden, unrecorded):
        assert (await client.get(f"{API}/destinations/{d}")).status_code == 404
        assert (await client.get(f"{API}/destinations/{d}/boundary")).status_code == 404

    # Prefix (2 characters), fuzzy short and fuzzy long queries.
    for q in ("TE", "TEST", "TEST Harbour Beach"):
        assert await searched(client, q) == {shown, other}, q
    assert set(await discovery.destinations_by_ids(session, [uuid.UUID(shown), uuid.UUID(hidden)])) == {
        uuid.UUID(shown)
    }


async def test_search_still_finds_the_published_among_many_unpublished_names(client, session, filter_on):  # noqa: ANN001
    for i in range(90):  # more identical names than the KNN window holds
        await f.destination(session, "Lantern Point", LAT + 0.0001 * i, LON)
    shown = str(await venue(session, "Lantern Point Lighthouse Walk"))
    await set_publication(session, uuid.UUID(shown))
    assert await searched(client, "TEST") == {shown}
    assert await searched(client, "TEST Lantern Point") == {shown}


async def test_withdrawal_applies_to_cached_search_cells_and_validators(client, session, filter_on):  # noqa: ANN001
    shown, hidden = await pair(session)
    assert await searched(client, "TEST Harbour") == {shown}  # ranking now cached
    first = await client.get(f"{API}/geofences", params={"cell": CELL})
    assert {v["venue_id"] for v in first.json()["venues"]} == {shown}  # cell body now cached
    assert first.headers["cache-control"] == "public, no-cache"
    detail = await client.get(f"{API}/destinations/{shown}")

    await set_publication(session, uuid.UUID(shown), "unpublished")
    assert await searched(client, "TEST Harbour") == set()
    again = await client.get(
        f"{API}/geofences", params={"cell": CELL}, headers={"If-None-Match": first.headers["etag"]}
    )
    assert again.status_code == 200 and again.json()["venues"] == []
    r = await client.get(f"{API}/destinations/{shown}", headers={"If-None-Match": detail.headers["etag"]})
    assert r.status_code == 404
    assert await listed(client) == set()

    await set_publication(session, uuid.UUID(shown))
    assert ids(await cell(client)) == {shown}


async def test_crowd_reads_serve_published_only(client, session, filter_on, monkeypatch):  # noqa: ANN001
    shown, hidden = await pair(session)
    await current_condition(session, shown)
    await current_condition(session, hidden)

    r = await client.get(f"{API}/crowds/conditions", params={"bbox": BBOX})
    assert {i["destination_id"] for i in r.json()["items"]} == {shown}
    items = (await client.get(f"{API}/crowds/conditions", params={"destination_id": [shown, hidden]})).json()["items"]
    assert items[0]["level"] == "low"
    assert (items[1]["status"], items[1]["level"], items[1]["reason"], items[1]["source"]) == (
        "unavailable",
        None,
        "no_recent_data",
        None,
    )
    r = await client.get(f"{API}/crowds/heatmap", params={"bbox": BBOX})
    assert {c["destination_id"] for c in r.json()["cells"]} == {shown}
    assert (await client.get(f"{API}/crowds/typical-week", params={"destination_id": hidden})).status_code == 404
    assert (await client.get(f"{API}/quiet-nearby", params={"destination_id": hidden})).status_code == 404
    r = await client.get(f"{API}/quiet-nearby", params={"lat": LAT, "lon": LON})
    assert {a["destination_id"] for a in r.json()["alternatives"]} == {shown}
    r = await client.get(f"{API}/quiet-nearby", params={"destination_id": shown})
    assert r.status_code == 200 and r.json()["alternatives"] == [] and r.json()["availability"] == "no_candidates"

    from app.domains.billing.models import Entitlement

    u = await sign_in(client, "plus")
    session.add(
        Entitlement(
            user_id=uuid.UUID(u["user"]["id"]),
            source="admin_grant",
            status="active",
            is_paid=False,
            starts_at=utcnow() - timedelta(minutes=1),
            ends_at=utcnow() + timedelta(days=1),
        )
    )
    await session.commit()
    path = f"{API}/crowds/predictions"
    assert (await client.get(path, params={"destination_id": hidden}, headers=u["headers"])).status_code == 404
    assert (await client.get(path, params={"destination_id": shown}, headers=u["headers"])).status_code == 200

    monkeypatch.setattr(get_settings(), "presence_public_enabled", True)
    for _ in range(12):
        for d in (shown, hidden):
            session.add(
                VenuePresence(
                    contributor_hash=uuid.uuid4().bytes * 2,
                    destination_id=uuid.UUID(d),
                    confirmed_at=utcnow(),
                    expires_at=utcnow() + timedelta(minutes=30),
                    accuracy_band="high",
                )
            )
    await session.commit()
    assert (await client.get(PRESENCE, params={"destination_id": shown})).json()["status"] == "available"
    r = (await client.get(PRESENCE, params={"destination_id": hidden})).json()
    assert (r["status"], r["reason"], r["contributor_band"]) == ("insufficient_data", "below_threshold", None)


async def test_presence_and_observations_are_attributed_to_published_only(client, session, filter_on):  # noqa: ANN001
    shown, hidden = await pair(session)
    u = await adult(client, "walker")
    now = utcnow()
    window = now.replace(minute=now.minute - now.minute % 5, second=0, microsecond=0).isoformat()
    r = await client.post(
        PRESENCE,
        json=event(uuid.UUID(hidden), await version_of(session, uuid.UUID(hidden)), window),
        headers=u["headers"],
    )
    assert r.status_code == 422 and r.json()["code"] == "venue_not_eligible"
    r = await client.post(
        PRESENCE,
        json=event(uuid.UUID(shown), await version_of(session, uuid.UUID(shown)), window),
        headers=u["headers"],
    )
    assert r.status_code == 200 and r.json()["status"] == "accepted", r.text

    await authorize_location(client, u)
    fix = {"observed_at": utcnow().isoformat(), "accuracy_m": 10}
    body = {"observations": [{"lat": LAT + 0.003, "lon": LON, **fix}, {"lat": LAT, "lon": LON, **fix}]}
    r = await client.post(f"{API}/crowds/observations", json=body, headers=u["headers"])
    assert r.json() == {"accepted": 1, "discarded": 1}, r.text
    assert set(await session.scalars(select(CrowdObservation.destination_id))) == {uuid.UUID(shown)}


async def test_user_relationships_survive_withdrawal(client, session, filter_on):  # noqa: ANN001
    shown, hidden = await pair(session)
    u = await sign_in(client, "traveller")
    for purpose in ("community_sharing", "crowd_alerts"):
        await consent(client, u, purpose)
    h = u["headers"]
    assert (await client.put(f"{API}/wishlist/{hidden}", headers=h)).status_code == 404
    assert (await client.put(f"{API}/wishlist/{shown}", headers=h)).status_code == 200
    footprint = {
        "destination_id": shown,
        "current_lat": LAT,
        "current_lon": LON,
        "accuracy_m": 10,
        "observed_at": utcnow().isoformat(),
        "share_with_community": True,
    }
    assert (await client.post(f"{API}/footprints", json=footprint, headers=h)).status_code == 201
    r = await client.post(f"{API}/footprints", json={**footprint, "destination_id": hidden}, headers=h)
    assert r.status_code == 404
    r = await client.post(f"{API}/crowd-alerts", json={"destination_id": hidden, "trigger_level": "low"}, headers=h)
    assert r.status_code == 404
    r = await client.post(f"{API}/crowd-alerts", json={"destination_id": shown, "trigger_level": "low"}, headers=h)
    assert r.status_code == 201, r.text
    tip = {
        "category": "transport",
        "title": "Last bus",
        "body": "Leaves early",
        "location_label": "Harbour stop",
        "lat": LAT,
        "lon": LON,
        "current_lat": LAT,
        "current_lon": LON,
        "current_accuracy_m": 10,
    }
    r = await client.post(f"{API}/local-awareness", json={**tip, "destination_id": hidden}, headers=h)
    assert r.status_code == 404
    r = await client.post(f"{API}/local-awareness", json={**tip, "destination_id": shown}, headers=h)
    assert r.status_code == 201 and r.json()["destination_id"] == shown, r.text

    community = await client.get(f"{API}/footprints/community", params={"lat": LAT, "lon": LON})
    assert [i["destination"]["id"] for i in community.json()["items"]] == [shown]

    await set_publication(session, uuid.UUID(shown), "unpublished")
    await current_condition(session, shown)

    # The saved place stays saved, as a historical summary marked unavailable: no photo, no crowd (the current
    # condition above is not served), no boundary or Hidden Gem flag.
    saved = (await client.get(f"{API}/wishlist", headers=h)).json()["items"]
    assert [(i["destination_id"], i["saved"], i["destination_available"]) for i in saved] == [(shown, True, False)]
    d = saved[0]["destination"]
    assert (d["id"], d["primary_photo"], d["crowd"], d["is_hidden_gem"], d["boundary_type"]) == (
        shown,
        None,
        None,
        False,
        "none",
    )
    mine = (await client.get(f"{API}/footprints", headers=h)).json()["items"]
    assert [(m["destination"]["id"], m["destination"]["primary_photo"], m["destination"]["crowd"]) for m in mine] == [
        (shown, None, None)
    ]
    assert [m["destination_available"] for m in mine] == [False]
    assert (await client.get(f"{API}/destinations/{shown}")).status_code == 404
    for params in ({"lat": LAT, "lon": LON}, {"destination_id": shown}):
        assert (await client.get(f"{API}/footprints/community", params=params)).json()["items"] == []
    r = (await client.get(f"{API}/footprints/community/summary", params={"destination_id": shown})).json()
    assert r["suppressed"] is True and r["footprint_count"] is None
    feed = (await client.get(f"{API}/local-awareness", params={"lat": LAT, "lon": LON})).json()["items"]
    assert [i["destination_id"] for i in feed] == [None]
    assert await engine.evaluate_alerts(session) == 0
    assert len((await client.get(f"{API}/crowd-alerts", headers=h)).json()) == 1
    assert await session.scalar(select(WishlistItem.destination_id)) == uuid.UUID(shown)

    await set_publication(session, uuid.UUID(shown))
    assert await engine.evaluate_alerts(session) == 1
    saved = (await client.get(f"{API}/wishlist", headers=h)).json()["items"]
    assert saved[0]["destination"]["id"] == shown
    assert saved[0]["destination_available"] is True
    # The user can remove a saved place whatever its state; the removal is a sync tombstone.
    await set_publication(session, uuid.UUID(shown), "unpublished")
    assert (await client.delete(f"{API}/wishlist/{shown}", headers=h)).status_code == 204
    assert (await client.get(f"{API}/wishlist", headers=h)).json()["items"] == []


async def test_own_footprints_of_a_deactivated_destination_stay_listed(client, session):  # noqa: ANN001
    shown = await venue(session, "Closing Beach")
    u = await sign_in(client, "traveller")
    body = {
        "destination_id": str(shown),
        "current_lat": LAT,
        "current_lon": LON,
        "accuracy_m": 10,
        "observed_at": utcnow().isoformat(),
    }
    assert (await client.post(f"{API}/footprints", json=body, headers=u["headers"])).status_code == 201
    await f.raw(session, "update destinations set status = 'inactive' where id = :i", i=shown)
    await session.commit()
    r = await client.get(f"{API}/footprints", headers=u["headers"])
    assert r.status_code == 200 and r.json()["items"][0]["destination"]["id"] == str(shown), r.text


async def test_no_paid_call_for_unpublished_destinations(client, session, filter_on, fake, monkeypatch):  # noqa: ANN001, F811
    did = await _dest(session)  # the name the fake provider matches
    params = {"destination_id": str(did), "fetch": "demand"}
    for path in ("crowds/conditions", "crowds/typical-week", "quiet-nearby"):
        assert (await client.get(f"{API}/{path}", params=params)).status_code == 404, path
    assert await discovery.destinations_by_ids(session, [did]) == {}
    entity = await session.get(Destination, did)
    out = await bt.ensure_fresh(session, entity, bt.Demand(trigger="refresh", want_live=True))
    assert out.live_reason == "unsupported_venue" and fake.calls == []

    await set_publication(session, did)
    assert (await client.get(f"{API}/crowds/conditions", params=params)).status_code == 200
    spent = len(fake.calls)
    assert spent > 0

    # Demand recorded while published must not be refreshed after the withdrawal.
    s = get_settings()
    monkeypatch.setattr(s, "besttime_proactive_live_enabled", True)
    monkeypatch.setattr(s, "besttime_proactive_hours_per_day", 24)
    monkeypatch.setattr(s, "besttime_hot_venue_requests_7d", 1)
    later = utcnow() + timedelta(hours=2)
    assert len(await bt.proactive_candidates(session, later)) == 1
    await set_publication(session, did, "unpublished")
    assert await bt.proactive_candidates(session, later) == []
    assert (await client.get(f"{API}/crowds/conditions", params=params)).status_code == 404
    cached = (await client.get(f"{API}/crowds/conditions", params={"destination_id": str(did)})).json()["items"][0]
    assert cached["status"] == "unavailable" and cached["source"] is None
    r = await client.get(f"{API}/crowds/heatmap", params={"bbox": "73.7,15.4,73.8,15.6"})
    assert r.json()["provider_cells"] == [] and len(fake.calls) == spent


async def test_quiet_nearby_enrichment_skips_unpublished_candidates(client, session, filter_on, fake):  # noqa: ANN001, F811
    provider = PerVenueClient(delay=0)
    bt.set_client(provider)
    origin = await _dest(session, "Reis Magos")
    open_ = await _dest(session, "Aguada", GOA[0] + 0.0003)
    await _dest(session, "Chapora", GOA[0] + 0.0006)  # unpublished, nearest after Aguada
    await set_publication(session, origin)
    await set_publication(session, open_)
    r = await client.get(f"{API}/quiet-nearby", params={"destination_id": str(origin), "fetch": "demand"})
    assert r.status_code == 200, r.text
    assert {a["destination_id"] for a in r.json()["alternatives"]} <= {str(open_)}
    assert provider.calls and not any("Chapora" in name for _, name in provider.calls)


async def test_administrators_still_manage_unpublished_destinations(client, session, filter_on):  # noqa: ANN001
    _, hidden = await pair(session)
    admin = await sign_in(client, "admin-user")
    await f.make_role(session, admin["user"]["id"])
    r = await client.patch(
        f"{API}/internal/admin/destinations/{hidden}", json={"is_hidden_gem": True}, headers=admin["headers"]
    )
    assert r.status_code == 200, r.text
