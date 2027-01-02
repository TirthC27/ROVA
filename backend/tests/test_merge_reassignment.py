"""Users' footprints and saved places survive the OSM import's definitive merges (FINDING-1001), through Cloud 1's
reassign_destination. Synthetic OSM data only (tests/osm_builder.py)."""

from __future__ import annotations

import uuid
from collections import Counter
from pathlib import Path

import pytest

from app.core.db import get_engine
from app.domains.crowds import engine
from app.domains.discovery.venues import hygiene, review, upsert
from app.domains.discovery.venues.hygiene import VisitorSuitability
from tests import factories as f
from tests.conftest import consent, sign_in
from tests.osm_builder import Osm, base_world
from tests.test_crowds import _set_condition
from tests.test_engagement import fix

pytest.importorskip("osmium")
from tests.test_venue_pipeline import run  # noqa: E402

BAY = (10.3, 70.3)  # lat, lon of the synthetic beach polygon (way 31) that survives the merge
COVE = (10.3005, 70.3005)  # the node inside it (301) that the import folds into it


def world(*, merged: bool = False, cove: bool = True) -> Osm:
    """Way 31 and node 301 are two venues while their names differ; with one name the node merges into the way.
    Nodes 302 and 303 share a name and category 2 km apart and always stay two venues."""
    o = base_world()
    o.box(31, BAY[1], BAY[0], 0.002, natural="beach", name="TEST Merge Bay")
    if cove:
        name = "TEST Merge Bay" if merged else "TEST Old Cove"
        o.node(301, COVE[1], COVE[0], natural="beach", name=name)
    o.node(302, 70.12, 10.12, tourism="viewpoint", name="TEST Twin Point")
    o.node(303, 70.12, 10.138, tourism="viewpoint", name="TEST Twin Point")
    return o


async def ids(session) -> dict[int, uuid.UUID]:  # noqa: ANN001
    await session.rollback()
    out = dict(await f.raw(session, "select osm_id, id from destinations"))
    await session.rollback()
    return out


async def state(session, ident: uuid.UUID) -> tuple[str, str | None]:  # noqa: ANN001
    await session.rollback()
    [row] = await f.raw(session, "select status, inactive_reason from destinations where id = :i", i=ident)
    await session.rollback()
    return row


async def records(session) -> dict[str, list]:  # noqa: ANN001
    """Every user record row that references a destination, as stored."""
    await session.rollback()
    out = {
        "footprints": await f.raw(session, "select to_jsonb(x) from footprints x order by x.id"),
        "wishlist": await f.raw(
            session, "select to_jsonb(x) from wishlist_items x order by x.user_id, x.destination_id"
        ),
        "reactions": await f.raw(session, "select to_jsonb(x) from footprint_reactions x order by 1"),
    }
    await session.rollback()
    return out


async def footprint(client, user, dest: uuid.UUID, at: tuple[float, float], **extra) -> dict:  # noqa: ANN001
    body = {"destination_id": str(dest), **fix(*at), **extra}
    r = await client.post("/api/v1/footprints", json=body, headers=user["headers"])
    assert r.status_code == 201, r.text
    return r.json()


async def save(client, user, dest: uuid.UUID) -> None:  # noqa: ANN001
    assert (await client.put(f"/api/v1/wishlist/{dest}", headers=user["headers"])).status_code == 200


async def unsave(client, user, dest: uuid.UUID) -> None:  # noqa: ANN001
    assert (await client.delete(f"/api/v1/wishlist/{dest}", headers=user["headers"])).status_code == 204


async def get(client, user, path: str, **params) -> dict:  # noqa: ANN001
    r = await client.get(f"/api/v1/{path}", headers=user["headers"], params=params)
    assert r.status_code == 200, r.text
    return r.json()


async def saved(client, user) -> list[str]:  # noqa: ANN001
    return [i["destination_id"] for i in (await get(client, user, "wishlist"))["items"]]


