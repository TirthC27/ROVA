"""Defects the Batch 3 pilot and template validation found in application code. Each test states the required
behaviour and fails until the code is corrected. Synthetic records on real PostGIS, no monkeypatched blockers."""

from __future__ import annotations

import uuid

import httpx
import pytest

from app.core.db import get_sessionmaker
from app.domains.discovery import publication
from app.domains.discovery.venues import review
from tests import factories as f
from tests.test_curation_import import REVIEW, new_record, rollback, run, sheet


async def create(tmp_path, ref: str, name: str, **cells: str) -> uuid.UUID:  # noqa: ANN001
    result = await run(sheet(new_record(ref, name, **cells)), tmp_path / "recovery")
    assert result["status"] == "applied", result
    return uuid.UUID(result["rows"][0]["destination_id"])


async def approve(destination_id: uuid.UUID) -> None:
    async with get_sessionmaker()() as s:
        await review.record_review(s, destination_id, "pilot-editor", suitability="public_visitor", geo_checked=True)
        await s.commit()


async def record(session, destination_id: uuid.UUID) -> dict:  # noqa: ANN001
    await session.rollback()
    [(row,)] = await f.raw(
        session,
        "SELECT to_jsonb(p) - 'updated_at' FROM destination_publication p WHERE destination_id = :i",
        i=destination_id,
    )
    await session.rollback()
    return row


def publish_row(ref: str, name: str, status: str) -> dict[str, str]:
    return new_record(ref, name, publication_status=status)


async def test_rolling_back_an_unpublish_restores_the_publication_record(session, tmp_path) -> None:  # noqa: ANN001
    """curation.py `_restore` republishes through `publication.set_status`, which stamps a new `published_at`, and
    does not write the recorded one back. The publishing batch before it can then never be rolled back."""
    ident = await create(tmp_path, "SYN-DEF-1", "Synthetic Promenade")
    await approve(ident)
    published = await run(sheet(publish_row("SYN-DEF-1", "Synthetic Promenade", "published")), tmp_path / "recovery")
    assert published["status"] == "applied", published
    before = await record(session, ident)
    withdrawn = await run(sheet(publish_row("SYN-DEF-1", "Synthetic Promenade", "unpublished")), tmp_path / "recovery")
    assert withdrawn["status"] == "applied", withdrawn

    assert (await rollback(withdrawn["batch_id"]))["status"] == "rolled_back"
    assert await record(session, ident) == before
    result = await rollback(published["batch_id"])
    assert result["status"] == "rolled_back", result["conflicts"]


@pytest.mark.parametrize("how", ["publication_admin_unpublish", "review_private_residence"])
async def test_withdrawing_outside_the_import_hides_an_import_created_record(
    client: httpx.AsyncClient,
    session,  # noqa: ANN001
    tmp_path,  # noqa: ANN001
    how: str,
) -> None:
    """A record the import created is active only while published (curation.py `_set_own_status`). The operator
    tools (publication.set_status via publication_admin.py, review.record_review) leave it active, so with the
    publication filter off a withdrawn record, even a reviewed private residence, stays public (B1-02)."""
    ident = await create(tmp_path, "SYN-DEF-2", "Synthetic Courtyard")
    await approve(ident)
    result = await run(sheet(publish_row("SYN-DEF-2", "Synthetic Courtyard", "published")), tmp_path / "recovery")
    assert result["status"] == "applied", result
    assert (await client.get(f"/api/v1/destinations/{ident}")).status_code == 200

    async with get_sessionmaker()() as s:
        if how == "review_private_residence":
            assert await review.record_review(s, ident, "pilot-editor", suitability="private_residence")
        else:  # what `publication_admin.py unpublish` calls
            await publication.set_status(s, ident, publication.PublicationStatus.UNPUBLISHED, "pilot-editor")
        await s.commit()
    assert (await record(session, ident))["status"] == "unpublished"
    assert (await client.get(f"/api/v1/destinations/{ident}")).status_code == 404


async def test_the_operator_tool_can_republish_an_import_created_record(
    client: httpx.AsyncClient,
    session,  # noqa: ANN001
    tmp_path,  # noqa: ANN001
) -> None:
    """The other half of B1-02: withdrawal deactivates the record, so publishing it again must reactivate it. A draft
    that was never published still goes through the import, and a refused publication leaves the record inactive."""
    ident = await create(tmp_path, "SYN-DEF-5", "Synthetic Terrace")
    await approve(ident)
    async with get_sessionmaker()() as s:
        with pytest.raises(publication.PublicationError, match="destination_inactive"):
            await publication.set_status(s, ident, publication.PublicationStatus.PUBLISHED, "pilot-editor")
    result = await run(sheet(publish_row("SYN-DEF-5", "Synthetic Terrace", "published")), tmp_path / "recovery")
    assert result["status"] == "applied", result

    async def change(status: publication.PublicationStatus) -> None:
        async with get_sessionmaker()() as s:
            await publication.set_status(s, ident, status, "pilot-editor")
            await s.commit()

    await change(publication.PublicationStatus.UNPUBLISHED)
    async with get_sessionmaker()() as s:
        await review.record_review(s, ident, "pilot-editor", suitability="not_visitor")
        await s.commit()
    with pytest.raises(publication.PublicationError, match="not_visitor"):
        await change(publication.PublicationStatus.PUBLISHED)
    await session.rollback()
    assert await f.raw(session, "SELECT status FROM destinations WHERE id = :i", i=ident) == [("inactive",)]
    await approve(ident)
    await change(publication.PublicationStatus.PUBLISHED)
    assert (await client.get(f"/api/v1/destinations/{ident}")).status_code == 200


async def test_a_pending_duplicate_pair_with_an_unpublished_draft_blocks_publication(session, tmp_path) -> None:  # noqa: ANN001
    """venues/hygiene.py `_duplicate_blockers` skips a pair whose other record is not active. Records the import
    created are inactive until published, so one of two drafts listed as duplicates publishes with no decision."""
    first = await create(tmp_path, "SYN-DEF-3", "Synthetic Arcade")
    second = await create(tmp_path, "SYN-DEF-4", "Synthetic Arcade", duplicate_ids_to_review=str(first))
    assert await f.raw(session, "SELECT state FROM destination_duplicate_reviews") == [("pending",)]
    await session.rollback()
    await approve(second)

    row = new_record("SYN-DEF-4", "Synthetic Arcade", publication_status="published", **REVIEW)
    result = await run(sheet(row), tmp_path / "recovery")
    assert result["status"] == "invalid", "published although the duplicate pair has no decision"
    assert "duplicate_review_pending" in result["rows"][0]["errors"][0]["message"]
