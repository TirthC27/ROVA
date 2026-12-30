"""Read-API benchmark: search, explore, destination detail, cache-only Quiet Nearby and viewport conditions.

Complements `multiworker_bench.py` (crowd and paid paths). Same server launcher, scratch-database rules and resource
sampling. No provider request of any kind: every request here is cache-only.

Synthetic photos (one per destination near the benchmark points, clearly fake URLs and attribution) are inserted into
the scratch database so that photo enrichment and payload size are exercised; the restored catalogue has none.

Usage (from backend/, after `createdb -T rova rova_bench` and migrating it):
  ROVA_BENCH_DATABASE_URL=<scratch url> python scripts/api_mix_bench.py --workers 1 --clients 1 10 --out <file.json>
  ... --app-dir <other checkout>/backend   to serve another commit with the same harness
"""

from __future__ import annotations

import argparse
import asyncio
import gzip
import json
import os
import platform
import random
import subprocess
import sys
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import asyncpg
import httpx

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import crowd_benchmark as cb  # noqa: E402
import multiworker_bench as mb  # noqa: E402

POINTS = {  # dense and sparse areas of the catalogue
    "london": (51.5072, -0.1276),
    "manhattan": (40.7500, -73.9800),
    "paris": (48.8566, 2.3522),
    "mumbai": (19.0760, 72.8777),
    "goa": (15.4900, 73.8300),
}
SEARCH = {
    "short": ["be", "go", "st", "la", "sa", "pa"],
    "prefix": ["san", "par", "mon", "bea"],
    "ambiguous": ["fort", "beach", "lake", "museum"],
    "exact": ["Chapora Fort", "Eiffel Tower", "Central Park", "Hyde Park"],
    "misspelled": ["Chapora Frot", "Eifel Tower", "Calangut", "Centrl Park"],
    "long": ["Cola Beach South Goa", "Metropolitan Museum of Art", "Gateway of India Mumbai"],
}


async def prepare(seed: int) -> dict:
    """Destination ids near each point; synthetic primary photos for the ones that do not have one yet."""
    conn = await asyncpg.connect(mb.pg_dsn(os.environ[cb.TARGET_ENV]))
    try:
        ids: dict[str, list[str]] = {}
        for name, (lat, lon) in POINTS.items():
            rows = await conn.fetch(
                "select id from destinations where status = 'active' and ST_DWithin(location, "
                "ST_SetSRID(ST_MakePoint($2, $1), 4326)::geography, 15000) order by id limit 400",
                lat,
                lon,
            )
            ids[name] = [str(r["id"]) for r in rows]
        src = await conn.fetchval(
            "insert into data_sources (id, key, name, kind, license_name, attribution_text) "
            "values (gen_random_uuid(), 'bench-synthetic-photos', 'Synthetic benchmark photos', 'photos', 'CC0-1.0', "
            "'Synthetic benchmark photo (not a real image)') on conflict (key) do update set name = excluded.name "
            "returning id"
        )
        all_ids = [i for v in ids.values() for i in v]
        inserted = await conn.execute(
            "insert into destination_photos (id, destination_id, url, thumbnail_url, author, license_name, "
            "attribution_text, source_id, source_ref) "
            "select gen_random_uuid(), d::uuid, 'https://bench.invalid/' || d || '.jpg', "
            "'https://bench.invalid/t/' || d || '.jpg', "
            "'Synthetic author', 'CC0-1.0', 'Synthetic benchmark photo', $2, 'bench:' || d "
            "from unnest($1::text[]) d where not exists (select 1 from destination_photos p where "
            "p.destination_id = d::uuid)",
            all_ids,
            src,
        )
        await conn.execute("analyze destination_photos")
    finally:
        await conn.close()
    return {"ids": ids, "photos": inserted}


MIXES = {  # category weights (assumptions, BATCH3 § 8); every request is cache-only, never a provider call
    "read": {"search": 1, "explore": 1, "detail": 1, "quiet": 1, "viewport": 1},
    "launch": {
        "geofence": 15,
        "conditions": 15,
        "detail": 15,
        "explore": 10,
        "quiet": 10,
        "search": 10,
        "viewport": 10,
        "me": 5,
        "wishlist_list": 5,
        "wishlist_put": 5,
    },
    "search_heavy": {
        "geofence": 10,
        "conditions": 10,
        "detail": 15,
        "explore": 10,
        "quiet": 10,
        "search": 25,
        "viewport": 10,
        "me": 4,
        "wishlist_list": 3,
        "wishlist_put": 3,
    },
}


