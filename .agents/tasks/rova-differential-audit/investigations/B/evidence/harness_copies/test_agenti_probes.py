"""Agent I audit probes (authentication, privacy, ownership, reliability). Not application tests.

Copied into the exported snapshot's tests/ directory under /tmp by audit_run.sh so the repository fixtures apply
(real PostGIS, Alembic schema, static JWKS, providers replaced by test hooks). Every identity is synthetic.
Each probe records what it observed in TMP/I/probe_results.jsonl. Probes named `doc_` document behaviour and assert
what the code does today; the others assert the EXPECTED behaviour, so a failure is evidence of a defect.
Secret values, tokens and coordinates are never written to the results file (booleans and counts only).
"""

from __future__ import annotations

import io
import json
import logging
import os
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import jwt
import pytest
from PIL import Image

from tests import factories as f
from tests.conftest import consent, google_token, sign_in

OUT = Path(os.environ["AUDIT_TMP"]) / "I" / "probe_results.jsonl"
COLA = (15.0469, 73.9750)
SIGNING = "test-signing-key-" + "x" * 40


def record(probe: str, **data) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a") as fh:
        fh.write(json.dumps({"probe": probe, **data}, default=str) + "\n")


@pytest.fixture
async def raw_client():
    from app.main import app

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def fix(lat=COLA[0], lon=COLA[1], acc=20, minutes_ago=1) -> dict:
    return {
        "current_lat": lat,
        "current_lon": lon,
        "accuracy_m": acc,
        "observed_at": (datetime.now(UTC) - timedelta(minutes=minutes_ago)).isoformat(),
    }


def jpeg(with_gps: bool = False) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (128, 96), (10, 20, 30))
    if with_gps:
        exif = Image.Exif()
        exif[0x010F] = "AUDITMAKE"  # Make
        exif[0x8825] = {1: "N", 2: (15.0, 2.0, 49.0), 3: "E", 4: (73.0, 58.0, 30.0)}  # GPS IFD
        img.save(buf, "JPEG", exif=exif.tobytes())
    else:
        img.save(buf, "JPEG")
    return buf.getvalue()


def claims_for(user: dict, **over) -> dict:
    tok = jwt.decode(user["access_token"], options={"verify_signature": False})
    return {**tok, **over}


# ---------------------------------------------------------------- I01 access token failures (401 code matrix)


async def test_i01_access_token_failure_codes(raw_client, session):
    u = await sign_in(raw_client, "i01")
    now = int(time.time())
    expired = jwt.encode(claims_for(u, iat=now - 3600, exp=now - 60), SIGNING, algorithm="HS256")
    wrong_key = jwt.encode(claims_for(u), "another-key-" + "q" * 40, algorithm="HS256")
    none_alg = jwt.encode(claims_for(u), None, algorithm="none")
    wrong_aud = jwt.encode(claims_for(u, aud="other"), SIGNING, algorithm="HS256")
    unknown_sid = jwt.encode(claims_for(u, sid=str(uuid.uuid4())), SIGNING, algorithm="HS256")
    cases = {
        "missing": None,
        "expired": expired,
        "wrong_key": wrong_key,
        "alg_none": none_alg,
        "wrong_audience": wrong_aud,
        "unknown_session": unknown_sid,
        "garbage": "not-a-jwt-at-all",
    }
    out = {}
    for name, tok in cases.items():
        h = {"Authorization": f"Bearer {tok}"} if tok else {}
        r = await raw_client.get("/api/v1/me", headers=h)
        out[name] = {"status": r.status_code, "code": r.json().get("code"),
                     "www_authenticate": r.headers.get("www-authenticate")}
    record("i01 access token failures", cases=out)
    assert out["missing"] == {"status": 401, "code": "unauthorized", "www_authenticate": "Bearer"}
    assert out["expired"]["code"] == "token_expired"
    for k in ("wrong_key", "alg_none", "wrong_audience", "garbage"):
        assert out[k]["status"] == 401 and out[k]["code"] == "invalid_token", k
    assert out["unknown_session"]["code"] == "session_revoked"


