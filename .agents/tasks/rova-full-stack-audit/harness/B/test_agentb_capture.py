"""Agent B: capture actual serialized responses of every registered /api/v1 operation with synthetic fixtures.
Not an application test. Writes TMP/B/captured.json (tokens, signatures, e-mails and keys redacted)."""

from __future__ import annotations

import base64
import io
import json
import os
import re
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from PIL import Image

from app.core import ratelimit
from app.domains.billing.google_play import set_play_client
from tests import factories as f
from tests.conftest import STORAGE, authorize_location, consent, pubsub_token, sign_in
from tests.test_billing_creators import FakePlay, sub_state

OUT = Path(os.environ["AUDIT_TMP"]) / "B" / "captured.json"
CAP: list[dict] = []
SECRET_KEYS = {"access_token", "refresh_token", "id_token", "offline_proof", "billing_account_id", "email",
               "contact_email", "token", "purchase_token", "support_email", "travel_agency_email", "x"}


def clean(v, key=""):
    if isinstance(v, dict):
        return {k: clean(x, k) for k, x in v.items()}
    if isinstance(v, list):
        return [clean(x, key) for x in v[:3]]
    if isinstance(v, str):
        if key in SECRET_KEYS:
            return "[REDACTED]"
        v = re.sub(r"(/maps/files/)[^\"?]+", r"\1[REDACTED]", v)
        v = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[REDACTED-EMAIL]", v)
        v = re.sub(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9._-]+", "[REDACTED-JWT]", v)
        return v[:200]
    return v


class Cap:
    def __init__(self, c):
        self.c = c

    async def __call__(self, template: str, method: str, url: str, note: str = "", **kw):
        r = await self.c.request(method, url, **kw)
        ct = r.headers.get("content-type", "")
        if "json" in ct and r.content:
            body = clean(r.json())
        elif r.content:
            body = f"<{ct or 'binary'} {len(r.content)} bytes>"
        else:
            body = None
        req = {"url": url.split("?")[0], "params": clean(kw.get("params")), "json": clean(kw.get("json"))}
        req["url"] = re.sub(r"(/maps/files/).+", r"\1[REDACTED]", req["url"])
        CAP.append({"method": method, "route": template, "note": note, "status": r.status_code, "request": req,
                    "headers": {k: r.headers.get(k) for k in ("content-type", "cache-control", "etag", "x-rova-mode",
                                                                "retry-after") if r.headers.get(k)},
                    "response": body})
        return r