def _cell(lat: float, lon: float) -> str:
    return f"g1:{int((lat + 90) * 10)}:{int((lon + 180) * 10)}"


def one(kind: str, ids: dict[str, list[str]], rng: random.Random) -> tuple[str, str, str, dict]:
    """(category, method, url, params) for one request of `kind`."""
    names = list(POINTS)
    city = names[rng.randrange(len(names))]
    lat, lon = POINTS[city]
    if kind == "search":
        group = list(SEARCH)[rng.randrange(len(SEARCH))]
        params = {"q": rng.choice(SEARCH[group]), "type": "all"}
        if rng.random() < 0.5:
            params |= {"lat": lat, "lon": lon}
        return f"search_{group}", "GET", "/api/v1/search", params
    if kind == "explore":
        return "explore", "GET", "/api/v1/explore", {"lat": lat, "lon": lon, "radius_m": 25000}
    if kind == "detail":
        return "detail", "GET", f"/api/v1/destinations/{rng.choice(ids[city])}", {}
    if kind == "quiet":
        return "quiet_cache", "GET", "/api/v1/quiet-nearby", {"destination_id": rng.choice(ids[city])}
    if kind == "viewport":
        d = 0.25
        return "viewport", "GET", "/api/v1/crowds/conditions", {"bbox": f"{lon - d},{lat - d},{lon + d},{lat + d}"}
    if kind == "conditions":
        return (
            "conditions",
            "GET",
            "/api/v1/crowds/conditions",
            [("destination_id", i) for i in rng.sample(ids[city], 10)],
        )
    if kind == "geofence":
        return (
            "geofence",
            "GET",
            "/api/v1/geofences",
            {"cell": _cell(lat + rng.uniform(-0.2, 0.2), lon + rng.uniform(-0.2, 0.2))},
        )
    if kind == "me":
        return "me", "GET", "/api/v1/me", {}
    if kind == "wishlist_list":
        return "wishlist_list", "GET", "/api/v1/wishlist", {}
    if kind == "wishlist_put":
        return "wishlist_put", "PUT", f"/api/v1/wishlist/{rng.choice(ids[city])}", {}
    raise ValueError(kind)


def plan(ids: dict[str, list[str]], n: int, rng: random.Random, mix: str = "read") -> list[tuple[str, str, str, dict]]:
    weights = MIXES[mix]
    kinds = [k for k, w in weights.items() for _ in range(w)]
    if mix == "read":  # the batch 2 order: equal shares in a fixed rotation
        return [one(kinds[i % len(kinds)], ids, rng) for i in range(n)]
    return [one(rng.choice(kinds), ids, rng) for _ in range(n)]


