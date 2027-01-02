"""Agent E (contract reconciliation) audit harness. NOT an application test.

Produces actual serialized responses of every app-facing /api/v1 operation from the audited backend (real routers,
Pydantic models and FastAPI serialization) against a disposable PostGIS database with synthetic TEST fixtures, plus
crowd-state variants and error responses. External providers stay disabled (audit_run.sh); BestTime data is a
synthetic cache row inserted into the disposable database, never fetched.

Output: $AUDIT_TMP/E/backend_captures.json (full bodies; token, signature and e-mail values redacted).
Run: bash TMP/tools/audit_run.sh E -- bash -c 'cp $AUDIT_TMP/harness/E/backend/test_agente_capture.py tests/ &&
     pytest -p no:cacheprovider -q -s tests/test_agente_capture.py'
"""

from __future__ import annotations

import io
import json
import os
import re
import traceback
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import jwt
from PIL import Image

from app.core import ratelimit
from app.core.config import get_settings
from app.domains.billing.google_play import set_play_client
from tests import factories as f
from tests.conftest import STORAGE, sign_in
from tests.test_billing_creators import FakePlay, sub_state

OUT = Path(os.environ["AUDIT_TMP"]) / "E" / os.environ["AUDIT_LABEL"] / "backend_captures.json"  # Investigation C: one file per ref
CAP: list[dict] = []
ERRORS: list[str] = []
SECRET_KEYS = {"access_token", "refresh_token", "id_token", "offline_proof", "billing_account_id", "email",
               "contact_email", "token", "purchase_token", "support_email", "travel_agency_email"}


def clean(v, key=""):
    if isinstance(v, dict):
        return {k: clean(x, k) for k, x in v.items()}
    if isinstance(v, list):
        return [clean(x, key) for x in v]
    if isinstance(v, str):
        if key in SECRET_KEYS:
            return "[REDACTED]"
        v = re.sub(r"(/maps/files/)[^\"?]+", r"\1REDACTED", v)
        v = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "redacted@example.invalid", v)
        v = re.sub(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9._-]+", "[REDACTED-JWT]", v)
        return v
    return v


class Cap:
    def __init__(self, c):
        self.c = c

    async def __call__(self, op: str, method: str, url: str, note: str = "", variant: str = "", **kw):
        try:
            r = await self.c.request(method, url, **kw)
        except Exception as exc:  # noqa: BLE001
            ERRORS.append(f"{op} {note}: {exc!r}")
            return None
        ct = r.headers.get("content-type", "")
        if "json" in ct and r.content:
            body = clean(r.json())
        elif r.content:
            body = f"<{ct or 'binary'} {len(r.content)} bytes>"
        else:
            body = None
        CAP.append({
            "op": op, "method": method, "note": note, "variant": variant or note, "status": r.status_code,
            "request": {"url": re.sub(r"(/maps/files/).+", r"\1REDACTED", url.split("?")[0]),
                        "params": clean(kw.get("params")), "json": clean(kw.get("json"))},
            "headers": {k: r.headers.get(k) for k in ("content-type", "cache-control", "etag", "x-rova-mode",
                                                       "retry-after", "www-authenticate", "x-request-id")
                        if r.headers.get(k)},
            "response": body,
        })
        return r


def expired_token(user_id: str) -> str:
    from app.core import security

    now = datetime.now(UTC)
    claims = {"sub": user_id, "sid": str(uuid.uuid4()), "iat": int((now - timedelta(hours=2)).timestamp()),
              "exp": int((now - timedelta(hours=1)).timestamp()), "aud": security.ACCESS_AUDIENCE,
              "iss": security.ACCESS_ISSUER, "jti": uuid.uuid4().hex}
    return jwt.encode(claims, get_settings().jwt_signing_key.get_secret_value(), algorithm="HS256")


def week(tz: str, closed_now: bool = False) -> dict:
    local_hour = datetime.now(UTC).astimezone(ZoneInfo(tz)).hour
    days = []
    for d in range(7):
        hours = [55] * 24
        if closed_now:
            hours = [30] * 24
            hours[local_hour] = None
        days.append({"day": d, "hours": hours, "busy_hours": [12, 13], "quiet_hours": [6, 7],
                     "opening": [{"opens": "06:00", "closes": "22:00"}], "open_24h": False})
    return {"days": days}


