"""Agent G run D: demo-mode backend loaded with the repository's own synthetic demo fixture, over real HTTP.

NOT application code. `python -m app.demo.seed --reset --allow-any-db` loads the committed Goa open-data snapshot plus
simulated users, crowds (basis=simulated), tips, footprints, notifications and referrals into the disposable
rova_audit_g database only (the hidden --allow-any-db flag is needed because the audit database name has no 'demo').
Nothing leaves that database; it is dropped at the end. Journeys: S17-03, 04 (deferred feature, observed only), 06,
07-10, 11, 12, 13 (incl. >100 saves), 14, 16, 17, 18, 24, plus a crowd invariant sweep over every origin with a
current crowd level, and the Kotlin client stack against the demo server.
"""

from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import time
import traceback
from collections import Counter

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(__file__))

from g_lib import OUT, P, WORK, Keys, Recorder, Server, body, migrate, psql, server_env  # noqa: E402

DEMO = (15.009, 74.023)  # DemoLocationProvider fix (Palolem Beach) rounded to 3 decimals as AreaQuery does
GOA_BBOX = "73.6,14.85,74.35,15.85"
RANK = {"low": 0, "moderate": 1, "high": 2}


def hav(a: tuple, b: tuple) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371008.8 * math.asin(math.sqrt(h))


def norm(n: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (n or "").lower())


def demo_sign_in(x: Recorder, account: str) -> dict:
    b = body(x.call("POST", f"{P}/auth/demo", json_body={"account": account}, note=f"SignInViewModel demo account {account}",
                    expect=200)) or {}
    return {"access": b.get("access_token"), "refresh": b.get("refresh_token"), "user_id": (b.get("user") or {}).get("id"),
            "roles": (b.get("user") or {}).get("roles")}


def all_destinations(x: Recorder, tok: str) -> list[dict]:
    items, cursor, pages = [], None, 0
    while pages < 20:
        params = {"bbox": GOA_BBOX, "limit": 50, **({"cursor": cursor} if cursor else {})}
        b = body(x.call("GET", f"{P}/destinations", token=tok, params=params, note="catalogue sweep (viewport paging)",
                        expect=200, keep=False)) or {}
        items += b.get("items", [])
        cursor = b.get("next_cursor")
        pages += 1
        if not cursor:
            break
    return items


def quiet_sequence(x: Recorder, tok: str, origin_pt: tuple, fetch_first: str) -> dict:
    n0 = len(x.records)
    ex = body(x.call("GET", f"{P}/explore", token=tok, params={"lat": origin_pt[0], "lon": origin_pt[1]},
                     note="QN step 1: explore", expect=200)) or {}
    fav = next((s for s in ex.get("sections", []) if s["key"] == "nearby_favourites"), {"items": []})["items"]
    credited = [i for i in fav if (i.get("primary_photo") or {}).get("attribution")]
    hero = (credited or fav or [None])[0]
    params = {"destination_id": hero["id"], "fetch": fetch_first} if hero else {"lat": origin_pt[0], "lon": origin_pt[1],
                                                                                 "fetch": fetch_first}
    qn = body(x.call("GET", f"{P}/quiet-nearby", token=tok, params=params, note="QN step 2: quiet-nearby", expect=200)) or {}
    fav_photo = {i["id"] for i in credited}
    alts = [a for a in qn.get("alternatives", []) if not hero or a["destination_id"] != hero["id"]][:3]
    for a in alts:
        if a["destination_id"] not in fav_photo:
            x.call("GET", f"{P}/destinations/{a['destination_id']}", token=tok, note="QN step 3: photo fan-out", expect=200)
    pages = ([hero] if hero else []) + [i for i in credited if not hero or i["id"] != hero["id"]]
    for place in pages[1:3]:
        q2 = body(x.call("GET", f"{P}/quiet-nearby", token=tok, params={"destination_id": place["id"], "fetch": "cache"},
                         note="QN step 4: carousel page", expect=200)) or {}
        for a in [a for a in q2.get("alternatives", []) if a["destination_id"] != place["id"]][:3]:
            if a["destination_id"] not in fav_photo:
                x.call("GET", f"{P}/destinations/{a['destination_id']}", token=tok, note="QN step 4b: page photo fan-out",
                       expect=200)
    return {"favourites": [i["name"] for i in fav], "hero": hero and hero["name"], "heroId": hero and hero["id"],
            "heroDistance_m": hero and hero.get("distance_m"), "availability": qn.get("availability"),
            "originCrowd": qn.get("origin_crowd") and {k: qn["origin_crowd"].get(k) for k in ("status", "level", "basis")},
            "shownAlternatives": [{"name": a["name"], "verification": a["verification"], "distance_m_shown": a["distance_m"],
                                   "distance_from_user_m": round(hav(origin_pt, (a["location"]["lat"], a["location"]["lon"]))),
                                   "level": (a["crowd"] or {}).get("level"), "basis": (a["crowd"] or {}).get("basis")}
                                  for a in alts],
            "requests": len(x.records) - n0}


