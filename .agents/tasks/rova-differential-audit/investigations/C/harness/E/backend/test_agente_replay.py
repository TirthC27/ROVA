"""Agent E audit harness. NOT an application test.

Replays the exact HTTP requests the compiled Android client produced (TMP/E/kotlin_out/android_requests.json,
written by RequestRecorderTest) against the real audited backend (routers, Pydantic request models, validation,
error handlers) with synthetic TEST fixtures in a disposable PostGIS database. Placeholders in the recorded requests
are replaced by fixture ids and test credentials. External providers stay disabled; Google Play is the test FakePlay.

Output: $AUDIT_TMP/E/request_replay.json
"""

from __future__ import annotations

import base64
import json
import os
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
from PIL import Image

from app.core import ratelimit
from app.domains.billing.google_play import set_play_client
from tests import factories as f
from tests.conftest import STORAGE, google_token, sign_in
from tests.test_billing_creators import FakePlay, sub_state

TMP = Path(os.environ["AUDIT_TMP"])
REQS = TMP / "E" / "kotlin_out" / "android_requests.json"
OUT = TMP / "E" / os.environ["AUDIT_LABEL"] / "request_replay.json"  # Investigation C: one file per ref; requests come from the 63bcb0e Android client

PH = {
    "D1": "00000000-0000-4000-8000-0000000000d1", "D2": "00000000-0000-4000-8000-0000000000d2",
    "D4": "00000000-0000-4000-8000-0000000000d4", "PLACE": "00000000-0000-4000-8000-0000000000a1",
    "REPORT": "00000000-0000-4000-8000-0000000000b1", "ALERT": "00000000-0000-4000-8000-0000000000c1",
    "FOOTPRINT": "00000000-0000-4000-8000-0000000000e1", "OTHER_FOOTPRINT": "00000000-0000-4000-8000-0000000000e2",
    "NOTIFICATION": "00000000-0000-4000-8000-0000000000f1", "APPLICATION": "00000000-0000-4000-8000-0000000000aa",
    "REGION": "00000000-0000-4000-8000-0000000000ab", "MEDIA": "00000000-0000-4000-8000-0000000000ac",
    "MEDIA_LA": "00000000-0000-4000-8000-0000000000ad", "EVENT": "00000000-0000-4000-8000-0000000000ae",
}


def png() -> bytes:
    import io

    b = io.BytesIO()
    Image.new("RGB", (100, 100), (30, 60, 90)).save(b, "PNG")
    return b.getvalue()


