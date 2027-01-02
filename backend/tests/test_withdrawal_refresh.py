"""An editorial withdrawal survives catalogue refreshes, including a venue OSM re-creates under a new object id, and
stays apart from ordinary source removal (FIX B). Synthetic OSM data only (tests/osm_builder.py)."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest

from app.core.db import get_sessionmaker
from app.domains.discovery import publication
from app.domains.discovery.venues import curation, hygiene, review
from app.domains.discovery.venues.hygiene import VisitorSuitability
from tests import factories as f
from tests.conftest import sign_in
from tests.osm_builder import Osm, base_world
from tests.test_curation_import import new_record, run, sheet

pytest.importorskip("osmium")
from tests.test_venue_pipeline import run as refresh  # noqa: E402

API = "/api/v1"
LON, LAT = 70.3, 10.3
NAME = "TEST Lookout"


@pytest.fixture(autouse=True)
def no_blockers(monkeypatch: pytest.MonkeyPatch) -> None:
    async def none(*_: object) -> list[hygiene.Blocker]:
        return []

    monkeypatch.setattr(hygiene, "publication_blockers", none)


def world(v: int, shape: str | None = "node") -> Osm:
    """`shape` is how OSM maps the lookout: a node, a way that replaces it, a large way whose centre is over 300 m
    from the old node, or not at all. The museum is an unrelated venue that changes with every version."""
    o = base_world()
    tags = {"tourism": "viewpoint", "name": NAME}
    if shape == "node":
        o.node(201, LON, LAT, version=v, **tags)
    elif shape in ("way", "large_way"):
        d = 0.0003 if shape == "way" else 0.005  # 1 km across: within the viewpoint boundary limit
        west, south = (LON - d, LAT - d) if shape == "way" else (LON - 0.0005, LAT - 0.0005)
        east, north = west + 2 * d, south + 2 * d
        o.ring(501, [(west, south), (east, south), (east, north), (west, north)], version=v, **tags)
    o.node(202, 70.32, 10.32, version=v, tourism="museum", name=f"TEST Gallery Museum v{v}")
    return o


async def rows(session, like: str = NAME) -> list[tuple]:  # noqa: ANN001
    """(id, status, inactive_reason, osm_type, osm_id) of the records with that name."""
    await session.rollback()
    out = await f.raw(
        session,
        "SELECT id, status, inactive_reason, osm_type, osm_id FROM destinations WHERE name LIKE :n ORDER BY created_at",
        n=f"{like}%",
    )
    await session.rollback()
    return [tuple(r) for r in out]


async def public_names(session) -> list[str]:  # noqa: ANN001
    await session.rollback()
    out = await f.raw(
        session,
        f"SELECT d.name FROM destinations d WHERE {publication.eligible_sql()} "  # noqa: S608
        f"AND {publication.visitor_allowed_sql()} ORDER BY d.name",
    )
    await session.rollback()
    return [r[0] for r in out]


async def withdraw(how: str, ident: uuid.UUID, client, session) -> None:  # noqa: ANN001
    if how == "admin":
        admin = await sign_in(client, f"admin-{uuid.uuid4().hex[:8]}@example.test")
        await f.make_role(session, admin["user"]["id"])
        r = await client.patch(
            f"{API}/internal/admin/destinations/{ident}", json={"status": "inactive"}, headers=admin["headers"]
        )
        assert r.status_code == 200, r.text
        return
    async with get_sessionmaker()() as s:
        if how in ("unpublished", "rejected"):
            await publication.set_status(s, ident, publication.PublicationStatus(how), "test")
        else:
            await review.record_review(s, ident, "content-lead", suitability=VisitorSuitability(how))
        await s.commit()


async def decision(session, ident: uuid.UUID) -> list[tuple]:  # noqa: ANN001
    await session.rollback()
    out = await f.raw(
        session, "SELECT status, visitor_suitability FROM destination_publication WHERE destination_id = :i", i=ident
    )
    await session.rollback()
    return [tuple(r) for r in out]


@pytest.mark.parametrize("shape", ["way", "large_way"])
@pytest.mark.parametrize("how", ["admin", "unpublished", "rejected", "private_residence", "not_visitor"])
async def test_a_venue_remapped_under_a_new_osm_object_stays_withdrawn(
    client, session, tmp_path, how: str, shape: str
) -> None:  # noqa: ANN001
    await refresh(tmp_path, world(1), "v1")
    [(ident, *_)] = await rows(session)
    await withdraw(how, ident, client, session)
    before, status = await decision(session, ident), (await rows(session))[0][1]

    for n, v in enumerate((2, 3, 3)):  # the new object arrives, changes, then repeats unchanged
        res = await refresh(tmp_path, world(v, shape), f"r{n}")
        assert res["status"] == "succeeded", res
        assert await rows(session) == [(ident, status, None, "way", 501)]
        assert await decision(session, ident) == before
        assert (await rows(session, f"TEST Gallery Museum v{v}"))[0][1] == "active"  # unrelated venues keep updating
    if how in ("admin", "private_residence", "not_visitor"):  # hidden with the filter off, too
        assert NAME not in await public_names(session)


async def test_an_ordinary_source_removal_is_not_a_withdrawal(session, tmp_path) -> None:  # noqa: ANN001
    await refresh(tmp_path, world(1), "v1")
    [(ident, *_)] = await rows(session)
    await refresh(tmp_path, world(2, None), "gone")
    assert await rows(session) == [(ident, "inactive", "source_removed", "node", 201)]
    await refresh(tmp_path, world(3), "back")
    assert await rows(session) == [(ident, "active", None, "node", 201)]

    await refresh(tmp_path, world(4, None), "gone-again")
    await refresh(tmp_path, world(5, "way"), "remapped")  # not withdrawn: the new object is a new, public venue
    old, new = await rows(session)
    assert old == (ident, "inactive", "source_removed", "node", 201)
    assert new[1:] == ("active", None, "way", 501) and new[0] != ident


async def test_deactivating_a_source_removed_venue_is_a_withdrawal(client, session, tmp_path) -> None:  # noqa: ANN001
    await refresh(tmp_path, world(1), "v1")
    [(ident, *_)] = await rows(session)
    await refresh(tmp_path, world(2, None), "gone")
    await withdraw("admin", ident, client, session)
    for n, v in enumerate((3, 4)):
        await refresh(tmp_path, world(v), f"back{n}")
        assert await rows(session) == [(ident, "inactive", None, "node", 201)]


async def _editorial(session, tmp_path: Path, status: str = "published") -> tuple[uuid.UUID, bytes]:  # noqa: ANN001
    await refresh(tmp_path, base_world(), "places")
    data = sheet(
        new_record(
            name=NAME,
            lat=f"{LAT:.6f}",
            lon=f"{LON:.6f}",
            admin_region="TEST State",
            publication_status=status,
            category="viewpoint",
            description="A synthetic lookout.",
            description_source_key="rova-editorial",
        )
    )
    created = await run(data, tmp_path / "recovery")
    assert created["status"] == "applied", created
    return uuid.UUID(created["rows"][0]["destination_id"]), data


@pytest.mark.parametrize("how", ["admin", "unpublished", "rejected", "private_residence", "not_visitor"])
async def test_a_refresh_adds_no_public_copy_of_a_withdrawn_editorial_record(
    client, session, tmp_path, how: str
) -> None:  # noqa: ANN001
    ident, _ = await _editorial(session, tmp_path)
    await withdraw(how, ident, client, session)
    for n, (v, shape) in enumerate(((1, "node"), (2, "node"), (3, "way"), (3, "way"))):
        res = await refresh(tmp_path, world(v, shape), f"r{n}")
        assert res["status"] == "succeeded", res
        [row] = await rows(session)
        assert row[:3] == (ident, "inactive", None) and row[3:] == (shape, 201 if shape == "node" else 501)
        assert NAME not in await public_names(session)
        assert f"TEST Gallery Museum v{v}" in await public_names(session)


async def test_a_rolled_back_import_does_not_hide_the_catalogue_venue(session, tmp_path) -> None:  # noqa: ANN001
    ident, _ = await _editorial(session, tmp_path)
    async with get_sessionmaker()() as s:
        [(batch,)] = await f.raw(s, "SELECT id FROM curation_batches")
        assert (await curation.rollback(s, batch, actor="test"))["status"] == "rolled_back"
    await refresh(tmp_path, world(1), "v1")
    old, new = await rows(session)
    assert old == (ident, "inactive", None, None, None)
    assert new[1:] == ("active", None, "node", 201)


async def test_an_active_record_is_linked_before_a_hidden_one_of_the_same_name(client, session, tmp_path) -> None:  # noqa: ANN001
    hidden, data = await _editorial(session, tmp_path)
    await withdraw("unpublished", hidden, client, session)
    source = await f.source(session, "wikidata")
    active = uuid.uuid4()
    await f.raw(
        session,
        "INSERT INTO destinations (id, name, category, location, country_code, source_id, source_ref) VALUES "
        "(:i, :n, 'viewpoint', ST_SetSRID(ST_MakePoint(:lon, :lat), 4326), 'IN', :src, 'Q910001')",
        i=active,
        n=NAME,
        lon=LON + 0.001,
        lat=LAT,
        src=source,
    )
    await session.commit()
    await refresh(tmp_path, world(1), "v1")
    assert {r[0]: r[1:] for r in await rows(session)} == {
        hidden: ("inactive", None, None, None),
        active: ("active", None, "node", 201),
    }
