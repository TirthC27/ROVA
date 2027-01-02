"""Brief §9: duplicate review administration through scripts/venue_hygiene.py. Synthetic data only."""

from __future__ import annotations

import importlib.util
import json
import uuid
from pathlib import Path

import pytest

from app.domains.discovery.venues import hygiene
from tests import factories as f
from tests.conftest import sign_in
from tests.test_batch3_c_reassignment import footprint, mark_merged, pair, post, save, snapshot, subscribe

_spec = importlib.util.spec_from_file_location(
    "venue_hygiene_b3", Path(__file__).resolve().parents[1] / "scripts" / "venue_hygiene.py"
)
assert _spec and _spec.loader
cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cli)


async def command(session, *argv: object) -> dict:  # noqa: ANN001
    out = await cli.run(session, cli.parser().parse_args([str(a) for a in argv]))
    json.dumps(out)  # what the command line prints
    return out


async def seeded(client, session) -> tuple[uuid.UUID, uuid.UUID]:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "traveller", name="Very Private Person")
    await footprint(client, u, old, review="private words")
    await save(client, u, old)
    await subscribe(client, u, old)
    await post(session, u, old)
    await hygiene.record_duplicate_candidate(session, old, new, {"kind": "duplicate", "tier": "likely"})
    await session.commit()
    return old, new


def both(old: uuid.UUID, new: uuid.UUID) -> tuple:
    return ("--first", old, "--second", new)


async def approve(session, old, new) -> None:  # noqa: ANN001
    await command(
        session, "decide", *both(old, new), "--state", "duplicate", "--primary", new, "--reviewer", "QA", "--apply"
    )


async def test_reviews_filters_unresolved(client, session) -> None:  # noqa: ANN001
    old, new = await seeded(client, session)
    assert len((await command(session, "reviews", "--state", "pending"))["reviews"]) == 1
    await approve(session, old, new)
    assert (await command(session, "reviews", "--state", "pending"))["reviews"] == []


async def test_show_reports_identity_evidence_and_geography(client, session) -> None:  # noqa: ANN001
    old, new = await seeded(client, session)
    out = await command(session, "show", *both(old, new))
    assert out["evidence"] == {"kind": "duplicate", "tier": "likely"} and out["decision"]["state"] == "pending"
    assert out["geography"] == {
        "distance_m": 0.0,
        "same_country": True,
        "same_admin_region": True,
        "boundaries_overlap": None,
    }
    assert [d["id"] for d in out["destinations"]] == [str(old), str(new)]


async def test_preview_counts_affected_records(client, session) -> None:  # noqa: ANN001
    old, new = await seeded(client, session)
    before = await snapshot(session)
    out = await command(session, "preview", *both(old, new))
    assert (out["eligible"], out["reason"]) == (False, "no_reviewed_decision")
    forward = next(d for d in out["directions"] if d["from"] == str(old))
    assert forward["counts"] == {
        "footprints": 1,
        "wishlist_moved": 1,
        "wishlist_merged": 0,
        "alerts_moved": 1,
        "alerts_deduplicated": 0,
        "alert_conflicts": 0,
        "local_awareness_posts": 1,
    }
    assert "footprints" not in forward["other_references_not_moved"]
    assert await snapshot(session) == before
    await approve(session, old, new)
    await mark_merged(session, old)
    out = await command(session, "preview", *both(old, new))
    assert out["eligible"] is True and [(d["from"], d["to"]) for d in out["directions"]] == [(str(old), str(new))]


async def test_merge_is_dry_run_until_apply(client, session) -> None:  # noqa: ANN001
    old, new = await seeded(client, session)
    await approve(session, old, new)
    await mark_merged(session, old)
    before = await snapshot(session)
    args = ("merge", *both(old, new), "--reviewer", "QA")
    dry = await command(session, *args)
    assert dry["applied"] is False and dry["counts"]["footprints"] == 1
    assert await snapshot(session) == before
    assert await f.raw(session, "select 1 from audit_events where action='destination.merge_reassigned'") == []
    done = await command(session, *args, "--apply")
    assert done["applied"] is True and done["counts"] == dry["counts"]
    assert await f.raw(session, "select destination_id from footprints") == [(new,)]
    again = await command(session, *args, "--apply")
    assert not any(again["counts"].values())