async def upload(c, headers, purpose):
    r = await c.post("/api/v1/media", headers=headers, data={"purpose": purpose},
                     files={"file": ("p.png", png(), "image/png")})
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def test_replay(session):
    from app.main import app

    reqs = json.loads(REQS.read_text())
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    results = []
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        P = "/api/v1"
        COLA = (15.0469, 73.9750)
        place = await f.place(session, "South Goa", *COLA,
                              boundary_wkt="MULTIPOLYGON(((73.8 14.9,74.2 14.9,74.2 15.3,73.8 15.3,73.8 14.9)))")
        hours = [{"day": d, "open": "00:00", "close": "23:59"} for d in range(7)]
        d1 = await f.destination(session, "Cola Beach", *COLA, photo=True, hours=hours, place_id=place)
        d2 = await f.destination(session, "Agonda Beach", 15.0433, 73.9863, place_id=place)
        d4 = await f.destination(session, "Big Park", 15.05, 73.97, category="park")
        await f.raw(session, "update destinations set boundary=ST_Multi(ST_MakeEnvelope(73.969,15.049,73.971,15.051,"
                    "4326))::geography, boundary_type='mapped', boundary_confidence='high' where id=:d", d=d4)
        await session.commit()
        u = await sign_in(c, "replay-user", name="Replay User")
        other = await sign_in(c, "replay-other", name="Other")
        admin = await sign_in(c, "replay-admin", name="Admin")
        lo = await sign_in(c, "replay-logout", name="Logout")
        rr = await sign_in(c, "replay-refresh", name="Refresh")
        await f.make_role(session, admin["user"]["id"])
        H, O, A = u["headers"], other["headers"], admin["headers"]
        for who in (H, O):
            for purpose in ("community_sharing", "crowd_alerts", "push_notifications"):
                await c.put(f"{P}/me/consents/{purpose}", headers=who, json={"granted": True, "policy_version": "test-1"})
            await c.put(f"{P}/me/location-authorization", headers=who,
                        json={"granted": True, "disclosure_version": "test-location-v1", "age_18_or_over": True})
        # Plus for the replay user (admin grant), so Plus-only requests reach validation and the handler.
        await c.post(f"{P}/internal/admin/entitlements/grant", headers=A,
                     json={"user_id": u["user"]["id"], "ends_at": "2099-01-01T00:00:00Z", "reason": "TEST"})
        # Content owned by the other user (votes, flags, reactions), and by the replay user (edits, deletes).
        la_other = await c.post(f"{P}/local-awareness", headers=O, json={
            "category": "food", "title": "TEST tip", "body": "TEST body", "location_label": "Cola", "lat": COLA[0],
            "lon": COLA[1], "current_lat": COLA[0], "current_lon": COLA[1], "current_accuracy_m": 20})
        la_mine = await c.post(f"{P}/local-awareness", headers=H, json={
            "category": "transport", "title": "TEST mine", "body": "TEST body", "location_label": "Cola",
            "lat": COLA[0], "lon": COLA[1], "current_lat": COLA[0], "current_lon": COLA[1], "current_accuracy_m": 20})
        fix = {"destination_id": str(d1), "current_lat": COLA[0], "current_lon": COLA[1], "accuracy_m": 10,
               "observed_at": datetime.now(UTC).isoformat(), "experience_tags": ["peaceful"], "review": "TEST",
               "share_with_community": True}
        fp_other = await c.post(f"{P}/footprints", headers=O, json=fix)
        fp_mine = await c.post(f"{P}/footprints", headers=H, json={**fix, "destination_id": str(d2),
                                                                   "current_lat": 15.0433, "current_lon": 73.9863})
        fp_mine2 = await c.post(f"{P}/footprints", headers=H, json={**fix, "destination_id": str(d4),
                                                                    "current_lat": 15.05, "current_lon": 73.97,
                                                                    "share_with_community": False})
        media_fp = await upload(c, H, "footprint")
        media_get = await upload(c, H, "footprint")
        media_la = await upload(c, H, "local_awareness")
        await f.raw(session, "insert into notifications (id,user_id,type,title,body,data,deep_link,dedupe_key) values "
                    "(gen_random_uuid(),:u,'crowd_alert','T','B','{}'::jsonb,'rova://notifications','r1')",
                    u=uuid.UUID(u["user"]["id"]))
        await session.commit()
        nid = (await c.get(f"{P}/notifications", headers=H)).json()["items"][0]["id"]
        # Creator programme: terms published; the other user is an approved creator with a referral code.
        await c.patch(f"{P}/internal/admin/creators/programme", headers=A,
                      json={"terms_version": "v1", "terms_url": "https://example.test/terms"})
        app_other = await c.post(f"{P}/creators/applications", headers=O, json={
            "full_name": "Other Person", "contact_email": "o@example.com", "instagram_handle": "@other",
            "audience_range": "under_1k", "accepted_terms_version": "v1"})
        await c.post(f"{P}/internal/admin/creators/applications/{app_other.json()['id']}/approve", headers=A,
                     json={"note": "ok"})
        code = (await c.get(f"{P}/creators/me", headers=O)).json()["creator"]["referral_code"]
        await f.raw(session, "insert into points_ledger (user_id,delta,reason,source_type,source_id,idempotency_key)"
                    " values (:u,5000,'adjustment','test','x','replay-pts')", u=uuid.UUID(u["user"]["id"]))
        await session.commit()
        cat = (await c.get(f"{P}/creators/rewards/catalogue", headers=H)).json()
        plus_item = next(i for i in cat["items"] if i["code"] == "plus")
        # Billing: fake Play client and product mapping.
        play = FakePlay()
        set_play_client(play)
        await c.post(f"{P}/internal/admin/billing/plan-products", headers=A,
                     json={"plan_code": "plus_monthly_in", "provider": "google_play", "product_id": "rova_plus_monthly"})
        play.subs["AUDIT_PURCHASE_TOKEN"] = sub_state(u["user"]["id"])
        # Maps region and package.
        await c.post(f"{P}/internal/admin/data-sources", headers=A, json={
            "key": "test-maps", "name": "TEST maps", "kind": "maps", "license_name": "TEST", "attribution_text": "TEST"})
        region = (await c.post(f"{P}/internal/admin/maps/regions", headers=A, json={
            "slug": "test-goa", "name": "TEST Goa", "kind": "state", "country_code": "IN",
            "bounds": [73.6, 14.8, 74.4, 15.8], "boundary_quality": "bbox_only"})).json()["id"]
        (STORAGE / "maps").mkdir(parents=True, exist_ok=True)
        (STORAGE / "maps" / "tr.pmtiles").write_bytes(b"PMTiles-test" * 100)
        pkg = (await c.post(f"{P}/internal/admin/maps/packages", headers=A, json={
            "region_id": region, "kind": "basemap_2d", "version": 1, "tile_type": "mvt", "min_zoom": 0, "max_zoom": 14,
            "data_source_key": "test-maps",
            "assets": [{"role": "tiles", "storage_key": "maps/tr.pmtiles",
                        "content_type": "application/octet-stream"}]})).json()["id"]
        await c.post(f"{P}/internal/admin/maps/packages/{pkg}/publish", headers=A)
        manifest = (await c.get(f"{P}/maps/regions/{region}/manifest", headers=H)).json()
        file_token = manifest["assets"][0]["url"].rsplit("/", 1)[-1] if manifest.get("assets") else "missing"
        lat_c, lon_c = int((15.05 + 90) * 10), int((73.97 + 180) * 10)
        cell = f"g1:{lat_c}:{lon_c}"
        cellj = (await c.get(f"{P}/geofences", params={"cell": cell})).json()
        bver = next((v["boundary_version"] for v in cellj.get("venues", []) if v["venue_id"] == str(d4)), "0" * 16)
        refresh_token = rr["refresh_token"]

        ids = {"D1": str(d1), "D2": str(d2), "D4": str(d4), "PLACE": str(place), "REPORT": la_other.json()["id"],
               "ALERT": str(uuid.uuid4()), "FOOTPRINT": fp_other.json()["id"], "OTHER_FOOTPRINT": fp_mine2.json()["id"],
               "NOTIFICATION": nid, "APPLICATION": str(uuid.uuid4()), "REGION": region, "MEDIA": media_get,
               "MEDIA_LA": media_la, "EVENT": str(uuid.uuid4())}
        per_op = {
            "deleteLocalAwarenessReport": {"REPORT": la_mine.json()["id"]},
            "updateFootprint": {"FOOTPRINT": fp_mine.json()["id"]},
            "createFootprint": {"MEDIA": media_fp},
        }
        tokens = {"AUDIT_ID_TOKEN": google_token("replay-new"), "AUDIT_REFRESH_TOKEN": refresh_token,
                  "AUDIT_CELL": cell, "AUDIT_BOUNDARY_V": bver, "AUDIT_REQUIRED_DISCLOSURE": "test-location-v1",
                  "AUDIT_TOKEN": file_token, "AUDIT_REFERRAL_CODE": code,
                  # The recorder used a reserved .invalid domain, which EmailStr rejects (harness artefact).
                  "applicant@example.invalid": "applicant@example.com"}
        ratelimit.reset_memory_store()

        for rq in reqs:
            op = rq["operation"]
            mapping = {**ids, **per_op.get(op, {})}

            def sub(text: str) -> str:
                for k, ph in PH.items():
                    text = text.replace(ph, mapping[k])
                for k, v in tokens.items():
                    text = text.replace(k, v)
                return text

            path = sub(rq["path"])
            query = sub(rq["query"])
            headers = {}
            if rq.get("contentType"):
                headers["Content-Type"] = rq["contentType"]
            if rq["hasAuthorization"]:
                headers["Authorization"] = (lo if op == "logout" else u)["headers"]["Authorization"]
            if rq["idempotencyKey"]:
                headers["Idempotency-Key"] = str(uuid.uuid4())
            if "range" in [h.lower() for h in rq.get("headerNames", [])]:
                headers["Range"] = "bytes=0-9"
            content = None
            if "bodyText" in rq:
                text = sub(rq["bodyText"])
                if op == "redeemReward":
                    body = json.loads(text)
                    body["price"], body["conditions"] = plus_item["price"], plus_item["conditions"]
                    text = json.dumps(body)
                content = text.encode()
            elif "bodyBase64" in rq:
                content = base64.b64decode(rq["bodyBase64"])
            url = path + (f"?{query}" if query else "")
            r = await c.request(rq["method"], url, content=content, headers=headers)
            try:
                rb = r.json() if "json" in r.headers.get("content-type", "") else None
            except ValueError:
                rb = None
            if op == "createCrowdAlert" and r.status_code < 300:
                ids["ALERT"] = rb["id"]
            if op == "submitCreatorApplication" and r.status_code < 300:
                ids["APPLICATION"] = rb["id"]
            code_ = rb.get("code") if isinstance(rb, dict) else None
            fe = rb.get("field_errors") if isinstance(rb, dict) else None
            if 200 <= r.status_code < 400:
                cls = "ACCEPTED"
            elif r.status_code == 422 and code_ == "validation_failed" and fe:
                cls = "REQUEST_SCHEMA_REJECTED"
            else:
                cls = "BUSINESS_RULE_OR_STATE"
            results.append({"operation": op, "note": rq.get("note", ""), "method": rq["method"],
                            "path": rq["path"], "query": rq["query"], "status": r.status_code,
                            "classification": cls, "code": code_, "fieldErrors": fe,
                            "message": rb.get("message") if isinstance(rb, dict) else None})
        set_play_client(None)
        ratelimit.reset_memory_store()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"agent": "E", "snapshotSha": os.environ["AUDIT_REF_SHA"], "label": os.environ["AUDIT_LABEL"],
                               "replayedAtUtc": datetime.now(UTC).isoformat(), "results": results}, indent=1))
    print("replayed", len(results))
    for x in results:
        print(x["status"], x["classification"], x["operation"], x["note"], x["code"] or "",
              re.sub(r"\s+", " ", json.dumps(x["fieldErrors"]))[:160] if x["fieldErrors"] else "")
