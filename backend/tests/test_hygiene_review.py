"""Duplicate review and publication safeguards (T05) end to end against PostGIS. Synthetic geography only."""

from __future__ import annotations

import importlib.util
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.core.db import utcnow
from app.core.models import AuditEvent
from app.domains.discovery import publication
from app.domains.discovery.models import DestinationDuplicateReview, DestinationPublication
from app.domains.discovery.publication import PublicationError, PublicationStatus
from app.domains.discovery.venues import duplicates, hygiene, review
from app.domains.discovery.venues.hygiene import DuplicateState, VisitorSuitability
from tests import factories as f
from tests import hygiene_data as h

_spec = importlib.util.spec_from_file_location(
    "venue_hygiene", Path(__file__).resolve().parents[1] / "scripts" / "venue_hygiene.py"
)
assert _spec and _spec.loader
cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cli)


async def blocked(session, destination_id: uuid.UUID) -> set[str]:  # noqa: ANN001
    return {b.code for b in await hygiene.publication_blockers(session, destination_id)}


async def approve(session, destination_id: uuid.UUID) -> None:  # noqa: ANN001
    """Suitability and geographic review, plus the content review that set_status needs."""
    await review.record_review(session, destination_id, "QA", VisitorSuitability.PUBLIC_VISITOR, geo_checked=True)
    row = await session.get(DestinationPublication, destination_id)
    row.reviewed_by, row.reviewed_at = "QA", utcnow()
    await session.commit()


async def publish(session, destination_id: uuid.UUID) -> None:  # noqa: ANN001
    await publication.set_status(session, destination_id, PublicationStatus.PUBLISHED, "QA")
    await session.commit()


async def status(session, destination_id: uuid.UUID) -> str:  # noqa: ANN001
    return await session.scalar(
        select(DestinationPublication.status).where(DestinationPublication.destination_id == destination_id)
    )


async def two_beaches(session) -> tuple[uuid.UUID, uuid.UUID]:  # noqa: ANN001
    """One shore mapped twice: polygon edges about 9 m apart, representative points about 2.2 km apart."""
    south = await h.destination(
        session, "TEST Long Beach", 10.01, 70.0, boundary=h.rectangle(69.9995, 10.0, 70.0005, 10.02)
    )
    north = await h.destination(
        session, "TEST Long Beach", 10.03008, 70.0, boundary=h.rectangle(69.9995, 10.02008, 70.0005, 10.04008)
    )
    return south, north


async def snapshot(session) -> list:  # noqa: ANN001
    return await f.raw(
        session,
        "select id, name, category, status, inactive_reason, ST_AsText(location), ST_AsText(boundary), updated_at "
        "from destinations order by id",
    )


async def test_split_shore_is_detected_from_its_edges_and_nothing_is_merged(session) -> None:  # noqa: ANN001
    south, north = await two_beaches(session)
    before = await snapshot(session)
    (found,) = await duplicates.find_candidates(session, country="IN")
    assert {found.first, found.second} == {south, north} and found.tier == "likely"
    assert 8 < found.edge_m < 10 and 2150 < found.point_m < 2300
    assert await duplicates.find_candidates(session, focus=south) == [found]
    assert await duplicates.find_candidates(session, focus=north) == [found]
    for one in (south, north):
        assert "unreviewed_duplicate_candidate" in await blocked(session, one)
    await hygiene.record_duplicate_candidate(session, found.first, found.second, found.evidence)
    await session.commit()
    assert "duplicate_review_pending" in await blocked(session, south)
    assert "unreviewed_duplicate_candidate" not in await blocked(session, south)
    assert await snapshot(session) == before


async def test_duplicate_decision_keeps_one_record_published(session) -> None:  # noqa: ANN001
    south, north = await two_beaches(session)
    await approve(session, south)
    await approve(session, north)
    with pytest.raises(PublicationError) as undecided:
        await publish(session, south)
    assert {b.code for b in undecided.value.blockers} == {"unreviewed_duplicate_candidate"}

    await review.decide_duplicate(session, south, north, DuplicateState.DISTINCT, "QA")
    await publish(session, south)
    await publish(session, north)
    before = await snapshot(session)
    withdrawn = await review.decide_duplicate(
        session, north, south, DuplicateState.DUPLICATE, "QA", primary=south, note="one shore"
    )
    await session.commit()
    assert withdrawn == [north]
    assert (await status(session, south), await status(session, north)) == ("published", "unpublished")
    assert await blocked(session, south) == set()
    assert await blocked(session, north) == {"marked_duplicate"}
    assert await snapshot(session) == before  # both stay active and unchanged
    actions = list(await session.scalars(select(AuditEvent.action).where(AuditEvent.actor_id == "QA")))
    assert actions.count("hygiene.duplicate_decision") == 2