# ---------------------------------------------------------------- I02 public endpoint with a stale token


async def test_i02_doc_public_endpoint_with_expired_token(raw_client, session):
    """Optional-auth (public) operations reject an expired token instead of serving anonymously."""
    u = await sign_in(raw_client, "i02")
    now = int(time.time())
    expired = jwt.encode(claims_for(u, iat=now - 3600, exp=now - 60), SIGNING, algorithm="HS256")
    mid = uuid.uuid4()
    anon = await raw_client.get(f"/api/v1/media/{mid}")
    stale = await raw_client.get(f"/api/v1/media/{mid}", headers={"Authorization": f"Bearer {expired}"})
    d = await f.destination(session, "I02", *COLA)
    det_anon = await raw_client.get(f"/api/v1/destinations/{d}")
    det_stale = await raw_client.get(f"/api/v1/destinations/{d}", headers={"Authorization": f"Bearer {expired}"})
    record("i02 public endpoint with expired token", media_anonymous=anon.status_code,
           media_expired_token=[stale.status_code, stale.json().get("code")],
           destination_anonymous=det_anon.status_code,
           destination_expired_token=[det_stale.status_code, det_stale.json().get("code")])
    assert anon.status_code == 404 and stale.status_code == 401 and stale.json()["code"] == "token_expired"


# ---------------------------------------------------------------- I03 suspended account


async def test_i03_suspended_account(raw_client, session):
    u = await sign_in(raw_client, "i03")
    await f.raw(session, "update users set status='suspended' where id=:i", i=uuid.UUID(u["user"]["id"]))
    await session.commit()
    me = await raw_client.get("/api/v1/me", headers=u["headers"])
    ref = await raw_client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]})
    again = await raw_client.post("/api/v1/auth/google", json={"id_token": google_token("i03")})
    record("i03 suspended account", api=[me.status_code, me.json().get("code")],
           refresh=[ref.status_code, ref.json().get("code")],
           new_google_sign_in=[again.status_code, again.json().get("code") if again.status_code != 200 else "signed_in"])
    assert me.status_code == 403 and me.json()["code"] == "account_suspended"
    assert ref.status_code == 401 and ref.json()["code"] == "account_suspended"


# ---------------------------------------------------------------- I04 logout ends session and push tokens


async def test_i04_logout_revokes_session_and_push_token(raw_client, session):
    u = await sign_in(raw_client, "i04")
    token = "fcm-audit-token-" + "a" * 40
    reg = await raw_client.put("/api/v1/devices/push-token", json={"token": token}, headers=u["headers"])
    out = await raw_client.post("/api/v1/auth/logout", headers=u["headers"])
    after = await raw_client.get("/api/v1/me", headers=u["headers"])
    ref = await raw_client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]})
    rows = await f.raw(session, "select invalidated_at is not null from push_tokens where token=:t", t=token)
    out2 = await raw_client.post("/api/v1/auth/logout", headers=u["headers"])
    record("i04 logout", register=reg.status_code, logout=out.status_code,
           access_after=[after.status_code, after.json().get("code")],
           refresh_after=[ref.status_code, ref.json().get("code")],
           push_token_invalidated=rows[0][0] if rows else None,
           second_logout=[out2.status_code, out2.json().get("code") if out2.content else None])
    assert out.status_code == 204 and after.json()["code"] == "session_revoked"
    assert ref.json()["code"] == "session_revoked" and rows and rows[0][0] is True


# ---------------------------------------------------------------- I05 ownership and access control (IDOR)


