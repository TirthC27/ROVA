"""Shared interfaces of the curated launch catalogue: publication eligibility, editorial field protection,
duplicate candidates, the import contract and the migration chain."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert

from app.core.config import Settings, get_settings
from app.core.db import utcnow
from app.core.models import DataSource
from app.domains.crowds import attribution
from app.domains.discovery import editorial, publication
from app.domains.discovery.models import Destination, DestinationDuplicateReview, DestinationPublication
from app.domains.discovery.publication import PublicationError, PublicationStatus
from app.domains.discovery.venues import curation_contract, hygiene

SYNTHETIC_SOURCE = {
    "key": "synthetic-test",
    "name": "Synthetic test source",
    "kind": "destinations",
    "license_name": "Test only",
    "attribution_text": "Test only",
}


@pytest.fixture
def filter_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "publication_filter_enabled", True)


async def _destination(session, name: str = "Synthetic Point", **values) -> uuid.UUID:  # noqa: ANN001
    await session.execute(insert(DataSource).values(**SYNTHETIC_SOURCE).on_conflict_do_nothing())
    source = await session.scalar(select(DataSource.id).where(DataSource.key == SYNTHETIC_SOURCE["key"]))
    d = Destination(
        name=name,
        category="park",
        location="SRID=4326;POINT(10 10)",
        country_code="IN",
        source_id=source,
        source_ref=str(uuid.uuid4()),
        **values,
    )
    session.add(d)
    await session.flush()
    return d.id


async def _public(session) -> set[uuid.UUID]:  # noqa: ANN001
    orm = set(await session.scalars(select(Destination.id).where(publication.eligible())))
    sql = f"SELECT d.id FROM destinations d WHERE {publication.eligible_sql('d')}"  # noqa: S608
    assert orm == set((await session.execute(text(sql))).scalars())
    return orm


def test_filter_is_off_by_default() -> None:
    assert Settings.model_fields["publication_filter_enabled"].default is False
    assert publication.publication_filter_enabled() is False
    assert "destination_publication" not in publication.eligible_sql()
    with pytest.raises(ValueError):
        publication.eligible_sql("d; drop table x")


async def test_a_fix_is_attributed_to_the_destination_whose_radius_holds_it(session) -> None:  # noqa: ANN001
    dest = await _destination(session)
    assert await attribution.destination_for_fix(session, 10, 10, 20) == dest
    assert await attribution.destination_for_fix(session, 10.01, 10, 20) is None


async def test_without_the_filter_eligibility_is_the_active_status(session) -> None:  # noqa: ANN001
    active = await _destination(session)
    await _destination(session, status="inactive")
    assert await _public(session) == {active}
    assert (await session.get(Destination, active)).editorial_fields == []


async def test_with_the_filter_only_published_rows_are_eligible(session, filter_on, monkeypatch) -> None:  # noqa: ANN001
    async def no_blockers(*_: object) -> list[hygiene.Blocker]:
        return []

    dest = await _destination(session)
    other = await _destination(session)
    assert await _public(session) == set()

    await publication.set_status(session, dest, PublicationStatus.DRAFT, "test")
    assert await _public(session) == set()
    with pytest.raises(PublicationError) as unreviewed:
        await publication.set_status(session, dest, PublicationStatus.PUBLISHED, "test")
    assert "not_reviewed" in {b.code for b in unreviewed.value.blockers}

    row = await session.get(DestinationPublication, dest)
    row.reviewed_by, row.reviewed_at = "test-reviewer", utcnow()
    monkeypatch.setattr(hygiene, "publication_blockers", no_blockers)
    row = await publication.set_status(session, dest, PublicationStatus.PUBLISHED, "test")
    assert row.published_at is not None
    assert await _public(session) == {dest}
    assert await publication.eligible_ids(session, [dest, other]) == {dest}
    assert await publication.is_eligible(session, other) is False

    await publication.set_status(session, dest, PublicationStatus.UNPUBLISHED, "test")
    assert await _public(session) == set()


async def test_publishing_fails_closed_for_missing_destinations(session) -> None:  # noqa: ANN001
    with pytest.raises(PublicationError):
        await publication.set_status(session, uuid.uuid4(), PublicationStatus.DRAFT, "test")


async def test_protected_fields_keep_their_value_in_a_refresh(session) -> None:  # noqa: ANN001
    dest = await _destination(
        session,
        name="Reviewed Name",
        editorial_fields=editorial.merge_fields([], ["name", "crowd_contribution_eligible"]),
        crowd_contribution_eligible=False,
    )
    updates = ", ".join(
        f"{column} = {editorial.keep_sql(column, incoming)}"
        for column, incoming in (
            ("name", "'Source Name'"),
            ("category", "'beach'"),
            ("crowd_contribution_eligible", "true"),
        )
    )
    await session.execute(text(f"UPDATE destinations d SET {updates} WHERE d.id = :id"), {"id": dest})  # noqa: S608
    row = (
        await session.execute(
            select(Destination.name, Destination.category, Destination.crowd_contribution_eligible).where(
                Destination.id == dest
            )
        )
    ).one()
    assert tuple(row) == ("Reviewed Name", "beach", False)


async def test_keep_expr_on_upsert(session) -> None:  # noqa: ANN001
    dest = await _destination(session, name="Reviewed Name", editorial_fields=["location", "name"])
    stored = (await session.execute(select(Destination.source_id, Destination.source_ref))).one()
    await session.execute(
        insert(Destination)
        .values(
            name="Source Name",
            category="beach",
            location="SRID=4326;POINT(20 20)",
            country_code="IN",
            source_id=stored.source_id,
            source_ref=stored.source_ref,
        )
        .on_conflict_do_update(
            constraint="uq_destinations_source_ref",
            set_={
                "name": editorial.keep_expr("name", "Source Name"),
                "category": editorial.keep_expr("category", "beach"),
                "location": editorial.keep_expr("location", "SRID=4326;POINT(20 20)"),
            },
        )
    )
    row = (
        await session.execute(
            select(Destination.name, Destination.category, func.ST_AsText(Destination.location)).where(
                Destination.id == dest
            )
        )
    ).one()
    assert tuple(row) == ("Reviewed Name", "beach", "POINT(10 10)")


def test_unknown_editorial_names_are_errors() -> None:
    assert editorial.merge_fields(["name"], ["name", "category"]) == ["category", "name"]
    with pytest.raises(ValueError):
        editorial.merge_fields([], ["rating"])
    with pytest.raises(KeyError):
        editorial.keep_sql("website", "x.website")


async def test_duplicate_candidates_are_recorded_once_and_never_overwritten(session) -> None:  # noqa: ANN001
    first, second = await _destination(session), await _destination(session)
    await hygiene.record_duplicate_candidate(session, second, first, {"edge_m": 9})
    row = (await session.scalars(select(DestinationDuplicateReview))).one()
    assert (row.destination_a, row.destination_b, row.state) == (*sorted((first, second)), "pending")
    row.state = "distinct"
    await session.flush()
    await hygiene.record_duplicate_candidate(session, first, second, {"edge_m": 10})
    session.expire_all()
    row = (await session.scalars(select(DestinationDuplicateReview))).one()
    assert (row.state, row.evidence) == ("distinct", {"edge_m": 9})
    with pytest.raises(ValueError):
        await hygiene.record_duplicate_candidate(session, first, first, {})


def test_coordinate_problems() -> None:
    assert hygiene.coordinate_problems(10.0, 20.0) == []
    for lat, lon in ((91.0, 0.0), (0.0, 181.0), (float("nan"), 1.0), (0.0, 0.0)):
        assert hygiene.coordinate_problems(lat, lon)


def test_import_contract() -> None:
    assert len(curation_contract.TEMPLATE_COLUMNS) == len(set(curation_contract.TEMPLATE_COLUMNS)) == 53
    assert {o.value for o in curation_contract.Operation} == {"update_existing", "create_new", "add_photo", "clear"}
    assert set(curation_contract.EDITORIAL_SOURCES) == {"rova-editorial", "rova-editorial-hours", "rova-photography"}


def test_migration_chain_is_linear_and_joins_batch2_at_one_head() -> None:
    backend = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["mrg01"]  # one head: the merge of Batch 2 (0021) and this chain (rd05)
    assert script.get_revision("mrg01").down_revision == ("0021", "rd05")
    assert script.get_revision("rd01").down_revision == "0017"
    rd = [r.revision for r in script.iterate_revisions("rd05", "0017")]
    assert rd == ["rd05", "rd04", "rd03", "rd02", "rd01"]
    assert script.get_revision("0018").down_revision == "0017"  # 0018 is Batch 2's, not a destination revision
