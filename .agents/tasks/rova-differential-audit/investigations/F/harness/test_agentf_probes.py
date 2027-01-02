"""Investigation F audit probes (not application tests). Copied into an exported backend tree (scratch/F/rt) so the
repository fixtures (real PostGIS, Alembic schema, static JWKS) apply. Synthetic fixtures only. Each probe records the
observed values to F_OUT; assertions state the behaviour the contract or the finding expects.

Probes p01-p05, p07, p10, p22, p23 are copied from the baseline agent B harness (rova-full-stack-audit/harness/B) so
the differential result is comparable. f01-f09 are new for Investigation F.
"""

from __future__ import annotations

import io
import json
import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from tests import factories as f
from tests.conftest import consent, sign_in

OUT = Path(os.environ["F_OUT"])
COLA = (15.0469, 73.9750)


def record(probe: str, **data) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a") as fh:
        fh.write(json.dumps({"ref": os.environ.get("F_REF"), "probe": probe, **data}, default=str) + "\n")


@pytest.fixture
async def raw_client():
    from app.main import app

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def fix(lat=COLA[0], lon=COLA[1], acc=20) -> dict:
    return {
        "current_lat": lat,
        "current_lon": lon,
        "accuracy_m": acc,
        "observed_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
    }


async def _follow(c, url, headers, params=None):
    params = {**(params or {}), "limit": 1}
    first = await c.get(url, params=params, headers=headers)
    assert first.status_code == 200, first.text
    cur = first.json()["next_cursor"]
    assert cur, "expected a next_cursor"
    second = await c.get(url, params={**params, "cursor": cur}, headers=headers)
    record(f"pagination {url}", page1=first.status_code, page2=second.status_code,
           page2_code=second.json().get("code"))
    return second


async def _creator(session, raw_client, sub: str, code: str):
    creator = await sign_in(raw_client, sub)
    cid = uuid.UUID(creator["user"]["id"])
    app_id, creator_id = uuid.uuid4(), uuid.uuid4()
    await f.raw(
        session,
        "insert into creator_applications (id,user_id,full_name,contact_email,instagram_handle,audience_range,"
        "terms_version,status) values (:a,:u,'TEST C','c@example.test','testc','under_1k','v1','approved')",
        a=app_id, u=cid,
    )
    await f.raw(session, "insert into creators (id,user_id,application_id,referral_code) values (:c,:u,:a,:code)",
                c=creator_id, u=cid, a=app_id, code=code)
    await session.commit()
    return creator


# ---- baseline probes (agent B), unchanged logic -------------------------------------------------------------------

async def test_p01_wishlist_second_page(raw_client, session):
    u = await sign_in(raw_client, "p01")
    for i in range(3):
        d = await f.destination(session, f"W{i}", COLA[0] + i * 0.001, COLA[1])
        assert (await raw_client.put(f"/api/v1/wishlist/{d}", headers=u["headers"])).status_code == 200
    r = await _follow(raw_client, "/api/v1/wishlist", u["headers"])
    assert r.status_code == 200, r.text


async def test_p02_my_footprints_second_page(raw_client, session):
    u = await sign_in(raw_client, "p02")
    d = await f.destination(session, "FP", *COLA)
    for _ in range(3):
        r = await raw_client.post("/api/v1/footprints", headers=u["headers"], json={"destination_id": str(d), **fix()})
        assert r.status_code == 201, r.text
    r = await _follow(raw_client, "/api/v1/footprints", u["headers"])
    assert r.status_code == 200, r.text


async def test_p03_notifications_second_page(raw_client, session):
    u = await sign_in(raw_client, "p03")
    for i in range(3):
        await f.raw(
            session,
            "insert into notifications (id, user_id, type, title, body, data, dedupe_key) values "
            "(gen_random_uuid(), :u, 'support', 'T', 'B', '{}'::jsonb, :k)",
            u=uuid.UUID(u["user"]["id"]),
            k=f"k{i}",
        )
    await session.commit()
    r = await _follow(raw_client, "/api/v1/notifications", u["headers"])
    assert r.status_code == 200, r.text