async def test_i05_cross_user_access_is_denied(raw_client, session):
    a = await sign_in(raw_client, "i05a")
    b = await sign_in(raw_client, "i05b")
    await consent(raw_client, a, "community_sharing")
    d = await f.destination(session, "I05", *COLA)
    up = await raw_client.post("/api/v1/media", headers=a["headers"], data={"purpose": "footprint"},
                               files={"file": ("a.jpg", jpeg(), "image/jpeg")})
    mid = up.json()["id"]
    fp = await raw_client.post("/api/v1/footprints", headers=a["headers"],
                               json={"destination_id": str(d), **fix(), "review": "TEST private"})
    fid = fp.json()["id"]
    tip = await raw_client.post("/api/v1/local-awareness", headers=a["headers"], json={
        "category": "food", "title": "TEST tip", "body": "TEST body", "location_label": "TEST",
        "lat": COLA[0], "lon": COLA[1], "current_lat": COLA[0], "current_lon": COLA[1], "current_accuracy_m": 20})
    tid = tip.json()["id"]
    nid = uuid.uuid4()
    await f.raw(session, "insert into notifications (id,user_id,type,title,body) values (:n,:u,'support','TEST','TEST')",
                n=nid, u=uuid.UUID(a["user"]["id"]))
    await session.commit()

    res = {
        "patch_footprint": await raw_client.patch(f"/api/v1/footprints/{fid}", headers=b["headers"],
                                                  json={"review": "hijack"}),
        "delete_footprint": await raw_client.delete(f"/api/v1/footprints/{fid}", headers=b["headers"]),
        "delete_tip": await raw_client.delete(f"/api/v1/local-awareness/{tid}", headers=b["headers"]),
        "pending_photo_other_user": await raw_client.get(f"/api/v1/media/{mid}", headers=b["headers"]),
        "pending_photo_anonymous": await raw_client.get(f"/api/v1/media/{mid}"),
        "claim_other_users_photo": await raw_client.post(
            "/api/v1/footprints", headers=b["headers"],
            json={"destination_id": str(d), **fix(), "photo_upload_id": mid}),
        "mark_other_users_notification": await raw_client.post(f"/api/v1/notifications/{nid}/read",
                                                               headers=b["headers"]),
        "admin_route_as_user": await raw_client.get("/api/v1/internal/admin/media", headers=b["headers"]),
        "ingest_without_service_key": await raw_client.post("/api/v1/ingest/crowd-readings", json={}),
        "ingest_with_user_token": await raw_client.post("/api/v1/ingest/crowd-readings", json={},
                                                        headers=b["headers"]),
    }
    owner_photo = await raw_client.get(f"/api/v1/media/{mid}", headers=a["headers"])
    still = await f.raw(session, "select review from footprints where id=:i", i=uuid.UUID(fid))
    read = await f.raw(session, "select read_at is not null from notifications where id=:i", i=nid)
    export_b = (await raw_client.get("/api/v1/me/export", headers=b["headers"])).json()["data"]
    summary = {k: [v.status_code, (v.json().get("code") if v.content and v.headers.get("content-type", "").startswith(
        "application/json") else None)] for k, v in res.items()}
    record("i05 cross-user access", results=summary, owner_sees_pending_photo=owner_photo.status_code,
           footprint_unchanged=still[0][0] == "TEST private", other_notification_marked_read=read[0][0],
           export_b_footprints=len(export_b["footprints"]), export_b_reports=len(export_b["local_awareness_reports"]),
           export_b_email_is_own=export_b["profile"]["email"] == "i05b@example.test")
    assert summary["patch_footprint"][0] == 404 and summary["delete_footprint"][0] == 404
    assert summary["delete_tip"][0] == 404
    assert summary["pending_photo_other_user"][0] == 404 and summary["pending_photo_anonymous"][0] == 404
    assert summary["claim_other_users_photo"][0] == 404
    assert summary["admin_route_as_user"] == [403, "reviewer_required"]
    assert summary["ingest_without_service_key"][0] == 401 and summary["ingest_with_user_token"][0] == 401
    assert owner_photo.status_code == 200 and read[0][0] is False and still[0][0] == "TEST private"
    assert export_b["footprints"] == [] and export_b["local_awareness_reports"] == []


