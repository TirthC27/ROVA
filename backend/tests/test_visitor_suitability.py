"""FIX A: a place a person reviewed as a private residence or as not for visitors is never recommended, with
ROVA_PUBLICATION_FILTER_ENABLED off or on. Names, categories and suspicions exclude nothing. Synthetic venues on real
PostGIS; the paid provider is a counting fake."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.crowds.besttime import service as bt
from app.domains.discovery.models import Destination, DestinationPublication
from app.domains.discovery.venues import review
from app.domains.discovery.venues.hygiene import VisitorSuitability
from tests.besttime.test_service import PerVenueClient, _dest, fake  # noqa: F401  (fixture)
from tests.conftest import consent, sign_in
from tests.test_geofences import LAT, LON, venue
from tests.test_publication_paths import API, BBOX, current_condition


@pytest.fixture(params=[False, True], ids=["filter_off", "filter_on"])
def filter_enabled(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> bool:
    monkeypatch.setattr(get_settings(), "publication_filter_enabled", request.param)
    return request.param


async def record(session, destination_id: uuid.UUID, **values: str) -> None:  # noqa: ANN001
    """Writes the publication record directly. A record that is `published` and excluded cannot be produced by a review
    (it withdraws), which is what shows that the exclusion does not depend on the publication status."""
    session.add(DestinationPublication(destination_id=destination_id, **values))
    await session.commit()


async def five_groups(session) -> dict[str, str]:  # noqa: ANN001
    """The groups of the catalogue correction, all within 1 km. The residence-like names are deliberate."""

    async def add(name: str, step: int, category: str = "beach") -> uuid.UUID:
        return await venue(session, name, lat=LAT + 0.0012 * step, category=category)

    places = {
        "private": await add("Lantern Shore House", 0),
        "not_visitor": await add("Lantern Depot Yard", 1),
        "heritage": await add("Lantern Governor's Residence", 2, "heritage_site"),
        "attraction": await add("Lantern Sunset Villa and Homestead", 3, "tourist_attraction"),
        "suspected": await add("Lantern Riverside Cottage", 4),
        "verified": await add("Lantern Open Beach", 5),
    }
    await record(session, places["private"], status="published", visitor_suitability="private_residence")
    await record(session, places["not_visitor"], status="published", visitor_suitability="not_visitor")
    for group in ("heritage", "attraction"):
        await record(session, places[group], status="published", visitor_suitability="public_visitor")
    # Pending review: queued by a person, suitability left unreviewed (`publication_admin.py submit --note`).
    await record(session, places["suspected"], status="in_review", review_note="suspected_residence")
    await record(session, places["verified"], status="published", visitor_suitability="public_visitor")
    return {group: str(d) for group, d in places.items()}


def recommended(places: dict[str, str], filter_enabled: bool) -> set[str]:
    groups = ["heritage", "attraction", "verified"]
    if not filter_enabled:
        groups.append("suspected")  # with the filter on it is not published, as any record pending review
    return {places[g] for g in groups}


async def listed(client, path: str, params: dict) -> set[str]:  # noqa: ANN001
    r = await client.get(f"{API}/{path}", params=params)
    assert r.status_code == 200, r.text
    body = r.json()
    if path == "explore":
        return {i["id"] for s in body["sections"] for i in s["items"]}
    if path == "search":
        return {i["destination"]["id"] for i in body["items"]}
    if path == "quiet-nearby":
        return {a["destination_id"] for a in body["alternatives"]}
    if path == "crowds/heatmap":
        return {c["destination_id"] for c in body["cells"]}
    if path == "crowds/conditions":
        return {i["destination_id"] for i in body["items"]}
    return {i["id"] for i in body["items"]}


async def test_reviewed_exclusions_never_appear_on_recommendation_paths(client, session, filter_enabled):  # noqa: ANN001
    places = await five_groups(session)
    for d in places.values():
        await current_condition(session, d)
    expected = recommended(places, filter_enabled)
    here = {"lat": LAT, "lon": LON}

    assert await listed(client, "destinations", {**here, "radius_m": 5000}) == expected
    assert await listed(client, "destinations", {"bbox": BBOX}) == expected
    assert await listed(client, "explore", here) == expected
    # Prefix (2 characters), fuzzy short and fuzzy long queries.
    for q in ("TE", "TEST", "TEST Lantern"):
        assert await listed(client, "search", {"q": q, "type": "destination"}) == expected, q
    assert await listed(client, "quiet-nearby", here) == expected
    assert await listed(client, "crowds/heatmap", {"bbox": BBOX}) == expected
    assert await listed(client, "crowds/conditions", {"bbox": BBOX}) == expected

    r = await client.get(f"{API}/quiet-nearby", params={"destination_id": places["verified"]})
    assert {a["destination_id"] for a in r.json()["alternatives"]} == expected - {places["verified"]}
    for group in ("private", "not_visitor"):
        r = await client.get(f"{API}/quiet-nearby", params={"destination_id": places[group]})
        assert r.status_code == 404, group
    detail = (await client.get(f"{API}/destinations/{places['verified']}")).json()
    # Related places share the category group, so the heritage site and the attraction are not among a beach's.
    others = {places[g] for g in ("verified", "heritage", "attraction")}
    assert {x["id"] for x in detail["related"]} == expected - others

    # Nothing is deactivated, deleted or reclassified.
    statuses = set(await session.scalars(select(Destination.status).where(Destination.name.like("TEST Lantern%"))))
    assert statuses == {"active"}
    suspected = await session.get(DestinationPublication, uuid.UUID(places["suspected"]))
    assert (suspected.status, suspected.visitor_suitability) == ("in_review", "unreviewed")


async def test_a_review_excludes_and_a_later_review_restores(client, session, filter_enabled):  # noqa: ANN001
    places = await five_groups(session)
    target = places["verified"]
    u = await sign_in(client, "traveller")
    await consent(client, u, "community_sharing")
    footprint = {
        "destination_id": target,
        "current_lat": LAT + 0.0012 * 5,
        "current_lon": LON,
        "accuracy_m": 10,
        "observed_at": utcnow().isoformat(),
        "share_with_community": True,
    }
    assert (await client.post(f"{API}/footprints", json=footprint, headers=u["headers"])).status_code == 201
    assert (await client.put(f"{API}/wishlist/{target}", headers=u["headers"])).status_code == 200
    here = {"lat": LAT, "lon": LON}

    async def community() -> set[str]:
        r = await client.get(f"{API}/footprints/community", params=here)
        assert r.status_code == 200, r.text
        return {i["destination"]["id"] for i in r.json()["items"]}

    assert await community() == {target}
    assert target in await listed(client, "search", {"q": "TEST Lantern", "type": "destination"})  # ranking cached

    await review.record_review(session, uuid.UUID(target), "ops", suitability=VisitorSuitability.PRIVATE_RESIDENCE)
    await session.commit()
    assert await community() == set()
    assert target not in await listed(client, "search", {"q": "TEST Lantern", "type": "destination"})
    assert target not in await listed(client, "quiet-nearby", here)
    # The user's own relationships stay.
    saved = (await client.get(f"{API}/wishlist", headers=u["headers"])).json()["items"]
    assert [i["destination_id"] for i in saved] == [target]
    assert len((await client.get(f"{API}/footprints", headers=u["headers"])).json()["items"]) == 1

    await review.record_review(session, uuid.UUID(target), "ops", suitability=VisitorSuitability.PUBLIC_VISITOR)
    await session.commit()
    # With the filter on, the review also withdrew the publication; publishing again is a separate step.
    assert (target in await listed(client, "quiet-nearby", here)) is not filter_enabled


async def test_no_paid_call_or_cached_provider_cell_for_an_excluded_place(
    client,  # noqa: ANN001
    session,  # noqa: ANN001
    filter_enabled,  # noqa: ANN001
    fake,  # noqa: ANN001, F811
    monkeypatch,  # noqa: ANN001
):
    provider = PerVenueClient(delay=0)
    bt.set_client(provider)
    origin = await _dest(session, "Reis Magos")
    other = await _dest(session, "Aguada", 15.4971)
    home = await _dest(session, "Chapora", 15.4974)
    for d in (origin, other):
        await record(session, d, status="published", visitor_suitability="public_visitor")
    await record(session, home, status="published", visitor_suitability="private_residence")

    r = await client.get(f"{API}/quiet-nearby", params={"destination_id": str(home), "fetch": "demand"})
    assert r.status_code == 404 and provider.calls == []
    r = await client.get(f"{API}/quiet-nearby", params={"destination_id": str(origin), "fetch": "demand"})
    assert r.status_code == 200, r.text
    assert str(home) not in {a["destination_id"] for a in r.json()["alternatives"]}
    assert provider.calls and not any("Chapora" in name for _, name in provider.calls)

    async def cells() -> set[str]:
        r = await client.get(f"{API}/crowds/heatmap", params={"bbox": "73.7,15.4,73.8,15.6"})
        return {c["destination_id"] for c in r.json()["provider_cells"]}

    assert str(origin) in await cells()
    row = await session.get(DestinationPublication, origin)
    row.visitor_suitability = "private_residence"
    await session.commit()
    assert str(origin) not in await cells()  # the reading is still cached
