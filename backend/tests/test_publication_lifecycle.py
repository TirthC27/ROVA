"""Publication lifecycle through the operator script, catalogue refresh against the gate, and the rd01 upgrade."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.db import dispose_engine, get_sessionmaker
from app.core.models import AuditEvent
from app.domains.discovery import publication
from app.domains.discovery.models import DestinationPublication, LaunchArea
from app.domains.discovery.venues import hygiene, pipeline
from scripts import publication_admin
from tests import factories as f
from tests.conftest import BACKEND, TEST_DB, sign_in
from tests.test_geofences import cell, ids, venue
from tests.test_publication_paths import listed, searched
from tests.test_venue_pipeline import REG, world


@pytest.fixture
def filter_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "publication_filter_enabled", True)


@pytest.fixture
def no_blockers(monkeypatch: pytest.MonkeyPatch) -> None:
    async def none(*_: object) -> list:
        return []

    monkeypatch.setattr(hygiene, "publication_blockers", none)


async def admin(*argv: str) -> tuple[int, dict]:
    return await publication_admin.run(publication_admin.parser().parse_args(list(argv)))


async def test_draft_review_publish_unpublish_reject(client, session, filter_on, no_blockers):  # noqa: ANN001
    did = str(await f.destination(session, "Curated Fort", 15.5, 73.8, "fort"))
    url = f"/api/v1/destinations/{did}"
    code, _ = await admin("area", "GOA-1", "--name", "Test area", "--country", "in", "--supported", "--actor", "OPS")
    assert code == 0
    code, _ = await admin("area", "GOA-1", "--name", "Renamed area", "--country", "IN", "--actor", "OPS")
    area = await session.get(LaunchArea, "GOA-1")
    assert code == 0 and (area.name, area.supported) == ("Renamed area", True)  # omitted options are not blanked

    code, result = await admin("draft", did, "--area", "GOA-1", "--wave", "A", "--actor", "OPS")
    assert (code, result["changes"][0]["status"]) == (0, "draft")
    assert (await client.get(url)).status_code == 404  # a new draft is not public

    code, result = await admin("publish", did, "--actor", "OPS")
    assert code == 1 and "not_reviewed" in {b["code"] for b in result["blockers"]}
    assert (await admin("submit", did, "--actor", "OPS"))[0] == 0
    code, _ = await admin("review", did, "--suitability", "public_visitor", "--geo-checked", "--actor", "ED1")
    assert code == 0 and (await client.get(url)).status_code == 404  # a review alone publishes nothing
    assert (await admin("publish", did, "--actor", "ED1"))[0] == 0
    assert (await client.get(url)).status_code == 200

    # A published destination is not moved back to draft silently.
    code, result = await admin("draft", did, "--actor", "OPS")
    assert code == 1 and result["error"] == "refused" and (await client.get(url)).status_code == 200

    assert (await admin("unpublish", did, "--actor", "ED1", "--note", "closed for works"))[0] == 0
    assert (await client.get(url)).status_code == 404
    session.expire_all()
    row = await session.get(DestinationPublication, uuid.UUID(did))
    assert (row.status, row.launch_area_code, row.launch_wave, row.reviewed_by, row.geo_checked_by) == (
        "unpublished",
        "GOA-1",
        "A",
        "ED1",
        "ED1",
    )
    assert row.published_at and row.unpublished_at and row.review_note == "closed for works"
    assert (await admin("reject", did, "--actor", "ED1"))[0] == 0
    assert (await client.get(url)).status_code == 404
    code, result = await admin("list", "--status", "rejected")
    assert [i["destination_id"] for i in result["items"]] == [did]
    actions = set(await session.scalars(select(AuditEvent.action).where(AuditEvent.target_id == did)))
    assert {"publication.draft", "publication.reviewed", "publication.published", "publication.unpublished"} <= actions


@pytest.mark.parametrize("suitability", ["private_residence", "not_visitor", "unreviewed"])
async def test_disqualifying_review_withdraws(client, session, filter_on, no_blockers, suitability):  # noqa: ANN001
    did = str(await venue(session, "Harbour Reviewed Beach"))
    url = f"/api/v1/destinations/{did}"
    await admin("draft", did, "--actor", "OPS")
    await admin("review", did, "--suitability", "public_visitor", "--actor", "ED1")
    assert (await admin("publish", did, "--actor", "ED1"))[0] == 0

    # A review that keeps the record suitable leaves it published.
    code, result = await admin("review", did, "--note", "checked again", "--actor", "ED1")
    assert (code, result["changes"][0]["status"], result["changes"][0]["withdrawn"]) == (0, "published", False)
    assert await listed(client) == {did} and await searched(client, "TEST Harbour") == {did}
    assert ids(await cell(client)) == {did} and (await client.get(url)).status_code == 200

    code, result = await admin("review", did, "--suitability", suitability, "--actor", "ED1")
    assert code == 0
    assert result["changes"] == [
        {"destination_id": did, "from": "published", "status": "unpublished", "withdrawn": True}
    ]
    assert await listed(client) == set() and await searched(client, "TEST Harbour") == set()
    assert ids(await cell(client)) == set()
    assert (await client.get(url)).status_code == 404
    assert (await client.get(f"{url}/boundary")).status_code == 404
    session.expire_all()
    row = await session.get(DestinationPublication, uuid.UUID(did))
    assert (row.status, row.visitor_suitability) == ("unpublished", suitability) and row.unpublished_at
    actions = set(await session.scalars(select(AuditEvent.action).where(AuditEvent.target_id == did)))
    assert "publication.unpublished" in actions


async def test_one_blocked_id_changes_nothing(session, no_blockers):  # noqa: ANN001
    ready = str(await f.destination(session, "Ready", 15.5, 73.8))
    unreviewed = str(await f.destination(session, "Unreviewed", 15.6, 73.8))
    await admin("draft", ready, unreviewed, "--actor", "OPS")
    await admin("review", ready, "--actor", "ED1")
    assert (await admin("publish", ready, unreviewed, "--actor", "ED1"))[0] == 1
    assert set(await session.scalars(select(DestinationPublication.status))) == {"draft"}
    assert (await admin("draft", str(uuid.uuid4()), "--actor", "OPS"))[0] == 1
    assert (await admin("draft", ready, "--area", "NOWHERE", "--actor", "OPS"))[0] == 1


def test_actor_is_never_contact_data():
    with pytest.raises(SystemExit):
        publication_admin.parser().parse_args(["publish", str(uuid.uuid4()), "--actor", "someone@example.test"])


async def test_catalogue_refresh_cannot_publish(client, session, tmp_path, filter_on, no_blockers):  # noqa: ANN001
    pytest.importorskip("osmium")

    async def refresh(version: int) -> None:
        pbf = world(version).write(tmp_path / f"v{version}.osm")
        opts = pipeline.Options(extract="test", pbf=str(pbf), work_dir=str(tmp_path / "w"))
        result = await pipeline.run(opts, progress=lambda _m: None, reg=REG)
        assert result["status"] == "succeeded"

    async def public() -> set[uuid.UUID]:
        from app.domains.discovery.models import Destination

        await session.rollback()
        return set(await session.scalars(select(Destination.id).where(publication.eligible())))

    await refresh(1)
    assert await public() == set()  # a first import publishes nothing
    [(beach,)] = await f.raw(session, "select id from destinations where name = 'TEST Sunny Beach' limit 1")
    await admin("draft", str(beach), "--actor", "OPS")
    await admin("review", str(beach), "--actor", "ED1")
    assert (await admin("publish", str(beach), "--actor", "ED1"))[0] == 0
    await refresh(2)
    assert await public() == {beach}  # the decision survives a refresh; records it added or changed stay private
    assert await session.scalar(select(func.count()).select_from(DestinationPublication)) == 1

    await admin("unpublish", str(beach), "--actor", "ED1")
    await refresh(1)
    assert await public() == set()


async def test_upgrade_from_0017_keeps_data_and_publishes_nothing(client, session):  # noqa: ANN001
    env = {**os.environ, "ROVA_DATABASE_URL": TEST_DB}

    def alembic(*args: str) -> None:
        r = subprocess.run(  # noqa: S603 - fixed command, test-chosen arguments
            [sys.executable, "-m", "alembic", *args],
            cwd=BACKEND,
            env=env,
            capture_output=True,
            text=True,
        )
        assert r.returncode == 0, r.stderr

    user = await sign_in(client, "before-upgrade")
    await session.rollback()
    await dispose_engine()
    try:
        alembic("downgrade", "0017")
        async with get_sessionmaker()() as s:
            source = await f.source(s)
            [(did,)] = await f.raw(
                s,
                "insert into destinations (id, name, category, location, country_code, source_id, source_ref) values "
                "(gen_random_uuid(), 'TEST Before', 'beach', ST_GeogFromText('POINT(73.8 15.5)'), 'IN', :src, 'x') "
                "returning id",
                src=source,
            )
            await f.raw(
                s,
                "insert into wishlist_items (user_id, destination_id, updated_at) values (:u, :d, now())",
                u=uuid.UUID(user["user"]["id"]),
                d=did,
            )
            await s.commit()
        await dispose_engine()
    finally:
        alembic("upgrade", "head")
    async with get_sessionmaker()() as s:
        assert await f.raw(s, "select id, status, editorial_fields from destinations") == [(did, "active", [])]
        assert await f.raw(s, "select destination_id from wishlist_items") == [(did,)]
        assert await f.raw(s, "select count(*) from destination_publication") == [(0,)]
    await dispose_engine()