# ---------------------------------------------------------------- I06 photo metadata stripping


async def test_i06_uploaded_photo_has_no_exif_or_gps(raw_client, session):
    u = await sign_in(raw_client, "i06")
    src = jpeg(with_gps=True)
    pre = Image.open(io.BytesIO(src)).getexif()
    up = await raw_client.post("/api/v1/media", headers=u["headers"], data={"purpose": "footprint"},
                               files={"file": ("gps.jpg", src, "image/jpeg")})
    got = await raw_client.get(f"/api/v1/media/{up.json()['id']}", headers=u["headers"])
    post = Image.open(io.BytesIO(got.content)).getexif()
    record("i06 exif stripping", source_has_gps=bool(pre.get_ifd(0x8825)), source_has_make=0x010F in pre,
           upload=up.status_code, served=got.status_code, served_exif_tags=len(post),
           served_has_gps=bool(post.get_ifd(0x8825)), served_contains_make_text=b"AUDITMAKE" in got.content,
           cache_control=got.headers.get("cache-control"))
    assert pre.get_ifd(0x8825) and up.status_code == 201 and got.status_code == 200
    assert len(post) == 0 and b"AUDITMAKE" not in got.content


# ---------------------------------------------------------------- I07 account deletion and the lost-response retry


async def test_i07_account_deletion_and_retry_after_lost_response(raw_client, session):
    from app.core.storage import local_path

    a = await sign_in(raw_client, "i07a")
    b = await sign_in(raw_client, "i07b")
    await consent(raw_client, a, "community_sharing")
    d = await f.destination(session, "I07", *COLA)
    up = await raw_client.post("/api/v1/media", headers=a["headers"], data={"purpose": "footprint"},
                               files={"file": ("a.jpg", jpeg(), "image/jpeg")})
    mid = uuid.UUID(up.json()["id"])
    await f.raw(session, "update media_uploads set status='approved' where id=:i", i=mid)
    await session.commit()
    fp = await raw_client.post("/api/v1/footprints", headers=a["headers"],
                               json={"destination_id": str(d), **fix(), "share_with_community": True,
                                     "photo_upload_id": str(mid)})
    key = (await f.raw(session, "select storage_key from media_uploads where id=:i", i=mid))[0][0]
    file_before = local_path(key).is_file()
    first = await raw_client.post("/api/v1/me/delete", headers=a["headers"], json={"confirm": "DELETE"})
    # The app retries after a lost response (timeout): same access token, same request.
    retry = await raw_client.post("/api/v1/me/delete", headers=a["headers"], json={"confirm": "DELETE"})
    ref = await raw_client.post("/api/v1/auth/refresh", json={"refresh_token": a["refresh_token"]})
    community = await raw_client.get("/api/v1/footprints/community", params={"destination_id": str(d)},
                                     headers=b["headers"])
    users_left = (await f.raw(session, "select count(*) from users where id=:u", u=uuid.UUID(a["user"]["id"])))[0][0]
    sessions_left = (await f.raw(session, "select count(*) from auth_sessions where user_id=:u",
                                 u=uuid.UUID(a["user"]["id"])))[0][0]
    photo_rows = (await f.raw(session, "select count(*) from media_uploads where id=:i", i=mid))[0][0]
    record("i07 account deletion", footprint=fp.status_code, first=[first.status_code, first.json()],
           retry=[retry.status_code, retry.json().get("code")], refresh_after=[ref.status_code, ref.json().get("code")],
           community_items_after=len(community.json().get("items", [])) if community.status_code == 200 else
           community.status_code, users_left=users_left, sessions_left=sessions_left, photo_rows_left=photo_rows,
           photo_file_before=file_before, photo_file_after=local_path(key).is_file())
    assert first.status_code == 200 and first.json()["deleted"] is True
    assert users_left == 0 and sessions_left == 0 and photo_rows == 0 and not local_path(key).is_file()
    assert retry.status_code == 401