async def test_primary_waits_while_the_surplus_record_is_published(session) -> None:  # noqa: ANN001
    south, north = await two_beaches(session)
    await approve(session, north)
    await review.decide_duplicate(session, south, north, DuplicateState.DISTINCT, "QA")
    await publish(session, north)
    row = (await session.scalars(select(DestinationDuplicateReview))).one()
    row.state, row.primary_destination_id = "duplicate", south  # written directly, as an import may
    await session.commit()
    assert "duplicate_already_published" in await blocked(session, south)
    row.primary_destination_id = None
    await session.commit()
    assert "duplicate_primary_undecided" in await blocked(session, south)
    # A deactivated counterpart no longer competes with the record.
    await session.execute(text("update destinations set status = 'inactive' where id = :id"), {"id": north})
    await session.commit()
    assert not {c for c in await blocked(session, south) if c.startswith("duplicate")}


async def test_similar_names_nearby_are_only_candidates_until_decided(session) -> None:  # noqa: ANN001
    first = await h.destination(session, "TEST Rose Garden", 10.0, 70.0, "garden")
    second = await h.destination(session, "TEST Rose Garden", 10.004, 70.0, "garden")
    unrelated = await h.destination(session, "TEST Stone Bridge", 10.0001, 70.0, "landmark")
    (found,) = await duplicates.find_candidates(session, country="IN")
    assert found.tier == "review" and {found.first, found.second} == {first, second}
    assert await duplicates.find_candidates(session, focus=unrelated) == []
    await review.decide_duplicate(session, first, second, DuplicateState.DISTINCT, "QA")
    await session.commit()
    assert "unreviewed_duplicate_candidate" not in await blocked(session, first)
    assert len(await f.raw(session, "select id from destinations where status = 'active'")) == 3


async def test_sub_feature_is_blocked_and_its_parent_is_not(session) -> None:  # noqa: ANN001
    park = await h.destination(session, "TEST Bastion Fort", 10.0, 70.0, "fort", boundary=h.box(70.0, 10.0, 0.003))
    stage = await h.destination(session, "TEST Bastion Amphitheatre", 10.002, 70.002, "tourist_attraction")
    (found,) = await duplicates.find_candidates(session, country="IN")
    assert (found.tier, found.child) == ("parent_child", stage)
    assert "unreviewed_duplicate_candidate" not in await blocked(session, park)
    assert "unreviewed_duplicate_candidate" in await blocked(session, stage)
    await hygiene.record_duplicate_candidate(session, park, stage, found.evidence)
    await session.commit()
    assert "duplicate_review_pending" not in await blocked(session, park)
    assert "duplicate_review_pending" in await blocked(session, stage)
    await review.decide_duplicate(session, park, stage, DuplicateState.PARENT_CHILD, "QA", primary=park)
    await session.commit()
    assert not {c for c in await blocked(session, stage) if "duplicate" in c}


async def test_template_duplicate_ids_block_both_records_until_decided(session) -> None:  # noqa: ANN001
    """`duplicate_ids_to_review` pairs are recorded even when no rule would detect them."""
    first = await h.destination(session, "TEST Alpha Point", 10.0, 70.0, "viewpoint")
    second = await h.destination(session, "TEST Omega Lawn", 12.0, 72.0, "park")
    await hygiene.record_duplicate_candidate(session, first, second, {"source": "duplicate_ids_to_review"})
    await session.commit()
    for one in (first, second):
        assert "duplicate_review_pending" in await blocked(session, one)


async def test_publication_needs_both_reviews_and_records_them(session) -> None:  # noqa: ANN001
    dest = await h.destination(session, "TEST Quiet Lawn", 10.0, 70.0, "park")
    assert await blocked(session, dest) == {"geography_not_checked", "visitor_suitability_unreviewed"}
    await review.record_review(session, dest, "QA", VisitorSuitability.PUBLIC_VISITOR)
    assert await blocked(session, dest) == {"geography_not_checked"}
    await review.record_review(session, dest, "QA", geo_checked=True)
    await session.commit()
    assert await blocked(session, dest) == set()
    assert await status(session, dest) == "draft"  # a review publishes nothing
    assert await blocked(session, uuid.uuid4()) == {"destination_not_found"}


