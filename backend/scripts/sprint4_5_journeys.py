"""Sprint 4.5 Stage D (server side) and Stage F: journeys over real HTTP against `sprint4_5_harness.py`.

Synthetic users and events, mock BestTime, isolated database cloned from the catalogue. Run from backend/:

  scripts/with_local_pg.sh .venv/bin/python scripts/sprint4_5_journeys.py --out <dir outside git> [J1 ... J10 D]

Each live-mode run recreates the database, starts the processes and stops them again. J10 builds its own demo database
(migrated, seeded, synthetic map package) and drops it. Results hold request outcomes (method, path without query,
status), assertions and row counts; never tokens, headers or coordinates.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import hmac
import json
import os
import subprocess
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import asyncpg
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sprint4_5_harness import BACKEND, DEFAULT_WORKDIR, DISCLOSURE, Harness, secret  # noqa: E402

API = "/api/v1"
ANCHORS = {"mumbai": (18.9398, 72.8355), "pune": (18.5204, 73.8567), "delhi": (28.6139, 77.2090)}
CATALOGUE_TABLES = {
    "destinations",
    "destination_osm_refs",
    "places",
    "timezone_areas",
    "spatial_ref_sys",
    "venue_ingestion_runs",
}


class Run:
    """One harness plus the record of what was asked and asserted."""

    def __init__(self, h: Harness) -> None:
        self.h = h
        self.journey = "-"
        self.requests: list[dict] = []
        self.checks: list[dict] = []
        self.notes: list[dict] = []
        self.clock = 0
        self.http: httpx.AsyncClient
        self.db: asyncpg.Connection

    def check(self, name: str, ok: bool, detail: Any = None) -> bool:
        self.checks.append({"journey": self.journey, "name": name, "ok": bool(ok), "detail": detail})
        print(f"{'ok  ' if ok else 'FAIL'} {self.journey} {name}" + ("" if ok else f" :: {detail}"), flush=True)
        return ok

    def note(self, text: str, data: Any = None) -> None:
        self.notes.append({"journey": self.journey, "note": text, "data": data})

    async def call(self, method: str, path: str, user: dict | None = None, **kw: Any) -> httpx.Response:
        headers = {**kw.pop("headers", {}), **(user["headers"] if user else {})}
        r = await self.http.request(method, path, headers=headers, **kw)
        if not path.startswith("/__test__"):
            entry = {"journey": self.journey, "method": method, "path": path.split("?")[0], "status": r.status_code}
            if r.status_code >= 400:
                try:
                    entry["code"] = r.json().get("code")
                except ValueError:
                    pass
            self.requests.append(entry)
        return r

    async def test(self, name: str, **data: Any) -> dict:
        r = await self.http.post(f"/__test__/{name}", json=data)
        r.raise_for_status()
        return r.json()

    async def provider(self, **data: Any) -> dict:
        r = await self.http.post(f"{self.h.provider_url}/__control__", json=data)
        return r.json()

    async def provider_calls(self, op: str | None = None) -> int:
        return sum(1 for c in (await self.provider())["calls"] if op is None or c["op"] == op)

    async def set_clock(self, seconds: int) -> None:
        self.clock = seconds
        await self.test("clock", offset_seconds=seconds)

    def window(self, ago: int = 0) -> str:
        now = datetime.now(UTC) + timedelta(seconds=self.clock - ago)
        return datetime.fromtimestamp(int(now.timestamp()) // 300 * 300, UTC).isoformat()

    # --- users -----------------------------------------------------------------------------------------------------

    async def sign_in(self, sub: str) -> dict:
        token = (await self.test("id_token", sub=sub))["id_token"]
        registration = {  # a synthetic adult; versions as configured by the harness
            "date_of_birth": "1990-01-01",
            "terms_version": "test-terms-v1",
            "privacy_version": "test-privacy-v1",
        }
        r = await self.call("POST", f"{API}/auth/google", json={"id_token": token, "registration": registration})
        r.raise_for_status()
        body = r.json()
        return {
            "id": body["user"]["id"],
            "headers": {"Authorization": f"Bearer {body['access_token']}"},
            "refresh": body["refresh_token"],
        }

    async def authorize(self, u: dict, granted: bool = True, adult: bool | None = True) -> httpx.Response:
        body: dict[str, Any] = {"granted": granted, "disclosure_version": DISCLOSURE}
        if adult is not None and granted:
            body["age_18_or_over"] = adult
        return await self.call("PUT", f"{API}/me/location-authorization", u, json=body)

    async def adult(self, sub: str) -> dict:
        u = await self.sign_in(sub)
        (await self.authorize(u)).raise_for_status()
        return u

    # --- venues and presence ---------------------------------------------------------------------------------------

    async def cell(self, city: str, **kw: Any) -> httpx.Response:
        lat, lon = ANCHORS[city]
        cell = f"g1:{int((lat + 90) * 10)}:{int((lon + 180) * 10)}"
        return await self.call("GET", f"{API}/geofences?cell={cell}", **kw)

    async def venues(self, city: str) -> list[dict]:
        r = await self.cell(city)
        r.raise_for_status()
        return r.json()["venues"]

    async def crowd_venues(self, n: int = 6, city: str = "mumbai") -> list[dict]:
        """Catalogue venues in categories BestTime covers, with a locality, nearest to the city centre."""
        lat, lon = ANCHORS[city]
        rows = await self.db.fetch(
            "select id::text, name, ST_Y(location::geometry) lat, ST_X(location::geometry) lon from destinations d "
            "where status='active' and country_code='IN' and place_id is not null "
            "and category in ('museum','shopping_mall','monument','religious_site','art_gallery') "
            "and name ~ '^[A-Za-z][A-Za-z ]{7,40}$' "
            "order by location <-> ST_SetSRID(ST_MakePoint($1,$2),4326)::geography limit $3",
            lon,
            lat,
            n,
        )
        return [dict(r) for r in rows]

    def event(self, venue: dict, window: str | None = None, **over: Any) -> dict:
        return {
            "venue_id": venue["venue_id"],
            "event_id": str(uuid.uuid4()),
            "boundary_version": venue["boundary_version"],
            "event_type": "confirmed_presence",
            "observation_window": window or self.window(),
            "accuracy_band": "high",
            **over,
        }

    async def present(self, u: dict, body: dict) -> str:
        r = await self.call("POST", f"{API}/crowds/presence", u, json=body)
        return r.json()["status"] if r.status_code == 200 else f"{r.status_code}:{r.json().get('code')}"

    def contributor(self, u: dict, tag: str = "a") -> bytes:
        return hmac.new(secret(tag).encode(), f"{u['id']}|presence".encode(), hashlib.sha256).digest()

    async def rows(self, u: dict | None = None, tag: str = "a") -> tuple[int, int]:
        """(presence records, presence event hashes), for one account or in total."""
        out = []
        for table in ("venue_presence", "presence_events"):
            if u is None:
                out.append(await self.db.fetchval(f"select count(*) from {table}"))  # noqa: S608
            else:
                sql = f"select count(*) from {table} where contributor_hash = $1"  # noqa: S608
                out.append(await self.db.fetchval(sql, self.contributor(u, tag)))
        return out[0], out[1]

    async def mentions(self, user_id: str) -> dict[str, int]:
        """Rows anywhere outside the catalogue whose text form contains the account id."""
        tables = await self.db.fetch(
            "select schemaname s, tablename t from pg_tables where schemaname in ('public','sensitive')"
        )
        found = {}
        for row in tables:
            if row["t"] in CATALOGUE_TABLES:
                continue
            sql = f'select count(*) from "{row["s"]}"."{row["t"]}" x where x::text like $1'  # noqa: S608
            n = await self.db.fetchval(sql, f"%{user_id}%")
            if n:
                found[row["t"]] = n
        return found

    async def community(self, venue_id: str) -> dict:
        return (await self.call("GET", f"{API}/crowds/presence?destination_id={venue_id}")).json()

    async def conditions(self, venue_id: str, fetch: str = "cache", user: dict | None = None) -> dict:
        r = await self.call("GET", f"{API}/crowds/conditions?destination_id={venue_id}&fetch={fetch}", user)
        r.raise_for_status()
        return r.json()["items"][0]

    async def quiet(self, venue_id: str, fetch: str | None = None, user: dict | None = None) -> httpx.Response:
        extra = f"&fetch={fetch}" if fetch else ""
        return await self.call("GET", f"{API}/quiet-nearby?destination_id={venue_id}{extra}", user)

    async def credits(self) -> int:
        return await self.db.fetchval(
            "select coalesce(sum(coalesce(charged_credits, reserved_credits)),0)::int from besttime_usage"
        )

    async def clean(self) -> None:
        """Between journeys: provider healthy, no cached provider data, limits and clock reset."""
        await self.set_clock(0)
        await self.test("reset")
        await self.provider(reset=True)
        tables = await self.db.fetch("select tablename from pg_tables where tablename like 'besttime%'")
        await self.db.execute("truncate " + ", ".join(r["tablename"] for r in tables))
        await self.db.execute("truncate venue_presence, presence_events")


# --- Journeys -------------------------------------------------------------------------------------------------------


async def j1_first_time(x: Run) -> None:
    anon = await x.call("GET", f"{API}/me")
    x.check("unauthenticated profile refused", anon.status_code == 401, anon.status_code)
    u = await x.sign_in("j1-first")
    me = await x.call("GET", f"{API}/me", u)
    x.check("sign-in and profile", me.status_code == 200)
    home = await x.call("GET", f"{API}/explore", u)
    x.check("explore without location asks for it", home.json()["sections"][0]["availability"]["status"] != "available")
    lat, lon = ANCHORS["mumbai"]
    ex = await x.call("GET", f"{API}/explore?lat={lat}&lon={lon}", u)
    x.check(
        "explore with location returns venues", ex.status_code == 200 and len(ex.json()["sections"][1]["items"]) > 0
    )
    s = await x.call("GET", f"{API}/search?q=Mumbai&type=place", u)
    places = s.json().get("items", [])
    x.check("city search finds Mumbai", s.status_code == 200 and len(places) > 0, s.status_code)
    if places:
        pid = places[0]["place"]["id"]
        by_place = await x.call("GET", f"{API}/explore?place_id={pid}", u)
        x.check("explore by searched city", by_place.status_code == 200, by_place.status_code)
    venue = (await x.crowd_venues())[0]
    d = await x.call("GET", f"{API}/destinations/{venue['id']}", u)
    x.check("destination opens", d.status_code == 200 and d.json()["name"] == venue["name"], d.status_code)
    x.check("browsing spent nothing", await x.provider_calls() == 0 and await x.credits() == 0)
    before = await x.conditions(venue["id"])
    x.check("uncached crowd is unavailable, not quiet", before["status"] == "unavailable" and before["level"] is None)
    now = await x.conditions(venue["id"], "demand", u)
    x.check(
        "demanded crowd information is attributed BestTime data",
        now["source"] == "besttime" and now["status"] in ("observed", "estimated", "predicted"),
        {k: now.get(k) for k in ("status", "source", "reason", "level")},
    )
    spent = await x.credits()
    q = await x.quiet(venue["id"], "demand", u)
    body = q.json()
    x.check("quiet nearby answers", q.status_code == 200 and "alternatives" in body, q.status_code)
    used = await x.credits() - spent
    x.check("quiet nearby within 12 credits", used <= 12, used)
    x.note("journey 1 provider use", {"calls": await x.provider_calls(), "simulated_credits": await x.credits()})


async def j2_returning(x: Run) -> None:
    venue = (await x.crowd_venues())[0]
    a, b = await x.sign_in("j2-a"), await x.sign_in("j2-b")
    first = await x.conditions(venue["id"], "demand", a)
    calls, spent = await x.provider_calls(), await x.credits()
    x.check("first open retrieves", first["source"] == "besttime" and calls >= 1, {"calls": calls})
    for user, fetch in ((a, "cache"), (a, "demand"), (b, "demand"), (None, "cache")):
        again = await x.conditions(venue["id"], fetch, user)
        same = (again["source"], again["level"]) == (first["source"], first["level"])
        x.check(f"reopen ({fetch}, {'anon' if user is None else 'user'}) reuses shared cache", same, again)
    d = await x.call("GET", f"{API}/destinations/{venue['id']}", a)
    x.check("destination reopen", d.status_code == 200)
    x.check(
        "no further provider calls or credits",
        await x.provider_calls() == calls and await x.credits() == spent,
        {"calls": await x.provider_calls(), "credits": await x.credits()},
    )


async def j3_intercity(x: Run) -> None:
    u = await x.adult("j3-traveller")
    r1 = await x.cell("mumbai")
    mumbai = r1.json()["venues"]
    x.check("initial regional coverage", r1.status_code == 200 and len(mumbai) > 0, len(mumbai))
    r304 = await x.cell("mumbai", headers={"If-None-Match": r1.headers["etag"]})
    x.check("unchanged cell revalidates with 304", r304.status_code == 304, r304.status_code)
    pune = await x.venues("pune")
    x.check(
        "moving region returns a different venue set",
        len(pune) > 0 and not {v["venue_id"] for v in mumbai} & {v["venue_id"] for v in pune},
    )
    x.check("confirm at Mumbai venue", await x.present(u, x.event(mumbai[0])) == "accepted")
    await x.set_clock(1800)
    x.check("confirm at Pune replaces Mumbai", await x.present(u, x.event(pune[0])) == "accepted")
    x.check("one current record", (await x.rows(u))[0] == 1)
    where = await x.db.fetchval("select destination_id::text from venue_presence")
    x.check("record is the latest venue", where == pune[0]["venue_id"])
    for k in (2, 3):
        await x.set_clock(1800 * k)
        hb = x.event(pune[0], event_type="presence_heartbeat")
        x.check(f"heartbeat {k - 1}", await x.present(u, hb) == "accepted")
    x.check("heartbeats keep one record", (await x.rows(u))[0] == 1)
    expires = await x.db.fetchval("select expires_at from venue_presence")
    left_at = datetime.now(UTC) + timedelta(seconds=x.clock)
    x.check("record expires within 45 minutes of leaving", expires - left_at <= timedelta(minutes=45), str(expires))
    await x.set_clock(x.clock + 46 * 60)
    x.check("expired record no longer counts", expires <= datetime.now(UTC) + timedelta(seconds=x.clock))
    late = x.event(pune[0], x.window(ago=46 * 60), event_type="presence_heartbeat")
    x.check("heartbeat observed before leaving, delivered late, is stale", await x.present(u, late) == "stale")
    x.check("presence made no provider call", await x.provider_calls() == 0 and await x.credits() == 0)


async def j4_unsupported(x: Run) -> None:
    venue = (await x.crowd_venues())[0]
    await x.provider(unsupported=[venue["name"]])
    u = await x.sign_in("j4")
    d = await x.call("GET", f"{API}/destinations/{venue['id']}", u)
    x.check("unsupported venue stays discoverable", d.status_code == 200)
    c = await x.conditions(venue["id"], "demand", u)
    x.check(
        "crowd shown as unavailable with a reason",
        c["status"] == "unavailable" and c["level"] is None and c["reason"],
        {k: c.get(k) for k in ("status", "level", "reason", "source")},
    )
    calls = await x.provider_calls()
    for _ in range(5):
        await x.conditions(venue["id"], "demand", u)
    x.check("negative cache stops repeated matching", await x.provider_calls() == calls, await x.provider_calls())
    q = await x.quiet(venue["id"], "demand", u)
    alts = q.json().get("alternatives", [])
    x.check("alternatives still offered", q.status_code == 200 and len(alts) > 0, q.status_code)
    bad = [
        a
        for a in alts
        if a.get("verification") == "verified_quieter"
        or (a["crowd"]["status"] == "unavailable" and a.get("verification") != "unverified")
    ]
    x.check("no quieter claim against an origin without crowd data", not bad, [a.get("verification") for a in bad])


async def j5_poor_connectivity(x: Run) -> None:
    u = await x.adult("j5")
    venues = await x.venues("mumbai")
    r = await x.cell("mumbai")
    try:
        async with httpx.AsyncClient(base_url="http://127.0.0.1:9", timeout=1) as down:
            await down.get(f"{API}/geofences")
        x.check("network interruption simulated", False)
    except httpx.HTTPError:
        x.check("network interruption simulated", True)
    # Events observed while offline, delivered after reconnection (the client queue itself is covered by Stage G).
    queued = x.event(venues[0], x.window(ago=20 * 60))
    expired = x.event(venues[1], x.window(ago=45 * 60))
    x.check("event inside the queue window is accepted", await x.present(u, queued) == "accepted")
    x.check("retry with the same event id is a duplicate", await x.present(u, queued) == "duplicate")
    x.check("event past the queue window is stale", await x.present(u, expired) == "stale")
    older = x.event(venues[1], x.window(ago=30 * 60))
    x.check("older event for another venue cannot replace newer", await x.present(u, older) == "superseded")
    earlier = x.event(venues[0], x.window(ago=25 * 60))
    x.check("older event for the same venue changes nothing", await x.present(u, earlier) == "too_soon")
    x.check("still one record", (await x.rows(u))[0] == 1)
    revalidated = await x.cell("mumbai", headers={"If-None-Match": r.headers["etag"]})
    x.check("cached regional data revalidates after reconnection", revalidated.status_code == 304)


async def j6_withdrawal(x: Run) -> None:
    venues = await x.venues("mumbai")
    for scenario in ("online", "offline"):
        u = await x.adult(f"j6-{scenario}")
        x.check(f"{scenario}: presence confirmed", await x.present(u, x.event(venues[0])) == "accepted")
        queued = x.event(venues[1], x.window())
        if scenario == "offline":
            # The device withdraws while offline: the server has not been told, so it still holds the record.
            x.check("offline: server still holds data while withdrawal is pending", await x.rows(u) == (1, 1))
        r = await x.authorize(u, granted=False)
        x.check(f"{scenario}: withdrawal processed", r.status_code == 200 and r.json()["status"] == "revoked")
        x.check(f"{scenario}: records and event hashes deleted", await x.rows(u) == (0, 0), await x.rows(u))
        again = await x.authorize(u, granted=False)
        x.check(f"{scenario}: repeated withdrawal is idempotent", again.status_code == 200 and again.json() == r.json())
        status = await x.present(u, queued)
        x.check(f"{scenario}: queued event refused after withdrawal", status.startswith("403"), status)
        x.check(f"{scenario}: nothing recreated", await x.rows(u) == (0, 0))


async def j7_provider_down(x: Run) -> None:
    # Cold venues are in other cities, so Quiet Nearby around the warm Mumbai venue cannot have tried them already.
    venues = await x.crowd_venues(1)
    others = await x.crowd_venues(8, "pune")
    u = await x.sign_in("j7")
    warm = venues[0]
    first = await x.conditions(warm["id"], "demand", u)
    x.check("warm venue cached", first["source"] == "besttime", first)
    cold = iter(others)
    for mode in ("timeout", "rate_limited", "server_error", "malformed"):
        await x.test("reset")
        await x.provider(forecast=mode, live=mode, clear_calls=True)
        cached = await x.conditions(warm["id"], "demand", u)
        x.check(f"{mode}: cached information still served", cached["source"] == "besttime", cached.get("reason"))
        venue = next(cold)
        got = [await x.conditions(venue["id"], "demand", u) for _ in range(6)]
        x.check(
            f"{mode}: cold venue unavailable, never quiet",
            all(c["status"] == "unavailable" and c["level"] is None for c in got),
            [c["status"] for c in got],
        )
        calls = await x.provider_calls()
        x.check(f"{mode}: six demands for one venue make exactly 1 call", calls == 1, calls)
        d = await x.call("GET", f"{API}/destinations/{venue['id']}", u)
        q = await x.quiet(warm["id"], "demand", u)
        x.check(f"{mode}: discovery and Quiet Nearby keep working", d.status_code == 200 and q.status_code == 200)
    await x.test("reset")
    await x.provider(forecast="server_error", live="server_error", clear_calls=True)
    delhi = await x.crowd_venues(11, "delhi")
    for venue in delhi[:9]:
        await x.conditions(venue["id"], "demand", u)
    calls = await x.provider_calls()
    x.check("circuit breaker bounds calls across venues", calls <= 5, calls)
    x.note("simulated credits reserved or charged across failures", await x.credits())
    await x.test("reset")
    await x.provider(forecast="ok", live="ok", clear_calls=True)
    recovered = await x.conditions(delhi[0]["id"], "demand", u)
    x.note("previously failed venue right after recovery", {k: recovered.get(k) for k in ("status", "reason")})
    untouched = delhi[10]
    ok = await x.conditions(untouched["id"], "demand", u)
    x.check("untouched venue retrieves after recovery", ok["source"] == "besttime", ok.get("reason"))


async def j8_budget(x: Run) -> None:
    venues = await x.crowd_venues(4)
    u = await x.sign_in("j8")
    warm = venues[0]
    await x.conditions(warm["id"], "demand", u)
    previous = (await x.test("settings", besttime_forecast_daily_limit=0, besttime_forecast_monthly_limit=0))[
        "previous"
    ]
    calls, spent = await x.provider_calls(), await x.credits()
    blocked = await x.conditions(venues[1]["id"], "demand", u)
    x.check("paid retrieval blocked", blocked["status"] == "unavailable", blocked.get("reason"))
    q = await x.quiet(venues[2]["id"], "demand", u)
    x.check("quiet nearby still answers", q.status_code == 200)
    cached = await x.conditions(warm["id"], "demand", u)
    x.check("cached data still served", cached["source"] == "besttime")
    qc = await x.quiet(warm["id"])
    x.check("cached recommendations still work", qc.status_code == 200)
    browse = await x.call("GET", f"{API}/destinations/{venues[3]['id']}", u)
    x.check("browsing works", browse.status_code == 200)
    x.check(
        "no provider call and no credit after exhaustion",
        await x.provider_calls() == calls and await x.credits() == spent,
        {"calls": await x.provider_calls() - calls, "credits": await x.credits() - spent},
    )
    await x.test("settings", **previous)


async def j9_accounts(x: Run) -> None:
    venues = await x.venues("mumbai")
    a, b = await x.adult("j9-a"), await x.adult("j9-b")
    x.check("A confirms", await x.present(a, x.event(venues[0])) == "accepted")
    x.check("B confirms", await x.present(b, x.event(venues[1])) == "accepted")
    shared = x.event(venues[2], x.window())
    await x.authorize(b, granted=False)
    x.check("B's withdrawal leaves A untouched", await x.rows(a) == (1, 1), await x.rows(a))
    x.check("B has nothing", await x.rows(b) == (0, 0))
    x.check("event queued by B is refused for B", (await x.present(b, shared)).startswith("403"))
    me_a = await x.call("GET", f"{API}/me/location-authorization", a)
    x.check("A still authorized (no pending withdrawal carried over)", me_a.json()["status"] == "granted")
    export = await x.call("GET", f"{API}/me/export", b)
    x.check("B's export does not mention A", export.status_code == 200 and a["id"] not in export.text)
    dele = await x.call("POST", f"{API}/me/delete", a, json={"confirm": "DELETE"})
    x.check("A deleted", dele.status_code == 200 and dele.json()["deleted"] is True, dele.status_code)
    x.check("A's presence removed", await x.rows(a) == (0, 0))
    r = await x.call("GET", f"{API}/me", a)
    x.check("A's access token rejected", r.status_code == 401, r.status_code)
    r = await x.call("POST", f"{API}/auth/refresh", json={"refresh_token": a["refresh"]})
    x.check("A's refresh token rejected", r.status_code == 401, r.status_code)
    left = await x.mentions(a["id"])
    x.note("rows that still contain the deleted account id", left)
    x.check("only audit events keep the deleted id (documented retention)", set(left) <= {"audit_events"}, left)
    actions = await x.db.fetch(
        "select action, count(*) n from audit_events where actor_id::text = $1 group by action", a["id"]
    )
    x.note("retained audit actions for the deleted account", {r["action"]: r["n"] for r in actions})
    me_b = await x.call("GET", f"{API}/me", b)
    x.check("B unaffected by A's deletion", me_b.status_code == 200)


# --- Stage D, server side -------------------------------------------------------------------------------------------


async def stage_d(x: Run) -> None:
    venues = await x.venues("mumbai")
    v, other = venues[0], venues[1]
    plain = await x.sign_in("d-plain")
    status = await x.present(plain, x.event(v))
    x.check("no authorization: refused", status == "403:location_authorization_required", status)
    await x.authorize(plain, adult=None)
    status = await x.present(plain, x.event(v))
    x.check("granted without adult declaration: refused", status == "403:age_confirmation_required", status)
    await x.authorize(plain, adult=False)
    status = await x.present(plain, x.event(v))
    x.check("declared under 18: refused", status == "403:age_confirmation_required", status)
    x.check("refused events stored nothing", await x.rows() == (0, 0))

    # One record per account; heartbeats never add visitors; expiry. Display is off by default.
    users = [await x.adult(f"d-{i}") for i in range(10)]
    for u in users[:9]:
        await x.present(u, x.event(v))
    shown = await x.community(v["venue_id"])
    x.check("public display off by default", shown["reason"] == "display_disabled", shown)
    await x.test("settings", presence_public_enabled=True)
    for k in (1, 2, 3):
        await x.set_clock(k * 900)
        for u in users[:9]:
            await x.present(u, x.event(v, event_type="presence_heartbeat"))
    shown = await x.community(v["venue_id"])
    x.check("9 accounts with repeated heartbeats stay below the threshold of 10", shown["reason"] == "below_threshold")
    x.check("one record per account", (await x.rows())[0] == 9, await x.rows())
    await x.present(users[9], x.event(v))
    shown = await x.community(v["venue_id"])
    x.check("10th account reaches the band", shown["contributor_band"] == "10-24", shown)
    await x.set_clock(x.clock + 46 * 60)
    shown = await x.community(v["venue_id"])
    x.check("expired records excluded", shown["status"] == "insufficient_data", shown)
    await x.test("settings", presence_public_enabled=False)

    # Payload: coordinates are not part of the contract.
    await x.clean()
    u = users[0]
    body = {**x.event(v), "lat": 1.234567, "lon": 2.345678}
    status = await x.present(u, body)
    x.note("presence request carrying extra lat/lon fields", status)
    columns = await x.db.fetch(
        "select table_name, column_name from information_schema.columns where table_name in "
        "('venue_presence','presence_events') order by 1, 2"
    )
    names = [f"{c['table_name']}.{c['column_name']}" for c in columns]
    x.check(
        "presence tables have no coordinate column",
        not [n for n in names if any(k in n.split(".")[1] for k in ("lat", "lon", "geom", "location", "point"))],
        names,
    )
    x.check("extra coordinate fields are rejected", status.startswith("422"), status)

    # Concurrent duplicates.
    await x.clean()
    body = x.event(v)
    results = await asyncio.gather(*[x.present(u, body) for _ in range(10)])
    x.check("10 concurrent duplicates: one accepted", sorted(results).count("accepted") == 1, results)
    moves = [x.present(u, x.event(other if i % 2 else v)) for i in range(10)]
    await asyncio.gather(*moves)
    x.check("concurrent confirmations at two venues keep one record", (await x.rows(u))[0] == 1)
    status = await x.present(u, x.event(v, boundary_version="0" * 16))
    x.check("stale boundary version refused", status == "409:boundary_version_mismatch", status)
    status = await x.present(u, x.event(v, x.window(ago=-3600)))
    x.check("future observation refused", status == "422:observation_time_invalid", status)

    # Re-grant after withdrawal: the event hashes are gone, so an old queued event is judged on its age alone.
    await x.clean()
    body = x.event(v, x.window(ago=10 * 60))
    await x.present(u, body)
    await x.authorize(u, granted=False)
    await x.authorize(u)
    x.note("event sent before a withdrawal, replayed after a new grant", await x.present(u, body))

    # Races: ingestion against withdrawal, then against deletion.
    await x.clean()
    for how in ("withdrawal", "deletion"):
        leftovers, outcomes = 0, {}
        for i in range(25):
            await x.test("reset")
            racer = await x.adult(f"d-race-{how}-{i}")
            await x.present(racer, x.event(v))
            leave = (
                x.authorize(racer, granted=False)
                if how == "withdrawal"
                else x.call("POST", f"{API}/me/delete", racer, json={"confirm": "DELETE"})
            )
            calls = [x.present(racer, x.event(other if k % 2 else v)) for k in range(6)]
            calls.insert(i % 6, leave)
            for res in await asyncio.gather(*calls):
                key = res if isinstance(res, str) else f"leave:{res.status_code}"
                outcomes[key] = outcomes.get(key, 0) + 1
            leftovers += sum(await x.rows(racer))
        x.note(f"race outcomes: ingestion vs {how} (25 rounds, 6 events each)", outcomes)
        x.check(f"ingestion vs {how}: no rows left after 25 rounds", leftovers == 0, leftovers)
        x.check(f"ingestion vs {how}: every leave succeeded", outcomes.get("leave:200") == 25, outcomes)
        x.check(f"ingestion vs {how}: no server error", not [k for k in outcomes if k.startswith(("500", "leave:5"))])
    x.check("presence made no provider call", await x.provider_calls() == 0 and await x.credits() == 0)

    # Secret rotation with synthetic secrets: purge script, obsolete process refused, restart on the new secret.
    await x.clean()
    await x.present(u, x.event(v))
    rot = subprocess.run(
        [sys.executable, "scripts/rotate_contributor_secret.py", "--confirm"],
        cwd=BACKEND,
        env=x.h.env("b"),
        capture_output=True,
        text=True,
    )
    x.check("rotation script succeeds", rot.returncode == 0, rot.stdout[-300:])
    x.note("rotation script output", rot.stdout.strip().splitlines())
    x.check("rotation purged transient records", await x.rows() == (0, 0))
    x.check("rotation output shows no secret", "synthetic-contributor-secret" not in rot.stdout + rot.stderr)
    status = await x.present(u, x.event(v))
    x.check("process with the obsolete secret is refused", status == "503:crowd_contributions_not_configured", status)
    x.check("obsolete process wrote nothing", await x.rows() == (0, 0))
    x.h.stop()
    x.h.start("b")
    u = await x.sign_in("d-0")
    # d-0 withdrew and granted again above, so its events must carry the current consent generation (DEF-04).
    auth = (await x.call("GET", f"{API}/me/location-authorization", u)).json()
    status = await x.present(u, x.event(v, consent_generation=auth["consent_generation"]))
    x.check("process with the new secret accepts", status == "accepted", status)
    x.check("new record keyed with the new secret", await x.rows(u, "b") == (1, 1))
    await x.authorize(u, granted=False)
    x.check("withdrawal after rotation leaves nothing", await x.rows() == (0, 0))
    x.h.stop()
    x.h.start("a")
    await x.db.execute("delete from contributor_secret_epoch")


# --- Journey 10: demo smoke script and a synthetic map package ------------------------------------------------------


async def j10_maps(x: Run) -> None:
    r = await x.call("POST", f"{API}/auth/demo", json={"account": "admin"})
    admin = {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}
    base = f"{API}/internal/admin"
    source = {
        "key": "sprint45-synthetic",
        "name": "SYNTHETIC test package",
        "kind": "maps",
        "license_name": "TEST-ONLY",
        "attribution_text": "Synthetic test bytes, not a geographic map",
    }
    await x.call("POST", f"{base}/data-sources", admin, json=source)
    region = await x.call(
        "POST",
        f"{base}/maps/regions",
        admin,
        json={
            "slug": "sprint45-synthetic-south",
            "name": "SYNTHETIC South test region",
            "kind": "district",
            "country_code": "IN",
            "bounds": [73.9, 14.9, 74.2, 15.4],
            "boundary_quality": "bbox_only",
        },
    )
    x.check("synthetic region registered", region.status_code == 200, region.status_code)
    rid = region.json()["id"]
    payload = os.urandom(200_000)
    key = "sprint45/synthetic.pmtiles"
    (x.h.storage / "sprint45").mkdir(parents=True, exist_ok=True)
    (x.h.storage / key).write_bytes(payload)
    pkg = await x.call(
        "POST",
        f"{base}/maps/packages",
        admin,
        json={
            "region_id": rid,
            "kind": "basemap_2d",
            "version": 1,
            "tile_type": "mvt",
            "min_zoom": 0,
            "max_zoom": 14,
            "data_source_key": source["key"],
            "assets": [{"role": "tiles", "storage_key": key, "content_type": "application/vnd.pmtiles"}],
        },
    )
    x.check("synthetic package registered", pkg.status_code == 200, pkg.text[:200])
    pub = await x.call("POST", f"{base}/maps/packages/{pkg.json()['id']}/publish", admin)
    x.check("synthetic package published", pub.status_code == 200, pub.status_code)

    env = {**x.h.env(), "SMOKE_BASE_URL": x.h.url, "UV_OFFLINE": "1"}
    env.update({k: v for k, v in os.environ.items() if k.startswith("UV_")})
    smoke = subprocess.run(["bash", "scripts/smoke_demo_http.sh"], cwd=BACKEND, env=env, capture_output=True, text=True)
    lines = smoke.stdout.strip().splitlines()
    x.note("demo smoke script output", lines)
    x.check("existing demo smoke script passes", smoke.returncode == 0, lines)

    u = await x.call("POST", f"{API}/auth/demo", json={"account": "traveller"})
    user = {"headers": {"Authorization": f"Bearer {u.json()['access_token']}"}}
    man = (await x.call("GET", f"{API}/maps/regions/{rid}/manifest", user)).json()
    asset = man["assets"][0]
    url = asset["url"].removeprefix(x.h.url)
    got = await x.http.get(url)
    x.check(
        "download matches manifest size and SHA-256",
        got.content == payload
        and asset["size_bytes"] == len(got.content)
        and asset["sha256"] == hashlib.sha256(got.content).hexdigest(),
    )
    part = await x.http.get(url, headers={"Range": "bytes=100000-"})
    x.check("resume from offset", part.status_code == 206 and got.content[100_000:] == part.content, part.status_code)
    r = await x.http.get(url, headers={"Range": "bytes=900000-"})
    x.check("unsatisfiable range refused", r.status_code == 416, r.status_code)
    r = await x.http.get(url[:-4] + "AAAA")
    x.check("tampered download token refused", r.status_code == 403, r.status_code)
    r = await x.call("GET", f"{API}/maps/regions/{uuid.uuid4()}/manifest", user)
    x.check("unknown region: 404", r.status_code == 404, r.status_code)
    r = await x.call("GET", f"{API}/maps/regions/{rid}/manifest")
    x.check("manifest requires sign-in", r.status_code == 401, r.status_code)
    # The traveller bought a Trip Pass in the smoke script; `newcomer` is still Free.
    n = await x.call("POST", f"{API}/auth/demo", json={"account": "newcomer"})
    free = {"headers": {"Authorization": f"Bearer {n.json()['access_token']}"}}
    r = await x.call("GET", f"{API}/maps/terrain/manifest?region_id={rid}", free)
    x.check("free account cannot get terrain", r.status_code == 403, r.status_code)
    (x.h.storage / key).write_bytes(payload[:-1] + bytes([payload[-1] ^ 1]))
    changed = await x.http.get(url)
    x.check("corrupted file is detectable by checksum", hashlib.sha256(changed.content).hexdigest() != asset["sha256"])
    (x.h.storage / key).unlink()
    r = await x.http.get(url)
    x.check("missing file: 404", r.status_code == 404, r.status_code)


LIVE = {
    "J1": j1_first_time,
    "J2": j2_returning,
    "J3": j3_intercity,
    "J4": j4_unsupported,
    "J5": j5_poor_connectivity,
    "J6": j6_withdrawal,
    "J7": j7_provider_down,
    "J8": j8_budget,
    "J9": j9_accounts,
    "D": stage_d,
}


async def drive(x: Run, names: list[str], live: bool) -> None:
    async with httpx.AsyncClient(base_url=x.h.url, timeout=60) as http:
        x.http, x.db = http, await asyncpg.connect(x.h.dsn, server_settings={"search_path": "public,sensitive"})
        try:
            for name in names:
                x.journey = name
                if live:
                    await x.clean()
                try:
                    await (LIVE[name] if live else j10_maps)(x)
                except Exception as exc:  # noqa: BLE001 - a broken journey is a failed result, keep going
                    x.check("journey completed", False, f"{type(exc).__name__}: {exc}"[:300])
            x.journey = names[-1]
            egress = await x.test("egress")
            provider = await x.provider()
            x.check(
                "no outbound non-loopback connection",
                egress["refused"] == 0 and provider["refused_egress"] == 0,
                egress,
            )
        finally:
            await x.db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("names", nargs="*", default=[*LIVE, "J10"])
    parser.add_argument("--out", type=Path, default=DEFAULT_WORKDIR)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []
    requests: list[dict] = []
    notes: list[dict] = []
    live = [n for n in args.names if n in LIVE]
    groups = []
    if live:
        groups.append((Harness(args.out), live, True))
    if "J10" in args.names:
        demo = Harness(args.out, db="rova_s45_demo", template="empty", mode="demo", port=8767, provider_port=8768)
        groups.append((demo, ["J10"], False))
    for h, names, is_live in groups:
        h.stop()
        h.reset_db()
        try:
            if not is_live:
                subprocess.run(
                    [sys.executable, "-m", "app.demo.seed", "--reset"],
                    cwd=BACKEND,
                    env=h.env(),
                    check=True,
                    capture_output=True,
                )
            h.start()
            x = Run(h)
            asyncio.run(drive(x, names, is_live))
            checks += x.checks
            requests += x.requests
            notes += x.notes
        finally:
            h.stop()
            if not is_live:
                h.psql(f'drop database if exists "{h.db}" with (force)')
    failed = [c for c in checks if not c["ok"]]
    report = {
        "run_at": datetime.now(UTC).isoformat(),
        "journeys": args.names,
        "passed": len(checks) - len(failed),
        "failed": len(failed),
        "checks": checks,
        "notes": notes,
        "requests": requests,
    }
    name = "journeys_" + ("all" if len(args.names) > 4 else "_".join(args.names)) + ".json"
    (args.out / name).write_text(json.dumps(report, indent=1, default=str))
    print(f"passed={report['passed']} failed={report['failed']} requests={len(requests)} -> {args.out / name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