# ---------------------------------------------------------------- I08 retried mutation with a fresh location fix


async def test_i08_doc_idempotent_retry_with_new_fix(raw_client, session):
    """Android reuses the Idempotency-Key on retry but takes a new location fix, so the body differs."""
    u = await sign_in(raw_client, "i08")
    d = await f.destination(session, "I08", *COLA)
    k = "audit-i08-" + uuid.uuid4().hex
    body1 = {"destination_id": str(d), **fix(minutes_ago=2)}
    body2 = {"destination_id": str(d), **fix(lat=COLA[0] + 0.0001, minutes_ago=0)}
    h = {**u["headers"], "Idempotency-Key": k}
    first = await raw_client.post("/api/v1/footprints", headers=h, json=body1)
    retry_new_fix = await raw_client.post("/api/v1/footprints", headers=h, json=body2)
    retry_same = await raw_client.post("/api/v1/footprints", headers=h, json=body1)
    new_key = await raw_client.post("/api/v1/footprints", headers={**u["headers"], "Idempotency-Key": k + "x"},
                                    json=body2)
    n = (await f.raw(session, "select count(*) from footprints where user_id=:u", u=uuid.UUID(u["user"]["id"])))[0][0]
    record("i08 idempotent retry with new fix", first=first.status_code,
           retry_new_fix=[retry_new_fix.status_code, retry_new_fix.json().get("code"),
                          retry_new_fix.json().get("message")],
           retry_same_body=[retry_same.status_code, retry_same.headers.get("idempotent-replayed")],
           after_edit_new_key=new_key.status_code, footprints_stored=n)
    assert first.status_code == 201
    assert retry_new_fix.status_code == 422 and retry_new_fix.json()["code"] == "idempotency_key_reused"
    assert retry_same.status_code == 201 and retry_same.headers.get("idempotent-replayed") == "true"


# ---------------------------------------------------------------- I09 409 in-progress key


async def test_i09_doc_in_progress_idempotency_key(raw_client, session):
    """A key whose first request never finished (process killed mid-request) keeps answering 409."""
    from app.core.security import sha256
    from app.domains.engagement.schemas import FootprintCreate

    u = await sign_in(raw_client, "i09")
    d = await f.destination(session, "I09", *COLA)
    body = {"destination_id": str(d), **fix()}
    k = "audit-i09-" + uuid.uuid4().hex
    raw = FootprintCreate(**body).model_dump(mode="json")
    h = sha256(json.dumps({"m": "POST", "p": "/api/v1/footprints", "b": raw}, sort_keys=True))
    await f.raw(session, "insert into idempotency_keys (id,scope,key,method,path,request_hash) values "
                "(:i,:sc,:k,'POST','/api/v1/footprints',:h)", i=uuid.uuid4(), sc=u["user"]["id"], k=k, h=h)
    await session.commit()
    r1 = await raw_client.post("/api/v1/footprints", headers={**u["headers"], "Idempotency-Key": k}, json=body)
    r2 = await raw_client.post("/api/v1/footprints", headers={**u["headers"], "Idempotency-Key": k}, json=body)
    record("i09 in-progress key", first=[r1.status_code, r1.json().get("code")],
           second=[r2.status_code, r2.json().get("code")], retry_after=r1.headers.get("retry-after"))
    assert r1.status_code == 409 and r1.json()["code"] == "idempotency_in_progress"


# ---------------------------------------------------------------- I10 what an unhandled 500 writes to the log