async def test_p04_creator_referrals_second_page(raw_client, session):
    creator = await _creator(session, raw_client, "p04c", "ROVA-TESTC")
    for i in range(3):
        ref = await sign_in(raw_client, f"p04r{i}")
        r = await raw_client.post("/api/v1/creators/referrals", json={"code": "ROVA-TESTC"}, headers=ref["headers"])
        assert r.status_code == 201, r.text
    r = await _follow(raw_client, "/api/v1/creators/referrals", creator["headers"])
    assert r.status_code == 200, r.text


async def test_p05_rewards_ledger_second_page_control(raw_client, session):
    u = await sign_in(raw_client, "p05")
    for i in range(3):
        await f.raw(
            session,
            "insert into points_ledger (user_id,delta,reason,source_type,source_id,idempotency_key) values "
            "(:u,1,'adjustment','test','x',:k)",
            u=uuid.UUID(u["user"]["id"]), k=f"p05-{i}",
        )
    await session.commit()
    r = await _follow(raw_client, "/api/v1/creators/rewards", u["headers"])
    assert r.status_code == 200, r.text


async def test_p07_footprints_list_after_destination_deactivated(raw_client, session):
    u = await sign_in(raw_client, "p07")
    d = await f.destination(session, "Gone", *COLA)
    r = await raw_client.post("/api/v1/footprints", headers=u["headers"], json={"destination_id": str(d), **fix()})
    assert r.status_code == 201, r.text
    await f.raw(session, "update destinations set status='inactive' where id=:d", d=d)
    await session.commit()
    fp = await raw_client.get("/api/v1/footprints", headers=u["headers"])
    record("p07 deactivated destination", footprints_status=fp.status_code, footprints_code=fp.json().get("code"))
    assert fp.status_code == 200, fp.text


@pytest.mark.parametrize(
    "path,params,auth",
    [
        ("/api/v1/footprints/community", {"lat": 15, "lon": 74, "cursor": "eyJvIjoiYWIifQ"}, False),
        ("/api/v1/footprints", {"cursor": "eyJ4IjoxfQ"}, True),
        ("/api/v1/creators/referrals", {"cursor": "eyJ4IjoxfQ"}, True),
    ],
)
async def test_p10_malformed_cursor_is_400(raw_client, session, path, params, auth):
    u = await sign_in(raw_client, "p10")
    if path == "/api/v1/creators/referrals":
        u = await _creator(session, raw_client, "p10c", "ROVA-TESTP")
    r = await raw_client.get(path, params=params, headers=u["headers"] if auth else {})
    record(f"p10 malformed cursor {path}", cursor=params["cursor"], status=r.status_code, code=r.json().get("code"),
           has_mode_header="x-rova-mode" in r.headers, has_request_id_header="x-request-id" in r.headers)
    assert r.status_code == 400


async def test_p22_photo_not_public_after_footprint_deleted_or_unshared(raw_client, session):
    from PIL import Image

    u = await sign_in(raw_client, "p22")
    await consent(raw_client, u, "community_sharing")
    d = await f.destination(session, "Photo", *COLA)
    buf = io.BytesIO()
    Image.new("RGB", (100, 100), (1, 2, 3)).save(buf, "JPEG")
    m = await raw_client.post("/api/v1/media", headers=u["headers"], data={"purpose": "footprint"},
                              files={"file": ("a.jpg", buf.getvalue(), "image/jpeg")})
    mid = m.json()["id"]
    pending_anon = await raw_client.get(f"/api/v1/media/{mid}")
    pending_owner = await raw_client.get(f"/api/v1/media/{mid}", headers=u["headers"])
    await f.raw(session, "update media_uploads set status='approved' where id=:i", i=uuid.UUID(mid))
    await session.commit()
    fp = await raw_client.post("/api/v1/footprints", headers=u["headers"],
                               json={"destination_id": str(d), **fix(), "share_with_community": True,
                                     "photo_upload_id": mid})
    assert fp.status_code == 201, fp.text
    await consent(raw_client, u, "community_sharing", False)
    after_revoke = await raw_client.get(f"/api/v1/media/{mid}")
    await raw_client.delete(f"/api/v1/footprints/{fp.json()['id']}", headers=u["headers"])
    after_delete = await raw_client.get(f"/api/v1/media/{mid}")
    record("p22 photo visibility", pending_anonymous=pending_anon.status_code, pending_owner=pending_owner.status_code,
           anonymous_after_revoke=after_revoke.status_code, anonymous_after_delete=after_delete.status_code)
    assert after_revoke.status_code == 404 and after_delete.status_code == 404