async def besttime_row(session, dest, venue_id, *, live=None, live_level=None, live_available=None,
                       live_valid_until=None, wk=None, state="matched"):
    now = datetime.now(UTC)
    await f.raw(session,
                "insert into besttime_venues (venue_id,name,timezone,forecast_status,week,week_fetched_at,live,"
                "live_available,live_level,live_fetched_at,live_valid_until) values (:v,'TEST venue','Asia/Kolkata',"
                ":fs,cast(:wk as jsonb),:wf,cast(:live as jsonb),:la,:ll,:lf,:lv)",
                v=venue_id, fs="ok" if wk else "unknown", wk=json.dumps(wk) if wk else None,
                wf=now - timedelta(days=1) if wk else None, live=json.dumps(live) if live else None,
                la=live_available, ll=live_level, lf=now - timedelta(minutes=5) if live else None,
                lv=live_valid_until)
    await f.raw(session,
                "insert into besttime_venue_mappings (destination_id,state,besttime_venue_id) values (:d,:st,:v)",
                d=dest, st=state, v=venue_id if state == "matched" else None)


async def test_capture(session):
    from app.main import app

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        x = Cap(c)
        P = "/api/v1"
        COLA = (15.0469, 73.9750)
        now = datetime.now(UTC)
        # ---------------- fixtures (synthetic, TEST-prefixed)
        place = await f.place(session, "South Goa", *COLA,
                              boundary_wkt="MULTIPOLYGON(((73.8 14.9,74.2 14.9,74.2 15.3,73.8 15.3,73.8 14.9)))")
        hours = [{"day": d, "open": "00:00", "close": "23:59"} for d in range(7)]
        d1 = await f.destination(session, "Cola Beach", *COLA, photo=True, hours=hours, place_id=place)
        d2 = await f.destination(session, "Agonda Beach", 15.0433, 73.9863, place_id=place, photo=True)
        d3 = await f.destination(session, "Gem Waterfall", 15.06, 73.99, category="waterfall", hidden_gem=True)
        d4 = await f.destination(session, "Big Park", 15.05, 73.97, category="park")
        d5 = await f.destination(session, "Stale Fort", 15.052, 73.981, category="fort", place_id=place)
        d6 = await f.destination(session, "Closed Temple", 15.049, 73.978, category="religious_site", place_id=place)
        d7 = await f.destination(session, "Typically Closed Market", 15.051, 73.976, category="heritage_site")
        d8 = await f.destination(session, "Unsupported Museum", 15.048, 73.972, category="museum")
        d9 = await f.destination(session, "No Data Viewpoint", 15.046, 73.974, category="viewpoint")
        await f.raw(session, "update destinations set boundary=ST_Multi(ST_MakeEnvelope(73.969,15.049,73.971,15.051,"
                    "4326))::geography, boundary_type='mapped', boundary_confidence='high', locality='Cola', "
                    "admin_region='Goa' where id=:d", d=d4)
        # crowd states: observed with a real count (d1), ROVA contributor estimate (d2), expired row (d5)
        await f.raw(session, "insert into crowd_conditions (destination_id,status,level,basis,confidence,"
                    "estimated_visitors,as_of,valid_until) values (:d,'observed','moderate','authorized_source',"
                    "'high',420,now(),now()+interval '30 min')", d=d1)
        await f.raw(session, "insert into crowd_conditions (destination_id,status,level,basis,confidence,as_of,"
                    "valid_until) values (:d,'estimated','low','rova_contributor_sample','medium',now(),"
                    "now()+interval '15 min')", d=d2)
        await f.raw(session, "insert into crowd_conditions (destination_id,status,level,basis,confidence,as_of,"
                    "valid_until) values (:d,'observed','low','authorized_source','high',now()-interval '3 hour',"
                    "now()-interval '2 hour')", d=d5)
        # BestTime cache rows (synthetic; the provider is disabled and never called)
        hs = now.replace(minute=0, second=0, microsecond=0)
        await besttime_row(session, d3, "TEST-bt-live", live={"hour_start": hs.isoformat(), "live_busyness": 64},
                           live_available=True, live_level="moderate", live_valid_until=now + timedelta(minutes=40),
                           wk=week("Asia/Kolkata"))
        await besttime_row(session, d4, "TEST-bt-typical", wk=week("Asia/Kolkata"))
        await besttime_row(session, d6, "TEST-bt-closed", live={"reason": "closed"}, live_available=False,
                           live_valid_until=now + timedelta(minutes=40), wk=week("Asia/Kolkata"))
        await besttime_row(session, d7, "TEST-bt-tclosed", wk=week("Asia/Kolkata", closed_now=True))
        await besttime_row(session, d8, "TEST-bt-unsupported", state="unsupported")
        await session.commit()
        ids = {"d1": str(d1), "d2": str(d2), "d3": str(d3), "d4": str(d4), "d5": str(d5), "d6": str(d6),
               "d7": str(d7), "d8": str(d8), "d9": str(d9), "place": str(place)}

        # ---------------- environment / auth
        await x("GET /api/v1/environment", "GET", f"{P}/environment")
        await x("POST /api/v1/auth/demo", "POST", f"{P}/auth/demo", json={"account": "traveller"}, note="live mode")
        u = await sign_in(c, "cape-user")
        other = await sign_in(c, "cape-other", name="Other")
        admin = await sign_in(c, "cape-admin", name="Admin")
        await f.make_role(session, admin["user"]["id"])
        H, O, A = u["headers"], other["headers"], admin["headers"]
        from tests.conftest import google_token

        r = await x("POST /api/v1/auth/google", "POST", f"{P}/auth/google",
                    json={"id_token": google_token("cape-new"), "device_label": "TEST device"})
        await x("POST /api/v1/auth/refresh", "POST", f"{P}/auth/refresh", json={"refresh_token": r.json()["refresh_token"]})
        await x("POST /api/v1/auth/refresh", "POST", f"{P}/auth/refresh", json={"refresh_token": r.json()["refresh_token"]},
                note="reused refresh token", variant="error")
        await x("POST /api/v1/auth/logout", "POST", f"{P}/auth/logout",
                headers={"Authorization": f"Bearer {r.json()['access_token']}"})
        await x("POST /api/v1/auth/google", "POST", f"{P}/auth/google", json={"id_token": "x" * 30},
                note="invalid id token", variant="error")
        await x("POST /api/v1/auth/google", "POST", f"{P}/auth/google", json={}, note="missing body field",
                variant="error")

        # ---------------- me
        await x("GET /api/v1/me", "GET", f"{P}/me", headers=H)
        await x("GET /api/v1/me", "GET", f"{P}/me", note="no token", variant="error")
        await x("GET /api/v1/me", "GET", f"{P}/me", headers={"Authorization": f"Bearer {expired_token(u['user']['id'])}"},
                note="expired access token", variant="error")
        await x("GET /api/v1/me", "GET", f"{P}/me", headers={"Authorization": "Bearer not-a-jwt"},
                note="invalid access token", variant="error")
        await x("PATCH /api/v1/me", "PATCH", f"{P}/me", headers=H, json={"onboarding_completed": True})
        await x("GET /api/v1/me/preferences", "GET", f"{P}/me/preferences", headers=H)
        await x("PATCH /api/v1/me/preferences", "PATCH", f"{P}/me/preferences", headers=H,
                json={"travel_theme": "beach", "appearance": "dark"})
        await x("PATCH /api/v1/me/preferences", "PATCH", f"{P}/me/preferences", headers=H,
                json={"travel_theme": None}, note="explicit null clears")
        await x("PATCH /api/v1/me/preferences", "PATCH", f"{P}/me/preferences", headers=H,
                json={"appearance": "neon"}, note="unknown enum value", variant="error")
        for purpose in ("community_sharing", "crowd_alerts", "push_notifications"):
            await x("PUT /api/v1/me/consents/{purpose}", "PUT", f"{P}/me/consents/{purpose}", headers=H,
                    json={"granted": True, "policy_version": "pending-b13"}, note=f"{purpose} with app's version")
        await x("PUT /api/v1/me/consents/{purpose}", "PUT", f"{P}/me/consents/community_sharing", headers=O,
                json={"granted": True, "policy_version": "test-1"})
        await x("GET /api/v1/me/location-authorization", "GET", f"{P}/me/location-authorization", headers=H)
        await x("PUT /api/v1/me/location-authorization", "PUT", f"{P}/me/location-authorization", headers=H,
                json={"granted": True, "disclosure_version": "test-location-v1", "age_18_or_over": True})
        await x("PUT /api/v1/me/location-authorization", "PUT", f"{P}/me/location-authorization", headers=O,
                json={"granted": True, "disclosure_version": "old-v0"}, note="outdated disclosure", variant="error")

        # ---------------- discovery
        ll = {"lat": COLA[0], "lon": COLA[1]}
        await x("GET /api/v1/explore", "GET", f"{P}/explore", params=ll, headers=H)
        await x("GET /api/v1/explore", "GET", f"{P}/explore", params={"place_id": str(place)}, note="place_id")
        await x("GET /api/v1/explore", "GET", f"{P}/explore", note="no location")
        await x("GET /api/v1/explore", "GET", f"{P}/explore", params={"lat": 0, "lon": 0}, note="no coverage")
        await x("GET /api/v1/explore", "GET", f"{P}/explore", params={"lat": 95, "lon": 0}, note="lat out of range",
                variant="error")
        await x("GET /api/v1/explore/hidden-gems", "GET", f"{P}/explore/hidden-gems", params=ll, headers=H,
                note="free user", variant="error")
        await x("GET /api/v1/destinations", "GET", f"{P}/destinations", params={**ll, "limit": 3})
        r = await c.get(f"{P}/destinations", params={**ll, "limit": 3})
        nc = r.json().get("next_cursor")
        if nc:
            await x("GET /api/v1/destinations", "GET", f"{P}/destinations", params={**ll, "limit": 3, "cursor": nc},
                    note="page 2")
        await x("GET /api/v1/destinations", "GET", f"{P}/destinations", params={"bbox": "73.9,15.0,74.1,15.1"},
                note="bbox")
        await x("GET /api/v1/destinations", "GET", f"{P}/destinations", params={**ll, "category": ["beach", "park"]},
                note="repeated category")
        await x("GET /api/v1/destinations", "GET", f"{P}/destinations", params={**ll, "category": "nope"},
                note="unknown category")
        await x("GET /api/v1/destinations", "GET", f"{P}/destinations", note="missing location", variant="error")
        await x("GET /api/v1/destinations", "GET", f"{P}/destinations", params={**ll, "cursor": "!!bad"},
                note="malformed cursor", variant="error")
        await x("GET /api/v1/destinations", "GET", f"{P}/destinations", params={"bbox": "74.1,15.0,73.9,15.1"},
                note="inverted bbox", variant="error")
        for k in ("d1", "d2", "d3", "d4", "d9"):
            await x("GET /api/v1/destinations/{destination_id}", "GET", f"{P}/destinations/{ids[k]}", headers=H,
                    note=f"{k}")
        await x("GET /api/v1/destinations/{destination_id}", "GET", f"{P}/destinations/{d1}", note="anonymous")
        await x("GET /api/v1/destinations/{destination_id}", "GET", f"{P}/destinations/{uuid.uuid4()}",
                note="not found", variant="error")
        await x("GET /api/v1/destinations/{destination_id}", "GET", f"{P}/destinations/not-a-uuid",
                note="malformed id", variant="error")
        await x("GET /api/v1/destinations/{destination_id}/boundary", "GET", f"{P}/destinations/{d4}/boundary")
        await x("GET /api/v1/destinations/{destination_id}/boundary", "GET", f"{P}/destinations/{d1}/boundary",
                note="no boundary")
        await x("GET /api/v1/search", "GET", f"{P}/search", params={"q": "goa"})
        await x("GET /api/v1/search", "GET", f"{P}/search", params={"q": "cola", **ll, "type": "destination"})
        await x("GET /api/v1/search", "GET", f"{P}/search", params={"q": "zzzzqq"}, note="no results")
        await x("GET /api/v1/search", "GET", f"{P}/search", params={"q": "c"}, note="too short", variant="error")
        lat_c, lon_c = int((15.05 + 90) * 10), int((73.97 + 180) * 10)
        cell = f"g1:{lat_c}:{lon_c}"
        r = await x("GET /api/v1/geofences", "GET", f"{P}/geofences", params={"cell": cell})
        etag = r.headers.get("etag") if r is not None else None
        if etag:
            await x("GET /api/v1/geofences", "GET", f"{P}/geofences", params={"cell": cell},
                    headers={"if-none-match": etag}, note="if-none-match 304")

        # ---------------- crowds (every state)
        all_ids = [ids[k] for k in ("d1", "d2", "d3", "d4", "d5", "d6", "d7", "d8", "d9")]
        await x("GET /api/v1/crowds/conditions", "GET", f"{P}/crowds/conditions", params={"destination_id": all_ids},
                note="all crowd states")
        await x("GET /api/v1/crowds/conditions", "GET", f"{P}/crowds/conditions", params={"bbox": "73.9,15.0,74.1,15.1"},
                note="bbox")
        await x("GET /api/v1/crowds/conditions", "GET", f"{P}/crowds/conditions",
                params={"destination_id": str(uuid.uuid4())}, note="unknown destination id")
        await x("GET /api/v1/crowds/conditions", "GET", f"{P}/crowds/conditions",
                params={"destination_id": [ids["d1"], ids["d2"]], "fetch": "demand"}, note="demand with two ids",
                variant="error")
        await x("GET /api/v1/crowds/conditions", "GET", f"{P}/crowds/conditions",
                params={"destination_id": ids["d9"], "fetch": "demand"}, note="demand, provider disabled")
        await x("GET /api/v1/crowds/conditions", "GET", f"{P}/crowds/conditions", note="no ids", variant="error")
        await x("GET /api/v1/crowds/typical-week", "GET", f"{P}/crowds/typical-week", params={"destination_id": ids["d4"]})
        await x("GET /api/v1/crowds/typical-week", "GET", f"{P}/crowds/typical-week", params={"destination_id": ids["d9"]},
                note="unavailable")
        await x("GET /api/v1/crowds/heatmap", "GET", f"{P}/crowds/heatmap", params={"bbox": "73.9,15.0,74.1,15.1"})
        await x("GET /api/v1/crowds/predictions", "GET", f"{P}/crowds/predictions", params={"destination_id": ids["d1"]},
                headers=H, note="free user", variant="error")
        await x("GET /api/v1/crowds/presence", "GET", f"{P}/crowds/presence", params={"destination_id": ids["d4"]})
        cellj = (await c.get(f"{P}/geofences", params={"cell": cell})).json()
        version = next((v["boundary_version"] for v in cellj.get("venues", []) if v["venue_id"] == ids["d4"]), "0" * 16)
        window = datetime.fromtimestamp(int(now.timestamp()) // 300 * 300, UTC).isoformat()
        await x("POST /api/v1/crowds/presence", "POST", f"{P}/crowds/presence", headers=H,
                json={"venue_id": ids["d4"], "event_id": str(uuid.uuid4()), "boundary_version": version,
                      "event_type": "confirmed_presence", "observation_window": window, "accuracy_band": "high"})
        await x("POST /api/v1/crowds/presence", "POST", f"{P}/crowds/presence", headers=H,
                json={"venue_id": ids["d4"], "event_id": str(uuid.uuid4()), "boundary_version": version,
                      "event_type": "confirmed_presence", "observation_window": window, "accuracy_band": "high",
                      "lat": 1.0}, note="unknown field rejected", variant="error")
        await x("GET /api/v1/quiet-nearby", "GET", f"{P}/quiet-nearby", params={"destination_id": ids["d1"]}, headers=H)
        await x("GET /api/v1/quiet-nearby", "GET", f"{P}/quiet-nearby", params=ll, note="lat/lon")
        await x("GET /api/v1/quiet-nearby", "GET", f"{P}/quiet-nearby", params={"lat": 0, "lon": 0}, note="no candidates")
        r = await x("POST /api/v1/crowd-alerts", "POST", f"{P}/crowd-alerts", headers=H,
                    json={"destination_id": ids["d1"], "trigger_level": "low"})
        await x("POST /api/v1/crowd-alerts", "POST", f"{P}/crowd-alerts", headers=H,
                json={"destination_id": ids["d1"], "trigger_level": "moderate"}, note="moderate trigger", variant="error")
        await x("GET /api/v1/crowd-alerts", "GET", f"{P}/crowd-alerts", headers=H)
        if r is not None and r.status_code < 300:
            await x("DELETE /api/v1/crowd-alerts/{alert_id}", "DELETE", f"{P}/crowd-alerts/{r.json()['id']}", headers=H)

        # ---------------- media / local awareness
        buf = io.BytesIO()
        Image.new("RGB", (100, 100), (10, 20, 30)).save(buf, "PNG")
        r = await x("POST /api/v1/media", "POST", f"{P}/media", headers=H, data={"purpose": "footprint"},
                    files={"file": ("a.png", buf.getvalue(), "image/png")})
        assert "id" in r.json(), r.text
        media_id = r.json()["id"]
        await x("POST /api/v1/media", "POST", f"{P}/media", headers=H, data={"purpose": "footprint"},
                files={"file": ("a.txt", b"not an image at all", "text/plain")}, note="not an image", variant="error")
        r2 = await c.post(f"{P}/media", headers=H, data={"purpose": "local_awareness"},
                          files={"file": ("b.png", buf.getvalue(), "image/png")})
        await x("GET /api/v1/media/{media_id}", "GET", f"{P}/media/{media_id}", headers=H, note="owner, pending")
        await x("GET /api/v1/media/{media_id}", "GET", f"{P}/media/{media_id}", note="anonymous, pending",
                variant="error")
        la_body = {"category": "food", "title": "TEST tip", "body": "TEST body", "location_label": "Cola",
                   "lat": COLA[0], "lon": COLA[1], "current_lat": COLA[0], "current_lon": COLA[1],
                   "current_accuracy_m": 20, "destination_id": ids["d1"], "sticker_id": "coffee",
                   "photo_upload_id": r2.json()["id"]}
        r = await x("POST /api/v1/local-awareness", "POST", f"{P}/local-awareness", headers=H, json=la_body)
        rid = r.json()["id"]
        await x("GET /api/v1/local-awareness", "GET", f"{P}/local-awareness", params={"place_id": str(place)}, headers=O)
        await x("GET /api/v1/local-awareness", "GET", f"{P}/local-awareness", params=ll, note="anonymous lat/lon")
        await x("GET /api/v1/local-awareness", "GET", f"{P}/local-awareness", params={"lat": 0, "lon": 0}, note="empty")
        await x("PUT /api/v1/local-awareness/{report_id}/vote", "PUT", f"{P}/local-awareness/{rid}/vote", headers=O,
                json={"value": 1})
        await x("PUT /api/v1/local-awareness/{report_id}/vote", "PUT", f"{P}/local-awareness/{rid}/vote", headers=O,
                json={"value": 2}, note="invalid vote", variant="error")
        await x("DELETE /api/v1/local-awareness/{report_id}/vote", "DELETE", f"{P}/local-awareness/{rid}/vote", headers=O)
        await x("POST /api/v1/local-awareness/{report_id}/flags", "POST", f"{P}/local-awareness/{rid}/flags", headers=O,
                json={"reason": "spam"})

        # ---------------- wishlist / footprints
        await x("PUT /api/v1/wishlist/{destination_id}", "PUT", f"{P}/wishlist/{d1}", headers=H)
        await c.put(f"{P}/wishlist/{d2}", headers=H)
        await x("GET /api/v1/wishlist", "GET", f"{P}/wishlist", headers=H)
        await x("DELETE /api/v1/wishlist/{destination_id}", "DELETE", f"{P}/wishlist/{d1}", headers=H)
        await x("GET /api/v1/wishlist", "GET", f"{P}/wishlist", params={"since": "2020-01-01T00:00:00Z"}, headers=H,
                note="since sync with tombstone")
        fix = {"destination_id": ids["d1"], "current_lat": COLA[0], "current_lon": COLA[1], "accuracy_m": 10,
               "observed_at": now.isoformat(), "experience_tags": ["peaceful"], "review": "TEST",
               "share_with_community": True, "photo_upload_id": media_id, "sticker_id": "beach"}
        r = await x("POST /api/v1/footprints", "POST", f"{P}/footprints", headers=H, json=fix)
        fid = r.json().get("id")
        await x("POST /api/v1/footprints", "POST", f"{P}/footprints", headers=H,
                json={**fix, "current_lat": 15.2, "current_lon": 74.2, "photo_upload_id": None},
                note="outside geofence", variant="error")
        await x("GET /api/v1/footprints", "GET", f"{P}/footprints", headers=H)
        await x("PATCH /api/v1/footprints/{footprint_id}", "PATCH", f"{P}/footprints/{fid}", headers=H,
                json={"review": "edited"})
        await x("GET /api/v1/footprints/community", "GET", f"{P}/footprints/community", params=ll, headers=O)
        await x("GET /api/v1/footprints/community", "GET", f"{P}/footprints/community", params={"lat": 0, "lon": 0},
                note="empty")
        await x("GET /api/v1/footprints/community/summary", "GET", f"{P}/footprints/community/summary",
                params={"destination_id": ids["d1"]})
        await x("PUT /api/v1/footprints/{footprint_id}/reactions/{kind}", "PUT",
                f"{P}/footprints/{fid}/reactions/helpful", headers=O)
        await x("DELETE /api/v1/footprints/{footprint_id}/reactions/{kind}", "DELETE",
                f"{P}/footprints/{fid}/reactions/helpful", headers=O)
        await x("POST /api/v1/footprints/{footprint_id}/flags", "POST", f"{P}/footprints/{fid}/flags", headers=O,
                json={"reason": "other"})
        r2 = await c.post(f"{P}/footprints", headers=H, json={**fix, "photo_upload_id": None})
        if r2.status_code < 300:
            await x("DELETE /api/v1/footprints/{footprint_id}", "DELETE", f"{P}/footprints/{r2.json()['id']}", headers=H)

        # ---------------- notifications
        await f.raw(session, "insert into notifications (id,user_id,type,title,body,data,deep_link,dedupe_key) "
                    "values (gen_random_uuid(),:u,'crowd_alert','T','B','{}'::jsonb,'rova://notifications','c1')",
                    u=uuid.UUID(u["user"]["id"]))
        await session.commit()
        r = await x("GET /api/v1/notifications", "GET", f"{P}/notifications", headers=H)
        nid = r.json()["items"][0]["id"]
        await x("POST /api/v1/notifications/{notification_id}/read", "POST", f"{P}/notifications/{nid}/read", headers=H)
        await x("POST /api/v1/notifications/read-all", "POST", f"{P}/notifications/read-all", headers=H)
        await x("GET /api/v1/notifications/preferences", "GET", f"{P}/notifications/preferences", headers=H)
        await x("PATCH /api/v1/notifications/preferences", "PATCH", f"{P}/notifications/preferences", headers=H,
                json={"quiet_hours_start": "22:00", "quiet_hours_end": "07:00", "timezone": "Asia/Kolkata"})
        await x("PUT /api/v1/devices/push-token", "PUT", f"{P}/devices/push-token", headers=H,
                json={"token": "t" * 40, "platform": "android"})
        await x("DELETE /api/v1/devices/push-token", "DELETE", f"{P}/devices/push-token", headers=H,
                json={"token": "t" * 40})

        # ---------------- support
        await x("GET /api/v1/support/contact", "GET", f"{P}/support/contact")
        await x("POST /api/v1/support", "POST", f"{P}/support", headers=H,
                json={"category": "account", "subject": "TEST subject", "message": "TEST message body"})

        # ---------------- billing
        await x("GET /api/v1/plans", "GET", f"{P}/plans", params={"market": "IN"}, headers=H)
        await x("GET /api/v1/plans", "GET", f"{P}/plans", note="no market")
        await x("GET /api/v1/entitlements/keys", "GET", f"{P}/entitlements/keys")
        await x("GET /api/v1/entitlements", "GET", f"{P}/entitlements", headers=H, note="free")
        await x("POST /api/v1/billing/verify", "POST", f"{P}/billing/verify", headers=H,
                json={"provider": "google_play", "kind": "subscription", "product_id": "rova_plus_monthly",
                      "purchase_token": "tok-" + "1" * 20}, note="play client not set", variant="error")
        play = FakePlay()
        set_play_client(play)
        await c.post(f"{P}/internal/admin/billing/plan-products", headers=A,
                     json={"plan_code": "plus_monthly_in", "provider": "google_play", "product_id": "rova_plus_monthly"})
        tok = "tok-" + "9" * 20
        play.subs[tok] = sub_state(u["user"]["id"])
        await x("POST /api/v1/billing/verify", "POST", f"{P}/billing/verify", headers=H,
                json={"provider": "google_play", "kind": "subscription", "product_id": "rova_plus_monthly",
                      "purchase_token": tok})
        await x("GET /api/v1/entitlements", "GET", f"{P}/entitlements", headers=H, note="plus")
        await x("GET /api/v1/explore/hidden-gems", "GET", f"{P}/explore/hidden-gems", params=ll, headers=H, note="plus")
        await x("GET /api/v1/crowds/predictions", "GET", f"{P}/crowds/predictions", params={"destination_id": ids["d1"]},
                headers=H, note="plus")
        set_play_client(None)

        # ---------------- creators / rewards
        await x("GET /api/v1/creators/me", "GET", f"{P}/creators/me", headers=O)
        app_body = {"full_name": "Other Person", "contact_email": "o@example.com", "instagram_handle": "@other",
                    "audience_range": "under_1k", "accepted_terms_version": "v1"}
        await x("POST /api/v1/creators/applications", "POST", f"{P}/creators/applications", headers=O, json=app_body,
                note="terms unpublished", variant="error")
        await c.patch(f"{P}/internal/admin/creators/programme", headers=A,
                      json={"terms_version": "v1", "terms_url": "https://example.test/terms"})
        r = await x("POST /api/v1/creators/applications", "POST", f"{P}/creators/applications", headers=O, json=app_body)
        aid = r.json()["id"]
        await x("POST /api/v1/creators/applications", "POST", f"{P}/creators/applications", headers=O, json=app_body,
                note="duplicate application", variant="error")
        await x("GET /api/v1/creators/applications", "GET", f"{P}/creators/applications", headers=O)
        await c.post(f"{P}/internal/admin/creators/applications/{aid}/approve", headers=A, json={"note": "ok"})
        code = (await c.get(f"{P}/creators/me", headers=O)).json()["creator"]["referral_code"]
        await x("GET /api/v1/creators/me", "GET", f"{P}/creators/me", headers=O, note="approved creator")
        newbie = await sign_in(c, "cape-newbie")
        await x("POST /api/v1/creators/referrals", "POST", f"{P}/creators/referrals", headers=newbie["headers"],
                json={"code": code})
        await x("POST /api/v1/creators/referrals", "POST", f"{P}/creators/referrals", headers=newbie["headers"],
                json={"code": "NOPE0000"}, note="unknown code", variant="error")
        await x("GET /api/v1/creators/referrals", "GET", f"{P}/creators/referrals", headers=O)
        await x("GET /api/v1/creators/rewards", "GET", f"{P}/creators/rewards", headers=O)
        await f.raw(session, "insert into points_ledger (user_id,delta,reason,source_type,source_id,idempotency_key)"
                    " values (:u,2000,'adjustment','test','x','cape-pts')", u=uuid.UUID(newbie["user"]["id"]))
        await session.commit()
        r = await x("GET /api/v1/creators/rewards/catalogue", "GET", f"{P}/creators/rewards/catalogue",
                    headers=newbie["headers"])
        item = next(i for i in r.json()["items"] if i["code"] == "plus")
        await x("POST /api/v1/creators/rewards/orders", "POST", f"{P}/creators/rewards/orders",
                headers={**newbie["headers"], "Idempotency-Key": str(uuid.uuid4())},
                json={"code": "plus", "price": item["price"], "conditions": item["conditions"]})
        t3 = await sign_in(c, "cape-t3", name="T3")
        r = await c.post(f"{P}/creators/applications", headers=t3["headers"], json=app_body)
        if r.status_code < 300:
            await x("POST /api/v1/creators/applications/{application_id}/withdraw", "POST",
                    f"{P}/creators/applications/{r.json()['id']}/withdraw", headers=t3["headers"])

        # ---------------- maps
        await c.post(f"{P}/internal/admin/data-sources", headers=A,
                     json={"key": "test-maps", "name": "TEST maps", "kind": "maps", "license_name": "TEST",
                           "attribution_text": "TEST"})
        r = await c.post(f"{P}/internal/admin/maps/regions", headers=A,
                         json={"slug": "test-goa", "name": "TEST Goa", "kind": "state", "country_code": "IN",
                               "bounds": [73.6, 14.8, 74.4, 15.8], "boundary_quality": "bbox_only"})
        region_id = r.json()["id"]
        (STORAGE / "maps").mkdir(parents=True, exist_ok=True)
        (STORAGE / "maps" / "te.pmtiles").write_bytes(b"PMTiles-test" * 100)
        r = await c.post(f"{P}/internal/admin/maps/packages", headers=A,
                         json={"region_id": region_id, "kind": "basemap_2d", "version": 1, "tile_type": "mvt",
                               "min_zoom": 0, "max_zoom": 14, "data_source_key": "test-maps",
                               "assets": [{"role": "tiles", "storage_key": "maps/te.pmtiles",
                                           "content_type": "application/octet-stream"}]})
        await c.post(f"{P}/internal/admin/maps/packages/{r.json()['id']}/publish", headers=A)
        await x("GET /api/v1/maps/regions", "GET", f"{P}/maps/regions", params={"q": "goa"})
        await x("GET /api/v1/maps/regions/{region_id}", "GET", f"{P}/maps/regions/{region_id}")
        await x("GET /api/v1/maps/regions/{region_id}/manifest", "GET", f"{P}/maps/regions/{region_id}/manifest", headers=H)
        full = (await c.get(f"{P}/maps/regions/{region_id}/manifest", headers=H)).json()
        if full.get("assets"):
            await x("GET /api/v1/maps/files/{token}", "GET", full["assets"][0]["url"].replace("http://test", ""),
                    headers={"Range": "bytes=0-9"}, note="range request")
        await x("GET /api/v1/maps/terrain/manifest", "GET", f"{P}/maps/terrain/manifest", params={"region_id": region_id},
                headers=H)

        # ---------------- generic error shapes
        await x("GET /api/v1/explore", "DELETE", f"{P}/explore", note="method not allowed", variant="error")
        await x("GET /api/v1/nope", "GET", f"{P}/nope", note="unknown route", variant="error")
        s = get_settings()
        old = s.geofence_cell_rate_per_hour
        try:
            s.geofence_cell_rate_per_hour = 1
            ratelimit.reset_memory_store()
            await c.get(f"{P}/geofences", params={"cell": cell})
            await x("GET /api/v1/geofences", "GET", f"{P}/geofences", params={"cell": cell}, note="rate limited",
                    variant="error")
        finally:
            s.geofence_cell_rate_per_hour = old
            ratelimit.reset_memory_store()

        # ---------------- account (destructive last)
        await x("GET /api/v1/me/export", "GET", f"{P}/me/export", headers=H)
        await x("DELETE /api/v1/local-awareness/{report_id}", "DELETE", f"{P}/local-awareness/{rid}", headers=H)
        await x("POST /api/v1/me/delete", "POST", f"{P}/me/delete", headers=H, json={"confirm": "nope"},
                note="wrong confirmation", variant="error")
        await x("POST /api/v1/me/delete", "POST", f"{P}/me/delete", headers=H, json={"confirm": "DELETE"})
        ratelimit.reset_memory_store()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"agent": "E", "snapshotSha": os.environ["AUDIT_REF_SHA"], "label": os.environ["AUDIT_LABEL"],
                               "capturedAtUtc": now.isoformat(), "fixtureIds": ids, "harnessErrors": ERRORS,
                               "captures": CAP}, indent=1, default=str))
    print("captured", len(CAP), "errors", len(ERRORS))
    for e in ERRORS:
        print("ERR", e)