async def test_i10_doc_unhandled_error_log_content(raw_client, session):
    from app.core.middleware import JsonFormatter

    lines: list[str] = []

    class Capture(logging.Handler):
        def emit(self, rec: logging.LogRecord) -> None:
            lines.append(JsonFormatter().format(rec))

    h = Capture(level=logging.ERROR)
    lg = logging.getLogger("rova.errors")
    lg.addHandler(h)
    try:
        u = await sign_in(raw_client, "i10")
        await consent(raw_client, u, "community_sharing")
        r = await raw_client.post("/api/v1/local-awareness", headers=u["headers"], json={
            "category": "food", "title": "AUDITTITLE10", "body": "AUDITBODY10 text", "location_label": "AUDITLABEL10",
            "lat": 15.04691, "lon": 73.97501, "current_lat": 15.04692, "current_lon": 73.97502,
            "current_accuracy_m": 20, "destination_id": str(uuid.uuid4())})
    finally:
        lg.removeHandler(h)
    text = "\n".join(lines)
    record("i10 unhandled 500 log content", status=r.status_code, code=r.json().get("code"),
           response_has_request_id_header="x-request-id" in r.headers, log_records=len(lines),
           log_bytes=len(text), log_has_sql_parameters="[parameters:" in text,
           log_has_title=text.count("AUDITTITLE10"), log_has_body=text.count("AUDITBODY10"),
           log_has_label=text.count("AUDITLABEL10"), log_has_user_id=text.count(u["user"]["id"]),
           log_has_snapped_subject_coordinate=("15.047" in text) or ("73.975" in text),
           log_has_device_coordinate=("15.04692" in text) or ("73.97502" in text))
    assert r.status_code == 500


# ---------------------------------------------------------------- I11 shared per-IP limits on auth


async def test_i11_doc_refresh_rate_limit_shared_per_ip(raw_client, session):
    """60 refreshes per minute per client IP: every user behind one carrier NAT address shares the budget."""
    statuses = []
    retry_after = None
    for i in range(62):
        r = await raw_client.post("/api/v1/auth/refresh", json={"refresh_token": f"invalid-refresh-token-{i:04d}xx"})
        statuses.append(r.status_code)
        if r.status_code == 429:
            retry_after = r.headers.get("retry-after")
    u = await sign_in(raw_client, "i11")
    real = await raw_client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]})
    record("i11 refresh limit per IP", count_401=statuses.count(401), count_429=statuses.count(429),
           first_429_at=(statuses.index(429) + 1) if 429 in statuses else None, retry_after=retry_after,
           valid_user_refresh_same_ip=[real.status_code, real.json().get("code")])
    assert statuses.count(401) == 60 and statuses[60] == 429


# ---------------------------------------------------------------- I12 malformed and oversized requests


async def test_i12_malformed_requests(raw_client, session):
    bad_json = await raw_client.post("/api/v1/auth/google", content=b"{not json",
                                     headers={"content-type": "application/json"})
    wrong_type = await raw_client.post("/api/v1/auth/google", content=b"id_token=x",
                                       headers={"content-type": "application/x-www-form-urlencoded"})
    u = await sign_in(raw_client, "i12")
    bad_key = await raw_client.post("/api/v1/footprints", headers={**u["headers"], "Idempotency-Key": "short"},
                                    json={"destination_id": str(uuid.uuid4()), **fix()})
    not_image = await raw_client.post("/api/v1/media", headers=u["headers"], data={"purpose": "footprint"},
                                      files={"file": ("a.jpg", b"GIF89a" + b"0" * 200, "image/jpeg")})
    record("i12 malformed requests", bad_json=[bad_json.status_code, bad_json.json().get("code")],
           form_body=[wrong_type.status_code, wrong_type.json().get("code")],
           short_idempotency_key=[bad_key.status_code, bad_key.json().get("code")],
           not_an_image=[not_image.status_code, not_image.json().get("code")])
    assert bad_json.status_code == 422 and bad_json.json()["code"] == "validation_failed"
    assert bad_key.status_code == 400 and not_image.status_code == 415