async def test_p23_creator_with_referrals_can_delete_account(raw_client, session):
    creator = await _creator(session, raw_client, "p23c", "ROVA-TEST2")
    ref = await sign_in(raw_client, "p23r")
    await raw_client.post("/api/v1/creators/referrals", json={"code": "ROVA-TEST2"}, headers=ref["headers"])
    r = await raw_client.post("/api/v1/me/delete", headers=creator["headers"], json={"confirm": "DELETE"})
    left = await f.raw(session, "select count(*) from creator_applications where contact_email='c@example.test'")
    record("p23 creator delete", status=r.status_code, creator_application_rows_left=left[0][0])
    assert r.status_code == 200


# ---- Investigation F probes ----------------------------------------------------------------------------------------

APP = {
    "full_name": "Synthetic Applicant",
    "contact_email": "applicant@example.com",
    "audience_range": "1k_10k",
    "accepted_terms_version": "2026-12",
}
HANDLE_CASES = {
    "instagram_only": {"instagram_handle": "@synthetic.travels"},
    "x_only": {"x_handle": "@synthetic_x"},
    "both": {"instagram_handle": "@synthetic.travels", "x_handle": "@synthetic_x"},
    "neither": {},
    "both_null": {"instagram_handle": None, "x_handle": None},
    "both_blank": {"instagram_handle": "", "x_handle": ""},
}


@pytest.mark.parametrize("case", list(HANDLE_CASES))
async def test_f01_creator_application_handle_combinations(raw_client, session, case):
    """Contract 0.11.0: both handles optional and nullable; main backend requires at least one."""
    await f.raw(session, "update creator_programme set terms_version='2026-12', terms_url='https://example.test/t'")
    await session.commit()
    u = await sign_in(raw_client, f"f01-{case}")
    r = await raw_client.post("/api/v1/creators/applications", json={**APP, **HANDLE_CASES[case]},
                              headers=u["headers"])
    body = r.json()
    record("f01 application handles", case=case, status=r.status_code, code=body.get("code"),
           stored_instagram=body.get("instagram_handle"), stored_x=body.get("x_handle"))


async def test_f02_application_terms_unpublished(raw_client, session):
    """Default programme state (terms_version NULL) refuses every application."""
    u = await sign_in(raw_client, "f02")
    r = await raw_client.post("/api/v1/creators/applications", json={**APP, **HANDLE_CASES["both"]},
                              headers=u["headers"])
    me = await raw_client.get("/api/v1/creators/me", headers=u["headers"])
    record("f02 terms unpublished", status=r.status_code, code=r.json().get("code"),
           programme=me.json().get("programme"))


async def test_f03_footprint_points_for_non_creator(raw_client, session):
    """FINDING-5502 backend side: a verified community footprint by an ordinary user earns no point."""
    u = await sign_in(raw_client, "f03")
    await consent(raw_client, u, "community_sharing")
    d = await f.destination(session, "Pts", *COLA)
    r = await raw_client.post("/api/v1/footprints", headers=u["headers"],
                              json={"destination_id": str(d), **fix(), "share_with_community": True,
                                    "review": "Quiet morning."})
    assert r.status_code == 201, r.text
    rw = await raw_client.get("/api/v1/creators/rewards", headers=u["headers"])
    record("f03 points non-creator", footprint_status=r.status_code, visibility=r.json().get("visibility"),
           location_verified=r.json().get("location_verified"), rewards_status=rw.status_code,
           points_balance=rw.json().get("points_balance"), is_creator=rw.json().get("is_creator"))


async def test_f04_community_feed_anonymity_and_flag(raw_client, session):
    """Backend capability behind FINDING-539 and the anonymity/privacy checks of FINDING-508."""
    author = await sign_in(raw_client, "f04a", name="Synthetic Author")
    await consent(raw_client, author, "community_sharing")
    d = await f.destination(session, "Anon", *COLA)
    r = await raw_client.post("/api/v1/footprints", headers=author["headers"],
                              json={"destination_id": str(d), **fix(), "share_with_community": True})
    assert r.status_code == 201, r.text
    fid = r.json()["id"]
    reader = await sign_in(raw_client, "f04r")
    feed = await raw_client.get("/api/v1/footprints/community",
                                params={"lat": COLA[0], "lon": COLA[1], "sort": "recent"})
    items = feed.json().get("items", [])
    text = json.dumps(feed.json())
    flag = await raw_client.post(f"/api/v1/footprints/{fid}/flags", json={"reason": "spam"}, headers=reader["headers"])
    flag_anon = await raw_client.post(f"/api/v1/footprints/{fid}/flags", json={"reason": "spam"})
    record("f04 community anonymity and flag", feed_status=feed.status_code, items=len(items),
           item_keys=sorted(items[0].keys()) if items else [], author_name_in_feed="Synthetic Author" in text,
           author_id_in_feed=author["user"]["id"] in text, flag_status=flag.status_code, flag_code=flag.json().get("code")
           if flag.content else None, flag_anonymous_status=flag_anon.status_code)