def sweep(x: Recorder, tok: str, dests: list[dict]) -> dict:
    """Crowd invariants over every destination that has a current crowd level, as Quiet Nearby origin."""
    by_id = {d["id"]: d for d in dests}
    conds = body(x.call("GET", f"{P}/crowds/conditions", token=tok, params={"bbox": GOA_BBOX, "fetch": "cache"},
                        note="conditions for the catalogue (cache)", expect=200, keep=False)) or {}
    items = conds.get("items", [])
    dist = Counter((c.get("status"), c.get("level"), c.get("basis")) for c in items)
    origins = [c for c in items if c.get("status") in ("observed", "estimated") and c.get("level")]
    stats = Counter()
    examples: dict[str, list] = {}

    def ex(k: str, v: object) -> None:
        stats[k] += 1
        examples.setdefault(k, [])
        if len(examples[k]) < 5:
            examples[k].append(v)

    for c in origins:
        oid = c["destination_id"]
        q = body(x.call("GET", f"{P}/quiet-nearby", token=tok, params={"destination_id": oid, "fetch": "cache"},
                        note="sweep: Android hero request shape", expect=200, keep=False)) or {}
        stats["responses"] += 1
        alts = q.get("alternatives", [])
        stats["alternatives"] += len(alts)
        stats[f"availability:{q.get('availability')}"] += 1
        ol = (q.get("origin_crowd") or {}).get("level")
        shown = [a for a in alts if a["destination_id"] != oid][:3]
        names_seen: dict[str, dict] = {}
        for a in alts:
            ac = a.get("crowd") or {}
            if a["verification"] == "verified_quieter":
                stats["verified_quieter"] += 1
                if not ol or not ac.get("level") or RANK[ac["level"]] >= RANK[ol]:
                    ex("verified_quieter_not_lower", (by_id.get(oid, {}).get("name"), ol, a["name"], ac.get("level")))
                if ac.get("basis") != (q.get("origin_crowd") or {}).get("basis"):
                    ex("verified_quieter_mixed_basis", (ac.get("basis"), (q.get("origin_crowd") or {}).get("basis")))
            if a["verification"] == "unverified" and any(r["code"] == "less_crowded" for r in a.get("reasons", [])):
                ex("unverified_with_less_crowded", a["name"])
            if a["verification"] != "unverified" and ac.get("status") not in ("observed", "estimated"):
                ex("verified_without_current_crowd", a["name"])
            if ac.get("reason") in ("closed", "typically_closed"):
                ex("closed_alternative", a["name"])
            if abs((a.get("distance_m") or 0) - (a.get("distance_from_origin_m") or -1)) > 0.5:
                ex("distance_m_not_from_origin", a["name"])
            if a["distance_m"] > 15000:
                ex("beyond_default_radius", (a["name"], a["distance_m"]))
            k = norm(a["name"])
            if k in names_seen:
                other = names_seen[k]
                gap = hav((a["location"]["lat"], a["location"]["lon"]), (other["location"]["lat"], other["location"]["lon"]))
                ex("same_name_pair_in_one_response", (a["name"], round(gap)))
                if a in shown and other in shown:
                    ex("same_name_pair_in_shown_top3", (by_id.get(oid, {}).get("name"), a["name"], round(gap)))
            names_seen[k] = a
            if by_id.get(a["destination_id"], {}).get("is_hidden_gem"):
                ex("hidden_gem_offered_to_free_user", a["name"])
        if not ol:
            ex("origin_without_level", oid)
    return {"conditionDistribution": {f"{s}/{l}/{b}": n for (s, l, b), n in dist.most_common()},
            "originsWithLevel": len(origins), "stats": dict(stats), "examples": examples}


