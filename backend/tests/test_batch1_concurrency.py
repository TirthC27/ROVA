"""Batch 1 follow-up: lock order between deleting a point-earning footprint and reusing its photo.

Deleting a footprint that earned a creator point reverses the point (locks the user row FOR UPDATE) and discards
its photo (locks the upload row FOR UPDATE). Creating a footprint with the same photo share-locks the upload
(`claim_for`) and then inserts a row whose foreign key takes KEY SHARE on the same user row. If the delete locks
the user before the photo, the two wait on each other and PostgreSQL aborts one of them with a deadlock.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.db import get_sessionmaker
from app.core.models import MediaUpload
from app.domains.creators.models import Creator, CreatorApplication
from app.domains.engagement.models import Footprint as FootprintRow
from app.domains.media import service as media
from tests import factories as f
from tests.test_batch1_media import (
    COLA,
    _author,
    _file,
    _footprint,
    _status,
    _upload,
    auto_approve,  # noqa: F401  (autouse fixture: uploads approved at once)
)


async def _make_creator(session, uid: uuid.UUID) -> None:
    application = CreatorApplication(
        user_id=uid,
        full_name="TEST",
        contact_email="t@example.test",
        x_handle="t",
        audience_range="under_1k",
        terms_version="t",
        status="approved",
    )
    session.add(application)
    await session.flush()
    session.add(Creator(user_id=uid, application_id=application.id, referral_code="TEST-CODE-9"))
    await session.commit()


async def test_deleting_a_rewarded_footprint_while_its_photo_is_reused_does_not_deadlock(client, session):
    u = await _author(client, "lock-order")
    uid = uuid.UUID(u["user"]["id"])
    await _make_creator(session, uid)
    first = await f.destination(session, "Cola", *COLA)
    second = await f.destination(session, "Agonda", *COLA)
    photo, url = await _upload(client, u)
    fp = await _footprint(client, u, first, photo)
    awarded = await f.raw(
        session, "select count(*) from points_ledger where user_id = :u and reason = 'qualifying_footprint'", u=uid
    )
    assert awarded[0][0] == 1, "the footprint must have earned a point, so deleting it locks the user row"
    path = await _file(session, photo)

    async with get_sessionmaker()() as reusing:
        # Step 1 of creating a footprint: share-lock the photo and keep the transaction open.
        assert await media.claim_for(reusing, uuid.UUID(photo), uid, "footprint") == uuid.UUID(photo)

        delete = asyncio.create_task(client.delete(f"/api/v1/footprints/{fp}", headers=u["headers"]))
        await asyncio.sleep(0.5)  # the delete now waits on the photo lock (and, before the fix, holds the user row)
        assert not delete.done()

        # Step 2: insert the new footprint. Its user_id foreign key needs KEY SHARE on the user row.
        reusing.add(
            FootprintRow(
                user_id=uid,
                destination_id=second,
                visited_at=datetime.now(UTC),
                location_verified=True,
                visibility="community",
                experience_tags=[],
                photo_upload_id=uuid.UUID(photo),
            )
        )
        await asyncio.wait_for(reusing.flush(), 10)
        await reusing.commit()

    r = await asyncio.wait_for(delete, 10)
    assert r.status_code == 204, r.text

    # The photo is still used by the new footprint: it stays, and stays public.
    status = await session.scalar(
        select(MediaUpload.status).where(MediaUpload.id == uuid.UUID(photo)).execution_options(populate_existing=True)
    )
    assert status == "approved"
    assert path.is_file()
    assert await _status(client, url) == 200
    # The deleted footprint's point was reversed exactly once.
    reversals = await f.raw(
        session, "select count(*) from points_ledger where user_id = :u and reason = 'reversal'", u=uid
    )
    assert reversals[0][0] == 1