async def seeded(client, session, tmp_path: Path) -> tuple[dict, uuid.UUID, uuid.UUID]:  # noqa: ANN001
    """First import, then one user with a footprint and a saved place on the venue that will be merged."""
    assert (await run(tmp_path, world(), "v1"))["status"] == "succeeded"
    found = await ids(session)
    user = await sign_in(client, "traveller")
    await footprint(client, user, found[301], COVE)
    await save(client, user, found[301])
    return user, found[301], found[31]


async def test_confirmed_osm_merge_moves_footprints_and_saved_places(client, session, tmp_path) -> None:  # noqa: ANN001
    user, cove, bay = await seeded(client, session, tmp_path)
    token = (await get(client, user, "wishlist"))["sync_token"]

    res = await run(tmp_path, world(merged=True), "v2")
    assert res["counters"]["deactivated_merged"] == 1 and res["counters"]["merged_with_survivor"] == 1
    assert await state(session, cove) == ("inactive", "merged")
    assert await state(session, bay) == ("active", None)
    assert [i["destination"]["id"] for i in (await get(client, user, "footprints"))["items"]] == [str(bay)]
    assert await saved(client, user) == [str(bay)]
    delta = (await get(client, user, "wishlist", since=token))["items"]
    assert {(i["destination_id"], i["saved"], i["availability"]) for i in delta} == {
        (str(cove), False, "merged"),
        (str(bay), True, "available"),
    }


async def test_historical_footprints_keep_everything_but_the_destination(client, session, tmp_path) -> None:  # noqa: ANN001
    assert (await run(tmp_path, world(), "v1"))["status"] == "succeeded"
    found = await ids(session)
    cove, bay = found[301], found[31]
    author, reader = await sign_in(client, "author"), await sign_in(client, "reader")
    await consent(client, author, "community_sharing")
    old = await footprint(
        client,
        author,
        cove,
        COVE,
        review="low tide",
        experience_tags=["peaceful"],
        share_with_community=True,
    )
    await footprint(client, author, cove, COVE)  # a second visit to the same venue
    await footprint(client, author, bay, BAY)  # and one to the surviving venue
    r = await client.put(f"/api/v1/footprints/{old['id']}/reactions/helpful", headers=reader["headers"])
    assert r.status_code == 200, r.text
    before = await records(session)

    await run(tmp_path, world(merged=True), "v2")
    after = await records(session)
    old_rows, new_rows = ({row["id"]: row for (row,) in x["footprints"]} for x in (before, after))
    assert new_rows.keys() == old_rows.keys() and len(new_rows) == 3
    for ident, row in old_rows.items():
        if row["destination_id"] == str(bay):
            assert new_rows[ident] == row  # the survivor's own footprint is not touched
        else:  # only the venue changes, and with it the row's update stamp
            assert new_rows[ident] == {**row, "destination_id": str(bay), "updated_at": new_rows[ident]["updated_at"]}
    assert after["reactions"] == before["reactions"] != []
    feed = await client.get("/api/v1/footprints/community", params={"destination_id": str(bay)})
    assert [(i["id"], i["review"]) for i in feed.json()["items"]] == [(old["id"], "low tide")]


async def test_existing_wishlist_entries_for_both_destinations(client, session, tmp_path) -> None:  # noqa: ANN001
    assert (await run(tmp_path, world(), "v1"))["status"] == "succeeded"
    found = await ids(session)
    cove, bay = found[301], found[31]
    both = await sign_in(client, "both")
    removed_survivor = await sign_in(client, "removed-survivor")
    removed_merged = await sign_in(client, "removed-merged")
    removed_both = await sign_in(client, "removed-both")
    for user in (both, removed_survivor, removed_merged, removed_both):
        await save(client, user, cove)
        await save(client, user, bay)
    await unsave(client, removed_survivor, bay)
    await unsave(client, removed_merged, cove)
    await unsave(client, removed_both, cove)
    await unsave(client, removed_both, bay)
    sql = "select user_id, destination_id, created_at from wishlist_items"
    await session.rollback()
    created = {(u, d): at for u, d, at in await f.raw(session, sql)}

    await run(tmp_path, world(merged=True), "v2")
    for user in (both, removed_survivor, removed_merged):
        assert await saved(client, user) == [str(bay)]
    assert await saved(client, removed_both) == []  # a removed place is not brought back
    await session.rollback()
    # Nothing is deleted or duplicated: each user keeps both rows with their original saved dates.
    assert {(u, d): at for u, d, at in await f.raw(session, sql)} == created and len(created) == 8
    live = await f.raw(session, "select destination_id from wishlist_items where deleted_at is null")
    assert live == [(bay,)] * 3