async def test_capture(session):
    from app.main import app

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        x = Cap(c)
        P = "/api/v1"
        COLA = (15.0469, 73.9750)
        # --- fixtures
        place = await f.place(session, "South Goa", *COLA,
                              boundary_wkt="MULTIPOLYGON(((73.8 14.9,74.2 14.9,74.2 15.3,73.8 15.3,73.8 14.9)))")
        hours = [{"day": d, "open": "00:00", "close": "23:59"} for d in range(7)]
        d1 = await f.destination(session, "Cola Beach", *COLA, photo=True, hours=hours, place_id=place)
        d2 = await f.destination(session, "Agonda Beach", 15.0433, 73.9863, place_id=place)
        d3 = await f.destination(session, "Gem Waterfall", 15.06, 73.99, category="waterfall", hidden_gem=True)
        d4 = await f.destination(session, "Big Park", 15.05, 73.97, category="park")
        await f.raw(session, "update destinations set boundary=ST_Multi(ST_MakeEnvelope(73.969,15.049,73.971,15.051,"
                    "4326))::geography, boundary_type='mapped', boundary_confidence='high', locality='Cola', "
                    "admin_region='Goa' where id=:d", d=d4)
        await f.raw(session, "insert into crowd_conditions (destination_id,status,level,basis,confidence,as_of,"
                    "valid_until) values (:d,'observed','moderate','authorized_source','high',now(),"
                    "now()+interval '30 min')", d=d1)
        await session.commit()

        # --- environment / auth
        await x("/environment", "GET", f"{P}/environment")
        await x("/auth/demo", "POST", f"{P}/auth/demo", json={"account": "traveller"}, note="live mode")
        u = await sign_in(c, "cap-user")
        admin = await sign_in(c, "cap-admin", name="Cap Admin")
        await f.make_role(session, admin["user"]["id"])
        other = await sign_in(c, "cap-other", name="Other")
        H, A, O = u["headers"], admin["headers"], other["headers"]
        from tests.conftest import google_token

        r = await x("/auth/google", "POST", f"{P}/auth/google", json={"id_token": google_token("cap-new")})
        await x("/auth/refresh", "POST", f"{P}/auth/refresh", json={"refresh_token": r.json()["refresh_token"]})
        await x("/auth/logout", "POST", f"{P}/auth/logout",
                headers={"Authorization": f"Bearer {r.json()['access_token']}"})
        await x("/auth/google", "POST", f"{P}/auth/google", json={"id_token": "x" * 30}, note="invalid token")

        # --- me
        await x("/me", "GET", f"{P}/me", headers=H)
        await x("/me", "PATCH", f"{P}/me", headers=H, json={"onboarding_completed": True})
        await x("/me/preferences", "GET", f"{P}/me/preferences", headers=H)
        await x("/me/preferences", "PATCH", f"{P}/me/preferences", headers=H,
                json={"travel_theme": "beach", "appearance": "dark"})
        for purpose in ("community_sharing", "crowd_alerts", "push_notifications"):
            await x("/me/consents/{purpose}", "PUT", f"{P}/me/consents/{purpose}", headers=H,
                    json={"granted": True, "policy_version": "test-1"})
        await consent(c, other, "community_sharing")
        await x("/me/location-authorization", "GET", f"{P}/me/location-authorization", headers=H)
        await x("/me/location-authorization", "PUT", f"{P}/me/location-authorization", headers=H,
                json={"granted": True, "disclosure_version": "test-location-v1", "age_18_or_over": True})

        # --- discovery
        ll = {"lat": COLA[0], "lon": COLA[1]}
        await x("/explore", "GET", f"{P}/explore", params=ll, headers=H)
        await x("/explore", "GET", f"{P}/explore", note="no location")
        await x("/explore", "GET", f"{P}/explore", params={"lat": 0, "lon": 0}, note="no coverage")
        await x("/explore/hidden-gems", "GET", f"{P}/explore/hidden-gems", params=ll, headers=H, note="free user")
        await x("/destinations", "GET", f"{P}/destinations", params={**ll, "limit": 2})
        await x("/destinations", "GET", f"{P}/destinations", params={"bbox": "73.9,15.0,74.1,15.1"}, note="bbox")
        await x("/destinations", "GET", f"{P}/destinations", params={**ll, "category": "nope"}, note="unknown cat")
        await x("/destinations", "GET", f"{P}/destinations", note="missing location")
        await x("/destinations/{destination_id}", "GET", f"{P}/destinations/{d1}", headers=H)
        await x("/destinations/{destination_id}", "GET", f"{P}/destinations/{uuid.uuid4()}", note="not found")
        await x("/destinations/{destination_id}/boundary", "GET", f"{P}/destinations/{d4}/boundary")
        await x("/search", "GET", f"{P}/search", params={"q": "goa"})
        await x("/search", "GET", f"{P}/search", params={"q": "cola", **ll})
        await x("/search", "GET", f"{P}/search", params={"q": "c"}, note="too short")
        lat_c, lon_c = int((15.05 + 90) * 10), int((73.97 + 180) * 10)
        await x("/geofences", "GET", f"{P}/geofences", params={"cell": f"g1:{lat_c}:{lon_c}"})

        # --- crowds
        await x("/crowds/conditions", "GET", f"{P}/crowds/conditions",
                params={"destination_id": [str(d1), str(d2)]})
        await x("/crowds/conditions", "GET", f"{P}/crowds/conditions", params={"bbox": "73.9,15.0,74.1,15.1"})
        await x("/crowds/conditions", "GET", f"{P}/crowds/conditions", params={"destination_id": str(uuid.uuid4())},
                note="unknown destination id")
        await x("/crowds/typical-week", "GET", f"{P}/crowds/typical-week", params={"destination_id": str(d1)})
        await x("/crowds/heatmap", "GET", f"{P}/crowds/heatmap", params={"bbox": "73.9,15.0,74.1,15.1"})
        await x("/crowds/predictions", "GET", f"{P}/crowds/predictions", params={"destination_id": str(d1)},
                headers=H, note="free user")
        await x("/crowds/presence", "GET", f"{P}/crowds/presence", params={"destination_id": str(d4)})
        cell = (await c.get(f"{P}/geofences", params={"cell": f"g1:{lat_c}:{lon_c}"})).json()
        version = next((v["boundary_version"] for v in cell.get("venues", []) if v["venue_id"] == str(d4)), "0" * 16)
        window = datetime.fromtimestamp(int(datetime.now(UTC).timestamp()) // 300 * 300, UTC).isoformat()
        await x("/crowds/presence", "POST", f"{P}/crowds/presence", headers=H,
                json={"venue_id": str(d4), "event_id": str(uuid.uuid4()), "boundary_version": version,
                      "event_type": "confirmed_presence", "observation_window": window, "accuracy_band": "high"})
        await x("/crowds/observations", "POST", f"{P}/crowds/observations", headers=H,
                json={"observations": [{"lat": COLA[0], "lon": COLA[1], "accuracy_m": 10,
                                        "observed_at": datetime.now(UTC).isoformat()}]},
                note="legacy route enabled only by test env")
        await x("/quiet-nearby", "GET", f"{P}/quiet-nearby", params={"destination_id": str(d1)}, headers=H)
        await x("/quiet-nearby", "GET", f"{P}/quiet-nearby", params=ll)
        r = await x("/crowd-alerts", "POST", f"{P}/crowd-alerts", headers=H,
                    json={"destination_id": str(d1), "trigger_level": "low"})
        await x("/crowd-alerts", "GET", f"{P}/crowd-alerts", headers=H)
        await x("/crowd-alerts/{alert_id}", "DELETE", f"{P}/crowd-alerts/{r.json()['id']}", headers=H)
        await x("/ingest/crowd-readings", "POST", f"{P}/ingest/crowd-readings", json={"readings": []},
                note="no service key")

        # --- media / local awareness
        buf = io.BytesIO()
        Image.new("RGB", (100, 100), (10, 20, 30)).save(buf, "PNG")
        r = await x("/media", "POST", f"{P}/media", headers=H, data={"purpose": "footprint"},
                    files={"file": ("a.png", buf.getvalue(), "image/png")})
        media_id = r.json()["id"]
        r2 = await c.post(f"{P}/media", headers=H, data={"purpose": "local_awareness"},
                          files={"file": ("b.png", buf.getvalue(), "image/png")})
        await x("/media/{media_id}", "GET", f"{P}/media/{media_id}", headers=H, note="owner, pending")
        await x("/media/{media_id}", "GET", f"{P}/media/{media_id}", note="anonymous, pending")
        la_body = {"category": "food", "title": "TEST tip", "body": "TEST body", "location_label": "Cola",
                   "lat": COLA[0], "lon": COLA[1], "current_lat": COLA[0], "current_lon": COLA[1],
                   "current_accuracy_m": 20, "destination_id": str(d1), "sticker_id": "coffee",
                   "photo_upload_id": r2.json()["id"]}
        r = await x("/local-awareness", "POST", f"{P}/local-awareness", headers=H, json=la_body)
        rid = r.json()["id"]
        await x("/local-awareness", "GET", f"{P}/local-awareness", params={"place_id": str(place)}, headers=O)
        await x("/local-awareness", "GET", f"{P}/local-awareness", params=ll)
        await x("/local-awareness/{report_id}/vote", "PUT", f"{P}/local-awareness/{rid}/vote", headers=O,
                json={"value": 1})
        await x("/local-awareness/{report_id}/vote", "DELETE", f"{P}/local-awareness/{rid}/vote", headers=O)
        await x("/local-awareness/{report_id}/flags", "POST", f"{P}/local-awareness/{rid}/flags", headers=O,
                json={"reason": "spam"})
        for n in range(2):
            t = await sign_in(c, f"flag{n}")
            await c.post(f"{P}/local-awareness/{rid}/flags", headers=t["headers"], json={"reason": "spam"})
        await x("/internal/admin/abuse/local-awareness", "GET", f"{P}/internal/admin/abuse/local-awareness",
                headers=A)
        await x("/internal/admin/abuse/local-awareness/{report_id}", "POST",
                f"{P}/internal/admin/abuse/local-awareness/{rid}", headers=A, json={"action": "restore"})

        # --- wishlist / footprints
        await x("/wishlist/{destination_id}", "PUT", f"{P}/wishlist/{d1}", headers=H)
        await x("/wishlist", "GET", f"{P}/wishlist", headers=H)
        await x("/wishlist/{destination_id}", "DELETE", f"{P}/wishlist/{d1}", headers=H)
        await x("/wishlist", "GET", f"{P}/wishlist", params={"since": "2020-01-01T00:00:00Z"}, headers=H,
                note="since sync")
        fix = {"destination_id": str(d1), "current_lat": COLA[0], "current_lon": COLA[1], "accuracy_m": 10,
               "observed_at": datetime.now(UTC).isoformat(), "experience_tags": ["peaceful"], "review": "TEST",
               "share_with_community": True, "photo_upload_id": media_id, "sticker_id": "beach"}
        r = await x("/footprints", "POST", f"{P}/footprints", headers=H, json=fix,
                    )
        fid = r.json().get("id")
        await x("/footprints", "GET", f"{P}/footprints", headers=H)
        await x("/footprints/{footprint_id}", "PATCH", f"{P}/footprints/{fid}", headers=H, json={"review": "edited"})
        await x("/footprints/community", "GET", f"{P}/footprints/community", params=ll, headers=O)
        await x("/footprints/community/summary", "GET", f"{P}/footprints/community/summary",
                params={"destination_id": str(d1)})
        await x("/footprints/{footprint_id}/reactions/{kind}", "PUT", f"{P}/footprints/{fid}/reactions/helpful",
                headers=O)
        await x("/footprints/{footprint_id}/reactions/{kind}", "DELETE", f"{P}/footprints/{fid}/reactions/helpful",
                headers=O)
        await x("/footprints/{footprint_id}/flags", "POST", f"{P}/footprints/{fid}/flags", headers=O,
                json={"reason": "other"})
        await x("/internal/admin/abuse/footprints", "GET", f"{P}/internal/admin/abuse/footprints", headers=A)
        await x("/internal/admin/abuse/footprints/{footprint_id}", "POST",
                f"{P}/internal/admin/abuse/footprints/{fid}", headers=A, json={"action": "restore"})
        r2 = await c.post(f"{P}/footprints", headers=H, json={**fix, "photo_upload_id": None})
        await x("/footprints/{footprint_id}", "DELETE", f"{P}/footprints/{r2.json()['id']}", headers=H)

        # --- media moderation
        await x("/internal/admin/media", "GET", f"{P}/internal/admin/media", headers=A)
        await x("/internal/admin/media/{media_id}/file", "GET", f"{P}/internal/admin/media/{media_id}/file",
                headers=A)
        await x("/internal/admin/media/{media_id}", "POST", f"{P}/internal/admin/media/{media_id}", headers=A,
                json={"action": "approve"})

        # --- notifications
        await f.raw(session, "insert into notifications (id,user_id,type,title,body,data,deep_link,dedupe_key) "
                    "values (gen_random_uuid(),:u,'crowd_alert','T','B','{}'::jsonb,'rova://notifications','c1')",
                    u=uuid.UUID(u["user"]["id"]))
        await session.commit()
        r = await x("/notifications", "GET", f"{P}/notifications", headers=H)
        nid = r.json()["items"][0]["id"]
        await x("/notifications/{notification_id}/read", "POST", f"{P}/notifications/{nid}/read", headers=H)
        await x("/notifications/read-all", "POST", f"{P}/notifications/read-all", headers=H)
        await x("/notifications/preferences", "GET", f"{P}/notifications/preferences", headers=H)
        await x("/notifications/preferences", "PATCH", f"{P}/notifications/preferences", headers=H,
                json={"quiet_hours_start": "22:00", "quiet_hours_end": "07:00", "timezone": "Asia/Kolkata"})
        await x("/devices/push-token", "PUT", f"{P}/devices/push-token", headers=H,
                json={"token": "t" * 40, "platform": "android"})
        await x("/devices/push-token", "DELETE", f"{P}/devices/push-token", headers=H,
                json={"token": "t" * 40})

        # --- support
        await x("/support/contact", "GET", f"{P}/support/contact")
        await x("/support", "POST", f"{P}/support", headers=H,
                json={"category": "account", "subject": "TEST subject", "message": "TEST message body"})
        await x("/support", "POST", f"{P}/support", json={"category": "account", "subject": "TEST",
                                                          "message": "TEST message body"}, note="anon no email")

        # --- billing
        await x("/plans", "GET", f"{P}/plans", params={"market": "IN"}, headers=H)
        await x("/entitlements/keys", "GET", f"{P}/entitlements/keys")
        await x("/entitlements", "GET", f"{P}/entitlements", headers=H, note="free")
        play = FakePlay()
        set_play_client(play)
        await x("/internal/admin/billing/plan-products", "POST", f"{P}/internal/admin/billing/plan-products",
                headers=A, json={"plan_code": "plus_monthly_in", "provider": "google_play",
                                 "product_id": "rova_plus_monthly"})
        tok = "tok-" + "9" * 20
        play.subs[tok] = sub_state(u["user"]["id"])
        await x("/billing/verify", "POST", f"{P}/billing/verify", headers=H,
                json={"provider": "google_play", "kind": "subscription", "product_id": "rova_plus_monthly",
                      "purchase_token": tok})
        await x("/billing/verify", "POST", f"{P}/billing/verify", headers=H,
                json={"provider": "demo", "kind": "subscription", "product_id": "rova_plus_monthly",
                      "purchase_token": tok}, note="demo provider in live mode")
        await x("/entitlements", "GET", f"{P}/entitlements", headers=H, note="plus")
        await x("/explore/hidden-gems", "GET", f"{P}/explore/hidden-gems", params=ll, headers=H, note="plus")
        await x("/crowds/predictions", "GET", f"{P}/crowds/predictions", params={"destination_id": str(d1)},
                headers=H, note="plus")
        msg = {"message": {"data": base64.b64encode(json.dumps({"packageName": "app.rova.test",
                                                                 "testNotification": {}}).encode()).decode(),
                           "messageId": "m1"}, "subscription": "s"}
        await x("/billing/webhooks/{provider}", "POST", f"{P}/billing/webhooks/google_play", json=msg,
                headers={"Authorization": f"Bearer {pubsub_token()}"})
        await x("/internal/admin/billing/reconciliation", "GET", f"{P}/internal/admin/billing/reconciliation",
                headers=A)
        await x("/internal/admin/billing/reconcile", "POST", f"{P}/internal/admin/billing/reconcile", headers=A)
        await x("/internal/admin/entitlements/grant", "POST", f"{P}/internal/admin/entitlements/grant", headers=A,
                json={"user_id": other["user"]["id"], "ends_at": "2099-01-01T00:00:00Z", "reason": "TEST"})

        # --- creators / rewards
        await x("/creators/me", "GET", f"{P}/creators/me", headers=O)
        app_body = {"full_name": "Other Person", "contact_email": "o@example.com", "instagram_handle": "@other",
                    "audience_range": "under_1k", "accepted_terms_version": "v1"}
        await x("/creators/applications", "POST", f"{P}/creators/applications", headers=O, json=app_body,
                note="terms unpublished")
        await x("/internal/admin/creators/programme", "PATCH", f"{P}/internal/admin/creators/programme", headers=A,
                json={"terms_version": "v1", "terms_url": "https://example.test/terms"})
        r = await x("/creators/applications", "POST", f"{P}/creators/applications", headers=O, json=app_body)
        aid = r.json()["id"]
        await x("/creators/applications", "GET", f"{P}/creators/applications", headers=O)
        await x("/internal/admin/creators/applications", "GET", f"{P}/internal/admin/creators/applications",
                headers=A)
        r = await x("/internal/admin/creators/applications/{application_id}/approve", "POST",
                    f"{P}/internal/admin/creators/applications/{aid}/approve", headers=A, json={"note": "ok"})
        creator_id = r.json()["id"]
        code = (await c.get(f"{P}/creators/me", headers=O)).json()["creator"]["referral_code"]
        newbie = await sign_in(c, "cap-newbie")
        await x("/creators/referrals", "POST", f"{P}/creators/referrals", headers=newbie["headers"],
                json={"code": code})
        await x("/creators/referrals", "GET", f"{P}/creators/referrals", headers=O)
        await x("/creators/rewards", "GET", f"{P}/creators/rewards", headers=O)
        await f.raw(session, "insert into points_ledger (user_id,delta,reason,source_type,source_id,idempotency_key)"
                    " values (:u,2000,'adjustment','test','x','cap-pts')", u=uuid.UUID(other["user"]["id"]))
        await session.commit()
        r = await x("/creators/rewards/catalogue", "GET", f"{P}/creators/rewards/catalogue", headers=H)
        r = await c.get(f"{P}/creators/rewards/catalogue", headers=newbie["headers"])
        item = next(i for i in r.json()["items"] if i["code"] == "plus")
        await f.raw(session, "insert into points_ledger (user_id,delta,reason,source_type,source_id,idempotency_key)"
                    " values (:u,2000,'adjustment','test','x','cap-pts2')", u=uuid.UUID(newbie["user"]["id"]))
        await session.commit()
        r = await x("/creators/rewards/orders", "POST", f"{P}/creators/rewards/orders",
                    headers={**newbie["headers"], "Idempotency-Key": str(uuid.uuid4())},
                    json={"code": "plus", "price": item["price"], "conditions": item["conditions"]})
        oid = r.json()["history"][0]["id"] if r.status_code == 200 else str(uuid.uuid4())
        await x("/internal/admin/rewards/orders/{order_id}/production", "GET",
                f"{P}/internal/admin/rewards/orders/{oid}/production", headers=A, note="fulfilled order")
        await x("/internal/admin/rewards/orders/{order_id}", "PATCH", f"{P}/internal/admin/rewards/orders/{oid}",
                headers=A, json={"status": "cancelled"}, note="terminal order")
        await x("/internal/admin/creators/rewards", "GET", f"{P}/internal/admin/creators/rewards", headers=A)
        await x("/internal/admin/creators/rewards/{eligibility_id}/review", "POST",
                f"{P}/internal/admin/creators/rewards/{uuid.uuid4()}/review", headers=A, json={"status": "approved"},
                note="not found")
        await x("/internal/admin/abuse/referrals", "GET", f"{P}/internal/admin/abuse/referrals", headers=A)
        await x("/internal/admin/creators/{creator_id}/end", "POST", f"{P}/internal/admin/creators/{creator_id}/end",
                headers=A, json={"status": "suspended", "reason": "TEST reason"})
        t2 = await sign_in(c, "cap-t2", name="T2")
        r = await c.post(f"{P}/creators/applications", headers=t2["headers"], json=app_body)
        await x("/internal/admin/creators/applications/{application_id}/reject", "POST",
                f"{P}/internal/admin/creators/applications/{r.json()['id']}/reject", headers=A, json={})
        t3 = await sign_in(c, "cap-t3", name="T3")
        r = await c.post(f"{P}/creators/applications", headers=t3["headers"], json=app_body)
        await x("/creators/applications/{application_id}/withdraw", "POST",
                f"{P}/creators/applications/{r.json()['id']}/withdraw", headers=t3["headers"])

        # --- admin destinations / providers / maps
        await x("/internal/admin/destinations/{destination_id}", "PATCH", f"{P}/internal/admin/destinations/{d2}",
                headers=A, json={"is_hidden_gem": False})
        await x("/internal/admin/destinations/integrity", "GET", f"{P}/internal/admin/destinations/integrity",
                headers=A)
        await x("/internal/admin/providers", "GET", f"{P}/internal/admin/providers", headers=A)
        await x("/internal/admin/data-sources", "POST", f"{P}/internal/admin/data-sources", headers=A,
                json={"key": "test-maps", "name": "TEST maps", "kind": "maps", "license_name": "TEST",
                      "attribution_text": "TEST"})
        r = await x("/internal/admin/maps/regions", "POST", f"{P}/internal/admin/maps/regions", headers=A,
                    json={"slug": "test-goa", "name": "TEST Goa", "kind": "state", "country_code": "IN",
                          "bounds": [73.6, 14.8, 74.4, 15.8], "boundary_quality": "bbox_only"})
        region_id = r.json()["id"]
        (STORAGE / "maps").mkdir(parents=True, exist_ok=True)
        (STORAGE / "maps" / "t.pmtiles").write_bytes(b"PMTiles-test" * 100)
        r = await x("/internal/admin/maps/packages", "POST", f"{P}/internal/admin/maps/packages", headers=A,
                    json={"region_id": region_id, "kind": "basemap_2d", "version": 1, "tile_type": "mvt",
                          "min_zoom": 0, "max_zoom": 14, "data_source_key": "test-maps",
                          "assets": [{"role": "tiles", "storage_key": "maps/t.pmtiles",
                                      "content_type": "application/octet-stream"}]})
        pkg = r.json()["id"]
        await x("/internal/admin/maps/packages/{package_id}/publish", "POST",
                f"{P}/internal/admin/maps/packages/{pkg}/publish", headers=A)
        await x("/maps/regions", "GET", f"{P}/maps/regions", params={"q": "goa"})
        await x("/maps/regions/{region_id}", "GET", f"{P}/maps/regions/{region_id}")
        r = await x("/maps/regions/{region_id}/manifest", "GET", f"{P}/maps/regions/{region_id}/manifest",
                    headers=H)
        full = (await c.get(f"{P}/maps/regions/{region_id}/manifest", headers=H)).json()
        await x("/maps/files/{token}", "GET", full["assets"][0]["url"].replace("http://test", ""))
        await x("/maps/terrain/manifest", "GET", f"{P}/maps/terrain/manifest", params={"region_id": region_id},
                headers=H)
        await x("/internal/admin/ingestion/wikidata", "POST", f"{P}/internal/admin/ingestion/wikidata", headers=A,
                json={"bbox": [73.9, 15.0, 74.0, 15.1]}, note="ingestion disabled")
        await x("/internal/admin/diagnostics", "GET", f"{P}/internal/admin/diagnostics", headers=A)
        await x("/internal/admin/besttime/usage", "GET", f"{P}/internal/admin/besttime/usage", headers=A)
        await x("/internal/admin/besttime/reconcile", "POST", f"{P}/internal/admin/besttime/reconcile", headers=A,
                note="provider disabled")

        # --- destructive last
        await x("/me/export", "GET", f"{P}/me/export", headers=H)
        await x("/local-awareness/{report_id}", "DELETE", f"{P}/local-awareness/{rid}", headers=H)
        await x("/me/delete", "POST", f"{P}/me/delete", headers=newbie["headers"], json={"confirm": "DELETE"},
                note="user with reward order")
        await x("/me/delete", "POST", f"{P}/me/delete", headers=H, json={"confirm": "DELETE"},
                note="user with footprints, media, subscription")

        # ops endpoints (not in schema)
        await x("/healthz", "GET", "/healthz")
        await x("/readyz", "GET", "/readyz")
        ratelimit.reset_memory_store()
    set_play_client(None)
    OUT.write_text(json.dumps(CAP, indent=1, default=str))
    print("captured", len(CAP))
