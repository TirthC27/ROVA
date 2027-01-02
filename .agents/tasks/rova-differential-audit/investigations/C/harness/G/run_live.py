"""Agent G run L: live-mode backend over real HTTP. NOT application code.

Phase L0  fresh migrated database, nothing loaded (journey S17-23) plus first-launch requests (S17-01, S17-02).
Phase L1  clearly synthetic TEST-prefixed fixtures (tests/factories.py builders, synthetic crowd_conditions rows and
          synthetic BestTime cache rows; the provider is never called) for S17-06..13, 17, 18, 22, and footprint
          persistence (S17-14). Persistence checks restart the API process between write and read.
Phase L2  the production Android OkHttp/Retrofit stack (compiled on a plain JVM, see kotlin/) calls this live server.

Outputs: TMP/G/live_run.json (redacted exchanges and checks), TMP/G/live_session.json is NOT written (tokens stay in
/tmp/rova-audit/g/work and are destroyed with the tool call).
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import time
import traceback
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(__file__))

from g_lib import OUT, P, WORK, Keys, Recorder, Server, body, migrate, psql  # noqa: E402

USER = (15.047, 73.975)  # Android rounds discovery coordinates to 3 decimals (CommonMappers.kt AreaQuery)
COLA = (15.0469, 73.9750)
CHILE = (-33.45, -70.66)
DB_FACTS: dict = {}


async def load_fixtures() -> dict:
    from app.core.db import dispose_engine, get_sessionmaker
    from tests import factories as f

    ids: dict = {}
    now = datetime.now(UTC)
    ist = now.astimezone(ZoneInfo("Asia/Kolkata"))
    h = ist.hour
    closed_now = [{"day": d, "open": f"{(h + 12) % 24:02d}:00", "close": f"{(h + 13) % 24:02d}:00"} for d in range(7)]
    open_all_day = [{"day": d, "open": "00:00", "close": "23:59"} for d in range(7)]
    async with get_sessionmaker()() as s:
        place = await f.place(s, "AuditG South Goa", *COLA,
                              boundary_wkt="MULTIPOLYGON(((73.8 14.9,74.2 14.9,74.2 15.3,73.8 15.3,73.8 14.9)))")
        ids["place"] = place
        D = [
            ("obs", "Obs Beach", 15.0469, 73.9750, "beach", dict(photo=True, hours=open_all_day, place_id=place)),
            ("est", "Est Beach", 15.0433, 73.9863, "beach", dict(photo=True, place_id=place)),
            ("btlive", "BT Live Waterfall", 15.0600, 73.9900, "waterfall", {}),
            ("typ", "Typical Park", 15.0500, 73.9700, "park", {}),
            ("stale", "Stale Fort", 15.0520, 73.9810, "fort", dict(place_id=place)),
            ("btclosed", "Closed Temple", 15.0490, 73.9780, "religious_site", dict(place_id=place)),
            ("hclosed", "Hours Closed Museum", 15.0475, 73.9765, "museum", dict(hours=closed_now)),
            ("hopen", "Hours Open Fort", 15.0480, 73.9700, "fort", dict(hours=open_all_day)),
            ("none", "NoData Viewpoint", 15.0460, 73.9740, "viewpoint", {}),
            ("twin_a", "Twin Beach", 15.0450, 73.9790, "beach", dict(photo=True)),
            ("twin_b", "Twin Beach", 15.0452, 73.9791, "beach", {}),
            ("far", "Far Beach", 15.2000, 73.9500, "beach", {}),
            ("nohours", "Unknown Hours Beach", 15.0440, 73.9720, "beach", {}),
            ("gem", "Gem Falls", 15.0700, 73.9900, "waterfall", dict(hidden_gem=True)),
            ("notz", "No Timezone Fort", 15.0485, 73.9705, "fort", dict(hours=closed_now, tz=None)),
        ]
        for key, name, lat, lon, cat, kw in D:
            ids[key] = await f.destination(s, f"AuditG {name}", lat, lon, cat, **kw)

        def cc(key, status, level, basis, conf, valid_min, visitors=None, as_of_min=0):
            return f.raw(s, "insert into crowd_conditions (destination_id,status,level,basis,confidence,"
                            "estimated_visitors,as_of,valid_until) values (:d,:st,:lv,:b,:c,:v,"
                            "now() - make_interval(mins => :ao), now() + make_interval(mins => :vm))",
                         d=ids[key], st=status, lv=level, b=basis, c=conf, v=visitors, ao=as_of_min, vm=valid_min)

        await cc("obs", "observed", "moderate", "authorized_source", "high", 30, visitors=420)
        await cc("est", "estimated", "low", "rova_contributor_sample", "medium", 15)
        await cc("stale", "observed", "low", "authorized_source", "high", -120, as_of_min=180)
        for k in ("twin_a", "twin_b", "hclosed", "far", "nohours", "notz", "hopen"):
            await cc(k, "estimated", "low", "rova_contributor_sample", "medium", 15)
        # Synthetic BestTime cache rows (never fetched): live low, typical week only, live closed.
        def week(closed_hour: int | None = None) -> dict:
            days = []
            for d in range(7):
                hours = [55] * 24
                if closed_hour is not None:
                    hours[closed_hour] = None
                days.append({"day": d, "hours": hours, "busy_hours": [12, 13], "quiet_hours": [6, 7],
                             "opening": [{"opens": "06:00", "closes": "22:00"}], "open_24h": False})
            return {"days": days}

        async def bt(key, venue, live=None, la=None, ll=None, lv=None, wk=None, state="matched"):
            await f.raw(s, "insert into besttime_venues (venue_id,name,timezone,forecast_status,week,week_fetched_at,"
                           "live,live_available,live_level,live_fetched_at,live_valid_until) values (:v,'TEST venue',"
                           "'Asia/Kolkata',:fs,cast(:wk as jsonb),:wf,cast(:live as jsonb),:la,:ll,:lf,:lv)",
                        v=venue, fs="ok" if wk else "unknown", wk=json.dumps(wk) if wk else None,
                        wf=now - timedelta(days=1) if wk else None, live=json.dumps(live) if live else None,
                        la=la, ll=ll, lf=now - timedelta(minutes=5) if live else None, lv=lv)
            await f.raw(s, "insert into besttime_venue_mappings (destination_id,state,besttime_venue_id) "
                           "values (:d,:st,:v)", d=ids[key], st=state, v=venue if state == "matched" else None)

        hs = now.replace(minute=0, second=0, microsecond=0)
        await bt("btlive", "TEST-g-live", live={"hour_start": hs.isoformat(), "live_busyness": 30}, la=True, ll="low",
                 lv=now + timedelta(minutes=40), wk=week())
        await bt("typ", "TEST-g-typical", wk=week())
        await bt("btclosed", "TEST-g-closed", live={"reason": "closed"}, la=False, lv=now + timedelta(minutes=40),
                 wk=week())
        await s.commit()
        DB_FACTS["destinations"] = (await f.raw(s, "select count(*) from destinations"))[0][0]
        DB_FACTS["crowd_conditions"] = (await f.raw(s, "select count(*) from crowd_conditions"))[0][0]
    await dispose_engine()
    return {k: str(v) for k, v in ids.items()}


def sign_in(x: Recorder, keys: Keys, sub: str, name: str | None) -> dict:
    r = x.call("POST", f"{P}/auth/google", json_body={"id_token": keys.google_token(sub), "device_label": "AuditG"},
               note=f"Credential Manager ID token for {sub} (synthetic JWKS)", expect=200)
    b = body(r) or {}
    tok = b.get("access_token")
    if name and tok:
        x.call("PATCH", f"{P}/me", token=tok, json_body={"display_name": name, "onboarding_completed": True},
               note="SetupNameViewModel PATCH /me", expect=200)
    return {"access": tok, "refresh": b.get("refresh_token"), "user_id": (b.get("user") or {}).get("id"),
            "is_new": b.get("is_new_user")}


def names(items: list) -> list:
    return [i.get("name") for i in items]


def phase_l0(x: Recorder, keys: Keys) -> dict:
    out: dict = {}
    x.j("S17-23")
    x.call("GET", "/healthz", note="liveness", expect=200)
    x.call("GET", "/readyz", note="readiness on empty DB", expect=(200, 503))
    env = body(x.call("GET", f"{P}/environment", note="AppShellViewModel environment probe", expect=200)) or {}
    x.check("live mode reported", env.get("mode") == "live", env)
    # S17-02: no permission, no area -> Android sends nothing (AreaQuery.withPlace(None) == null). Server view:
    x.j("S17-02")
    r = body(x.call("GET", f"{P}/explore", note="no lat/lon/place_id (what the server does if called)", expect=200)) or {}
    x.check("explore without location is explicit unavailable", all(
        s.get("availability", {}).get("reason") == "location_not_provided" for s in r.get("sections", [])), r.get("sections"))
    r = x.call("GET", f"{P}/quiet-nearby", note="no origin", expect=422)
    x.check("quiet-nearby without origin is 422 location_required", (body(r) or {}).get("code") == "location_required", body(r))
    # S17-01 first launch, location granted, empty database.
    x.j("S17-01")
    x.call("GET", f"{P}/explore", params={"lat": USER[0], "lon": USER[1]}, note="anonymous explore before sign-in gate",
           expect=200)
    u = sign_in(x, keys, "audit-g-first", None)
    out["first"] = u
    x.check("new user flagged is_new_user", u.get("is_new") is True, u.get("is_new"))
    me = body(x.call("GET", f"{P}/me", token=u["access"], note="StartGate profile", expect=200)) or {}
    x.check("profile has no display name before setup", not me.get("display_name"), {"display_name": me.get("display_name")})
    x.call("PATCH", f"{P}/me", token=u["access"], json_body={"display_name": "AuditG First", "onboarding_completed": True},
           note="SetupNameViewModel", expect=200)
    x.call("PATCH", f"{P}/me/preferences", token=u["access"], json_body={"travel_theme": "beach"},
           note="SetupThemeViewModel", expect=200)
    x.j("S17-23")
    ex = body(x.call("GET", f"{P}/explore", token=u["access"], params={"lat": USER[0], "lon": USER[1]},
                     note="ExploreViewModel GET /explore (device area)", expect=200)) or {}
    secs = {s["key"]: s for s in ex.get("sections", [])}
    x.check("empty DB: explore sections empty with reasons",
            all(not s["items"] for s in secs.values()),
            {k: s.get("availability") for k, s in secs.items()})
    qn = body(x.call("GET", f"{P}/quiet-nearby", token=u["access"],
                     params={"lat": USER[0], "lon": USER[1], "fetch": "demand"},
                     note="QuietNearbyViewModel: no hero -> lat/lon request, first load fetch=demand", expect=200)) or {}
    x.check("empty DB: quiet-nearby no_candidates", qn.get("availability") == "no_candidates", qn.get("availability"))
    sr = body(x.call("GET", f"{P}/search", token=u["access"], params={"q": "beach", "lat": USER[0], "lon": USER[1],
                                                                        "type": "all"},
                     note="SearchViewModel", expect=200)) or {}
    x.check("empty DB: search empty", not sr.get("items"), len(sr.get("items", [])))
    la = body(x.call("GET", f"{P}/local-awareness", token=u["access"], params={"lat": USER[0], "lon": USER[1], "limit": 50},
                     note="LocalAwarenessViewModel (device area)", expect=200)) or {}
    x.check("empty DB: local awareness empty", not la.get("items"), la.get("availability") or len(la.get("items", [])))
    cf = body(x.call("GET", f"{P}/footprints/community", token=u["access"],
                     params={"lat": USER[0], "lon": USER[1], "sort": "recent", "limit": 100},
                     note="CommunityFootprintsViewModel", expect=200)) or {}
    x.check("empty DB: community footprints empty", not cf.get("items"), len(cf.get("items", [])))
    mr = body(x.call("GET", f"{P}/maps/regions", token=u["access"], params={"limit": 50},
                     note="OfflineSearchViewModel", expect=200)) or {}
    x.check("empty DB: no offline map regions", not mr.get("items"), len(mr.get("items", [])))
    x.call("GET", f"{P}/wishlist", token=u["access"], params={"limit": 100}, note="wishlist full sync", expect=200)
    x.call("GET", f"{P}/notifications", token=u["access"], params={"unread_only": "false", "limit": 100},
           note="NotificationsViewModel", expect=200)
    x.call("GET", f"{P}/footprints", token=u["access"], params={"limit": 100}, note="MyFootprints", expect=200)
    x.call("GET", f"{P}/creators/me", token=u["access"], note="CreatorProgramViewModel", expect=200)
    x.call("GET", f"{P}/plans", token=u["access"], params={"market": "IN"}, note="PlusPlansViewModel", expect=200)
    x.call("GET", f"{P}/entitlements", token=u["access"], note="entitlement refresh", expect=200)
    x.call("GET", f"{P}/support/contact", token=u["access"], note="HelpSupportViewModel", expect=(200, 503))
    hg = x.call("GET", f"{P}/explore/hidden-gems", token=u["access"], params={"lat": USER[0], "lon": USER[1], "limit": 50},
                note="free user hidden gems (FEAT-011 deferred)", expect=403)
    x.check("free user hidden gems 403 plus_required", (body(hg) or {}).get("code") == "plus_required", body(hg))
    # Location authorization in live with no ROVA_LOCATION_DISCLOSURE_VERSION configured (documented default).
    r = x.call("PUT", f"{P}/me/location-authorization", token=u["access"],
               json_body={"granted": True, "disclosure_version": "pending-b13"},
               note="Android placeholder disclosure version (setup path, not reached by UI)")
    x.check("placeholder disclosure refused", r is not None and r.status_code >= 400, {"status": r.status_code if r else None,
                                                                                         "code": (body(r) or {}).get("code")})
    return out


def quiet_sequence(x: Recorder, tok: str, ids: dict, fetch_first: str) -> dict:
    """QuietNearbyViewModel.load(): explore -> hero -> quiet-nearby(destination_id) -> photo fan-out -> carousel pages."""
    n0 = len(x.records)
    ex = body(x.call("GET", f"{P}/explore", token=tok, params={"lat": USER[0], "lon": USER[1]},
                     note="QN step 1: explore (nearby_favourites)", expect=200)) or {}
    fav = next((s for s in ex.get("sections", []) if s["key"] == "nearby_favourites"), {"items": []})["items"]
    credited = [i for i in fav if (i.get("primary_photo") or {}).get("attribution")]
    hero = (credited or fav or [None])[0]
    res = {"favourites": names(fav), "hero": hero and hero.get("name")}
    if hero is None:
        qn = body(x.call("GET", f"{P}/quiet-nearby", token=tok, params={"lat": USER[0], "lon": USER[1], "fetch": fetch_first},
                         note="QN step 2 (no hero): lat/lon", expect=200)) or {}
    else:
        qn = body(x.call("GET", f"{P}/quiet-nearby", token=tok, params={"destination_id": hero["id"], "fetch": fetch_first},
                         note="QN step 2: quiet-nearby for hero", expect=200)) or {}
    alts = [a for a in qn.get("alternatives", []) if not hero or a["destination_id"] != hero["id"]][:3]
    fav_photo = {i["id"] for i in credited}
    for a in alts:
        if a["destination_id"] not in fav_photo:
            x.call("GET", f"{P}/destinations/{a['destination_id']}", token=tok,
                   note="QN step 3: photo fan-out (QuietAlternative has no attribution)", expect=200)
    pages = ([hero] if hero else []) + [i for i in credited if not hero or i["id"] != hero["id"]]
    for place in pages[1:3]:
        q2 = body(x.call("GET", f"{P}/quiet-nearby", token=tok, params={"destination_id": place["id"], "fetch": "cache"},
                         note="QN step 4: carousel page (cache)", expect=200)) or {}
        for a in [a for a in q2.get("alternatives", []) if a["destination_id"] != place["id"]][:3]:
            if a["destination_id"] not in fav_photo:
                x.call("GET", f"{P}/destinations/{a['destination_id']}", token=tok, note="QN step 4b: page photo fan-out",
                       expect=200)
    res.update({"availability": qn.get("availability"), "originCrowd": qn.get("origin_crowd"),
                "alternatives": [{"name": a["name"], "verification": a["verification"], "distance_m": a["distance_m"],
                                  "distance_from_origin_m": a.get("distance_from_origin_m"),
                                  "crowd": {k: a["crowd"].get(k) for k in ("status", "level", "basis", "reason", "source")},
                                  "reasons": [r["code"] + ":" + r["text"] for r in a.get("reasons", [])],
                                  "primary_photo_url": bool(a.get("primary_photo_url"))}
                                 for a in qn.get("alternatives", [])],
                "requests": len(x.records) - n0})
    return res


def phase_l1(x: Recorder, keys: Keys, srv: Server, ids: dict) -> dict:
    out: dict = {"ids": ids}
    users = [sign_in(x, keys, f"audit-g-u{i}", f"AuditG User {i}") for i in range(1, 4)]
    a = users[0]
    tok = a["access"]
    # Community favourite signal: 3 distinct users save obs and est (community_min_cohort = 3).
    x.j("S17-13")
    for u in users:
        for k in ("obs", "est"):
            x.call("PUT", f"{P}/wishlist/{ids[k]}", token=u["access"], note=f"wishlist replay PUT ({k})", expect=200)
    # S17-06 / S17-10 Quiet Nearby with an origin hero.
    x.j("S17-06")
    out["quiet"] = quiet_sequence(x, tok, ids, "demand")
    qa = {a["name"]: a for a in out["quiet"]["alternatives"]}
    x.check("hero is the nearby favourite with a credited photo", out["quiet"]["hero"] == "TEST AuditG Obs Beach", out["quiet"])
    x.j("S17-10")
    x.check("closed by provider excluded", "TEST AuditG Closed Temple" not in qa, list(qa))
    x.check("closed by 'verified' hours excluded", "TEST AuditG Hours Closed Museum" not in qa, list(qa))
    x.check("outside 15 km radius excluded", "TEST AuditG Far Beach" not in qa, list(qa))
    x.check("provider live never 'quieter than'", qa.get("TEST AuditG BT Live Waterfall", {}).get("verification") in
            (None, "verified_low"), qa.get("TEST AuditG BT Live Waterfall"))
    twins = [n for n in out["quiet"]["alternatives"] if n["name"] == "TEST AuditG Twin Beach"]
    x.check("duplicate same-name places 25 m apart returned as separate alternatives (expect 1)", len(twins) <= 1,
            twins)
    est = qa.get("TEST AuditG Est Beach", {})
    x.check("contributor-sample vs authorized-source compared as verified_quieter (FINDING-1004 expects not)",
            est.get("verification") != "verified_quieter", est)
    same = [al for al in out["quiet"]["alternatives"] if al["distance_m"] != al["distance_from_origin_m"]]
    x.check("with destination_id, distance_m equals distance_from_origin_m (distance from hero, not user)",
            not same, out["quiet"]["alternatives"][:3])
    hopen = qa.get("TEST AuditG Hours Open Fort", {})
    x.check("OSM-like hours produce 'Open now (verified hours)' reason", any(r.startswith("open_now") for r in hopen.get("reasons", [])),
            hopen)
    notz = qa.get("TEST AuditG No Timezone Fort")
    x.check("hours present but no timezone: closed-now place still offered (open_now unknown)", notz is not None, notz)
    gem = qa.get("TEST AuditG Gem Falls")
    x.check("hidden gem offered to signed-in free user as quiet alternative", gem is not None, gem)
    # Same origin by lat/lon (distance from the user) for comparison.
    q_pt = body(x.call("GET", f"{P}/quiet-nearby", token=tok, params={"lat": USER[0], "lon": USER[1], "fetch": "cache"},
                       note="comparison: point origin", expect=200)) or {}
    out["quiet_point"] = {"availability": q_pt.get("availability"),
                          "alternatives": [(al["name"], al["verification"], al["distance_m"]) for al in q_pt.get("alternatives", [])]}
    # S17-07/08/09 destination detail crowd variants and Crowd insights demand.
    for j, k in (("S17-07", "btlive"), ("S17-07", "obs"), ("S17-08", "est"), ("S17-09", "none"), ("S17-09", "stale"),
                 ("S17-09", "typ"), ("S17-09", "btclosed")):
        x.j(j)
        d = body(x.call("GET", f"{P}/destinations/{ids[k]}", token=tok, note=f"DestinationViewModel ({k})", expect=200)) or {}
        c = d.get("crowd") or {}
        out.setdefault("detail", {})[k] = {kk: c.get(kk) for kk in ("status", "level", "basis", "source", "reason", "confidence",
                                                                   "valid_until", "relative_busyness", "estimated_visitors")}
        out["detail"][k]["typical"] = bool(c.get("typical"))
        out["detail"][k]["opening_hours"] = {kk: (d.get("opening_hours") or {}).get(kk) for kk in ("status", "open_now", "timezone")}
        if k in ("btlive", "est", "none"):
            cr = body(x.call("GET", f"{P}/crowds/conditions", token=tok,
                             params={"destination_id": ids[k], "fetch": "demand"},
                             note="CrowdInsightsViewModel requestCondition (fetch=demand; provider disabled)", expect=200)) or {}
            it = (cr.get("items") or [{}])[0]
            out.setdefault("insights", {})[k] = {kk: it.get(kk) for kk in ("status", "level", "basis", "reason", "source")}
            x.call("GET", f"{P}/crowds/predictions", token=tok, params={"destination_id": ids[k], "day": "today"},
                   note="Crowd insights forecast (Plus only)", expect=(200, 403))
    x.check("unknown/none never low", out["detail"]["none"]["level"] is None and out["detail"]["none"]["status"] == "unavailable",
            out["detail"]["none"])
    x.check("expired row served as unavailable/stale", out["detail"]["stale"]["reason"] == "stale" and
            out["detail"]["stale"]["level"] is None, out["detail"]["stale"])
    x.check("provider live labelled estimated with basis provider_live, confidence null",
            out["detail"]["btlive"]["status"] == "estimated" and out["detail"]["btlive"]["basis"] == "provider_live"
            and out["detail"]["btlive"]["confidence"] is None, out["detail"]["btlive"])
    # S17-11 search and pagination.
    x.j("S17-11")
    s1 = body(x.call("GET", f"{P}/search", token=tok, params={"q": "AuditG", "lat": USER[0], "lon": USER[1], "type": "all"},
                     note="SearchViewModel page 1 (server default limit)", expect=200)) or {}
    def sid(i: dict) -> str:
        return str((i.get("destination") or i.get("place") or {}).get("id"))

    seen = [sid(i) for i in s1.get("items", [])]
    out["search"] = {"page1": len(seen), "next": bool(s1.get("next_cursor")),
                     "types": sorted({i.get("type") for i in s1.get("items", [])})}
    if s1.get("next_cursor"):
        s2 = body(x.call("GET", f"{P}/search", token=tok, params={"q": "AuditG", "lat": USER[0], "lon": USER[1], "type": "all",
                                                                  "cursor": s1["next_cursor"]}, note="load more", expect=200)) or {}
        p2 = [sid(i) for i in s2.get("items", [])]
        out["search"]["page2"] = len(p2)
        out["search"]["repeatedAcrossPages"] = len(set(seen) & set(p2))
    x.call("GET", f"{P}/search", token=tok, params={"q": "x" * 81, "type": "all"}, note="81 chars (Android allows 100)",
           expect=422)
    # S17-12 change location: manual area, then outside coverage, then map viewport.
    x.j("S17-12")
    em = body(x.call("GET", f"{P}/explore", token=tok, params={"place_id": ids["place"]}, note="manual area (place_id)",
                     expect=200)) or {}
    out["explore_manual"] = {s["key"]: len(s["items"]) for s in em.get("sections", [])}
    out["explore_manual_origin"] = em.get("origin")
    ec = body(x.call("GET", f"{P}/explore", token=tok, params={"lat": CHILE[0], "lon": CHILE[1]},
                     note="location outside catalogue", expect=200)) or {}
    out["explore_chile"] = {s["key"]: s.get("availability") for s in ec.get("sections", [])}
    x.call("GET", f"{P}/destinations", token=tok, params={"bbox": "73.9,15.0,74.1,15.1", "limit": 50},
           note="MapDiscovery viewport", expect=200)
    x.call("GET", f"{P}/destinations", token=tok, params={"lat": USER[0], "lon": USER[1], "radius_m": 15000,
                                                          "category": ["beach", "unknown_cat"], "limit": 50},
           note="category filter with unknown code", expect=422)
    # S17-13 save and reopen, with API restart between write and read.
    x.j("S17-13")
    w1 = body(x.call("GET", f"{P}/wishlist", token=tok, params={"limit": 100}, note="WishlistRepository full sync", expect=200)) or {}
    x.call("PUT", f"{P}/wishlist/{ids['btlive']}", token=tok, note="DestinationViewModel.toggleWishlist -> queued PUT", expect=200)
    x.call("PUT", f"{P}/wishlist/{ids['btlive']}", token=tok, note="replay of the same PUT (idempotent)", expect=200)
    det = body(x.call("GET", f"{P}/destinations/{ids['btlive']}", token=tok, note="reopen destination", expect=200)) or {}
    x.check("destination detail reports in_wishlist", det.get("in_wishlist") is True, det.get("in_wishlist"))
    srv.restart()
    w2 = body(x.call("GET", f"{P}/wishlist", token=tok, params={"since": w1.get("sync_token")} if w1.get("sync_token") else
                     {"limit": 100}, note="after API restart: delta sync", expect=200)) or {}
    x.check("saved place persisted across restart", any(i.get("destination_id") == ids["btlive"] and i.get("saved")
                                                        for i in w2.get("items", [])), [i.get("destination_id") for i in w2.get("items", [])])
    x.call("DELETE", f"{P}/wishlist/{ids['btlive']}", token=tok, note="remove", expect=(200, 204))
    w3 = body(x.call("GET", f"{P}/wishlist", token=tok, params={"since": w2.get("sync_token")} if w2.get("sync_token") else
                     {"limit": 100}, note="delta sync after remove (tombstone)", expect=200)) or {}
    x.check("removal delivered as tombstone", any(i.get("destination_id") == ids["btlive"] and not i.get("saved")
                                                  for i in w3.get("items", [])), w3.get("items"))
    wl = body(x.call("GET", f"{P}/wishlist", token=tok, params={"limit": 100}, note="wishlist rows carry crowd?", expect=200)) or {}
    out["wishlist_item_crowd"] = [bool((i.get("destination") or {}).get("crowd")) for i in wl.get("items", [])]
    # S17-17 edit profile, persisted across restart.
    x.j("S17-17")
    x.call("PATCH", f"{P}/me", token=tok, json_body={"display_name": "AuditG Renamed"}, note="EditProfileViewModel", expect=200)
    x.call("PATCH", f"{P}/me", token=tok, json_body={"display_name": ""}, note="empty name", expect=422)
    srv.restart()
    me = body(x.call("GET", f"{P}/me", token=tok, note="after restart", expect=200)) or {}
    x.check("display name persisted", me.get("display_name") == "AuditG Renamed", me.get("display_name"))
    x.call("PATCH", f"{P}/me", token=tok, json_body={"avatar_url": "https://example.test/a.jpg", "bio": "x"},
           note="profile photo/bio fields do not exist", expect=(200, 422))
    # S17-14 community footprints: create (consent with Android's placeholder policy version), list, react, restart.
    x.j("S17-14")
    x.call("PUT", f"{P}/me/consents/community_sharing", token=tok, json_body={"granted": True, "policy_version": "pending-b13"},
           note="PrivacyViewModel/LeaveFootprint consent (Android placeholder version)", expect=200)
    fp = x.call("POST", f"{P}/footprints", token=tok, headers={"Idempotency-Key": "audit-g-fp-1"},
                json_body={"destination_id": ids["obs"], "current_lat": COLA[0], "current_lon": COLA[1], "accuracy_m": 12.5,
                           "observed_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                           "experience_tags": ["peaceful"], "review": "TEST AuditG review",
                           "share_with_community": True, "sticker_id": "beach"},
                note="LeaveFootprintViewModel submit", expect=201)
    fpb = body(fp) or {}
    x.check("footprint verified and shared", fpb.get("location_verified") is True and fpb.get("visibility") == "community", fpb)
    cf = body(x.call("GET", f"{P}/footprints/community", token=users[1]["access"],
                     params={"lat": USER[0], "lon": USER[1], "sort": "recent", "limit": 100},
                     note="another user's feed", expect=200)) or {}
    item = next((i for i in cf.get("items", []) if i.get("id") == fpb.get("id")), None)
    x.check("shared footprint visible to another user", item is not None, len(cf.get("items", [])))
    x.check("community item has no author identity", item is not None and not any(k in item for k in ("user", "author", "user_id")),
            sorted(item.keys()) if item else None)
    if fpb.get("id"):
        x.call("PUT", f"{P}/footprints/{fpb['id']}/reactions/same_experience", token=users[1]["access"], note="react", expect=200)
        x.call("PUT", f"{P}/footprints/{fpb['id']}/reactions/same_experience", token=users[1]["access"], note="react again",
               expect=200)
    srv.restart()
    cf2 = body(x.call("GET", f"{P}/footprints/community", token=users[2]["access"],
                      params={"lat": USER[0], "lon": USER[1], "sort": "recent", "limit": 100}, note="after restart",
                      expect=200)) or {}
    item2 = next((i for i in cf2.get("items", []) if i.get("id") == fpb.get("id")), {})
    x.check("reaction counted once and persisted", item2.get("same_experience_count") == 1, item2.get("same_experience_count"))
    mine = body(x.call("GET", f"{P}/footprints", token=tok, params={"limit": 100}, note="My footprints", expect=200)) or {}
    x.check("footprint listed in My footprints", any(i.get("id") == fpb.get("id") for i in mine.get("items", [])),
            len(mine.get("items", [])))
    x.call("POST", f"{P}/footprints/{fpb.get('id')}/flags", token=users[2]["access"], json_body={"reason": "spam"},
           note="report endpoint exists (no Android UI, FINDING-539)", expect=(200, 201, 204, 422))
    # S17-15 community profiles: no route exists.
    x.j("S17-15")
    x.call("GET", f"{P}/users/{a['user_id']}", token=tok, note="public profile route (absent)", expect=404)
    x.call("GET", f"{P}/posts", token=tok, note="travel posts route (absent)", expect=404)
    x.j("S17-05")
    x.call("GET", f"{P}/local-experiences", token=tok, note="local experiences route (absent)", expect=404)
    # S17-16 refer a friend: normal user has no code; applying a made-up code.
    x.j("S17-16")
    cm = body(x.call("GET", f"{P}/creators/me", token=tok, note="CreatorProgramViewModel", expect=200)) or {}
    out["creator_me"] = {k: (v if k not in ("referral_code", "code") else "[REDACTED]" if v else None) for k, v in cm.items()}
    x.call("POST", f"{P}/creators/applications", token=tok,
           json_body={"full_name": "AuditG Applicant", "contact_email": "audit-g@audit-g-synthetic.org",
                      "instagram_handle": "@auditg_test", "audience_range": "1k_10k", "accepted_terms_version": "v1"},
           note="apply (terms unpublished in a fresh DB)", expect=(201, 422, 503))
    x.call("POST", f"{P}/creators/referrals", token=users[1]["access"], json_body={"code": "AUDITG00"},
           note="apply referral code (Android service exists, no UI)", expect=(404, 422))
    # S17-18 pull-to-refresh with a valid cache: two identical requests.
    x.j("S17-18")
    r1 = x.call("GET", f"{P}/explore", token=tok, params={"lat": USER[0], "lon": USER[1]}, note="initial", expect=200)
    r2 = x.call("GET", f"{P}/explore", token=tok, params={"lat": USER[0], "lon": USER[1]}, note="pull-to-refresh", expect=200)
    f1, f2 = (body(r1) or {}).get("freshness"), (body(r2) or {}).get("freshness")
    out["refresh"] = {"freshness1": f1, "freshness2": f2, "etag": bool(r1.headers.get("etag")) if r1 else None,
                      "cache_control": r1.headers.get("cache-control") if r1 else None}
    x.call("GET", f"{P}/quiet-nearby", token=tok, params={"destination_id": ids["obs"], "fetch": "demand"},
           note="QuietNearbyViewModel.refresh(): fetch=demand", expect=200)
    # S17-22 continuing after auth expires.
    x.j("S17-22")
    exp = keys.expired_access(a["user_id"])
    r = x.call("GET", f"{P}/me", token=exp, note="expired access token", expect=401)
    x.check("expired token -> 401 token_expired", (body(r) or {}).get("code") == "token_expired", body(r))
    r = x.call("POST", f"{P}/auth/refresh", json_body={"refresh_token": a["refresh"]}, note="TokenRefreshCoordinator", expect=200)
    pair = body(r) or {}
    x.call("GET", f"{P}/me", token=pair.get("access_token"), note="retry with new token", expect=200)
    r = x.call("POST", f"{P}/auth/refresh", json_body={"refresh_token": a["refresh"]}, note="old refresh token reused",
               expect=401)
    out["reuse_code"] = (body(r) or {}).get("code")
    r = x.call("GET", f"{P}/me", token=pair.get("access_token"), note="new access token after reuse detection", expect=(200, 401))
    out["after_reuse"] = {"status": r.status_code if r else None, "code": (body(r) or {}).get("code")}
    b2 = users[1]
    x.call("POST", f"{P}/auth/logout", token=b2["access"], note="logout", expect=(200, 204))
    r = x.call("POST", f"{P}/auth/refresh", json_body={"refresh_token": b2["refresh"]}, note="refresh after logout", expect=401)
    out["after_logout_code"] = (body(r) or {}).get("code")
    r = x.call("GET", f"{P}/me", token=b2["access"], note="access token after logout", expect=401)
    out["after_logout_access_code"] = (body(r) or {}).get("code")
    # Material for the Kotlin client phase: a fresh signed-in user and an expired token for it.
    k = sign_in(x, keys, "audit-g-kotlin", "AuditG Kotlin")
    (WORK / "kotlin_session.json").write_text(json.dumps({
        "mode": "live", "baseUrl": "http://127.0.0.1:18436/", "access": k["access"], "refresh": k["refresh"],
        "expired": keys.expired_access(k["user_id"]), "ids": ids, "lat": USER[0], "lon": USER[1]}))
    os.chmod(WORK / "kotlin_session.json", 0o600)
    return out


def kotlin_phase() -> dict:
    """Builds and runs TMP/harness/G/kotlin against the running server. Gradle downloads only build dependencies."""
    t0 = time.time()
    r = subprocess.run(["bash", os.path.join(os.path.dirname(__file__), "run_kotlin.sh")], capture_output=True, text=True,
                       timeout=1200)
    return {"exit": r.returncode, "seconds": round(time.time() - t0, 1), "tail": r.stdout[-1500:] + r.stderr[-800:]}


def main() -> None:
    keys = Keys()
    x = Recorder("live")
    srv = Server(keys, "live")
    result: dict = {"phases": {}}
    try:
        result["migrate"] = migrate()
        result["dbBefore"] = {"destinations": psql("select count(*) from destinations"),
                              "places": psql("select count(*) from places")}
        srv.start()
        result["phases"]["L0"] = phase_l0(x, keys)
        ids = asyncio.run(load_fixtures())
        result["dbFixtures"] = DB_FACTS
        result["phases"]["L1"] = phase_l1(x, keys, srv, ids)
        x.j("S17-21")
        if os.environ.get("AUDIT_G_SKIP_KOTLIN") != "1":
            result["kotlin"] = kotlin_phase()
        # S17-21: API process down (connection refused) as seen by a plain HTTP client.
        srv.stop()
        x.call("GET", f"{P}/explore", params={"lat": USER[0], "lon": USER[1]}, note="API down: connection refused")
    except Exception:  # noqa: BLE001
        result["error"] = traceback.format_exc()[-3000:]
    finally:
        srv.stop()
        for p in ("first",):
            result["phases"].get("L0", {}).pop(p, None)
        x.save("live_run.json", {"result": result})
        try:
            psql("select 1", db="postgres")
            psql("drop database if exists rova_audit_c with (force)", db="postgres")
            result["dropped"] = True
        except Exception as exc:  # noqa: BLE001
            result["dropped"] = f"failed: {exc}"
        x.save("live_run.json", {"result": result})
        ok = sum(1 for c in x.checks if c["ok"])
        print(json.dumps({"records": len(x.records), "checks": len(x.checks), "checksOk": ok,
                          "error": bool(result.get("error")), "kotlinExit": (result.get("kotlin") or {}).get("exit"),
                          "dropped": result.get("dropped")}))


if __name__ == "__main__":
    main()
