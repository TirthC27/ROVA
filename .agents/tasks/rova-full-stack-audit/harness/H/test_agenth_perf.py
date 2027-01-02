"""Agent H audit harness (performance, caching, paid-provider consumption). NOT an application test.

Copied at run time into tests/besttime/ of the snapshot export under /tmp/rova-audit/h/src/backend, so the
repository fixtures apply: real PostgreSQL + PostGIS, Alembic schema, static JWKS, and the repository's own
BestTime FakeClient (`tests/besttime/test_service.py`). No real provider is ever called: the BestTime base URL is a
closed local port (audit_run.sh) and `service.set_client()` installs the fake before any demand request.

Every test records what it observed in TMP/H/measurements.jsonl. Assertions only check that a probe ran; the
recorded numbers are the evidence. Timings are in-process ASGI timings in the audit sandbox, not production figures.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import event, func, select, text

from app.core.config import get_settings
from app.core.db import get_engine
from app.domains.crowds.besttime import service
from app.domains.crowds.besttime.models import BestTimeDemand, BestTimeMapping, BestTimeUsage
from app.domains.crowds.besttime.types import BestTimeError
from tests import factories as f
from tests.besttime.test_service import GOA, FakeClient, PerVenueClient, fake  # noqa: F401 (fixture)
from tests.conftest import sign_in

OUT = Path(os.environ["AUDIT_TMP"]) / "H" / "measurements.jsonl"
P = "/api/v1"
COLA = (15.0469, 73.9750)
# Distinct, unrelated names so that the free alias rule (same real place) does not merge them.
WORDS = ["Reis Magos", "Aguada", "Chapora", "Corjuem", "Cabo Rama", "Tiracol", "Mormugao", "Alorna", "Rachol",
         "Nanus", "Sinquerim", "Halarn", "Colvale", "Khorjuve", "Betul", "Panaji", "Mapusa", "Ponda", "Sanguem",
         "Quepem", "Canacona", "Pernem", "Bicholim", "Sattari", "Dharbandora"]


def record(probe: str, **data) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a") as fh:
        fh.write(json.dumps({"probe": probe, **data}, default=str) + "\n")


class SqlCounter:
    """Counts SQL statements sent by the application engine while active."""

    def __init__(self) -> None:
        self.n = 0
        self.kinds: Counter = Counter()

    def _cb(self, conn, cursor, statement, params, context, executemany):  # noqa: ANN001, ARG002
        self.n += 1
        self.kinds[statement.split(None, 1)[0].upper()] += 1

    def __enter__(self) -> SqlCounter:
        event.listen(get_engine().sync_engine, "before_cursor_execute", self._cb)
        return self

    def __exit__(self, *exc) -> None:  # noqa: ANN002
        event.remove(get_engine().sync_engine, "before_cursor_execute", self._cb)


async def timed_get(client, url, params=None, headers=None):  # noqa: ANN001, ANN201
    with SqlCounter() as c:
        t = time.perf_counter()
        r = await client.get(url, params=params, headers=headers)
        ms = (time.perf_counter() - t) * 1000
    return r, {"status": r.status_code, "sql": c.n, "sql_kinds": dict(c.kinds), "bytes": len(r.content),
               "ms_sandbox": round(ms, 1)}


async def plus_user(client, session, sub: str) -> dict:  # noqa: ANN001
    admin = await sign_in(client, sub + "-admin", name="Admin")
    await f.make_role(session, admin["user"]["id"])
    u = await sign_in(client, sub, name="Plus")
    r = await client.post(f"{P}/internal/admin/entitlements/grant", headers=admin["headers"],
                          json={"user_id": u["user"]["id"], "ends_at": "2099-01-01T00:00:00Z", "reason": "TEST audit H"})
    assert r.status_code == 200, r.text
    return u


async def fort(session, name: str, lat: float, lon: float, photo: bool = False, category: str = "fort"):  # noqa: ANN001, ANN201
    did = await f.destination(session, name, lat, lon, category, photo=photo)
    await f.raw(session, "update destinations set name = :n, locality = 'Testville', admin_region = 'Goa' where id = :i",
                n=name, i=did)
    await session.commit()
    return did


async def usage(session) -> dict:  # noqa: ANN001
    rows = (await session.execute(select(BestTimeUsage.operation, BestTimeUsage.status,
                                         func.coalesce(BestTimeUsage.charged_credits, BestTimeUsage.reserved_credits))))
    out = {"rows": 0, "credits_counted": 0, "by_op": Counter(), "by_status": Counter()}
    for op, st, cr in rows.all():
        out["rows"] += 1
        out["credits_counted"] += int(cr or 0)
        out["by_op"][op] += 1
        out["by_status"][st] += 1
    out["by_op"], out["by_status"] = dict(out["by_op"]), dict(out["by_status"])
    await session.commit()
    return out


def calls(fk: FakeClient) -> dict:
    return dict(Counter(op for op, _ in fk.calls))


# ---------------------------------------------------------------------------------------------------------------
# H01: SQL statements, payload bytes and sandbox timing per Android-used endpoint, at 20 and 200 destinations
# ---------------------------------------------------------------------------------------------------------------


async def test_h01_query_counts_per_endpoint(client, session):  # noqa: ANN001
    plus = await plus_user(client, session, "h01-plus")
    savers = [await sign_in(client, f"h01-saver-{i}", name=f"Saver {i}") for i in range(3)]

    async def seed(start: int, n: int) -> list:
        ids = []
        for i in range(start, start + n):
            ids.append(await f.destination(session, f"Q{i}", COLA[0] + 0.0004 * (i % 40), COLA[1] + 0.0004 * (i // 40),
                                           photo=(i % 2 == 0), hidden_gem=(i % 10 == 0)))
        for d in ids[::3]:
            await f.raw(session, "insert into crowd_conditions (destination_id,status,level,basis,confidence,as_of,"
                        "valid_until) values (:d,'estimated','low','rova_contributor_sample','low',now(),"
                        "now() + interval '30 minutes') on conflict do nothing", d=d)
        await session.commit()
        return ids

    ids = await seed(0, 20)
    for s in savers:
        for d in ids[:3]:
            assert (await client.put(f"{P}/wishlist/{d}", headers=s["headers"])).status_code == 200
    ll = {"lat": COLA[0], "lon": COLA[1]}
    bbox = f"{COLA[1] - 0.05},{COLA[0] - 0.05},{COLA[1] + 0.05},{COLA[0] + 0.05}"

    def endpoints(all_ids: list) -> list:
        H = plus["headers"]
        return [
            ("GET /environment", f"{P}/environment", None, None),
            ("GET /me (signed in)", f"{P}/me", None, H),
            ("GET /entitlements (Plus)", f"{P}/entitlements", None, H),
            ("GET /explore (anonymous)", f"{P}/explore", ll, None),
            ("GET /explore (signed-in Plus)", f"{P}/explore", ll, H),
            ("GET /explore/hidden-gems limit=50 (Android hero and stack)", f"{P}/explore/hidden-gems", {**ll, "limit": 50}, H),
            ("GET /explore/hidden-gems limit=1", f"{P}/explore/hidden-gems", {**ll, "limit": 1}, H),
            ("GET /destinations/{id} (anonymous)", f"{P}/destinations/{all_ids[0]}", None, None),
            ("GET /destinations/{id} (signed in)", f"{P}/destinations/{all_ids[0]}", None, H),
            ("GET /destinations radius 12 km limit 50 (map discovery)", f"{P}/destinations",
             {**ll, "radius_m": 12000, "limit": 50}, None),
            ("GET /search q=TEST", f"{P}/search", {"q": "TEST"}, None),
            ("GET /quiet-nearby destination_id fetch=cache", f"{P}/quiet-nearby",
             {"destination_id": str(all_ids[0]), "fetch": "cache"}, H),
            ("GET /quiet-nearby lat/lon", f"{P}/quiet-nearby", ll, None),
            ("GET /crowds/conditions 1 id", f"{P}/crowds/conditions", {"destination_id": [str(all_ids[0])]}, None),
            ("GET /crowds/conditions 50 ids", f"{P}/crowds/conditions",
             {"destination_id": [str(x) for x in all_ids[:50]]}, None),
            ("GET /crowds/conditions bbox", f"{P}/crowds/conditions", {"bbox": bbox}, None),
            ("GET /crowds/heatmap bbox", f"{P}/crowds/heatmap", {"bbox": bbox}, None),
            ("GET /crowds/presence", f"{P}/crowds/presence", {"destination_id": str(all_ids[0])}, None),
            ("GET /local-awareness lat/lon", f"{P}/local-awareness", ll, None),
            ("GET /footprints/community lat/lon", f"{P}/footprints/community", ll, None),
            ("GET /wishlist", f"{P}/wishlist", {"limit": 100}, H),
        ]

    results: dict = {}
    for n_label in ("20", "200"):
        if n_label == "200":
            ids = ids + await seed(20, 180)
        all_ids = ids
        for label, url, params, headers in endpoints(all_ids):
            await client.get(url, params=params, headers=headers)  # warm-up (first-call effects)
            r, m = await timed_get(client, url, params, headers)
            extra = {}
            if label.startswith("GET /explore ("):
                body = r.json()
                extra = {"items_per_section": {s["key"]: len(s["items"]) for s in body["sections"]},
                         "freshness": body["freshness"]}
            if label.startswith("GET /explore/hidden-gems"):
                extra = {"items": len(r.json().get("items", []))}
            results.setdefault(label, {})[n_label] = {**m, **extra}
            record("H01", destinations=n_label, endpoint=label, **m, **extra)
    record("H01-summary", scaling={k: {n: v[n]["sql"] for n in v} for k, v in results.items()})
    assert results


# ---------------------------------------------------------------------------------------------------------------
# H02: replay of the Android request sequence for startup, Explore, the Quiet Nearby tab, refresh and crowd sheet
# ---------------------------------------------------------------------------------------------------------------


async def test_h02_journey_replay_provider_calls(client, session, fake):  # noqa: ANN001, F811
    fk = PerVenueClient(delay=0)
    service.set_client(fk)
    names = ["Reis Magos", "Aguada", "Chapora", "Corjuem", "Cabo Rama", "Tiracol"]
    ids = [await fort(session, n, GOA[0] + 0.0003 * i, GOA[1], photo=(i in (0, 1))) for i, n in enumerate(names)]
    savers = [await sign_in(client, f"h02-saver-{i}", name=f"Saver {i}") for i in range(3)]
    for s in savers:
        for d in ids[:2]:
            assert (await client.put(f"{P}/wishlist/{d}", headers=s["headers"])).status_code == 200
    u = await sign_in(client, "h02-user", name="Journey")
    H = u["headers"]
    ll = {"lat": GOA[0], "lon": GOA[1]}
    fetched_details: set = set()

    async def step(name: str, reqs: list) -> dict:
        before_calls, before_usage = len(fk.calls), await usage(session)
        sql = 0
        out = []
        for method_url, params in reqs:
            r, m = await timed_get(client, method_url, params, H)
            sql += m["sql"]
            out.append(r)
        after = await usage(session)
        rec = {"step": name, "http_requests": len(reqs), "sql_statements": sql,
               "provider_calls": dict(Counter(op for op, _ in fk.calls[before_calls:])),
               "credits_counted_delta": after["credits_counted"] - before_usage["credits_counted"],
               "urls": [u_ for u_, _ in reqs]}
        record("H02", **rec)
        return {"rec": rec, "responses": out}

    def credited(item: dict) -> bool:
        ph = item.get("primary_photo")
        return bool(ph and ph.get("author") and ph.get("attribution"))

    # 1. Startup (signed in): environment, entitlements, Explore
    await step("startup: GET /environment, GET /me, GET /entitlements",
               [(f"{P}/environment", None), (f"{P}/me", None), (f"{P}/entitlements", None)])
    ex = await step("Explore tab: GET /explore", [(f"{P}/explore", ll)])
    favs = next(s for s in ex["responses"][0].json()["sections"] if s["key"] == "nearby_favourites")["items"]
    hero = next((x for x in favs if credited(x)), favs[0] if favs else None)
    assert hero is not None, "no nearby favourite: hero needed for the Quiet Nearby demand path"

    async def quiet_tab(label: str, fetch: str) -> None:
        first = await step(f"{label}: GET /explore + GET /quiet-nearby hero fetch={fetch}",
                           [(f"{P}/explore", ll), (f"{P}/quiet-nearby", {"destination_id": hero["id"], "fetch": fetch})])
        carousel = [hero] + [x for x in favs if x["id"] != hero["id"] and credited(x)]
        pages = [first["responses"][1].json()]
        rest = [(f"{P}/quiet-nearby", {"destination_id": p["id"], "fetch": "cache"}) for p in carousel[1:3]]
        if rest:
            more = await step(f"{label}: carousel prefetch (fetch=cache)", rest)
            pages += [r.json() for r in more["responses"]]
        credited_favs = {x["id"] for x in favs if credited(x)}
        missing = []
        for pg in pages:
            hero_id = pg.get("origin_destination_id")
            alts = [a for a in pg["alternatives"] if a["destination_id"] != hero_id][:3]
            for a in alts:
                if a["destination_id"] not in credited_favs and a["destination_id"] not in fetched_details:
                    fetched_details.add(a["destination_id"])
                    missing.append((f"{P}/destinations/{a['destination_id']}", None))
        await step(f"{label}: photo fan-out GET /destinations/{{id}} for alternatives without credited photo", missing)

    await quiet_tab("Quiet Nearby first open", "demand")
    for i in range(3):
        await quiet_tab(f"Quiet Nearby pull-to-refresh #{i + 1}", "demand")
    for i in range(3):
        await step(f"Crowd sheet open #{i + 1} for the hero (detail, conditions cache, conditions demand, presence)",
                   [(f"{P}/destinations/{hero['id']}", None),
                    (f"{P}/crowds/conditions", {"destination_id": [hero["id"]]}),
                    (f"{P}/crowds/conditions", {"destination_id": [hero["id"]], "fetch": "demand"}),
                    (f"{P}/crowds/presence", {"destination_id": hero["id"]})])
    # Next local hour: single-flight hour markers and live cache expire.
    await session.execute(text("delete from besttime_inflight"))
    await session.execute(text("update besttime_venues set live_valid_until = now() - interval '1 minute'"))
    await session.commit()
    await quiet_tab("Quiet Nearby pull-to-refresh after the hour changed", "demand")
    await step("Crowd sheet open for the hero after the hour changed",
               [(f"{P}/crowds/conditions", {"destination_id": [hero["id"]]}),
                (f"{P}/crowds/conditions", {"destination_id": [hero["id"]], "fetch": "demand"})])
    record("H02-total", provider_calls=calls(fk), usage=await usage(session))


# ---------------------------------------------------------------------------------------------------------------
# H03: how fast routine crowd-sheet opens use the default limits (per-IP/user abuse limits and the shared budget)
# ---------------------------------------------------------------------------------------------------------------


async def test_h03a_single_user_distinct_destinations(client, session, fake):  # noqa: ANN001, F811
    fk = PerVenueClient(delay=0)
    service.set_client(fk)
    u = await sign_in(client, "h03a", name="Opener")
    reasons = []
    for i in range(25):
        d = await fort(session, WORDS[i], GOA[0] + 0.0003 * (i % 5), GOA[1] + 0.0003 * (i // 5))
        r = await client.get(f"{P}/crowds/conditions", params={"destination_id": str(d), "fetch": "demand"},
                             headers=u["headers"])
        it = r.json()["items"][0]
        reasons.append({"open": i + 1, "status": it["status"], "reason": it.get("reason"), "calls_so_far": len(fk.calls)})
    s = get_settings()
    record("H03a", limits={"user_daily_triggers": s.besttime_user_daily_triggers,
                           "ip_hourly_triggers": s.besttime_ip_hourly_triggers,
                           "forecast_daily_limit": s.besttime_forecast_daily_limit},
           opens=reasons, provider_calls=calls(fk), usage=await usage(session))


async def test_h03b_shared_daily_budget(client, session, fake, monkeypatch):  # noqa: ANN001, F811
    s = get_settings()
    monkeypatch.setattr(s, "besttime_user_daily_triggers", 10_000)
    monkeypatch.setattr(s, "besttime_ip_hourly_triggers", 10_000)
    fk = PerVenueClient(delay=0)
    service.set_client(fk)
    opens = []
    first_blocked = None
    users = [await sign_in(client, f"h03b-{i}", name=f"User {i}") for i in range(5)]
    for i in range(25):
        d = await fort(session, WORDS[i], GOA[0] + 0.0003 * (i % 5), GOA[1] + 0.0003 * (i // 5))
        u = users[i % 5]
        r = await client.get(f"{P}/crowds/conditions", params={"destination_id": str(d), "fetch": "demand"},
                             headers=u["headers"])
        it = r.json()["items"][0]
        opens.append({"open": i + 1, "status": it["status"], "reason": it.get("reason")})
        if first_blocked is None and it.get("reason") == "budget_limited":
            first_blocked = i + 1
    # A previously matched destination whose live reading expired: another user asks for it after exhaustion.
    await session.execute(text("update besttime_venues set live_valid_until = now() - interval '1 minute'"))
    await session.commit()
    first_id = (await session.execute(select(BestTimeMapping.destination_id).where(BestTimeMapping.state == "matched")
                                      .limit(1))).scalar()
    late = await sign_in(client, "h03b-late", name="Late")
    r = await client.get(f"{P}/crowds/conditions", params={"destination_id": str(first_id), "fetch": "demand"},
                         headers=late["headers"])
    record("H03b", forecast_daily_limit=s.besttime_forecast_daily_limit, first_budget_limited_open=first_blocked,
           opens=opens, late_user_on_matched_destination=r.json()["items"][0], provider_calls=calls(fk),
           usage=await usage(session))


# ---------------------------------------------------------------------------------------------------------------
# H04: repeated opens of one destination; demand counter inflation
# ---------------------------------------------------------------------------------------------------------------


async def test_h04_repeated_opens_same_destination(client, session, fake):  # noqa: ANN001, F811
    fk = PerVenueClient(delay=0)
    service.set_client(fk)
    d = await fort(session, "Reis Magos", *GOA)
    u = await sign_in(client, "h04", name="Repeat")
    for _ in range(5):
        await client.get(f"{P}/crowds/conditions", params={"destination_id": str(d), "fetch": "demand"}, headers=u["headers"])
    within_hour = calls(fk)
    await session.execute(text("update besttime_venues set live_valid_until = now() - interval '1 minute'"))
    await session.commit()
    await client.get(f"{P}/crowds/conditions", params={"destination_id": str(d), "fetch": "demand"}, headers=u["headers"])
    after_expiry = calls(fk)
    for _ in range(54):
        await client.get(f"{P}/crowds/conditions", params={"destination_id": str(d), "fetch": "demand"}, headers=u["headers"])
    demand = (await session.execute(select(func.sum(BestTimeDemand.requests)).where(BestTimeDemand.destination_id == d))).scalar()
    s = get_settings()
    record("H04", opens_within_hour=5, provider_calls_within_hour=within_hour, provider_calls_after_live_expiry=after_expiry,
           total_opens_by_one_user=60, besttime_demand_requests_recorded=int(demand or 0),
           hot_threshold_7d=s.besttime_hot_venue_requests_7d, refresh_days_normal=s.besttime_typical_refresh_days,
           refresh_days_hot=s.besttime_typical_refresh_days_hot, final_provider_calls=calls(fk),
           usage=await usage(session))


# ---------------------------------------------------------------------------------------------------------------
# H05: failing provider: does a failure or a retry make more paid calls?
# ---------------------------------------------------------------------------------------------------------------


async def test_h05_failures_and_retries(client, session, fake):  # noqa: ANN001, F811
    out = {}
    # (a) forecast fails with a server error; the user retries five times.
    fake.forecast = BestTimeError("server", "fake 500", charged=False)
    d1 = await fort(session, "Reis Magos", *GOA)
    reasons = []
    for _ in range(6):
        r = await client.get(f"{P}/crowds/conditions", params={"destination_id": str(d1), "fetch": "demand"})
        reasons.append(r.json()["items"][0].get("reason"))
    out["a_forecast_server_error"] = {"requests": 6, "provider_calls": calls(fake), "reasons": reasons}
    # (b) forecast ok, live times out after being sent (charged unknown); retried five times.
    fake.calls.clear()
    service.reset_state()
    fk = PerVenueClient(delay=0)
    fk.live_mode = BestTimeError("timeout", "fake timeout", charged=None)
    service.set_client(fk)
    d2 = await fort(session, "Aguada", GOA[0] + 0.0003, GOA[1])
    reasons = []
    for _ in range(6):
        r = await client.get(f"{P}/crowds/conditions", params={"destination_id": str(d2), "fetch": "demand"})
        reasons.append(r.json()["items"][0].get("reason"))
    out["b_live_timeout"] = {"requests": 6, "provider_calls": calls(fk), "reasons": reasons, "usage": await usage(session)}
    # (c) circuit breaker: distinct destinations, every forecast fails.
    service.reset_state()
    fc = FakeClient()
    fc.forecast = BestTimeError("server", "fake 500", charged=False)
    service.set_client(fc)
    reasons = []
    for i in range(8):
        d = await fort(session, f"Circuit Fort {i}", GOA[0] + 0.001 * (i + 2), GOA[1])
        r = await client.get(f"{P}/crowds/conditions", params={"destination_id": str(d), "fetch": "demand"})
        reasons.append(r.json()["items"][0].get("reason"))
    out["c_circuit"] = {"distinct_destinations": 8, "provider_calls": calls(fc), "reasons": reasons,
                        "threshold": get_settings().besttime_circuit_failure_threshold}
    record("H05", **out)


# ---------------------------------------------------------------------------------------------------------------
# H06: latency structure of demand requests (fake provider with a fixed delay)
# ---------------------------------------------------------------------------------------------------------------


async def test_h06_demand_latency_structure(client, session, fake):  # noqa: ANN001, F811
    delay = 0.4
    fk = PerVenueClient(delay=delay)
    fk.live_mode = "unavailable"  # alternatives stay unverified, so the bounded enrichment runs to its limit
    service.set_client(fk)
    names = ["Reis Magos", "Aguada", "Chapora", "Corjuem", "Cabo Rama", "Tiracol"]
    ids = [await fort(session, n, GOA[0] + 0.0003 * i, GOA[1]) for i, n in enumerate(names)]
    t = time.perf_counter()
    r = await client.get(f"{P}/quiet-nearby", params={"destination_id": str(ids[0]), "fetch": "demand"})
    qn_ms = (time.perf_counter() - t) * 1000
    qn_calls = list(fk.calls)
    fk.calls.clear()
    d = await fort(session, "Mormugao", GOA[0] + 0.0003 * 6, GOA[1])
    t = time.perf_counter()
    await client.get(f"{P}/crowds/conditions", params={"destination_id": str(d), "fetch": "demand"})
    cs_ms = (time.perf_counter() - t) * 1000
    cs_calls = list(fk.calls)
    t = time.perf_counter()
    await client.get(f"{P}/quiet-nearby", params={"destination_id": str(ids[0]), "fetch": "demand"})
    qn2_ms = (time.perf_counter() - t) * 1000
    record("H06", fake_delay_s=delay, quiet_nearby_demand={"status": r.status_code, "ms_sandbox": round(qn_ms),
           "sequential_provider_calls": len(qn_calls), "calls": qn_calls, "credits": (await usage(session))},
           crowd_sheet_demand={"ms_sandbox": round(cs_ms), "provider_calls": len(cs_calls), "calls": cs_calls},
           quiet_nearby_repeat_same_hour_ms=round(qn2_ms),
           besttime_timeout_seconds_default=get_settings().besttime_timeout_seconds,
           besttime_max_concurrency=get_settings().besttime_max_concurrency)


# ---------------------------------------------------------------------------------------------------------------
# H07: simultaneous users on distinct destinations (per-process concurrency limit) and DB pool use during a call
# ---------------------------------------------------------------------------------------------------------------


async def test_h07_simultaneous_users_distinct_destinations(client, session, fake):  # noqa: ANN001, F811
    state = {"inflight": 0, "max": 0, "pool_checked_out": [], "pool_checked_out_after_sleep": []}

    class Probe(PerVenueClient):
        async def forecast_new(self, q):  # noqa: ANN001, ANN201
            state["inflight"] += 1
            state["max"] = max(state["max"], state["inflight"])
            state["pool_checked_out"].append(get_engine().pool.checkedout())
            try:
                res = await super().forecast_new(q)
                state["pool_checked_out_after_sleep"].append(get_engine().pool.checkedout())
                return res
            finally:
                state["inflight"] -= 1

    fk = Probe(delay=0.5)
    service.set_client(fk)
    ids = [await fort(session, WORDS[i], GOA[0] + 0.0003 * (i % 4), GOA[1] + 0.0003 * (i // 4)) for i in range(8)]
    await session.commit()
    users = [await sign_in(client, f"h07-{i}", name=f"P{i}") for i in range(8)]
    t = time.perf_counter()
    rs = await asyncio.gather(*[client.get(f"{P}/crowds/conditions", params={"destination_id": str(d), "fetch": "demand"},
                                           headers=u["headers"]) for d, u in zip(ids, users, strict=True)])
    wall = (time.perf_counter() - t) * 1000
    # Same destination, 8 simultaneous users (single-flight).
    fk2 = PerVenueClient(delay=0.5)
    service.set_client(fk2)
    service.reset_state()
    d = await fort(session, WORDS[9], GOA[0] + 0.0003 * 5, GOA[1])
    await asyncio.gather(*[client.get(f"{P}/crowds/conditions", params={"destination_id": str(d), "fetch": "demand"},
                                      headers=u["headers"]) for u in users])
    record("H07", fake_delay_s=0.5, distinct_destinations=8, statuses=[r.status_code for r in rs],
           max_concurrent_forecast_calls=state["max"], wall_ms_sandbox=round(wall),
           pool_checked_out_at_call_start=state["pool_checked_out"], pool_checked_out_at_call_end=state["pool_checked_out_after_sleep"], pool_size=get_settings().db_pool_size,
           max_overflow=get_settings().db_max_overflow, same_destination_8_users_calls=calls(fk2))


# ---------------------------------------------------------------------------------------------------------------
# H08: freshness values on the wire
# ---------------------------------------------------------------------------------------------------------------


async def test_h08_freshness_values(client, session, fake):  # noqa: ANN001, F811
    from pydantic import ValidationError

    from app.domains.crowds import engine
    from app.domains.crowds.schemas import SourceReadingIn

    fk = PerVenueClient(delay=0)
    service.set_client(fk)
    d_short = await f.destination(session, "Short", *COLA)
    d_exp = await f.destination(session, "Expired", COLA[0] + 0.001, COLA[1])
    d_agg = await f.destination(session, "Aggregate", COLA[0] + 0.002, COLA[1])
    await f.raw(session, "insert into crowd_conditions (destination_id,status,level,basis,confidence,as_of,valid_until) "
                "values (:d,'estimated','low','rova_contributor_sample','low',now(),now() + interval '60 seconds')", d=d_short)
    await f.raw(session, "insert into crowd_conditions (destination_id,status,level,basis,confidence,as_of,valid_until) "
                "values (:d,'estimated','high','rova_contributor_sample','low',now() - interval '3 hours',"
                "now() - interval '2 hours')", d=d_exp)
    now = datetime.now(UTC)
    wm = get_settings().crowd_window_minutes
    ws = now.replace(second=0, microsecond=0) - timedelta(minutes=now.minute % wm) - timedelta(minutes=wm)
    await f.raw(session, "insert into crowd_aggregates (destination_id,window_start,window_minutes,contributor_count,"
                "suppressed,level) values (:d,:w,:m,12,false,'moderate')", d=d_agg, w=ws, m=wm)
    await session.commit()
    await engine.refresh_conditions(session)
    await session.commit()
    agg = (await f.raw(session, "select as_of, valid_until, status, basis from crowd_conditions where destination_id=:d",
                       d=d_agg))[0]

    def fr(body: dict) -> dict:
        x = body["freshness"]
        g, s_ = datetime.fromisoformat(x["generated_at"]), datetime.fromisoformat(x["stale_after"]) if x["stale_after"] else None
        return {"max_age_seconds": x["max_age_seconds"], "stale_after_minus_generated_s":
                (s_ - g).total_seconds() if s_ else None, "as_of": x["as_of"]}

    ll = {"lat": COLA[0], "lon": COLA[1]}
    out = {}
    ex = (await client.get(f"{P}/explore", params=ll)).json()
    out["explore"] = fr(ex)
    items = {i["id"]: i for s in ex["sections"] for i in s["items"]}
    out["explore_item_short_crowd"] = items.get(str(d_short), {}).get("crowd")
    out["explore_item_expired_crowd"] = items.get(str(d_exp), {}).get("crowd")
    out["destinations_page"] = fr((await client.get(f"{P}/destinations", params=ll)).json())
    out["crowds_conditions"] = fr((await client.get(f"{P}/crowds/conditions", params={"destination_id": [str(d_short)]})).json())
    bbox = f"{COLA[1] - 0.05},{COLA[0] - 0.05},{COLA[1] + 0.05},{COLA[0] + 0.05}"
    out["crowds_heatmap"] = fr((await client.get(f"{P}/crowds/heatmap", params={"bbox": bbox})).json())
    out["quiet_nearby"] = fr((await client.get(f"{P}/quiet-nearby", params=ll)).json())
    out["local_awareness"] = fr((await client.get(f"{P}/local-awareness", params=ll)).json())
    out["footprints_community"] = fr((await client.get(f"{P}/footprints/community", params=ll)).json())
    det = (await client.get(f"{P}/destinations/{d_short}")).json()
    out["destination_detail_has_freshness"] = "freshness" in det
    sr = (await client.get(f"{P}/search", params={"q": "TEST"})).json()
    out["search_has_freshness"] = "freshness" in sr
    out["contributor_estimate"] = {"as_of": agg[0], "valid_until": agg[1], "status": agg[2], "basis": agg[3],
                                   "validity_minutes": (agg[1] - agg[0]).total_seconds() / 60}
    # BestTime live reading (fake: live valid until the end of the current UTC hour)
    dl = await fort(session, "Reis Magos", *GOA)
    live = (await client.get(f"{P}/crowds/conditions", params={"destination_id": str(dl), "fetch": "demand"})).json()["items"][0]
    out["besttime_live_condition"] = {k: live.get(k) for k in ("status", "basis", "level", "as_of", "valid_until", "retrieved_at")}
    out["besttime_live_max_age_minutes"] = get_settings().besttime_live_max_age_minutes
    bounds = {}
    for v in (4, 5, 240, 241):
        try:
            SourceReadingIn(destination_id=dl, observed_at=now, valid_for_minutes=v, level="low")
            bounds[v] = "accepted"
        except ValidationError:
            bounds[v] = "rejected"
    out["source_reading_valid_for_minutes"] = bounds
    out["crowd_condition_validity_minutes_setting"] = get_settings().crowd_condition_validity_minutes
    record("H08", **out)


# ---------------------------------------------------------------------------------------------------------------
# H09: list, map, search, prefetch and cache-mode reads with the provider ENABLED (fake) must make no paid call
# ---------------------------------------------------------------------------------------------------------------


async def test_h09_non_demand_paths_make_no_paid_calls(client, session, fake):  # noqa: ANN001, F811
    fk = PerVenueClient(delay=0)
    service.set_client(fk)
    plus = await plus_user(client, session, "h09-plus")
    ids = [await fort(session, n, GOA[0] + 0.0003 * i, GOA[1], photo=True) for i, n in
           enumerate(["Reis Magos", "Aguada", "Chapora", "Corjuem"])]
    await f.raw(session, "update destinations set is_hidden_gem = true where id = :i", i=ids[1])
    await session.commit()
    H = plus["headers"]
    ll = {"lat": GOA[0], "lon": GOA[1]}
    bbox = f"{GOA[1] - 0.05},{GOA[0] - 0.05},{GOA[1] + 0.05},{GOA[0] + 0.05}"
    reqs = [
        (f"{P}/explore", ll), (f"{P}/explore/hidden-gems", {**ll, "limit": 50}), (f"{P}/destinations", {**ll, "limit": 50}),
        (f"{P}/destinations/{ids[0]}", None), (f"{P}/search", {"q": "Reis"}),
        (f"{P}/crowds/conditions", {"destination_id": [str(x) for x in ids]}), (f"{P}/crowds/conditions", {"bbox": bbox}),
        (f"{P}/crowds/heatmap", {"bbox": bbox}), (f"{P}/quiet-nearby", {"destination_id": str(ids[0]), "fetch": "cache"}),
        (f"{P}/quiet-nearby", {**ll, "fetch": "demand"}), (f"{P}/crowds/typical-week", {"destination_id": str(ids[0])}),
        (f"{P}/local-awareness", ll), (f"{P}/footprints/community", ll), (f"{P}/crowds/presence", {"destination_id": str(ids[0])}),
        (f"{P}/crowds/predictions", {"destination_id": str(ids[0])}),
    ]
    statuses = {}
    for url, params in reqs:
        r = await client.get(url, params=params, headers=H)
        statuses[f"{url.replace(P, '')} {json.dumps(params, sort_keys=True) if params else ''}"] = r.status_code
    no_calls = list(fk.calls)
    r = await client.get(f"{P}/crowds/typical-week", params={"destination_id": str(ids[2]), "fetch": "demand"}, headers=H)
    record("H09", requests=len(reqs), statuses=statuses, provider_calls_non_demand=no_calls,
           usage_rows_non_demand=0 if not no_calls else "see calls",
           typical_week_demand={"status": r.status_code, "provider_calls": [c for c in fk.calls if c not in no_calls]},
           usage=await usage(session))


# ---------------------------------------------------------------------------------------------------------------
# H10: duplicate requests (client retry after a lost response, or a resend while the first is in flight)
# ---------------------------------------------------------------------------------------------------------------


async def test_h10_duplicate_and_resent_requests(client, session, fake):  # noqa: ANN001, F811
    fk = PerVenueClient(delay=0.3)
    service.set_client(fk)
    d1 = await fort(session, "Reis Magos", *GOA)
    d2 = await fort(session, "Aguada", GOA[0] + 0.0003, GOA[1])
    params1 = {"destination_id": str(d1), "fetch": "demand"}
    await client.get(f"{P}/crowds/conditions", params=params1)
    await client.get(f"{P}/crowds/conditions", params=params1)
    sequential = calls(fk)
    fk.calls.clear()
    params2 = {"destination_id": str(d2), "fetch": "demand"}
    await asyncio.gather(client.get(f"{P}/crowds/conditions", params=params2),
                         client.get(f"{P}/crowds/conditions", params=params2))
    record("H10", sequential_duplicate_calls=sequential, concurrent_duplicate_calls=calls(fk))


# ---------------------------------------------------------------------------------------------------------------
# H11: side observation (for G): does the free alias rule treat names that differ only by a number as one place?
# ---------------------------------------------------------------------------------------------------------------


def test_h11_alias_rule_numbered_names() -> None:
    from app.domains.crowds.besttime import matching
    from app.domains.crowds.besttime.types import RovaVenue

    def v(name: str, lat: float) -> RovaVenue:
        return RovaVenue(destination_id=name, name=name, category="fort", lat=lat, lon=GOA[1], country_code="IN",
                         country_name="India", alt_names=(), localized_names={}, subcategory=None, admin_region="Goa",
                         locality="Testville", has_boundary=False, boundary_area_m2=None)

    pairs = [("Fort Number 00", "Fort Number 01"), ("Fort Number 00", "Fort Number 17"), ("Reis Magos", "Aguada"),
             ("Bastion 1", "Bastion 2")]
    out = {f"{a} | {b}": matching.are_aliases(v(a, GOA[0]), v(b, GOA[0] + 0.0003)) for a, b in pairs}
    record("H11", distance_m_approx=33, aliases=out)
