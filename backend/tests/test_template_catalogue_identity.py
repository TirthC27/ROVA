"""Batch 3: the original template against the authorised catalogue. Skipped unless
ROVA_TEMPLATE_CATALOGUE_URL names a DISPOSABLE database on this host with the catalogue restored into it.

    export ROVA_PG_PORT=55447 ROVA_PGDATA=<lane cluster>
    DUMP=<catalogue>/rova_catalogue_2026-12-26.dump        # its .sha256 file must verify
    (cd "$(dirname "$DUMP")" && sha256sum -c rova_catalogue_2026-12-26.dump.sha256)
    scripts/with_local_pg.sh bash -c "scripts/restore_catalogue.sh $DUMP rova_catalogue_g &&
      ROVA_TEMPLATE_CATALOGUE_URL=postgresql+asyncpg://rova@127.0.0.1:$ROVA_PG_PORT/rova_catalogue_g \\
      uv run pytest -q tests/test_template_catalogue_identity.py"

It applies the 51 existing rows as drafts and rolls them back; drop the database afterwards. Only counts are reported:
no catalogue name, id or coordinate beyond the public template leaves this test."""

from __future__ import annotations

import os
import uuid
from collections import Counter
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.domains.discovery import publication
from app.domains.discovery.venues import curation, hygiene
from tests.fixtures.pilot import evidence
from tests.test_curation_import import sheet
from tests.test_template_validation import NEW_POINTS, TEMPLATE, filled, template

URL = os.environ.get("ROVA_TEMPLATE_CATALOGUE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="ROVA_TEMPLATE_CATALOGUE_URL: no disposable catalogue database")


async def identity(session: AsyncSession, row: dict[str, str]) -> tuple[str, list[str]]:
    """Independent of the importer: (matched | ambiguous | missing, the template columns that differ)."""
    by_id = (
        await session.execute(
            text(
                "SELECT name, category, country_code, admin_region, boundary_type, geofence_radius_m, status, "
                "crowd_contribution_eligible, ST_Distance(location, CAST(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) "
                "AS geography)) FROM destinations WHERE id = :i"
            ),
            {"i": uuid.UUID(row["destination_id"]), "lat": float(row["lat"]), "lon": float(row["lon"])},
        )
    ).one_or_none()
    by_osm = set(
        await session.scalars(
            text(
                "SELECT destination_id FROM destination_osm_refs WHERE osm_type = :t AND osm_id = :o "
                "UNION SELECT id FROM destinations WHERE osm_type = :t AND osm_id = :o"
            ),
            {"t": row["osm_type"], "o": int(row["osm_id"])},
        )
    )
    if by_id is None and not by_osm:
        return "missing", []
    if by_id is None or by_osm != {uuid.UUID(row["destination_id"])}:
        return "ambiguous", []
    name, category, country, region, boundary, radius, status, eligible, distance = by_id
    differs = {
        "expected_catalogue_name": name != row["expected_catalogue_name"],
        "category": category != row["category"],
        "country_code": country != row["country_code"],
        "admin_region": region != row["admin_region"],
        "boundary_type_current": boundary != row["boundary_type_current"],
        "geofence_radius_m": radius != int(row["geofence_radius_m"]),
        "crowd_contribution_eligible": eligible != (row["crowd_contribution_eligible"] == "yes"),
        "lat/lon": distance > curation.SAME_POINT_M,
        "status_active": status != "active",
    }
    return "matched", [column for column, changed in differs.items() if changed]


async def counts(session: AsyncSession) -> tuple:
    row = (
        await session.execute(
            text(
                "SELECT (SELECT count(*) FROM destinations), (SELECT count(*) FROM destination_publication), "
                "(SELECT count(*) FROM destination_photos), (SELECT count(*) FROM destination_duplicate_reviews)"
            )
        )
    ).one()
    await session.rollback()
    return tuple(row)


async def test_the_existing_identities_in_the_authorised_catalogue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = make_url(URL)
    assert url.host in ("127.0.0.1", "localhost") and url.database.startswith("rova_catalogue"), (
        "only a disposable local catalogue database"
    )
    existing = [r for r in template() if r["operation"] == "update_existing"]
    ids = [uuid.UUID(r["destination_id"]) for r in existing]
    engine = create_async_engine(URL)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as s:
            before = await counts(s)
            assert before[1:] == (0, 0, 0), "not a freshly restored database"

            checks = [await identity(s, r) for r in existing]
            await s.rollback()
            state = Counter(kind for kind, _ in checks)
            differs = Counter(column for _, columns in checks for column in columns)

            dry = await curation.run_import(s, TEMPLATE.read_bytes(), "original_template.csv")
            errors = Counter(e["code"] for r in dry["rows"] for e in r["errors"])
            warnings = Counter(w.split(";")[0] for r in dry["rows"] for w in r["warnings"])
            resolved = sum(
                r["action"] != "error" and r["destination_id"] == t["destination_id"]
                for r, t in zip(dry["rows"], template(), strict=True)
            )
            assert await counts(s) == before
            assert (state["matched"], resolved, errors) == (51, 51, Counter(missing_value=3)), (state, errors)
            assert [r["import_key"] for r in dry["rows"] if r["errors"]] == list(NEW_POINTS)

            # Draft the 51 in this disposable database: none is public, none is publishable yet.
            applied = await curation.run_import(
                s,
                sheet(*(filled(r) for r in existing)),
                "original_template_existing.csv",
                apply=True,
                actor="pilot-editor",
                recovery_dir=tmp_path / "recovery",
            )
            assert applied["status"] == "applied", applied["summary"]
            with monkeypatch.context() as patch:
                patch.setattr(get_settings(), "publication_filter_enabled", True)
                visible = len(await publication.eligible_ids(s, ids))
            assert visible == 0
            blockers: Counter = Counter()
            for ident in ids:
                blockers.update({b.code for b in await hygiene.publication_blockers(s, ident)})
            await s.rollback()
            drafted = await counts(s)
            assert blockers["geography_not_checked"] == blockers["visitor_suitability_unreviewed"] == 51
            [(described,)] = (
                await s.execute(text("SELECT count(description) FROM destinations WHERE id = ANY(:ids)"), {"ids": ids})
            ).all()
            await s.rollback()

            undone = await curation.rollback(s, uuid.UUID(applied["batch_id"]), actor="pilot-editor")
            assert undone["status"] == "rolled_back", undone["status"]
            assert await counts(s) == before
    finally:
        await engine.dispose()

    evidence.record(
        "ROVA_TEMPLATE_RESULT",
        "authorised_catalogue",
        {
            "status": "checked",
            "identities_checked": 51,
            "matched": state["matched"],
            "ambiguous": state["ambiguous"],
            "missing": state["missing"],
            "resolved_by_importer": resolved,
            "columns_differing_from_catalogue": dict(differs),
            "dry_run_errors": dict(errors),
            "dry_run_warnings": dict(warnings),
            "drafts_applied_to_disposable_database": 51,
            "drafts_visible_with_filter_on": visible,
            "destination_rows_unchanged_in_number": drafted[0] == before[0],
            "publication_blockers_by_destination": dict(blockers),
            "existing_records_with_description": described,
            "catalogue_photos": before[2],
            "rolled_back": True,
        },
    )
