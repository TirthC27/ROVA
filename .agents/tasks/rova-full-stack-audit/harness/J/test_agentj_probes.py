"""Agent J (Phase 4) independent runtime probes. AUDIT ONLY.

Written from scratch by J (not copied from B/C/E probes) to re-verify the runtime-verified P1 findings
FINDING-1000, FINDING-1001/1500 and FINDING-1501 against the audited snapshot. Synthetic TEST rows only, in the
disposable database rova_audit_j; external providers stay disabled by the harness environment.

Each probe records what it observed into $AUDIT_TMP/review/j_probe_results.json and asserts nothing about the
expected defect, so the run reports observations rather than "passing" a defect.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text

from app.core.db import utcnow
from tests import factories
from tests.conftest import STORAGE, sign_in

OUT = Path(os.environ.get("AUDIT_TMP", "/tmp")) / "review" / "j_probe_results.json"
RESULTS: dict[str, dict] = {}


def _record(name: str, data: dict) -> None:
    RESULTS[name] = data
    OUT.parent.mkdir(parents=True, exist_ok=True)
    existing = json.loads(OUT.read_text()) if OUT.exists() else {}
    existing.update(RESULTS)
    OUT.write_text(json.dumps(existing, indent=2, sort_keys=True))


@pytest.fixture
async def jclient():
    """Like the suite's client fixture, but unhandled exceptions become the app's 500 response."""
    from app.main import app

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _me(c: httpx.AsyncClient, user: dict) -> uuid.UUID:
    r = await c.get("/api/v1/me", headers=user["headers"])
    assert r.status_code == 200, r.text
    return uuid.UUID(r.json()["id"])


async def _footprint(session, user_id: uuid.UUID, dest_id: uuid.UUID, minutes_ago: int, photo=None) -> uuid.UUID:
    fid = uuid.uuid4()
    await session.execute(
        text(
            "insert into footprints (id, user_id, destination_id, visited_at, location_verified, visibility, "
            "photo_upload_id, created_at, updated_at) values (:id, :u, :d, :v, true, 'community', :ph, :c, :c)"
        ),
        {
            "id": fid,
            "u": user_id,
            "d": dest_id,
            "v": utcnow() - timedelta(minutes=minutes_ago),
            "ph": photo,
            "c": utcnow() - timedelta(minutes=minutes_ago),
        },
    )
    return fid


async def test_j01_notifications_page2(jclient, session) -> None:
    user = await sign_in(jclient, "j-sub-1")
    uid = await _me(jclient, user)
    for i in range(3):
        await session.execute(
            text(
                "insert into notifications (id, user_id, type, title, body, created_at) "
                "values (:id, :u, 'support', 'TEST J', 'TEST J body', :c)"
            ),
            {"id": uuid.uuid4(), "u": uid, "c": utcnow() - timedelta(minutes=i)},
        )
    await session.commit()
    p1 = await jclient.get("/api/v1/notifications", params={"limit": 1}, headers=user["headers"])
    cur = p1.json().get("next_cursor") if p1.status_code == 200 else None
    p2 = await jclient.get("/api/v1/notifications", params={"limit": 1, "cursor": cur}, headers=user["headers"])
    _record(
        "j01_notifications_page2",
        {"page1": p1.status_code, "next_cursor_present": bool(cur), "page2": p2.status_code,
         "page2_code": p2.json().get("code") if p2.status_code >= 400 else None},
    )


async def test_j02_my_footprints_page2_and_inactive(jclient, session) -> None:
    user = await sign_in(jclient, "j-sub-2")
    uid = await _me(jclient, user)
    d1 = await factories.destination(session, "J one", 15.50, 73.80)
    d2 = await factories.destination(session, "J two", 15.51, 73.81)
    f1 = await _footprint(session, uid, d1, 10)
    await _footprint(session, uid, d2, 5)
    await session.commit()
    p1 = await jclient.get("/api/v1/footprints", params={"limit": 1}, headers=user["headers"])
    cur = p1.json().get("next_cursor") if p1.status_code == 200 else None
    p2 = await jclient.get("/api/v1/footprints", params={"limit": 1, "cursor": cur}, headers=user["headers"])
    before = await jclient.get("/api/v1/footprints", headers=user["headers"])
    await session.execute(text("update destinations set status = 'inactive' where id = :d"), {"d": d1})
    await session.commit()
    after = await jclient.get("/api/v1/footprints", headers=user["headers"])
    patch = await jclient.patch(f"/api/v1/footprints/{f1}", json={"review": "TEST J"}, headers=user["headers"])
    _record(
        "j02_my_footprints",
        {"page1": p1.status_code, "next_cursor_present": bool(cur), "page2": p2.status_code,
         "list_before_deactivation": before.status_code, "list_after_deactivation": after.status_code,
         "patch_after_deactivation": patch.status_code},
    )


async def test_j03_media_after_footprint_delete(jclient, session) -> None:
    user = await sign_in(jclient, "j-sub-3")
    uid = await _me(jclient, user)
    dest = await factories.destination(session, "J media", 15.52, 73.82)
    mid = uuid.uuid4()
    key = f"test-j/{mid}.jpg"
    path = STORAGE / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\xff\xd8\xff\xe0TEST-J-SYNTHETIC\xff\xd9")
    await session.execute(
        text(
            "insert into media_uploads (id, owner_user_id, purpose, storage_key, content_type, width, height, "
            "size_bytes, sha256, status) values (:id, :u, 'footprint', :k, 'image/jpeg', 1, 1, 20, :h, 'approved')"
        ),
        {"id": mid, "u": uid, "k": key, "h": "0" * 64},
    )
    fid = await _footprint(session, uid, dest, 3, photo=mid)
    await session.commit()
    before = await jclient.get(f"/api/v1/media/{mid}")
    deleted = await jclient.delete(f"/api/v1/footprints/{fid}", headers=user["headers"])
    after = await jclient.get(f"/api/v1/media/{mid}")
    status_row = (await session.execute(text("select status from media_uploads where id = :i"), {"i": mid})).scalar()
    _record(
        "j03_media_after_delete",
        {"anonymous_get_before": before.status_code, "delete_footprint": deleted.status_code,
         "anonymous_get_after": after.status_code, "cache_control_after": after.headers.get("cache-control"),
         "media_row_status_after": status_row},
    )