@pytest.mark.parametrize(
    "suitability,code",
    [
        (VisitorSuitability.PRIVATE_RESIDENCE, "private_residence"),
        (VisitorSuitability.NOT_VISITOR, "not_visitor"),
        (VisitorSuitability.UNREVIEWED, "visitor_suitability_unreviewed"),
    ],
)
async def test_residential_and_non_visitor_records_are_not_eligible(session, suitability, code) -> None:  # noqa: ANN001
    dest = await h.destination(session, "TEST Synthetic Dwelling", 10.0, 70.0, "tourist_attraction")
    await approve(session, dest)
    await publish(session, dest)
    assert await review.record_review(session, dest, "QA", suitability) is True
    await session.commit()
    assert await status(session, dest) == "unpublished"
    with pytest.raises(PublicationError) as refused:
        await publish(session, dest)
    assert {b.code for b in refused.value.blockers} == {code}
    assert await f.raw(session, "select status from destinations") == [("active",)]  # never deactivated here


async def test_sensitive_destinations_publish_only_without_crowd_contribution(session) -> None:  # noqa: ANN001
    shrine = await h.destination(session, "TEST Shrine", 10.0, 70.0, "religious_site")
    memorial = await h.destination(session, "TEST Pillar", 11.0, 71.0, "monument", subcategory="memorial")
    for dest in (shrine, memorial):
        await approve(session, dest)
        assert await blocked(session, dest) == {"sensitive_crowd_contribution_enabled"}
        await session.execute(
            text("update destinations set crowd_contribution_eligible = false where id = :id"), {"id": dest}
        )
        await session.commit()
        await publish(session, dest)
        assert await status(session, dest) == "published"


async def test_invalid_geography_blocks_publication(session) -> None:  # noqa: ANN001
    await h.state(session, "TEST State", h.box(70.0, 10.0, 0.5))
    await h.launch_area(session, "TEST-CIRCLE", center=(10.0, 70.0), radius_m=1000)
    dest = await h.destination(session, "TEST Astray", 10.0, 72.0, "park", admin_region="TEST State")
    await approve(session, dest)
    row = await session.get(DestinationPublication, dest)
    row.launch_area_code, row.boundary_class = "TEST-CIRCLE", "A"
    await session.commit()
    assert await blocked(session, dest) == {"outside_admin_region", "outside_launch_area", "boundary_missing"}


async def test_decisions_are_validated(session) -> None:  # noqa: ANN001
    first, second = await two_beaches(session)
    for kwargs, reviewer in (
        ({"state": DuplicateState.PENDING}, "QA"),
        ({"state": DuplicateState.DUPLICATE}, "QA"),
        ({"state": DuplicateState.PARENT_CHILD, "primary": uuid.uuid4()}, "QA"),
        ({"state": DuplicateState.DISTINCT, "primary": first}, "QA"),
        ({"state": DuplicateState.DISTINCT}, "someone@example.test"),
    ):
        with pytest.raises(ValueError):
            await review.decide_duplicate(session, first, second, reviewer=reviewer, **kwargs)
    with pytest.raises(ValueError):
        await review.record_review(session, first, "QA")
    with pytest.raises(ValueError):
        await review.record_review(session, uuid.uuid4(), "QA", geo_checked=True)
    assert await f.raw(session, "select 1 from destination_duplicate_reviews") == []


async def test_command_line_is_a_dry_run_until_apply(session) -> None:  # noqa: ANN001
    south, north = await two_beaches(session)

    async def command(*argv: str) -> dict:
        return await cli.run(session, cli.parser().parse_args(list(argv)))

    out = await command("scan", "--country", "IN")
    assert out["scanned"] == 2 and out["problems"] == {} and out["recorded"] is False
    assert [c["tier"] for c in out["duplicate_candidates"]] == ["likely"]
    assert "TEST Long Beach" not in str(out)
    assert await f.raw(session, "select 1 from destination_duplicate_reviews") == []
    await command("scan", "--country", "IN", "--apply")
    await command("scan", "--country", "IN", "--apply")  # idempotent
    assert [r["state"] for r in (await command("reviews", "--state", "pending"))["reviews"]] == ["pending"]

    decide = ("decide", "--first", str(south), "--second", str(north), "--reviewer", "QA")
    await command(*decide, "--state", "distinct")
    assert (await command("reviews"))["reviews"][0]["state"] == "pending"
    await command(*decide, "--state", "duplicate", "--primary", str(south), "--apply")
    assert (await command("reviews"))["reviews"][0]["primary"] == str(south)

    checked = ("review", "--id", str(south), "--reviewer", "QA", "--suitability", "public_visitor", "--geo-checked")
    await command(*checked)
    assert await f.raw(session, "select 1 from destination_publication") == []
    await command(*checked, "--apply")
    assert (await command("blockers", "--id", str(south)))[str(south)] == []
    assert [b["code"] for b in (await command("blockers", "--id", str(north)))[str(north)]] == [
        "geography_not_checked",
        "visitor_suitability_unreviewed",
        "marked_duplicate",
    ]