async def test_ambiguous_duplicate_candidates_are_left_for_review(client, session, tmp_path) -> None:  # noqa: ANN001
    assert (await run(tmp_path, world(), "v1"))["status"] == "succeeded"
    found = await ids(session)
    first, second = found[302], found[303]  # same name and category, two venues
    cove, bay = found[301], found[31]  # overlapping: a point inside the polygon
    user = await sign_in(client, "traveller")
    await footprint(client, user, first, (10.12, 70.12))
    for d in (first, second, cove, bay):
        await save(client, user, d)
    await hygiene.record_duplicate_candidate(session, first, second, {"kind": "duplicate", "tier": "likely"})
    # Even a reviewed `duplicate` decision records a verdict only; it does not merge.
    await review.decide_duplicate(session, cove, bay, hygiene.DuplicateState.DUPLICATE, "reviewer", primary=bay)
    await session.commit()
    before = await records(session)

    res = await run(tmp_path, world(), "v1b")
    assert res["counters"]["merged_with_survivor"] == 0
    assert await records(session) == before
    for d in (first, second, cove, bay):
        assert await state(session, d) == ("active", None)


@pytest.mark.parametrize("how", ["source_removed", "administrator", "merged_without_record", "survivor_inactive"])
async def test_deactivation_without_a_survivor_moves_nothing(client, session, tmp_path, how) -> None:  # noqa: ANN001
    _, cove, bay = await seeded(client, session, tmp_path)
    before = await records(session)
    second = world()
    if how == "source_removed":
        second = world(cove=False)  # deleted upstream
    elif how == "administrator":
        await f.raw(session, "update destinations set status = 'inactive' where id = :i", i=cove)
    elif how == "merged_without_record":
        # Marked merged, but no reference records where its OSM object went.
        second = world(cove=False)
        await f.raw(session, "delete from destination_osm_refs where destination_id = :i", i=cove)
    else:
        second = world(merged=True)  # the recorded survivor was deactivated by an administrator
        await f.raw(session, "update destinations set status = 'inactive' where id = :i", i=bay)
    await session.commit()

    res = await run(tmp_path, second, "v2")
    assert res["status"] == "succeeded" and res["counters"]["merged_with_survivor"] == 0
    reason = {"source_removed": "source_removed", "administrator": None}.get(how, "merged")
    assert await state(session, cove) == ("inactive", reason)
    assert await records(session) == before


async def test_repeated_imports_are_idempotent(client, session, tmp_path) -> None:  # noqa: ANN001
    user, _, bay = await seeded(client, session, tmp_path)
    await save(client, user, bay)
    await run(tmp_path, world(merged=True), "v2")
    once = await records(session)
    for name in ("v3", "v4"):
        res = await run(tmp_path, world(merged=True), name)
        assert res["status"] == "succeeded"
        assert await records(session) == once
    assert await saved(client, user) == [str(bay)]


async def test_merges_from_before_this_wiring_are_picked_up(client, session, tmp_path, monkeypatch) -> None:  # noqa: ANN001
    user, cove, bay = await seeded(client, session, tmp_path)

    async def not_wired(*_: object) -> None:
        return None

    monkeypatch.setattr(upsert, "reassign_destination", not_wired)
    await run(tmp_path, world(merged=True), "v2")
    assert await state(session, cove) == ("inactive", "merged") and await saved(client, user) == [str(cove)]
    monkeypatch.undo()
    # The mass-deactivation guard skips deactivation but not the sweep.
    monkeypatch.setattr(upsert, "MASS_DEACTIVATION_MIN", 0)
    monkeypatch.setattr(upsert, "MASS_DEACTIVATION_RATIO", 0.0)
    o = world(merged=True)
    del o.nodes[303]
    res = await run(tmp_path, o, "v3")
    assert res["counters"]["deactivation_skipped_over_threshold"] == 1
    assert await saved(client, user) == [str(bay)]