async def phase(
    srv: mb.Server, reqs: list[tuple[str, str, str, dict]], clients: int, gzip_ok: bool = False, duration: float = 0
) -> dict:
    lat: dict[str, list[float]] = defaultdict(list)
    queries: dict[str, list[int]] = defaultdict(list)
    size: dict[str, list[int]] = defaultdict(list)
    errors: dict[str, int] = defaultdict(int)
    queue = list(reversed(reqs))
    out: dict = {}

    wire: dict[str, list[int]] = defaultdict(list)
    stop_at = time.monotonic() + duration if duration else None
    pool = list(reqs)

    async def worker() -> None:
        enc = "gzip" if gzip_ok else "identity"
        async with httpx.AsyncClient(base_url=srv.base, timeout=60, headers=mb.AUTH) as c:
            while queue or (stop_at and time.monotonic() < stop_at):
                if stop_at and time.monotonic() >= stop_at:
                    break
                cat, method, url, params = queue.pop() if queue else pool[random.randrange(len(pool))]
                t0 = time.perf_counter()
                try:
                    async with c.stream(method, url, params=params, headers={"accept-encoding": enc}) as r:
                        raw = b"".join([chunk async for chunk in r.aiter_raw()])
                except httpx.HTTPError as exc:
                    errors[f"{cat}:{type(exc).__name__}"] += 1
                    continue
                lat[cat].append(time.perf_counter() - t0)  # seconds; cb.summary reports ms
                if r.status_code not in (200, 201):
                    errors[f"{cat}:{r.status_code}"] += 1
                queries[cat].append(int(r.headers.get("x-bench-queries", 0)))
                wire[cat].append(len(raw))
                gz = r.headers.get("content-encoding") == "gzip"
                size[cat].append(len(gzip.decompress(raw)) if gz else len(raw))

    t0 = time.perf_counter()
    cpu0 = srv.usage()[0]
    async with mb.measured(srv, out):
        await asyncio.gather(*(worker() for _ in range(clients)))
    wall = time.perf_counter() - t0
    cpu = srv.usage()[0] - cpu0
    n = sum(len(v) for v in lat.values())
    out["wire_bytes_total"] = sum(sum(v) for v in wire.values())
    out["overall"] = cb.summary([x for v in lat.values() for x in v])
    out |= {
        "requests": n,
        "errors": dict(errors),
        "throughput_rps": round(n / wall, 1),
        "server_cpu_ms_per_request": round(cpu * 1000 / n, 2) if n else None,
        "categories": {
            k: {
                **cb.summary(v),
                "queries_avg": round(sum(queries[k]) / len(queries[k]), 2),
                "bytes_avg": round(sum(size[k]) / len(size[k])),
                "wire_bytes_avg": round(sum(wire[k]) / len(wire[k])),
            }
            for k, v in sorted(lat.items())
        },
    }
    return out


async def main(args: argparse.Namespace) -> dict:
    cb.check_target(os.environ[cb.TARGET_ENV])
    cb.bootstrap_env(os.environ[cb.TARGET_ENV])
    import tests.conftest  # noqa: F401  (synthetic secrets for token signing)

    rng = random.Random(args.seed)
    prep = await prepare(args.seed)
    await mb.sign_in()
    result: dict = {
        "started_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "app_commit": subprocess.run(
            ["git", "-C", str(args.app_dir), "rev-parse", "HEAD"], capture_output=True, text=True, check=False
        ).stdout.strip(),
        "python": platform.python_version(),
        "logical_cpus": os.cpu_count(),
        "photos_inserted": prep["photos"],
        "mix": args.mix,
        "gzip": args.gzip,
        "search_cache_seconds": os.environ.get("ROVA_SEARCH_CACHE_SECONDS", "default"),
        "runs": {},
    }
    for workers in args.workers:
        async with mb.server(workers, args.app_dir) as srv:
            warm = plan(prep["ids"], 200, random.Random(args.seed + 1), args.mix)
            await phase(srv, warm, 4, args.gzip)  # warm caches, not recorded
            for clients in args.clients:
                reqs = plan(prep["ids"], args.requests, rng, args.mix)
                key = f"w{workers}_c{clients}"
                result["runs"][key] = await phase(srv, reqs, clients, args.gzip, args.duration)
                print(f"workers={workers} clients={clients} done", flush=True)
            if args.burst:
                # Burst: 10 clients for 20 s, then 100 clients for 30 s, then 10 again for 20 s (sudden popularity).
                reqs = plan(prep["ids"], 2000, rng, args.mix)
                for label, clients, secs in (("before", 10, 20), ("burst", 100, 30), ("after", 10, 20)):
                    result["runs"][f"w{workers}_burst_{label}"] = await phase(srv, reqs, clients, args.gzip, secs)
                print(f"workers={workers} burst done", flush=True)
    result["finished_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, nargs="+", default=[1])
    ap.add_argument("--clients", type=int, nargs="+", default=[1, 10])
    ap.add_argument("--requests", type=int, default=750)
    ap.add_argument("--app-dir", type=Path, default=cb.BACKEND)
    ap.add_argument("--seed", type=int, default=20261229)
    ap.add_argument("--mix", choices=sorted(MIXES), default="read")
    ap.add_argument("--gzip", action="store_true", help="send Accept-Encoding: gzip, as OkHttp does")
    ap.add_argument("--duration", type=float, default=0, help="seconds per phase (sustained load) instead of a count")
    ap.add_argument("--burst", action="store_true", help="add a 10 -> 100 -> 10 client burst phase")
    a = ap.parse_args()
    res = asyncio.run(main(a))
    Path(a.out).write_text(json.dumps(res, indent=1))