async def test_f05_review_limits_create_vs_update(raw_client, session):
    """FINDING-1021."""
    u = await sign_in(raw_client, "f05")
    d = await f.destination(session, "Rev", *COLA)
    c101 = await raw_client.post("/api/v1/footprints", headers=u["headers"],
                                 json={"destination_id": str(d), **fix(), "review": "x" * 101})
    ok = await raw_client.post("/api/v1/footprints", headers=u["headers"], json={"destination_id": str(d), **fix()})
    up150 = await raw_client.patch(f"/api/v1/footprints/{ok.json()['id']}", headers=u["headers"],
                                   json={"review": "y" * 150})
    record("f05 review limits", create_101=c101.status_code, update_150=up150.status_code)


async def test_f06_duplicate_footprints_without_key(raw_client, session):
    """FINDING-1511."""
    u = await sign_in(raw_client, "f06")
    d = await f.destination(session, "Dup", *COLA)
    body = {"destination_id": str(d), **fix(), "review": "Same"}
    a = await raw_client.post("/api/v1/footprints", headers=u["headers"], json=body)
    b = await raw_client.post("/api/v1/footprints", headers=u["headers"], json=body)
    n = await f.raw(session, "select count(*) from footprints where user_id=:u", u=uuid.UUID(u["user"]["id"]))
    record("f06 duplicates without key", first=a.status_code, second=b.status_code, rows=n[0][0])


async def test_f07_export_creator_application_fields(raw_client, session):
    """Which creator-application fields the account export returns (candidate NEW-F-002)."""
    await f.raw(session, "update creator_programme set terms_version='2026-12', terms_url='https://example.test/t'")
    await session.commit()
    u = await sign_in(raw_client, "f07")
    r = await raw_client.post("/api/v1/creators/applications", json={**APP, **HANDLE_CASES["both"]},
                              headers=u["headers"])
    assert r.status_code == 201, r.text
    ex = await raw_client.get("/api/v1/me/export", headers=u["headers"])
    data = ex.json().get("data", ex.json())
    apps = data.get("creator_applications") or []
    record("f07 export creator application", export_status=ex.status_code, export_keys=sorted(data.keys()),
           application_fields=sorted(apps[0].keys()) if apps else [],
           contact_email_in_export="applicant@example.com" in json.dumps(ex.json()),
           full_name_in_export="Synthetic Applicant" in json.dumps(ex.json()))


async def test_f08_referral_listing_is_anonymous(raw_client, session):
    """Privacy: a creator's referral listing never identifies the referred user."""
    creator = await _creator(session, raw_client, "f08c", "ROVA-TESTF")
    ref = await sign_in(raw_client, "f08r", name="Referred Person")
    a = await raw_client.post("/api/v1/creators/referrals", json={"code": "ROVA-TESTF"}, headers=ref["headers"])
    lst = await raw_client.get("/api/v1/creators/referrals", headers=creator["headers"])
    text = json.dumps(lst.json())
    record("f08 referral anonymity", apply_status=a.status_code, list_status=lst.status_code,
           item_keys=sorted(lst.json()["items"][0].keys()) if lst.json().get("items") else [],
           referred_id_in_listing=ref["user"]["id"] in text, referred_name_in_listing="Referred Person" in text)


async def test_f09_community_summary(raw_client, session):
    """GET /footprints/community/summary (backend capability with no Android screen)."""
    d = await f.destination(session, "Sum", *COLA)
    r = await raw_client.get("/api/v1/footprints/community/summary", params={"destination_id": str(d)})
    record("f09 community summary", status=r.status_code, keys=sorted(r.json().keys()) if r.status_code == 200 else
           r.json().get("code"))