async def test_a_failed_reassignment_rolls_back_the_merge_and_a_rerun_completes_it(
    client, session, tmp_path, monkeypatch
) -> None:  # noqa: ANN001
    user, cove, bay = await seeded(client, session, tmp_path)
    before = await records(session)
    real = upsert.reassign_destination

    async def fails_after_moving(conn, merged_id, survivor_id) -> None:  # noqa: ANN001
        await real(conn, merged_id, survivor_id)
        raise RuntimeError("TEST failure after reassignment")

    monkeypatch.setattr(upsert, "reassign_destination", fails_after_moving)
    with pytest.raises(RuntimeError, match="TEST failure"):
        await run(tmp_path, world(merged=True), "v2")
    # The `merged` mark and the moves share one transaction: neither happened.
    assert await state(session, cove) == ("active", None)
    assert await records(session) == before
    await session.rollback()
    statuses = await f.raw(session, "select status from venue_ingestion_runs order by id")
    assert statuses == [("succeeded",), ("failed",)]

    monkeypatch.undo()
    assert (await run(tmp_path, world(merged=True), "v3"))["status"] == "succeeded"
    assert await state(session, cove) == ("inactive", "merged") and await saved(client, user) == [str(bay)]


async def test_a_run_interrupted_after_superseding_a_venue_is_recovered(client, session, tmp_path, monkeypatch) -> None:  # noqa: ANN001
    user, cove, bay = await seeded(client, session, tmp_path)
    # The node's reference already points elsewhere, so the next import gives the node a new venue and supersedes
    # the old one in its first write transaction, before the new reference is recorded.
    await f.raw(session, "update destination_osm_refs set destination_id = :b where osm_id = 301", b=bay)
    await session.commit()

    async def boom(*_: object) -> None:
        raise RuntimeError("TEST interrupted before the sweep")

    monkeypatch.setattr(upsert, "deactivate_missing", boom)
    with pytest.raises(RuntimeError, match="TEST interrupted"):
        await run(tmp_path, world(), "v2")
    assert await state(session, cove) == ("inactive", "merged")
    assert [i["destination"]["id"] for i in (await get(client, user, "footprints"))["items"]] == [str(cove)]
    assert await saved(client, user) == [str(cove)]  # still readable in the meantime
    monkeypatch.undo()

    res = await run(tmp_path, world(), "v3")
    new = next(d for (d,) in await f.raw(session, "select destination_id from destination_osm_refs where osm_id = 301"))
    assert res["counters"]["merged_with_survivor"] == 1 and new not in (cove, bay)
    assert [i["destination"]["id"] for i in (await get(client, user, "footprints"))["items"]] == [str(new)]
    assert await saved(client, user) == [str(new)]


async def test_alerts_and_local_awareness_posts_do_not_point_users_at_a_merged_destination(
    client, session, tmp_path
) -> None:  # noqa: ANN001
    """Neither is moved (no transfer rule exists for them): the rows are kept as they are, a merged destination sends
    no alert, and a post loses only its link to a page that can no longer be opened."""
    user, cove, _ = await seeded(client, session, tmp_path)
    await consent(client, user, "crowd_alerts")
    await consent(client, user, "community_sharing")
    body = {"destination_id": str(cove), "trigger_level": "low"}
    assert (await client.post("/api/v1/crowd-alerts", json=body, headers=user["headers"])).status_code == 201
    tip = {
        "category": "transport", "title": "TEST bus", "body": "TEST tip", "location_label": "TEST stop",
        "destination_id": str(cove), "lat": COVE[0], "lon": COVE[1], "current_lat": COVE[0], "current_lon": COVE[1],
        "current_accuracy_m": 10,
    }  # fmt: skip
    r = await client.post("/api/v1/local-awareness", json=tip, headers=user["headers"])
    assert r.status_code == 201 and r.json()["destination_id"] == str(cove), r.text
    post = r.json()["id"]

    await run(tmp_path, world(merged=True), "v2")
    await _set_condition(session, cove, "low")  # a condition still valid for the merged id
    assert await engine.evaluate_alerts(session) == 0
    await session.commit()
    alerts = await get(client, user, "crowd-alerts")
    assert [a["destination_id"] for a in alerts] == [str(cove)]
    feed = await get(client, user, "local-awareness", lat=COVE[0], lon=COVE[1])
    assert [(i["id"], i["destination_id"]) for i in feed["items"]] == [(post, None)]
    await session.rollback()
    assert await f.raw(session, "select destination_id from local_awareness_reports") == [(cove,)]


