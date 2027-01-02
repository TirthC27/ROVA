"""The recommendation hold of the processed classification and the other section 4/5 read rules: held and surplus
duplicate records are not suggested, a person's review always wins, confirmed private residences get no paid call.
Synthetic venues on real PostGIS; the paid provider is a counting fake."""

from __future__ import annotations

import uuid

from app.core.db import get_sessionmaker
from app.domains.crowds import attribution
from app.domains.crowds.besttime import service as bt
from app.domains.discovery import service as discovery
from app.domains.discovery.models import CurationBatch, Destination, DestinationClassification
from app.domains.discovery.venues import review
from app.domains.discovery.venues.hygiene import DuplicateState, VisitorSuitability
from tests.besttime.test_service import PerVenueClient, _dest, fake  # noqa: F401  (fixture)
from tests.test_geofences import LAT, LON, venue
from tests.test_publication_paths import API, BBOX, current_condition
from tests.test_visitor_suitability import listed

HERE = {"lat": LAT, "lon": LON}


async def classify(session, destination_id: uuid.UUID, hold: str | None) -> None:  # noqa: ANN001
    batch = CurationBatch(file_name="synthetic", file_sha256="0" * 64, actor="OPS", row_count=1, summary={})
    session.add(batch)
    await session.flush()
    session.add(
        DestinationClassification(
            destination_id=destination_id,
            batch_id=batch.id,
            run_id="gvp-test",
            rule_version="gp-test",
            processing_status="NEEDS_REVIEW" if hold else "ELIGIBLE",
            publication_recommendation="hold_for_review" if hold else "candidate_for_editorial_review",
            visitor_suitability="review_required" if hold else "likely_visitor",
            access_restriction="suspected_restricted" if hold else "unknown",
            hold_reason=hold,
        )
    )
    await session.commit()


async def suggested(client) -> dict[str, set[str]]:  # noqa: ANN001
    discovery.reset_search_cache()  # a released hold reaches cached search rankings when they expire
    return {
        "nearby": await listed(client, "destinations", {**HERE, "radius_m": 5000}),
        "viewport": await listed(client, "destinations", {"bbox": BBOX}),
        "explore": await listed(client, "explore", HERE),
        "search": await listed(client, "search", {"q": "TEST Marigold", "type": "destination"}),
        "prefix": await listed(client, "search", {"q": "TE", "type": "destination"}),
        "quiet": await listed(client, "quiet-nearby", HERE),
        "heatmap": await listed(client, "crowds/heatmap", {"bbox": BBOX}),
        "conditions": await listed(client, "crowds/conditions", {"bbox": BBOX}),
    }


def everywhere(found: dict[str, set[str]], expected: set[uuid.UUID]) -> None:
    for path, ids in found.items():
        assert ids == {str(i) for i in expected}, path


async def test_a_held_place_is_not_suggested_until_a_person_reviews_it(client, session) -> None:  # noqa: ANN001
    open_place = await venue(session, "Marigold Open Beach")
    held = await venue(session, "Marigold Shore Villa", lat=LAT + 0.0012)
    flagged = await venue(session, "Marigold Garden House", lat=LAT + 0.0024)  # classified, not held
    for d in (open_place, held, flagged):
        await current_condition(session, str(d))
    await classify(session, held, "suspected_residence")
    await classify(session, flagged, None)

    everywhere(await suggested(client), {open_place, flagged})
    # Still there by id, as the same record; Quiet Nearby answers for a place the user names.
    assert (await client.get(f"{API}/destinations/{held}")).status_code == 200
    r = await client.get(f"{API}/quiet-nearby", params={"destination_id": str(held)})
    assert r.status_code == 200 and str(held) not in {a["destination_id"] for a in r.json()["alternatives"]}
    related = (await client.get(f"{API}/destinations/{open_place}")).json()["related"]
    assert str(held) not in {x["id"] for x in related}
    # A recommendation hold only: first-party contribution is untouched.
    assert held in await attribution.contribution_ids(session, [open_place, held])
    assert (await session.get(Destination, held)).status == "active"

    await review.record_review(session, held, "ED1", suitability=VisitorSuitability.PUBLIC_VISITOR)
    await session.commit()
    everywhere(await suggested(client), {open_place, held, flagged})
    await review.record_review(session, held, "ED1", suitability=VisitorSuitability.PRIVATE_RESIDENCE)
    await session.commit()
    everywhere(await suggested(client), {open_place, flagged})


async def test_only_the_kept_record_of_a_confirmed_duplicate_is_suggested(client, session) -> None:  # noqa: ANN001
    kept = await venue(session, "Marigold Beach")
    surplus = await venue(session, "Marigold Beach Point", lat=LAT + 0.0012)
    for d in (kept, surplus):
        await current_condition(session, str(d))
    everywhere(await suggested(client), {kept, surplus})  # an undecided pair hides nothing
    await review.decide_duplicate(session, kept, surplus, DuplicateState.DUPLICATE, "ED1", primary=kept)
    await session.commit()
    everywhere(await suggested(client), {kept})
    assert (await client.get(f"{API}/destinations/{surplus}")).status_code == 200

    # While the kept record is gone the other one represents the place.
    (await session.get(Destination, kept)).status = "inactive"
    await session.commit()
    assert await listed(client, "destinations", {**HERE, "radius_m": 5000}) == {str(surplus)}


async def test_no_paid_call_for_a_confirmed_private_residence(client, session, fake) -> None:  # noqa: ANN001, F811
    provider = PerVenueClient(delay=0)
    bt.set_client(provider)
    home = await _dest(session, "Chapora")
    await review.record_review(session, home, "ED1", suitability=VisitorSuitability.PRIVATE_RESIDENCE)
    await session.commit()
    for path in ("crowds/conditions", "crowds/typical-week"):
        r = await client.get(f"{API}/{path}", params={"destination_id": str(home), "fetch": "demand"})
        assert r.status_code == 200, r.text
    async with get_sessionmaker()() as s:
        demand = bt.Demand(trigger="refresh", want_live=True, enforce_abuse_limits=False)
        outcome = await bt.ensure_fresh(s, await s.get(Destination, home), demand)
        await s.commit()
    assert outcome.live_reason == "unsupported_venue" and provider.calls == []

    # The same demand for an ordinary place does reach the provider (the fake would have seen it).
    other = await _dest(session, "Aguada", 15.4971)
    r = await client.get(f"{API}/crowds/conditions", params={"destination_id": str(other), "fetch": "demand"})
    assert r.status_code == 200 and provider.calls