def run(x: Recorder, keys: Keys, srv: Server) -> dict:
    out: dict = {}
    x.j("S17-24")
    env = body(x.call("GET", f"{P}/environment", note="AppShellViewModel environment", expect=200)) or {}
    out["environment"] = {k: env.get(k) for k in ("mode", "simulated_data", "demo_sign_in", "notice")}
    tr = demo_sign_in(x, "traveller")
    pl = demo_sign_in(x, "plus")
    cr = demo_sign_in(x, "creator")
    nw = demo_sign_in(x, "newcomer")
    t = tr["access"]
    dests = all_destinations(x, t)
    out["catalogue"] = {"destinations": len(dests),
                        "withCreditedPhoto": sum(1 for d in dests if (d.get("primary_photo") or {}).get("attribution")),
                        "hiddenGems": sum(1 for d in dests if d.get("is_hidden_gem"))}
    # S17-03 Explore.
    x.j("S17-03")
    ex = body(x.call("GET", f"{P}/explore", token=t, params={"lat": DEMO[0], "lon": DEMO[1]},
                     note="ExploreViewModel (simulated Palolem fix)", expect=200)) or {}
    out["explore"] = {s["key"]: {"items": len(s["items"]), "availability": s.get("availability"),
                                 "withPhoto": sum(1 for i in s["items"] if i.get("primary_photo")),
                                 "crowdStatus": dict(Counter((i.get("crowd") or {}).get("status") for i in s["items"]))}
                      for s in ex.get("sections", [])}
    out["explore"]["hidden_gems"] = ex.get("hidden_gems")
    out["explore"]["freshness"] = ex.get("freshness")
    # S17-04 Hidden Gems (deferred): free vs Plus.
    x.j("S17-04")
    x.call("GET", f"{P}/explore/hidden-gems", token=t, params={"lat": DEMO[0], "lon": DEMO[1], "limit": 50},
           note="free user (Explore hero locked)", expect=403)
    hg = body(x.call("GET", f"{P}/explore/hidden-gems", token=pl["access"], params={"lat": DEMO[0], "lon": DEMO[1], "limit": 50},
                     note="Plus: ExploreViewModel.loadFeatured asks for 50 to show 1", expect=200)) or {}
    out["hiddenGems"] = {"plusItems": len(hg.get("items", [])), "next": bool(hg.get("next_cursor"))}
    if hg.get("items"):
        x.call("GET", f"{P}/destinations/{hg['items'][0]['id']}", token=pl["access"], note="open first gem", expect=200)
    # S17-06 / S17-10 Quiet Nearby (first load fetch=demand, as Android does).
    x.j("S17-06")
    out["quiet"] = quiet_sequence(x, t, DEMO, "demand")
    x.j("S17-10")
    out["sweep"] = sweep(x, t, dests)
    # S17-07/08/09 destination crowd in demo.
    x.j("S17-07")
    conds = body(x.call("GET", f"{P}/crowds/conditions", token=t,
                        params={"destination_id": [d["id"] for d in dests[:100]], "fetch": "cache"},
                        note="ids mode (100 max)", expect=200, keep=False)) or {}
    samples = {}
    for c in conds.get("items", []):
        key = c.get("status")
        if key not in samples:
            samples[key] = c["destination_id"]
    for st, did in samples.items():
        x.j({"observed": "S17-07", "estimated": "S17-08"}.get(st, "S17-09"))
        d = body(x.call("GET", f"{P}/destinations/{did}", token=t, note=f"destination with crowd status {st}", expect=200)) or {}
        out.setdefault("detail", {})[st] = {"crowd": {k: (d.get("crowd") or {}).get(k) for k in ("status", "level", "basis",
                                                                                                "reason", "valid_until")},
                                            "photos": len(d.get("photos") or []), "description": bool(d.get("description")),
                                            "hours": (d.get("opening_hours") or {}).get("status")}
        x.call("GET", f"{P}/crowds/conditions", token=t, params={"destination_id": did, "fetch": "demand"},
               note="Crowd insights fetch=demand (provider disabled)", expect=200)
        x.call("GET", f"{P}/crowds/predictions", token=pl["access"], params={"destination_id": did, "day": "today"},
               note="Plus forecast", expect=200)
    # S17-11 search and pagination.
    x.j("S17-11")
    s1 = body(x.call("GET", f"{P}/search", token=t, params={"q": "beach", "lat": DEMO[0], "lon": DEMO[1], "type": "all"},
                     note="page 1", expect=200)) or {}
    ids1 = [(i.get("destination") or i.get("place") or {}).get("id") for i in s1.get("items", [])]
    out["search"] = {"page1": len(ids1), "next": bool(s1.get("next_cursor"))}
    if s1.get("next_cursor"):
        s2 = body(x.call("GET", f"{P}/search", token=t, params={"q": "beach", "lat": DEMO[0], "lon": DEMO[1], "type": "all",
                                                                "cursor": s1["next_cursor"]}, note="load more", expect=200)) or {}
        ids2 = [(i.get("destination") or i.get("place") or {}).get("id") for i in s2.get("items", [])]
        out["search"].update({"page2": len(ids2), "repeatedAcrossPages": len(set(ids1) & set(ids2))})
    gem_names = {d["name"] for d in dests if d.get("is_hidden_gem")}
    out["search"]["hiddenGemsInFreeSearchPage1"] = sum(1 for i in s1.get("items", []) if (i.get("destination") or {}).get("name") in gem_names)
    # S17-12 change location: choose an area through search (type=place), then explore by place_id.
    x.j("S17-12")
    sp = body(x.call("GET", f"{P}/search", token=t, params={"q": "South Goa", "type": "place"}, note="area picker search",
                     expect=200)) or {}
    place = next((i["place"] for i in sp.get("items", []) if i.get("place")), None)
    out["areaPicker"] = {"places": len(sp.get("items", [])), "picked": place and place.get("name")}
    if place:
        em = body(x.call("GET", f"{P}/explore", token=t, params={"place_id": place["id"]}, note="manual area", expect=200)) or {}
        out["exploreManual"] = {s["key"]: len(s["items"]) for s in em.get("sections", [])}
        la = body(x.call("GET", f"{P}/local-awareness", token=t, params={"place_id": place["id"], "limit": 50},
                         note="Local Awareness for manual area (free cap)", expect=200)) or {}
        out["localAwarenessManual"] = {"items": len(la.get("items", [])), "keys": sorted(k for k in la.keys() if k != "items")}
        x.call("GET", f"{P}/quiet-nearby", token=t, params={"lat": place.get("location", {}).get("lat", DEMO[0]),
                                                            "lon": place.get("location", {}).get("lon", DEMO[1]),
                                                            "fetch": "cache"},
               note="manual area without hero -> centre point", expect=(200, 422))
    # S17-13 save and reopen: newcomer saves 101 places; full sync pages exactly as fetchAll does.
    x.j("S17-13")
    n = nw["access"]
    for d in dests[:101]:
        x.call("PUT", f"{P}/wishlist/{d['id']}", token=n, note="queued save replay", expect=200, keep=False)
    p1 = body(x.call("GET", f"{P}/wishlist", token=n, params={"limit": 100}, note="fetchAll page 1", expect=200)) or {}
    out["wishlist"] = {"page1": len(p1.get("items", [])), "next": bool(p1.get("next_cursor"))}
    if p1.get("next_cursor"):
        r = x.call("GET", f"{P}/wishlist", token=n, params={"limit": 100, "cursor": p1["next_cursor"]},
                   note="fetchAll page 2", expect=200)
        out["wishlist"]["page2Status"] = r.status_code if r is not None else None
    srv.restart()
    p1b = body(x.call("GET", f"{P}/wishlist", token=n, params={"limit": 100}, note="after restart", expect=200)) or {}
    out["wishlist"]["afterRestartPage1"] = len(p1b.get("items", []))
    tw = body(x.call("GET", f"{P}/wishlist", token=t, params={"limit": 100}, note="traveller wishlist", expect=200)) or {}
    out["wishlist"]["traveller"] = len(tw.get("items", []))
    # S17-14 Community Footprints.
    x.j("S17-14")
    cf = body(x.call("GET", f"{P}/footprints/community", token=t,
                     params={"lat": DEMO[0], "lon": DEMO[1], "sort": "recent", "limit": 100}, note="feed", expect=200)) or {}
    out["community"] = {"items": len(cf.get("items", [])), "next": bool(cf.get("next_cursor")),
                        "withPhoto": sum(1 for i in cf.get("items", []) if i.get("photo_url"))}
    if cf.get("next_cursor"):
        r = x.call("GET", f"{P}/footprints/community", token=t, params={"lat": DEMO[0], "lon": DEMO[1], "sort": "recent",
                                                                       "limit": 100, "cursor": cf["next_cursor"]},
                   note="feed page 2", expect=200)
        out["community"]["page2Status"] = r.status_code if r is not None else None
    photo = next((i.get("photo_url") for i in cf.get("items", []) if i.get("photo_url")), None)
    if photo:
        path = photo.split("127.0.0.1:18436")[-1] if "127.0.0.1" in photo else None
        out["community"]["photoUrlHost"] = "api_base_url" if path else "other"
        if path:
            r = x.call("GET", path, note="community photo as Coil loads it (no token)", expect=200)
            out["community"]["photoStatus"] = r.status_code if r is not None else None
    mf = body(x.call("GET", f"{P}/footprints", token=t, params={"limit": 100}, note="My footprints", expect=200)) or {}
    out["myFootprints"] = {"items": len(mf.get("items", [])), "next": bool(mf.get("next_cursor"))}
    nt = body(x.call("GET", f"{P}/notifications", token=t, params={"unread_only": "false", "limit": 100}, note="inbox",
                     expect=200)) or {}
    out["notifications"] = {"items": len(nt.get("items", [])), "deepLinks": [i.get("deep_link") and re.sub(r"[0-9a-f-]{36}", "<id>", i["deep_link"]) for i in nt.get("items", [])]}
    # S17-16 Refer a friend.
    x.j("S17-16")
    tm = body(x.call("GET", f"{P}/creators/me", token=t, note="traveller programme state", expect=200)) or {}
    cm = body(x.call("GET", f"{P}/creators/me", token=cr["access"], note="creator dashboard", expect=200)) or {}
    code = (cm.get("creator") or {}).get("referral_code")
    out["creator"] = {"travellerApplicationStatus": tm.get("application_status"), "travellerHasCode": bool((tm.get("creator") or {}).get("referral_code")),
                      "creatorHasCode": bool(code), "creatorStatus": (cm.get("creator") or {}).get("status"),
                      "programme": {k: v for k, v in (cm.get("programme") or {}).items() if k in ("open", "capacity", "terms_version", "accepting_applications", "status")}}
    rf = body(x.call("GET", f"{P}/creators/referrals", token=cr["access"], params={"limit": 50}, note="referrals page 1",
                     expect=200)) or {}
    out["creator"]["referralsPage1"] = len(rf.get("items", []))
    if rf.get("next_cursor"):
        r = x.call("GET", f"{P}/creators/referrals", token=cr["access"], params={"limit": 50, "cursor": rf["next_cursor"]},
                   note="referrals page 2", expect=200)
        out["creator"]["referralsPage2Status"] = r.status_code if r is not None else None
    if code:
        r = x.call("POST", f"{P}/creators/referrals", token=n, json_body={"code": code},
                   note="newcomer applies the creator's code (Android applyReferralCode has no screen)", expect=(200, 201, 409, 422))
        out["creator"]["applyStatus"] = r.status_code if r is not None else None
    # S17-17 edit profile persisted across restart.
    x.j("S17-17")
    x.call("PATCH", f"{P}/me", token=n, json_body={"display_name": "AuditG Newcomer", "onboarding_completed": True},
           note="SetupName / EditProfile", expect=200)
    srv.restart()
    me = body(x.call("GET", f"{P}/me", token=n, note="after restart", expect=200)) or {}
    x.check("demo profile edit persisted", me.get("display_name") == "AuditG Newcomer", me.get("display_name"))
    # S17-18 refresh.
    x.j("S17-18")
    r1 = x.call("GET", f"{P}/explore", token=t, params={"lat": DEMO[0], "lon": DEMO[1]}, note="before refresh", expect=200)
    r2 = x.call("GET", f"{P}/explore", token=t, params={"lat": DEMO[0], "lon": DEMO[1]}, note="pull-to-refresh", expect=200)
    out["refresh"] = {"cacheControl": r1.headers.get("cache-control") if r1 else None, "etag": bool(r1 and r1.headers.get("etag")),
                      "freshness": [(body(r1) or {}).get("freshness"), (body(r2) or {}).get("freshness")]}
    # Local awareness and offline maps in demo.
    x.j("S17-24")
    la = body(x.call("GET", f"{P}/local-awareness", token=t, params={"lat": DEMO[0], "lon": DEMO[1], "limit": 50},
                     note="Local Awareness device area", expect=200)) or {}
    out["localAwareness"] = {"items": len(la.get("items", []))}
    mr = body(x.call("GET", f"{P}/maps/regions", token=t, params={"limit": 50}, note="offline regions", expect=200)) or {}
    out["mapRegions"] = {"items": len(mr.get("items", [])),
                         "withPackage": sum(1 for i in mr.get("items", []) if i.get("package") or i.get("packages"))}
    # Kotlin client stack against the demo server (traveller session, hero as origin).
    (WORK / "kotlin_session.json").write_text(json.dumps({
        "mode": "demo", "baseUrl": "http://127.0.0.1:18436/", "access": t, "refresh": tr["refresh"],
        "expired": keys.expired_access(tr["user_id"]), "ids": {"obs": out["quiet"]["heroId"] or dests[0]["id"]},
        "lat": DEMO[0], "lon": DEMO[1]}))
    os.chmod(WORK / "kotlin_session.json", 0o600)
    return out


