"""Batch 1 integration: the editorial import against the real hygiene blockers, not a replaced stub."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.domains.discovery.venues import curation, review
from tests.test_curation_import import REVIEW, sheet, update, venue


async def run(data: bytes, recovery: Path) -> dict:
    async with get_sessionmaker()() as s:
        return await curation.run_import(s, data, "synthetic.csv", apply=True, actor="OPS", recovery_dir=recovery)


def codes(report: dict) -> set[str]:
    return {e["code"] for r in report["rows"] for e in r["errors"]}


async def test_import_publishes_only_after_the_hygiene_review(client, session, monkeypatch, tmp_path):  # noqa: ANN001
    monkeypatch.setattr(get_settings(), "publication_filter_enabled", True)
    ident = await venue(session, "Synthetic Garden")
    data = sheet(update(ident, "Synthetic Garden", publication_status="published", **REVIEW))

    blocked = await run(data, tmp_path)
    assert codes(blocked) == {"publication_blocked"}
    assert (await client.get(f"/api/v1/destinations/{ident}")).status_code == 404

    await review.record_review(session, ident, "ED1", suitability="public_visitor")
    await session.commit()
    assert codes(await run(data, tmp_path)) == set()
    assert (await client.get(f"/api/v1/destinations/{ident}")).status_code == 200


async def test_import_cannot_open_a_sensitive_place_to_contribution(session, tmp_path):  # noqa: ANN001
    ident = await venue(session, "Synthetic Shrine")
    refused = await run(sheet(update(ident, "Synthetic Shrine", category_override="religious_site")), tmp_path)
    assert codes(refused) == {"sensitive_crowd_contribution"}

    accepted = update(ident, "Synthetic Shrine", category_override="religious_site", crowd_contribution_eligible="no")
    assert codes(await run(sheet(accepted), tmp_path)) == set()
    eligible = await session.scalar(
        text("SELECT crowd_contribution_eligible FROM destinations WHERE id = :i"), {"i": ident}
    )
    assert eligible is False