async def test_merge_records_reviewer_decision_timestamp(client, session) -> None:  # noqa: ANN001
    old, new = await seeded(client, session)
    await approve(session, old, new)
    await mark_merged(session, old)
    await command(session, "merge", *both(old, new), "--reviewer", "RK", "--apply")
    [(actor, target, details, at)] = await f.raw(
        session,
        "select actor_id, target_id, details, created_at from audit_events where action='destination.merge_reassigned'",
    )
    assert (actor, target, details["survivor"]) == ("RK", str(old), str(new)) and at
    assert details["counts"]["alerts_moved"] == 1
    with pytest.raises(ValueError, match="reviewer"):
        await command(session, "merge", *both(old, new), "--reviewer", "someone@example.test", "--apply")


@pytest.mark.parametrize("case", ["no_reviewed_decision", "surplus_not_merged", "survivor_inactive"])
async def test_merge_refuses_without_reviewed_decision(client, session, case) -> None:  # noqa: ANN001
    old, new = await seeded(client, session)
    if case != "no_reviewed_decision":
        await approve(session, old, new)
    if case != "surplus_not_merged":
        await mark_merged(session, old)
    if case == "survivor_inactive":
        await f.raw(session, "update destinations set status='inactive' where id=:i", i=new)
        await session.commit()
    before = await snapshot(session)
    out = await command(session, "merge", *both(old, new), "--reviewer", "QA", "--apply")
    assert out == {"status": "not_eligible", "reason": case, "applied": False}
    assert await snapshot(session) == before


async def test_reject_records_distinct(client, session) -> None:  # noqa: ANN001
    old, new = await seeded(client, session)
    await command(session, "decide", *both(old, new), "--state", "distinct", "--reviewer", "QA", "--apply")
    decision = (await command(session, "show", *both(old, new)))["decision"]
    assert (decision["state"], decision["reviewed_by"]) == ("distinct", "QA") and decision["reviewed_at"]
    await mark_merged(session, old)
    out = await command(session, "merge", *both(old, new), "--reviewer", "QA", "--apply")
    assert out["reason"] == "no_reviewed_decision"


async def test_history_lists_past_decisions(client, session) -> None:  # noqa: ANN001
    old, new = await seeded(client, session)
    assert (await command(session, "history"))["decisions"] == []
    await approve(session, old, new)
    await mark_merged(session, old)
    await command(session, "merge", *both(old, new), "--reviewer", "QA", "--apply")
    for argv in ((), ("--destination", old), ("--destination", new)):
        out = await command(session, "history", *argv)
        assert [d["state"] for d in out["decisions"]] == ["duplicate"]
        assert [e["action"] for e in out["events"]] == ["hygiene.duplicate_decision", "destination.merge_reassigned"]
        assert all(e["reviewer"] == "QA" and e["at"] for e in out["events"])
    assert (await command(session, "history", "--destination", uuid.uuid4()))["events"] == []


async def test_output_has_no_names_or_contact_data(client, session) -> None:  # noqa: ANN001
    old, new = await seeded(client, session)
    await approve(session, old, new)
    await mark_merged(session, old)
    printed = ""
    for argv in (("show",), ("preview",), ("merge", "--reviewer", "QA", "--apply")):
        printed += json.dumps(await command(session, argv[0], *both(old, new), *argv[1:]))
    printed += json.dumps(await command(session, "history"))
    for private in (
        "TEST Duplicate",
        "TEST Survivor",
        "Very Private Person",
        "private words",
        "example.test",
        "TEST tip",
    ):
        assert private not in printed