def main() -> None:
    keys = Keys()
    x = Recorder("demo")
    srv = Server(keys, "demo")
    result: dict = {}
    try:
        result["migrate"] = migrate()
        seed = subprocess.run([sys.executable, "-m", "app.demo.seed", "--reset", "--allow-any-db"],
                              env=server_env(keys, "demo"), capture_output=True, text=True)
        result["seedExit"] = seed.returncode
        try:
            summ = json.loads(seed.stdout)
            summ.pop("accounts", None)
            result["seedSummary"] = summ
        except ValueError:
            result["seedTail"] = (seed.stdout[-600:] + seed.stderr[-1200:])
        if seed.returncode != 0:
            raise RuntimeError("demo seed failed")
        srv.start()
        result["journeys"] = run(x, keys, srv)
        if os.environ.get("AUDIT_G_SKIP_KOTLIN") != "1":
            t0 = time.time()
            env = dict(os.environ, AUDIT_G_LABEL="demo")
            k = subprocess.run(["bash", os.path.join(os.path.dirname(__file__), "run_kotlin.sh")], capture_output=True,
                               text=True, timeout=1200, env=env)
            result["kotlin"] = {"exit": k.returncode, "seconds": round(time.time() - t0, 1)}
    except Exception:  # noqa: BLE001
        result["error"] = traceback.format_exc()[-3000:]
    finally:
        srv.stop()
        try:
            psql("drop database if exists rova_audit_g with (force)", db="postgres")
            result["dropped"] = True
        except Exception as exc:  # noqa: BLE001
            result["dropped"] = f"failed: {exc}"
        x.save("demo_run.json", {"result": result})
        print(json.dumps({"records": len(x.records), "checks": len(x.checks), "error": bool(result.get("error")),
                          "kotlinExit": (result.get("kotlin") or {}).get("exit"), "dropped": result.get("dropped"),
                          "seedExit": result.get("seedExit")}))


if __name__ == "__main__":
    main()