async def test_merge_chains_reach_the_final_active_survivor(session) -> None:  # noqa: ANN001
    """A merged into B, B later merged into C, while A's reference still names B. A reference loop moves nothing."""
    made = [await f.destination(session, f"Chain {i}", *BAY) for i in range(5)]
    a, b, c, x, y = made
    for osm_id, (d, target) in enumerate(((a, b), (b, c), (c, c), (x, y), (y, x)), start=1):
        await f.raw(
            session,
            "update destinations set osm_type = 'node', osm_id = :o where id = :d",
            o=osm_id,
            d=d,
        )
        await f.raw(
            session,
            "insert into destination_osm_refs (osm_type, osm_id, destination_id, role) "
            "values ('node', :o, :t, 'primary')",
            o=osm_id,
            t=target,
        )
    await f.raw(
        session,
        "update destinations set status = 'inactive', inactive_reason = 'merged' where id = any(:i)",
        i=[a, b, x, y],
    )
    await session.commit()
    moves: list[tuple] = []
    real = upsert.reassign_destination

    async def spy(conn, merged_id, survivor_id) -> None:  # noqa: ANN001
        moves.append((merged_id, survivor_id))
        await real(conn, merged_id, survivor_id)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(upsert, "reassign_destination", spy)
        st: Counter = Counter()
        async with get_engine().begin() as conn:
            await upsert.reassign_merged(conn, st)
    assert sorted(moves) == sorted([(a, c), (b, c)]) and st["merged_with_survivor"] == 2


async def test_a_merge_does_not_lift_a_confirmed_private_residence(client, session, tmp_path) -> None:  # noqa: ANN001
    """The survivor is a record of its own and carries no such review. Moving the records there would show them
    again, so they stay until a person records the same review on the survivor."""
    assert (await run(tmp_path, world(), "v1"))["status"] == "succeeded"
    found = await ids(session)
    cove, bay = found[301], found[31]
    user = await sign_in(client, "traveller")
    await consent(client, user, "community_sharing")
    await footprint(client, user, cove, COVE, review="TEST note", share_with_community=True)
    await save(client, user, cove)
    await review.record_review(session, cove, "ops", suitability=VisitorSuitability.PRIVATE_RESIDENCE)
    await session.commit()
    before = await records(session)

    async def community() -> list:
        r = await client.get("/api/v1/footprints/community", params={"destination_id": str(bay)})
        return r.json()["items"]

    res = await run(tmp_path, world(merged=True), "v2")
    assert await state(session, cove) == ("inactive", "merged")
    assert (res["counters"]["merged_with_survivor"], res["counters"]["merged_held_private"]) == (0, 1)
    assert await records(session) == before and await community() == []
    [item] = (await get(client, user, "wishlist"))["items"]
    assert (item["saved"], item["availability"], item["destination"]) == (True, "merged", None)

    await review.record_review(session, bay, "ops", suitability=VisitorSuitability.PRIVATE_RESIDENCE)
    await session.commit()
    res = await run(tmp_path, world(merged=True), "v3")
    assert (res["counters"]["merged_with_survivor"], res["counters"]["merged_held_private"]) == (1, 0)
    assert await saved(client, user) == [str(bay)] and await community() == []
