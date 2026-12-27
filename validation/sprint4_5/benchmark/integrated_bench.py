"""Sprint 4.5 Stage J: the six-category workload of `workload_mix.json` against one API worker, mock provider.

Reuses `backend/scripts/multiworker_bench.py` (server processes, resource sampling, venue selection, ledger) and its
`bench_server.py`. The API and this load generator are separate processes. No BestTime request is possible.

Usage (from backend/, after `createdb -T rova rova_bench`; rate limits off, as in the Sprint 3 measurements):
  ROVA_BENCH_DATABASE_URL=<scratch url> python ../validation/sprint4_5/benchmark/integrated_bench.py --out <file.json>

Phases per traffic pattern (concentrated in one country, dispersed over 14): the mix at 1, 10, 50 and 100 clients.
Then presence only: 1,000 submissions with 20 in flight and 600 paced at 10 per second (Sprint 3 method).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import sys
import time
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[2] / "backend"
sys.path.insert(0, str(BACKEND / "scripts"))
sys.path.insert(0, str(BACKEND))

import asyncpg  # noqa: E402
import httpx  # noqa: E402
import multiworker_bench as mb  # noqa: E402

cb = mb.cb
API = "/api/v1"
USERS = 1000
MIX = json.loads((HERE / "workload_mix.json").read_text())["stage_j_mix"]
COLD_SHARE = 0.2  # of demand requests: a venue nobody has retrieved yet (assumption)


def cell_id(lat: float, lon: float) -> str:
    return f"g1:{int((lat + 90) * 10)}:{int((lon + 180) * 10)}"


async def make_users(c: httpx.AsyncClient) -> list[dict]:
    """Synthetic accounts and sessions in the scratch database; tokens signed with the synthetic test key."""
    from app.core.security import issue_access_token

    ids = [(uuid.uuid4(), uuid.uuid4()) for _ in range(USERS)]
    conn = await asyncpg.connect(mb.pg_dsn(os.environ[cb.TARGET_ENV]))
    await conn.executemany("insert into users (id) values ($1)", [(u,) for u, _ in ids])
    await conn.executemany("insert into auth_sessions (id, user_id) values ($1, $2)", [(s, u) for u, s in ids])
    await conn.close()
    users = [{"Authorization": f"Bearer {issue_access_token(u, s)[0]}"} for u, s in ids]
    body = {"granted": True, "disclosure_version": "test-location-v1", "age_18_or_over": True}
    sem = asyncio.Semaphore(8)

    async def grant(h: dict) -> None:
        async with sem:
            (await c.put(f"{API}/me/location-authorization", json=body, headers=h)).raise_for_status()

    await asyncio.gather(*(grant(h) for h in users))
    return users


async def presence_venues(c: httpx.AsyncClient) -> tuple[dict, dict]:
    """(cells, venues) per traffic pattern, from the geofence cells a device would download."""
    anchors = cb.ANCHORS
    lat, lon = anchors[cb.HOT_COUNTRY]
    cells = {
        "concentrated": [cell_id(lat, lon), cell_id(lat, lon - 0.1), cell_id(lat + 0.1, lon)],
        "dispersed": [cell_id(a, b) for a, b in anchors.values()],
    }
    venues: dict[str, list[dict]] = {}
    for pattern, ids in cells.items():
        venues[pattern] = []
        for cell in ids:
            r = await c.get(f"{API}/geofences", params={"cell": cell})
            r.raise_for_status()
            venues[pattern] += r.json()["venues"][:50]
    return cells, venues


def presence_body(venue: dict) -> dict:
    return {
        "venue_id": venue["venue_id"],
        "event_id": str(uuid.uuid4()),
        "boundary_version": venue["boundary_version"],
        "event_type": "confirmed_presence",
        "observation_window": datetime.fromtimestamp(int(time.time()) // 300 * 300, UTC).isoformat(),
        "accuracy_band": "high",
    }


class Stats:
    def __init__(self) -> None:
        self.lat: dict[str, list[float]] = {}
        self.queries: dict[str, list[int]] = {}
        self.wire: dict[str, list[int]] = {}
        self.body: dict[str, list[int]] = {}
        self.status: dict[str, Counter] = {}
        self.outcomes: Counter = Counter()

    async def send(self, kind: str, c: httpx.AsyncClient, method: str, url: str, **kw: Any) -> httpx.Response | None:
        t0 = time.perf_counter()
        try:
            async with c.stream(method, url, **kw) as r:
                wire = sum([len(chunk) async for chunk in r.aiter_raw()])
                took = time.perf_counter() - t0
        except httpx.HTTPError as exc:
            self.status.setdefault(kind, Counter())[type(exc).__name__] += 1
            self.lat.setdefault(kind, []).append(time.perf_counter() - t0)
            return None
        self.lat.setdefault(kind, []).append(took)
        self.status.setdefault(kind, Counter())[str(r.status_code)] += 1
        self.queries.setdefault(kind, []).append(int(r.headers.get("x-bench-queries", 0)))
        self.wire.setdefault(kind, []).append(wire)
        return r

    def report(self, wall: float) -> dict:
        everything = [v for x in self.lat.values() for v in x]
        errors = sum(n for c in self.status.values() for k, n in c.items() if k not in ("200", "304"))
        mean = lambda v: round(sum(v) / len(v), 1) if v else None  # noqa: E731
        return {
            "requests": len(everything),
            "errors": errors,
            "error_rate": round(errors / len(everything), 4),
            "throughput_rps": round(len(everything) / wall, 1),
            "overall": cb.summary(everything),
            "latency": {k: cb.summary(v) for k, v in self.lat.items()},
            "status": {k: dict(v) for k, v in self.status.items()},
            "db_queries_avg": {k: mean(v) for k, v in self.queries.items()},
            "db_queries_max": {k: max(v) for k, v in self.queries.items()},
            "wire_body_bytes_avg": {k: mean(v) for k, v in self.wire.items()},
            "wire_body_bytes_max": {k: max(v) for k, v in self.wire.items()},
            "presence_outcomes": dict(self.outcomes),
        }


async def mix(srv: mb.Server, world: dict, pattern: str, clients: int, total: int, seed: int) -> dict:
    kinds, weights = list(MIX), list(MIX.values())
    pool = world["hot"] if pattern == "concentrated" else world["warm"]
    anchors = [cb.ANCHORS[cb.HOT_COUNTRY]] if pattern == "concentrated" else list(cb.ANCHORS.values())
    stats, out = Stats(), {}
    before = await mb.ledger()

    async def loop(n: int) -> None:
        rng = random.Random(seed * 1000 + n)
        etags: dict[str, str] = {}  # one device's cell cache
        async with mb.client(srv, 1) as c:
            for _ in range(total // clients):
                kind = rng.choices(kinds, weights)[0]
                user = rng.choice(world["users"])
                if kind == "cached_crowd_reads":
                    params = {"destination_id": rng.choice(pool)}
                    await stats.send(kind, c, "GET", mb.CONDITIONS, params=params)
                elif kind == "nearby_discovery":
                    lat, lon = rng.choice(anchors)
                    params = {
                        "lat": round(lat + rng.uniform(-0.02, 0.02), 5),
                        "lon": round(lon + rng.uniform(-0.02, 0.02), 5),
                    }
                    await stats.send(kind, c, "GET", f"{API}/destinations", params=params, headers=user)
                elif kind == "cache_only_quiet_nearby":
                    params = {"destination_id": rng.choice(pool), "fetch": "cache"}
                    await stats.send(kind, c, "GET", mb.QUIET, params=params, headers=user)
                elif kind == "geofence_cell_downloads":
                    cell = rng.choice(world["cells"][pattern])
                    headers = {"Accept-Encoding": "gzip"}
                    if cell in etags:
                        headers["If-None-Match"] = etags[cell]
                    r = await stats.send(kind, c, "GET", f"{API}/geofences", params={"cell": cell}, headers=headers)
                    if r is not None and r.status_code in (200, 304):
                        etags[cell] = r.headers["etag"]
                elif kind == "presence_submissions":
                    body = presence_body(rng.choice(world["venues"][pattern]))
                    await _presence(stats, c, body, user)
                else:
                    cold = world["cold"] and rng.random() < COLD_SHARE
                    did = world["cold"].pop() if cold else rng.choice(pool)
                    params = {"destination_id": did, "fetch": "demand"}
                    await stats.send(kind, c, "GET", mb.CONDITIONS, params=params, headers=user)

    async with mb.measured(srv, out):
        t0 = time.perf_counter()
        await asyncio.gather(*(loop(n) for n in range(clients)))
        wall = time.perf_counter() - t0
    d = mb.delta(before, await mb.ledger())
    looked = d["cache_hits"] + d["cache_misses"]
    geo = stats.status.get("geofence_cell_downloads", Counter())
    return (
        out
        | stats.report(wall)
        | {
            "besttime_mock": d,
            "crowd_cache_hit_ratio": round(d["cache_hits"] / looked, 4) if looked else None,
            "geofence_304_ratio": round(geo["304"] / sum(geo.values()), 4) if geo else None,
        }
    )


async def _presence(stats: Stats, c: httpx.AsyncClient, body: dict, user: dict) -> None:
    t0 = time.perf_counter()
    try:
        r = await c.post(f"{API}/crowds/presence", json=body, headers=user)
    except httpx.HTTPError as exc:
        stats.status.setdefault("presence_submissions", Counter())[type(exc).__name__] += 1
        stats.lat.setdefault("presence_submissions", []).append(time.perf_counter() - t0)
        return
    kind = "presence_submissions"
    stats.lat.setdefault(kind, []).append(time.perf_counter() - t0)
    stats.status.setdefault(kind, Counter())[str(r.status_code)] += 1
    stats.queries.setdefault(kind, []).append(int(r.headers.get("x-bench-queries", 0)))
    stats.wire.setdefault(kind, []).append(len(r.content))
    if r.status_code == 200:
        stats.outcomes[r.json()["status"]] += 1


async def presence_only(srv: mb.Server, world: dict, pattern: str, paced_rps: float | None) -> dict:
    conn = await asyncpg.connect(mb.pg_dsn(os.environ[cb.TARGET_ENV]))
    await conn.execute("truncate sensitive.venue_presence, sensitive.presence_events")
    await conn.close()
    stats, out, rng = Stats(), {}, random.Random(7)
    total = 600 if paced_rps else len(world["users"])
    queue = list(world["users"][:total])
    async with mb.client(srv, 20) as c, mb.measured(srv, out):
        t0 = time.perf_counter()
        if paced_rps:
            tasks = []
            for n, user in enumerate(queue):
                await asyncio.sleep(max(0.0, t0 + n / paced_rps - time.perf_counter()))
                body = presence_body(rng.choice(world["venues"][pattern]))
                tasks.append(asyncio.create_task(_presence(stats, c, body, user)))
            await asyncio.gather(*tasks)
        else:

            async def loop() -> None:
                while queue:
                    await _presence(stats, c, presence_body(rng.choice(world["venues"][pattern])), queue.pop())

            await asyncio.gather(*(loop() for _ in range(20)))
        wall = time.perf_counter() - t0
    return out | stats.report(wall)


async def run(args: argparse.Namespace) -> dict:
    v = await mb.venues(args.seed)
    result: dict = {
        "started_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "mix": MIX,
        "cold_share_of_demand": COLD_SHARE,
        "requests_per_level": args.requests,
        "runs": {},
    }
    await mb.wait_for_hour(8)
    async with mb.server(1, mb.cb.BACKEND) as srv:
        await mb.reset()
        result["warm"] = await mb.warm(srv, v["warm"])
        async with mb.client(srv, 8) as c:
            users = await make_users(c)
            cells, venues = await presence_venues(c)
        world = {**v, "users": users, "cells": cells, "venues": venues}
        await mix(srv, world, "dispersed", 10, 200, 1)  # warm-up, discarded
        for pattern in ("concentrated", "dispersed"):
            for n in args.clients:
                result["runs"][f"{pattern}_{n}"] = await mix(srv, world, pattern, n, args.requests, args.seed + n)
                print(f"mix {pattern} clients={n} done", flush=True)
            result["runs"][f"{pattern}_presence_20_inflight"] = await presence_only(srv, world, pattern, None)
        result["runs"]["dispersed_presence_paced_10rps"] = await presence_only(srv, world, "dispersed", 10)
        log = srv.log.read_text()
        result["server_log"] = {"tracebacks": log.count("Traceback"), "path": str(srv.log)}
    result["finished_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--clients", type=int, nargs="+", default=[1, 10, 50, 100])
    ap.add_argument("--requests", type=int, default=2000, help="per concurrency level")
    ap.add_argument("--seed", type=int, default=20261227)
    args = ap.parse_args()
    os.environ["ROVA_RATE_LIMIT_ENABLED"] = "false"
    os.environ["ROVA_ACCESS_TOKEN_TTL_SECONDS"] = "7200"  # noqa: S105 - a duration
    mb.setup()
    result = asyncio.run(run(args))
    Path(args.out).write_text(json.dumps(result, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
