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


def plan(ids: dict[str, list[str]], n: int, rng: random.Random) -> list[tuple[str, str, dict]]:
    """Equal shares of search, explore, detail, cache-only Quiet Nearby and viewport conditions."""
    reqs: list[tuple[str, str, dict]] = []
    names = list(POINTS)
    for i in range(n):
        kind = ("search", "explore", "detail", "quiet", "viewport")[i % 5]
        city = names[rng.randrange(len(names))]
        lat, lon = POINTS[city]
        if kind == "search":
            group = list(SEARCH)[rng.randrange(len(SEARCH))]
            q = rng.choice(SEARCH[group])
            params = {"q": q, "type": "all"}
            if rng.random() < 0.5:
                params |= {"lat": lat, "lon": lon}
            reqs.append((f"search_{group}", "/api/v1/search", params))
        elif kind == "explore":
            reqs.append(("explore", "/api/v1/explore", {"lat": lat, "lon": lon, "radius_m": 25000}))
        elif kind == "detail":
            reqs.append(("detail", f"/api/v1/destinations/{rng.choice(ids[city])}", {}))
        elif kind == "quiet":
            reqs.append(("quiet_cache", "/api/v1/quiet-nearby", {"destination_id": rng.choice(ids[city])}))
        else:
            d = 0.25
            reqs.append(("viewport", "/api/v1/crowds/conditions", {"bbox": f"{lon - d},{lat - d},{lon + d},{lat + d}"}))
    return reqs


async def phase(srv: mb.Server, reqs: list[tuple[str, str, dict]], clients: int) -> dict:
    lat: dict[str, list[float]] = defaultdict(list)
    queries: dict[str, list[int]] = defaultdict(list)
    size: dict[str, list[int]] = defaultdict(list)
    errors: dict[str, int] = defaultdict(int)
    queue = list(reversed(reqs))
    out: dict = {}

    async def worker() -> None:
        async with httpx.AsyncClient(base_url=srv.base, timeout=60, headers=mb.AUTH) as c:
            while queue:
                cat, url, params = queue.pop()
                t0 = time.perf_counter()
                try:
                    r = await c.get(url, params=params, headers={"accept-encoding": "identity"})
                except httpx.HTTPError as exc:
                    errors[f"{cat}:{type(exc).__name__}"] += 1
                    continue
                lat[cat].append(time.perf_counter() - t0)  # seconds; cb.summary reports ms
                if r.status_code != 200:
                    errors[f"{cat}:{r.status_code}"] += 1
                queries[cat].append(int(r.headers.get("x-bench-queries", 0)))
                size[cat].append(len(r.content))

    t0 = time.perf_counter()
    cpu0 = srv.usage()[0]
    async with mb.measured(srv, out):
        await asyncio.gather(*(worker() for _ in range(clients)))
    wall = time.perf_counter() - t0
    cpu = srv.usage()[0] - cpu0
    n = sum(len(v) for v in lat.values())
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
        "runs": {},
    }
    for workers in args.workers:
        async with mb.server(workers, args.app_dir) as srv:
            warm = plan(prep["ids"], 200, random.Random(args.seed + 1))
            await phase(srv, warm, 4)  # warm caches, not recorded
            for clients in args.clients:
                reqs = plan(prep["ids"], args.requests, rng)
                result["runs"][f"w{workers}_c{clients}"] = await phase(srv, reqs, clients)
                print(f"workers={workers} clients={clients} done", flush=True)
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
    a = ap.parse_args()
    res = asyncio.run(main(a))
    Path(a.out).write_text(json.dumps(res, indent=1))
