"""FINDING-1501: deleted, detached, private or consent-revoked user photos must not stay publicly fetchable."""

from __future__ import annotations

import asyncio
import io
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from PIL import Image

from app.core.db import get_sessionmaker
from app.core.storage import local_path
from app.domains.media import service as media
from app.domains.users import service as users
from tests import factories as f
from tests.conftest import consent, sign_in

COLA = (15.0469, 73.9750)


@pytest.fixture(autouse=True)
def auto_approve(monkeypatch):
    """Moderation is not under test: uploads are approved at once, the state that used to make them public."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "media_auto_approve", True)


async def _upload(client, user, purpose: str = "footprint") -> tuple[str, str]:
    buf = io.BytesIO()
    Image.new("RGB", (96, 96), "blue").save(buf, format="JPEG")
    r = await client.post(
        "/api/v1/media",
        headers=user["headers"],
        data={"purpose": purpose},
        files={"file": ("p.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"], f"/api/v1/media/{r.json()['id']}"


async def _author(client, sub: str) -> dict:
    u = await sign_in(client, sub)
    await consent(client, u, "community_sharing")
    return u


def _fix() -> dict:
    return {
        "current_lat": COLA[0],
        "current_lon": COLA[1],
        "accuracy_m": 10,
        "observed_at": datetime.now(UTC).isoformat(),
    }


async def _footprint(client, user, dest: uuid.UUID, photo: str | None, share: bool = True) -> str:
    r = await client.post(
        "/api/v1/footprints",
        headers=user["headers"],
        json={"destination_id": str(dest), **_fix(), "share_with_community": share, "photo_upload_id": photo},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _tip(client, user, photo: str) -> str:
    r = await client.post(
        "/api/v1/local-awareness",
        headers=user["headers"],
        json={
            "category": "transport",
            "title": "Bus stop",
            "body": "The bus stops near the market.",
            "location_label": "Margao",
            "lat": COLA[0],
            "lon": COLA[1],
            "current_lat": COLA[0],
            "current_lon": COLA[1],
            "current_accuracy_m": 20,
            "photo_upload_id": photo,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def _status(client, url: str, user: dict | None = None) -> int:
    return (await client.get(url, headers=user["headers"] if user else {})).status_code


async def _file(session, photo: str) -> Path:
    return local_path((await f.raw(session, "select storage_key from media_uploads where id = :i", i=photo))[0][0])


async def test_footprint_delete_hides_and_removes_photo(client, session):
    u, other = await _author(client, "m1"), await sign_in(client, "m1b")
    d = await f.destination(session, "Cola", *COLA)
    photo, url = await _upload(client, u)
    kept, kept_url = await _upload(client, u)
    fp = await _footprint(client, u, d, photo)
    await _footprint(client, u, d, kept)
    assert await _status(client, url) == 200
    path = await _file(session, photo)

    # Someone else cannot delete it, and the attempt changes nothing.
    assert (await client.delete(f"/api/v1/footprints/{fp}", headers=other["headers"])).status_code == 404
    assert await _status(client, url) == 200 and path.is_file()

    assert (await client.delete(f"/api/v1/footprints/{fp}", headers=u["headers"])).status_code == 204
    assert await _status(client, url) == 404 and await _status(client, url, u) == 404
    assert not path.exists()
    # Repeating the deletion and the file cleanup is harmless, and unrelated media is untouched.
    assert (await client.delete(f"/api/v1/footprints/{fp}", headers=u["headers"])).status_code == 404
    media.remove_file((await f.raw(session, "select storage_key from media_uploads where id = :i", i=photo))[0][0])
    assert await _status(client, kept_url) == 200 and (await _file(session, kept)).is_file()


async def test_tip_delete_hides_and_removes_photo(client, session):
    u = await _author(client, "m2")
    photo, url = await _upload(client, u, "local_awareness")
    tip = await _tip(client, u, photo)
    assert await _status(client, url) == 200
    path = await _file(session, photo)
    assert (await client.delete(f"/api/v1/local-awareness/{tip}", headers=u["headers"])).status_code == 204
    assert await _status(client, url) == 404 and await _status(client, url, u) == 404
    assert not path.exists()
    assert (await client.delete(f"/api/v1/local-awareness/{tip}", headers=u["headers"])).status_code == 404


async def test_replacement_and_detach(client, session):
    u = await _author(client, "m3")
    d = await f.destination(session, "Cola", *COLA)
    first, first_url = await _upload(client, u)
    second, second_url = await _upload(client, u)
    fp = await _footprint(client, u, d, first)
    first_path, second_path = await _file(session, first), await _file(session, second)

    async def patch(body: dict) -> int:
        return (await client.patch(f"/api/v1/footprints/{fp}", json=body, headers=u["headers"])).status_code

    assert await patch({"photo_upload_id": first}) == 200  # same photo: kept
    assert await _status(client, first_url) == 200
    assert await patch({"photo_upload_id": second}) == 200
    assert await _status(client, first_url) == 404 and not first_path.exists()
    assert await _status(client, second_url) == 200
    assert await patch({"photo_upload_id": first}) == 422  # a removed photo cannot come back
    assert await _status(client, second_url) == 200
    assert await patch({"photo_upload_id": None}) == 200
    assert await _status(client, second_url) == 404 and not second_path.exists()


async def test_failed_replacement_preserves_original(client, session, monkeypatch):
    u, other = await _author(client, "m4"), await _author(client, "m4b")
    d = await f.destination(session, "Cola", *COLA)
    original, url = await _upload(client, u)
    foreign, _ = await _upload(client, other)
    replacement, _ = await _upload(client, u)
    fp = await _footprint(client, u, d, original)
    path = await _file(session, original)

    async def unchanged() -> None:
        assert await _status(client, url) == 200 and path.is_file()
        rows = await f.raw(session, "select photo_upload_id::text from footprints where id = :i", i=fp)
        assert rows == [(original,)]
        await session.commit()

    r = await client.patch(f"/api/v1/footprints/{fp}", json={"photo_upload_id": foreign}, headers=u["headers"])
    assert r.status_code == 404
    await unchanged()

    # A failure after the old photo was discarded, before commit: rolled back, file kept.
    from app.domains.engagement import router as engagement

    async def boom(*args, **kwargs):
        raise RuntimeError("TEST failure before commit")

    monkeypatch.setattr(engagement, "_footprint_out", boom)
    with pytest.raises(RuntimeError):
        await client.patch(f"/api/v1/footprints/{fp}", json={"photo_upload_id": replacement}, headers=u["headers"])
    await unchanged()


async def test_cleanup_failure_does_not_restore_access(client, session, monkeypatch):
    u = await _author(client, "m5")
    d = await f.destination(session, "Cola", *COLA)
    photo, url = await _upload(client, u)
    fp = await _footprint(client, u, d, photo)
    path = await _file(session, photo)

    def fail(self, missing_ok=False):
        raise PermissionError("TEST")

    monkeypatch.setattr(Path, "unlink", fail)
    assert (await client.delete(f"/api/v1/footprints/{fp}", headers=u["headers"])).status_code == 204
    assert path.is_file() and await _status(client, url) == 404 and await _status(client, url, u) == 404


async def test_revocation_and_regrant(client, session):
    u = await _author(client, "m6")
    d = await f.destination(session, "Cola", *COLA)
    fp_photo, fp_url = await _upload(client, u)
    tip_photo, tip_url = await _upload(client, u, "local_awareness")
    deleted, deleted_url = await _upload(client, u)
    await _footprint(client, u, d, fp_photo)
    await _tip(client, u, tip_photo)
    gone = await _footprint(client, u, d, deleted)
    assert (await client.delete(f"/api/v1/footprints/{gone}", headers=u["headers"])).status_code == 204
    assert await _status(client, fp_url) == 200 and await _status(client, tip_url) == 200
    paths = [await _file(session, fp_photo), await _file(session, tip_photo)]

    for _ in range(2):  # repeated revocation is safe
        await consent(client, u, "community_sharing", False)
        assert await _status(client, fp_url) == 404 and await _status(client, tip_url) == 404
        assert await _status(client, fp_url, u) == 200  # visibility only: the owner keeps the photo
    assert all(p.is_file() for p in paths)

    await consent(client, u, "community_sharing")
    assert await _status(client, fp_url) == 404 and await _status(client, tip_url) == 404
    assert await _status(client, deleted_url) == 404 and await _status(client, deleted_url, u) == 404


async def test_serving_follows_the_committed_consent(client, session):
    """Even if a post were still marked public, the bytes follow the consent record."""
    u = await _author(client, "m6b")
    d = await f.destination(session, "Cola", *COLA)
    photo, url = await _upload(client, u)
    await _footprint(client, u, d, photo)
    await f.raw(session, "update user_consents set granted = false where purpose = 'community_sharing'")
    await session.commit()
    assert await _status(client, url) == 404


async def test_revocation_waits_for_a_publish_in_progress(client, session):
    u = await _author(client, "m6c")
    uid = uuid.UUID(u["user"]["id"])

    async def revoke() -> None:
        async with get_sessionmaker()() as s:
            await users.set_consent(s, uid, "community_sharing", False, "test-1", None)
            await s.commit()

    async with get_sessionmaker()() as publishing:
        assert await users.has_consent(publishing, uid, "community_sharing", lock=True)
        task = asyncio.create_task(revoke())
        await asyncio.sleep(0.3)
        assert not task.done()
        await publishing.commit()
    await asyncio.wait_for(task, 5)
    assert not await users.has_consent(session, uid, "community_sharing")


async def test_private_unattached_and_hidden_photos_are_not_public(client, session):
    u, other = await _author(client, "m7"), await sign_in(client, "m7b")
    d = await f.destination(session, "Cola", *COLA)
    photo, url = await _upload(client, u)

    async def owner_only() -> None:
        assert await _status(client, url) == 404
        assert await _status(client, url, other) == 404
        assert await _status(client, url, u) == 200

    await owner_only()  # unattached
    fp = await _footprint(client, u, d, photo, share=False)
    await owner_only()  # private footprint

    async def share(value: bool) -> None:
        r = await client.patch(f"/api/v1/footprints/{fp}", json={"share_with_community": value}, headers=u["headers"])
        assert r.status_code == 200, r.text

    await share(True)
    assert await _status(client, url) == 200
    await share(False)
    await owner_only()
    await share(True)
    for change, undo in (
        (
            "update footprints set moderation_status = 'hidden_pending_review'",
            "update footprints set moderation_status = 'visible'",
        ),
        ("update destinations set status = 'inactive'", "update destinations set status = 'active'"),
    ):
        await f.raw(session, change)
        await session.commit()
        await owner_only()
        await f.raw(session, undo)
        await session.commit()
        assert await _status(client, url) == 200

    # Account rules: a suspended account cannot use its token to read its private photos.
    await share(False)
    await f.raw(session, "update users set status = 'suspended' where id = :i", i=u["user"]["id"])
    await session.commit()
    assert await _status(client, url, u) == 403 and await _status(client, url) == 404


async def test_expired_tip_photo_is_not_public(client, session):
    u = await _author(client, "m8")
    photo, url = await _upload(client, u, "local_awareness")
    await _tip(client, u, photo)
    await f.raw(session, "update local_awareness_reports set valid_until = now() - interval '1 minute'")
    await session.commit()
    assert await _status(client, url) == 404 and await _status(client, url, u) == 200


async def test_shared_photo_stays_while_referenced(client, session):
    u = await _author(client, "m9")
    d = await f.destination(session, "Cola", *COLA)
    photo, url = await _upload(client, u)
    private = await _footprint(client, u, d, photo, share=False)
    public = await _footprint(client, u, d, photo)
    third = await _footprint(client, u, d, photo)
    path = await _file(session, photo)
    assert await _status(client, url) == 200
    assert (await client.delete(f"/api/v1/footprints/{public}", headers=u["headers"])).status_code == 204
    assert await _status(client, url) == 200 and path.is_file()
    r = await client.patch(f"/api/v1/footprints/{third}", json={"photo_upload_id": None}, headers=u["headers"])
    assert r.status_code == 200
    # Only the private reference is left: not public, but not destroyed either.
    assert await _status(client, url) == 404 and await _status(client, url, u) == 200 and path.is_file()
    assert (await client.delete(f"/api/v1/footprints/{private}", headers=u["headers"])).status_code == 204
    assert await _status(client, url, u) == 404 and not path.exists()


async def test_cache_headers_forbid_reuse(client, session):
    u = await _author(client, "m10")
    d = await f.destination(session, "Cola", *COLA)
    photo, url = await _upload(client, u)
    await _footprint(client, u, d, photo)
    for headers in ({}, u["headers"]):
        r = await client.get(url, headers=headers)
        assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"


async def test_editorial_destination_photos_are_unaffected(client, session):
    u = await _author(client, "m11")
    d = await f.destination(session, "Cola", *COLA, photo=True)
    photo, _ = await _upload(client, u)
    fp = await _footprint(client, u, d, photo)
    before = (await client.get(f"/api/v1/destinations/{d}")).json()["photos"]
    await consent(client, u, "community_sharing", False)
    assert (await client.delete(f"/api/v1/footprints/{fp}", headers=u["headers"])).status_code == 204
    after = (await client.get(f"/api/v1/destinations/{d}")).json()["photos"]
    assert before == after and after[0]["url"] == "https://example.test/photo.jpg"


async def test_moderator_view_of_a_deleted_photo_is_not_found(client, session):
    u, admin = await _author(client, "m-adm"), await sign_in(client, "m-adm-mod")
    await f.make_role(session, admin["user"]["id"])
    d = await f.destination(session, "Cola", *COLA)
    photo, _ = await _upload(client, u)
    fp = await _footprint(client, u, d, photo)
    url = f"/api/v1/internal/admin/media/{photo}/file"
    assert await _status(client, url, admin) == 200

    assert (await client.delete(f"/api/v1/footprints/{fp}", headers=u["headers"])).status_code == 204
    assert await _status(client, url, admin) == 404


async def _moderate(client, admin, photo: str, action: str):
    return await client.post(f"/api/v1/internal/admin/media/{photo}", json={"action": action}, headers=admin["headers"])


async def test_moderation_cannot_resurrect_a_permanently_deleted_photo(client, session):
    """Owner direction: deletion is final. Approve or reject must not bring a removed photo back."""
    u, admin = await _author(client, "m-res"), await sign_in(client, "m-res-mod")
    await f.make_role(session, admin["user"]["id"])
    d = await f.destination(session, "Cola", *COLA)
    photo, url = await _upload(client, u)
    fp = await _footprint(client, u, d, photo)
    assert (await client.delete(f"/api/v1/footprints/{fp}", headers=u["headers"])).status_code == 204

    for action in ("approve", "reject"):
        r = await _moderate(client, admin, photo, action)
        assert r.status_code == 409, r.text
        assert r.json()["code"] == "photo_removed"
    assert (await _moderate(client, admin, photo, "remove")).status_code == 200  # repeating removal is harmless
    status = await f.raw(session, "select status from media_uploads where id = :i", i=photo)
    assert status[0][0] == "removed"
    # Still not servable, and no new post can claim it.
    assert await _status(client, url) == 404 and await _status(client, url, u) == 404
    r = await client.post(
        "/api/v1/footprints",
        headers=u["headers"],
        json={"destination_id": str(d), **_fix(), "share_with_community": False, "photo_upload_id": photo},
    )
    assert r.status_code == 422 and r.json()["code"] == "photo_unavailable"


async def test_moderation_rejection_stays_reversible_and_separate_from_deletion(client, session):
    u, admin = await _author(client, "m-rej"), await sign_in(client, "m-rej-mod")
    await f.make_role(session, admin["user"]["id"])
    d = await f.destination(session, "Cola", *COLA)
    photo, url = await _upload(client, u)
    await _footprint(client, u, d, photo)
    path = await _file(session, photo)

    assert (await _moderate(client, admin, photo, "reject")).status_code == 200
    assert await _status(client, url) == 404
    assert path.is_file()  # rejection hides the photo; it does not delete it
    assert (await _moderate(client, admin, photo, "approve")).status_code == 200
    assert await _status(client, url) == 200
