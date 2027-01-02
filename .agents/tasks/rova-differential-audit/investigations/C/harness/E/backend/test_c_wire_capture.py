"""Investigation C (differential audit) wire capture. NOT an application test.

Records the exact bytes and headers a backend ref puts on the wire for representative GET operations when the
client sends the headers the 63bcb0e Android OkHttp stack sends (Accept: application/json, Accept-Encoding: gzip;
android_requests.json shows Accept-Encoding on 87 of 88 recorded requests). Used for Baseline B (perf-batch3 #15:
gzip level 1 above 1,024 bytes, weak ETag, Cache-Control, 304). The raw body is kept undecoded (base64) so the
Kotlin harness can replay it through the production OkHttp stack. Synthetic TEST fixtures; providers disabled.
Output: $AUDIT_TMP/E/<label>/wire_captures.json (no tokens).
"""

from __future__ import annotations

import base64
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import httpx

from app.core import ratelimit
from tests import factories as f
from tests.conftest import sign_in

OUT = Path(os.environ["AUDIT_TMP"]) / "E" / os.environ["AUDIT_LABEL"] / "wire_captures.json"
P = "/api/v1"
COLA = (15.0469, 73.9750)
KEEP = ("content-type", "content-encoding", "content-length", "etag", "cache-control", "vary", "x-rova-mode")


async def test_c_wire_capture(session):
    from app.main import app

    caps, errors = [], []
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        place = await f.place(session, "South Goa", *COLA,
                              boundary_wkt="MULTIPOLYGON(((73.8 14.9,74.2 14.9,74.2 15.3,73.8 15.3,73.8 14.9)))")
        hours = [{"day": d, "open": "00:00", "close": "23:59"} for d in range(7)]
        d1 = await f.destination(session, "Cola Beach", *COLA, photo=True, hours=hours, place_id=place)
        d2 = await f.destination(session, "Agonda Beach", 15.0433, 73.9863, place_id=place, photo=True)
        d3 = await f.destination(session, "Palolem Beach", 15.0100, 74.0230, place_id=place, photo=True)
        d4 = await f.destination(session, "Big Park", 15.05, 73.97, category="park")
        await f.raw(session, "update destinations set boundary=ST_Multi(ST_MakeEnvelope(73.969,15.049,73.971,15.051,"
                    "4326))::geography, boundary_type='mapped', boundary_confidence='high' where id=:d", d=d4)
        await f.raw(session, "insert into crowd_conditions (destination_id,status,level,basis,confidence,"
                    "estimated_visitors,as_of,valid_until) values (:d,'observed','moderate','authorized_source',"
                    "'high',420,now(),now()+interval '30 min')", d=d1)
        await f.raw(session, "insert into crowd_conditions (destination_id,status,level,basis,confidence,as_of,"
                    "valid_until) values (:d,'estimated','low','rova_contributor_sample','medium',now(),"
                    "now()+interval '15 min')", d=d2)
        await session.commit()
        u = await sign_in(c, "c-wire-user", name="Wire User")
        H = u["headers"]
        android = {"Accept": "application/json", "Accept-Encoding": "gzip", "User-Agent": "okhttp/5.5.1"}
        ll = {"lat": COLA[0], "lon": COLA[1]}
        cases = [
            ("GET /api/v1/destinations/{destination_id}", f"{P}/destinations/{d1}", {}, H, "signed in"),
            ("GET /api/v1/destinations/{destination_id}", f"{P}/destinations/{d1}", {}, None, "anonymous"),
            ("GET /api/v1/destinations/{destination_id}/boundary", f"{P}/destinations/{d4}/boundary", {}, None, "mapped"),
            ("GET /api/v1/explore", f"{P}/explore", ll, H, "lat/lon"),
            ("GET /api/v1/quiet-nearby", f"{P}/quiet-nearby", {"destination_id": str(d1)}, H, "by destination"),
            ("GET /api/v1/search", f"{P}/search", {"q": "beach", **ll}, None, ""),
            ("GET /api/v1/destinations", f"{P}/destinations", ll, None, ""),
            ("GET /api/v1/crowds/conditions", f"{P}/crowds/conditions", {"destination_id": [str(d1), str(d2)]}, H, ""),
            ("GET /api/v1/wishlist", f"{P}/wishlist", {}, H, "empty"),
            ("GET /api/v1/me", f"{P}/me", {}, H, ""),
        ]
        for op, url, params, auth, note in cases:
            try:
                req = c.build_request("GET", url, params=params, headers={**android, **(auth or {})})
                r = await c.send(req, stream=True)
                raw = b"".join([chunk async for chunk in r.aiter_raw()])
                await r.aclose()
                caps.append({"op": op, "note": note, "status": r.status_code,
                             "headers": {k: r.headers.get(k) for k in KEEP if r.headers.get(k) is not None},
                             "rawBodyBase64": base64.b64encode(raw).decode(), "rawBytes": len(raw)})
                etag = r.headers.get("etag")
                if etag and op.endswith("{destination_id}"):
                    req = c.build_request("GET", url, params=params,
                                          headers={**android, **(auth or {}), "If-None-Match": etag})
                    r2 = await c.send(req, stream=True)
                    raw2 = b"".join([chunk async for chunk in r2.aiter_raw()])
                    await r2.aclose()
                    caps.append({"op": op, "note": f"{note}; If-None-Match (the app never sends it)",
                                 "status": r2.status_code,
                                 "headers": {k: r2.headers.get(k) for k in KEEP if r2.headers.get(k) is not None},
                                 "rawBodyBase64": base64.b64encode(raw2).decode(), "rawBytes": len(raw2)})
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{op} {note}: {exc!r}")
            ratelimit.reset_memory_store()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"snapshotSha": os.environ["AUDIT_REF_SHA"], "label": os.environ["AUDIT_LABEL"],
                               "capturedAtUtc": datetime.now(UTC).isoformat(), "harnessErrors": errors,
                               "captures": caps}, indent=1))
    for x in caps:
        print(x["status"], x["op"], x["note"], x["headers"].get("content-encoding"), x["headers"].get("etag"),
              x["headers"].get("cache-control"), x["rawBytes"])
    print("errors", errors)
