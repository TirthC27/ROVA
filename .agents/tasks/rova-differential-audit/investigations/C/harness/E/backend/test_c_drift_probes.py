"""Investigation C (differential audit) probe harness. NOT an application test.

Runs targeted contract probes against one backend ref (main 63bcb0e, PR #11/#13/#14/#15) with synthetic TEST
fixtures in a disposable PostGIS database. External providers stay disabled (harness/audit_run.sh). Every request is
the shape the 63bcb0e Android client sends unless the probe says otherwise.

  P-CG   consent_generation drift (0.12.0): presence events without consent_generation (as the 63bcb0e app sends
         them) from an account that never withdrew and from one that withdrew and granted again; plus an event that
         carries the field (as the PR #11 Android client would send it).
  P-1001 GET /footprints and GET /wishlist after a visited / saved destination is deactivated.
  P-1013 well-formed base64 JSON cursors with wrong keys: status and the X-ROVA-Mode / X-Request-Id headers.
  P-1014 POST /local-awareness with an unknown destination_id; admin PATCH {is_hidden_gem: null}; grant for an
         unknown user_id.
  P-1012 search pagination: 5 independent datasets of 5 matching destinations, limit 2, caller at the first one.
  P-528  search query of 80 and 81 characters.
  P-1019 the same refresh token sent twice, then the newest access token.
Output: $AUDIT_TMP/E/<label>/drift_probes.json (tokens never written).
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx

from app.core import ratelimit
from app.core.schemas import encode_cursor
from tests import factories as f
from tests.conftest import sign_in

OUT = Path(os.environ["AUDIT_TMP"]) / "E" / os.environ["AUDIT_LABEL"] / "drift_probes.json"
P = "/api/v1"
COLA = (15.0469, 73.9750)


def brief(r: httpx.Response) -> dict:
    try:
        b = r.json() if "json" in r.headers.get("content-type", "") else None
    except ValueError:
        b = None
    out = {"status": r.status_code, "x_rova_mode": r.headers.get("x-rova-mode"),
           "x_request_id_present": bool(r.headers.get("x-request-id"))}
    if isinstance(b, dict):
        out["code"] = b.get("code")
        for k in ("status", "consent_generation", "next_cursor"):
            if k in b:
                out[k] = b[k] if k != "next_cursor" else bool(b[k])
        if "items" in b:
            out["items"] = len(b["items"])
        if b.get("field_errors"):
            out["field_errors"] = [(e.get("field"), e.get("code")) for e in b["field_errors"]]
    return out


async def test_c_drift_probes(session):
    from app.main import app

    res: dict = {"snapshotSha": os.environ["AUDIT_REF_SHA"], "label": os.environ["AUDIT_LABEL"],
                 "ranAtUtc": datetime.now(UTC).isoformat(), "probes": {}, "harnessErrors": []}
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        place = await f.place(session, "South Goa", *COLA,
                              boundary_wkt="MULTIPOLYGON(((73.8 14.9,74.2 14.9,74.2 15.3,73.8 15.3,73.8 14.9)))")
        d1 = await f.destination(session, "Cola Beach", *COLA, photo=True, place_id=place)
        d2 = await f.destination(session, "Agonda Beach", 15.0433, 73.9863, place_id=place)
        d4 = await f.destination(session, "Big Park", 15.05, 73.97, category="park")
        await f.raw(session, "update destinations set boundary=ST_Multi(ST_MakeEnvelope(73.969,15.049,73.971,15.051,"
                    "4326))::geography, boundary_type='mapped', boundary_confidence='high' where id=:d", d=d4)
        await session.commit()
        a = await sign_in(c, "c-probe-a", name="Probe A")
        w = await sign_in(c, "c-probe-w", name="Probe W")
        admin = await sign_in(c, "c-probe-admin", name="Admin")
        await f.make_role(session, admin["user"]["id"])
        A, W, ADM = a["headers"], w["headers"], admin["headers"]
        ratelimit.reset_memory_store()

        # ---------------- P-CG consent generation
        try:
            grant = {"granted": True, "disclosure_version": "test-location-v1", "age_18_or_over": True}
            pr: dict = {}
            pr["grant_A"] = brief(await c.put(f"{P}/me/location-authorization", headers=A, json=grant))
            pr["grant_W"] = brief(await c.put(f"{P}/me/location-authorization", headers=W, json=grant))
            pr["withdraw_W"] = brief(await c.put(f"{P}/me/location-authorization", headers=W,
                                                 json={"granted": False, "disclosure_version": "test-location-v1"}))
            pr["regrant_W"] = brief(await c.put(f"{P}/me/location-authorization", headers=W, json=grant))
            pr["auth_after_regrant_W"] = brief(await c.get(f"{P}/me/location-authorization", headers=W))
            lat_c, lon_c = int((15.05 + 90) * 10), int((73.97 + 180) * 10)
            cellj = (await c.get(f"{P}/geofences", params={"cell": f"g1:{lat_c}:{lon_c}"})).json()
            version = next((v["boundary_version"] for v in cellj.get("venues", []) if v["venue_id"] == str(d4)), "0" * 16)
            window = datetime.fromtimestamp(int(datetime.now(UTC).timestamp()) // 300 * 300, UTC).isoformat()

            def ev(**extra):
                return {"venue_id": str(d4), "event_id": str(uuid.uuid4()), "boundary_version": version,
                        "event_type": "confirmed_presence", "observation_window": window, "accuracy_band": "high",
                        **extra}

            pr["event_A_without_field"] = brief(await c.post(f"{P}/crowds/presence", headers=A, json=ev()))
            pr["event_W_without_field_after_regrant"] = brief(await c.post(f"{P}/crowds/presence", headers=W, json=ev()))
            gen = pr["auth_after_regrant_W"].get("consent_generation", 1)
            pr["event_W_with_current_generation"] = brief(
                await c.post(f"{P}/crowds/presence", headers=W, json=ev(consent_generation=gen)))
            pr["presence_count_d4"] = brief(await c.get(f"{P}/crowds/presence", params={"destination_id": str(d4)}))
            res["probes"]["P-CG"] = pr
        except Exception as exc:  # noqa: BLE001
            res["harnessErrors"].append(f"P-CG: {exc!r}")
        ratelimit.reset_memory_store()

        # ---------------- P-1001 deactivated destination
        try:
            pr = {}
            for purpose in ("community_sharing",):
                await c.put(f"{P}/me/consents/{purpose}", headers=A, json={"granted": True, "policy_version": "test-1"})
            fp = await c.post(f"{P}/footprints", headers=A, json={
                "destination_id": str(d2), "current_lat": 15.0433, "current_lon": 73.9863, "accuracy_m": 10,
                "observed_at": datetime.now(UTC).isoformat(), "experience_tags": ["peaceful"], "review": "TEST"})
            pr["create_footprint"] = brief(fp)
            pr["wishlist_put"] = brief(await c.put(f"{P}/wishlist/{d2}", headers=A))
            pr["footprints_before"] = brief(await c.get(f"{P}/footprints", headers=A))
            pr["wishlist_before"] = brief(await c.get(f"{P}/wishlist", headers=A))
            pr["deactivate"] = brief(await c.patch(f"{P}/internal/admin/destinations/{d2}", headers=ADM,
                                                   json={"status": "inactive"}))
            pr["footprints_after"] = brief(await c.get(f"{P}/footprints", headers=A))
            pr["wishlist_after"] = brief(await c.get(f"{P}/wishlist", headers=A))
            res["probes"]["P-1001"] = pr
        except Exception as exc:  # noqa: BLE001
            res["harnessErrors"].append(f"P-1001: {exc!r}")
        ratelimit.reset_memory_store()

        # ---------------- P-1013 malformed cursors
        try:
            pr = {}
            bad = encode_cursor({"zz": "not-a-cursor"})
            ll = {"lat": COLA[0], "lon": COLA[1]}
            for name, url, params, hdr in (
                ("search", f"{P}/search", {"q": "beach"}, None),
                ("destinations", f"{P}/destinations", ll, None),
                ("community_footprints", f"{P}/footprints/community", ll, None),
                ("wishlist", f"{P}/wishlist", {}, A),
                ("notifications", f"{P}/notifications", {}, A),
            ):
                pr[name] = brief(await c.get(url, params={**params, "cursor": bad}, headers=hdr or {}))
            pr["search_negative_offset"] = brief(await c.get(f"{P}/search", params={"q": "beach",
                                                                                   "cursor": encode_cursor({"o": -5})}))
            res["probes"]["P-1013"] = pr
        except Exception as exc:  # noqa: BLE001
            res["harnessErrors"].append(f"P-1013: {exc!r}")
        ratelimit.reset_memory_store()

        # ---------------- P-1014 unknown references and explicit nulls
        try:
            pr = {}
            pr["la_unknown_destination"] = brief(await c.post(f"{P}/local-awareness", headers=A, json={
                "category": "food", "title": "TEST tip", "body": "TEST body", "location_label": "Cola",
                "lat": COLA[0], "lon": COLA[1], "current_lat": COLA[0], "current_lon": COLA[1],
                "current_accuracy_m": 20, "destination_id": str(uuid.uuid4())}))
            pr["admin_patch_null_hidden_gem"] = brief(await c.patch(f"{P}/internal/admin/destinations/{d1}",
                                                                    headers=ADM, json={"is_hidden_gem": None}))
            pr["admin_grant_unknown_user"] = brief(await c.post(f"{P}/internal/admin/entitlements/grant", headers=ADM,
                                                                json={"user_id": str(uuid.uuid4()),
                                                                      "ends_at": "2099-01-01T00:00:00Z",
                                                                      "reason": "TEST"}))
            res["probes"]["P-1014"] = pr
        except Exception as exc:  # noqa: BLE001
            res["harnessErrors"].append(f"P-1014: {exc!r}")
        ratelimit.reset_memory_store()

        # ---------------- P-1012 search pagination (5 independent datasets: fresh UUIDs change tie order)
        try:
            trials = []
            words = ["zephyr", "quokka", "marimba", "tundra", "saffron"]
            for k, word in enumerate(words):
                base = 15.30 + k * 0.2
                pts = [(base + i * 0.01, 74.00 + i * 0.01) for i in range(5)]
                made = [str(await f.destination(session, f"{word.title()} Cove {i}", la, lo)) for i, (la, lo) in enumerate(pts)]
                await session.commit()
                seen, statuses, cursor = [], [], None
                for _ in range(6):
                    params = {"q": word, "lat": pts[0][0], "lon": pts[0][1], "limit": 2, "type": "destination"}
                    if cursor:
                        params["cursor"] = cursor
                    r = await c.get(f"{P}/search", params=params)
                    statuses.append(r.status_code)
                    if r.status_code != 200:
                        break
                    b = r.json()
                    seen += [(i.get("destination") or {}).get("id") for i in b.get("items", [])]  # SearchItem.destination.id
                    cursor = b.get("next_cursor")
                    if not cursor:
                        break
                trials.append({"word": word, "statuses": statuses, "returned": len(seen), "unique": len(set(seen)),
                               "allFiveReturned": set(made) <= set(seen), "nearestFirst": bool(seen) and seen[0] == made[0]})
            res["probes"]["P-1012"] = {"matchingPerTrial": 5, "limit": 2, "trials": trials,
                                       "trialsWithDuplicatesOrMissing": sum(1 for t in trials if t["unique"] < 5 or not t["allFiveReturned"]),
                                       "trialsNearestNotFirst": sum(1 for t in trials if not t["nearestFirst"])}
        except Exception as exc:  # noqa: BLE001
            res["harnessErrors"].append(f"P-1012: {exc!r}")
        ratelimit.reset_memory_store()

        # ---------------- P-528 search length
        try:
            res["probes"]["P-528"] = {
                "q80": brief(await c.get(f"{P}/search", params={"q": "b" * 80})),
                "q81": brief(await c.get(f"{P}/search", params={"q": "b" * 81})),
            }
        except Exception as exc:  # noqa: BLE001
            res["harnessErrors"].append(f"P-528: {exc!r}")
        ratelimit.reset_memory_store()

        # ---------------- P-1019 refresh token reuse
        try:
            s = await sign_in(c, "c-probe-refresh", name="Refresh")
            rt = s["refresh_token"]
            r1 = await c.post(f"{P}/auth/refresh", json={"refresh_token": rt})
            r2 = await c.post(f"{P}/auth/refresh", json={"refresh_token": rt})
            newest = r1.json().get("access_token") if r1.status_code == 200 else None
            r3 = await c.get(f"{P}/me", headers={"Authorization": f"Bearer {newest}"}) if newest else None
            res["probes"]["P-1019"] = {"first_refresh": brief(r1), "replayed_refresh": brief(r2),
                                       "me_with_first_successor": brief(r3) if r3 is not None else None}
        except Exception as exc:  # noqa: BLE001
            res["harnessErrors"].append(f"P-1019: {exc!r}")
        ratelimit.reset_memory_store()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, default=str)[:6000])
