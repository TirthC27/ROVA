"""Sprint 4 crowd benchmark (task section 16). Mock provider, synthetic demand, no BestTime request of any kind.

Prepared in Stage C, run in Stage E. Nothing here is a measurement until it has been run and its JSON output filed.

What it does
* Runs against a SCRATCH CLONE of the development catalogue (name must contain `test` or `bench`, never `rova`), so
  spatial queries see the real venue density. Create it with `createdb -T rova rova_bench`, drop it afterwards.
* Demand goes to the `--venues-per-country` active venues nearest to one city centre in each of the 14 countries.
* BenchClient (a subclass of the test FakeClient) answers each query with a matching synthetic venue, a week that is
  open every hour and a deterministic low / moderate / high live reading (about 30 / 40 / 30 %). It sleeps
  `--provider-latency-ms` per call to stand in for provider response time. The real client is never constructed.
* Empties the BestTime tables of the scratch database (again before 4b and 5b), runs the phases below and writes one
  JSON document to `--out`.

Phases
1. Warm the shared cache for the warm subset (no latency recorded).
2. Concentrated traffic (20 hot venues in one country) and dispersed traffic (all seeded venues, 14 countries), at
   1, 10, 50 and 100 concurrent clients. Mix: cached destination state, cache-only Quiet Nearby, one demand
   request per client on a warmed venue (must cost zero provider calls).
3. Uncached orchestration, sequential, on cold venues. Local time = wall time minus simulated provider time.
4. Quiet Nearby on demand, sequential, cold origins: 4a with a warm neighbourhood, 4b with the shared cache emptied
   first, so alternatives are enriched. Records provider calls and credits per request against the 12-credit cap.
5. Deduplication: N identical concurrent demands on one cold venue; provider calls must be 1 forecast and 1 live.
   Then 50 identical concurrent Quiet Nearby demands for one cold origin.
6. Budget exhaustion: forecast daily limit 0; demanded cold venues must make no call.
7. Storage growth of BestTime tables and resource use (benchmark process and PostgreSQL processes).

The app runs in-process (ASGITransport): client and server share one event loop, so latency at 50 and 100 clients
includes queueing behind the load generator. PostgreSQL is local.

Usage (from backend/, after `createdb -T rova rova_bench`):
  ROVA_BENCH_DATABASE_URL=<scratch url> python scripts/crowd_benchmark.py --out <file.json> --migrate

Nothing is printed except counts, timings and database names. URLs and settings are never echoed.
"""

from __future__ import annotations

import argparse
import asyncio
import contextvars
import json
import math
import os
import platform
import random
import resource
import subprocess
import sys
import time
import uuid
import zlib
from dataclasses import replace
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

# One city centre per supported country: (latitude, longitude).
ANCHORS = {
    "IN": (28.6139, 77.2090), "US": (40.7580, -73.9855), "GB": (51.5074, -0.1278), "CA": (43.6532, -79.3832),
    "AU": (-33.8688, 151.2093), "AE": (25.2048, 55.2708), "SG": (1.2903, 103.8520), "MY": (3.1390, 101.6869),
    "PH": (14.5995, 120.9842), "FR": (48.8566, 2.3522), "DE": (52.5200, 13.4050), "NL": (52.3676, 4.9041),
    "ES": (40.4168, -3.7038), "IT": (41.9028, 12.4964),
}  # fmt: skip
HOT_COUNTRY = "GB"
BESTTIME_TABLES = ("besttime_venues", "besttime_venue_mappings", "besttime_usage")
# SQL statements of the current request are appended to the list held here.
QUERIES: contextvars.ContextVar[list[int] | None] = contextvars.ContextVar("queries", default=None)
CONCURRENCY = (1, 10, 50, 100)
TARGET_ENV = "ROVA_BENCH_DATABASE_URL"


def db_name(url: str) -> str:
    """Database name only. Credentials and host are never returned or printed."""
    return url.rsplit("/", 1)[-1].split("?")[0]


def check_target(url: str) -> str:
    name = db_name(url)
    if name == "rova" or not ("test" in name or "bench" in name):
        raise SystemExit(
            f"refusing target database '{name}': use a scratch database whose name contains 'test' or 'bench'"
        )
    return name


def pct(values: list[float], p: float) -> float | None:
    """Percentile in milliseconds (values are seconds)."""
    if not values:
        return None
    xs = sorted(values)
    k = min(len(xs) - 1, max(0, math.ceil(p / 100 * len(xs)) - 1))
    return round(xs[k] * 1000, 2)


def summary(values: list[float]) -> dict:
    return {"n": len(values), "p50_ms": pct(values, 50), "p95_ms": pct(values, 95), "p99_ms": pct(values, 99)}


def bootstrap_env(target: str) -> None:
    """The test harness reads its database from ROVA_TEST_DATABASE_URL before the app is imported."""
    os.environ["ROVA_TEST_DATABASE_URL"] = target
    os.environ["ROVA_DATABASE_URL"] = target


def migrate(target: str) -> None:
    env = {**os.environ, "ROVA_DATABASE_URL": target}
    r = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env, capture_output=True, text=True
    )
    if r.returncode != 0:
        raise SystemExit("alembic upgrade head failed on the scratch database")


async def pick_venues(per_country: int) -> list[tuple[str, uuid.UUID]]:
    """(country, venue id) for the active venues nearest to each country's anchor, nearest first."""
    from sqlalchemy import text

    from app.core.db import get_sessionmaker

    out: list[tuple[str, uuid.UUID]] = []
    async with get_sessionmaker()() as s:
        for cc, (lat, lon) in ANCHORS.items():
            res = await s.execute(
                text(
                    "select id from destinations where status = 'active' and country_code = :cc "
                    "order by location <-> ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography limit :n"
                ),
                {"cc": cc, "lat": lat, "lon": lon, "n": per_country},
            )
            out.extend((cc, r[0]) for r in res)
    return out


async def callable_venues(ids: list[uuid.UUID]) -> set[uuid.UUID]:
    """Venues for which a first demand reaches the provider (supported category and a locality or region)."""
    from app.core.db import get_sessionmaker
    from app.domains.crowds.besttime import matching, service
    from app.domains.discovery.models import Destination

    out: set[uuid.UUID] = set()
    async with get_sessionmaker()() as s:
        for i in ids:
            rv = await service.rova_venue(s, await s.get(Destination, i))
            if matching.is_eligible(rv)[0] and matching.build_query(rv) is not None:
                out.add(i)
    return out


def bench_client():  # noqa: ANN201
    """FakeClient that answers every query with its own matching synthetic venue and a mix of live levels."""
    from app.domains.crowds.besttime import matching
    from app.domains.crowds.besttime.types import ProviderVenue
    from tests.besttime.test_service import FakeClient

    points: dict[tuple[str, str], tuple[float, float]] = {}
    build = matching.build_query

    def remember(v):  # noqa: ANN001, ANN202
        q = build(v)
        if q is not None:
            points[(q.name, q.address)] = (v.lat, v.lon)
        return q

    matching.build_query = remember

    class BenchClient(FakeClient):
        async def forecast_new(self, q):  # noqa: ANN001, ANN202
            self.calls.append(("forecast_new", ""))
            await asyncio.sleep(self.delay)
            lat, lon = points[(q.name, q.address)]
            vid = f"bench_{zlib.crc32(f'{q.name}|{q.address}|{lat}|{lon}'.encode()):08x}"
            base = ProviderVenue(vid, q.name, q.address, lat, lon, None, "OTHER")
            self.venue_override = {k: getattr(base, k) for k in ("venue_id", "name", "address", "lat", "lon")}
            self.venue_override |= {"venue_type": "OTHER", "venue_types": ()}
            return self._week()

        async def live(self, venue_id, now=None):  # noqa: ANN001, ANN202
            r = await super().live(venue_id, now)
            bucket = zlib.crc32(venue_id.encode()) % 10
            return replace(r, live_busyness=30 if bucket < 3 else 60 if bucket < 7 else 90, timezone=None)

    return BenchClient()


async def reset_besttime() -> None:
    from sqlalchemy import text

    from app.core.db import get_sessionmaker

    async with get_sessionmaker()() as s:
        tables = (
            await s.execute(
                text("select tablename from pg_tables where schemaname='public' and tablename like 'besttime%'")
            )
        ).scalars()
        await s.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))
        await s.commit()


def postgres_usage() -> dict[str, float]:
    """CPU seconds (including reaped backends) and summed RSS of local `postgres` processes. Linux /proc; only the
    process name and counters are read."""
    tick, page = os.sysconf("SC_CLK_TCK"), os.sysconf("SC_PAGE_SIZE")
    cpu = rss = 0.0
    for d in Path("/proc").glob("[0-9]*"):
        try:
            if (d / "comm").read_text().strip() != "postgres":
                continue
            f = (d / "stat").read_text().rsplit(")", 1)[1].split()
        except OSError:
            continue
        cpu += sum(int(x) for x in f[11:15]) / tick
        rss += int(f[21]) * page
    return {"cpu_seconds": round(cpu, 2), "rss_sum_mb_includes_shared": round(rss / 2**20)}


async def table_bytes(names: tuple[str, ...]) -> dict[str, int]:
    from sqlalchemy import text

    from app.core.db import get_sessionmaker

    async with get_sessionmaker()() as s:
        out = {}
        for n in names:
            out[n] = int(await s.scalar(text("select coalesce(pg_total_relation_size(to_regclass(:n)), 0)"), {"n": n}))
        return out


async def credits_spent() -> int:
    """Charged credits, or the reservation for rows still in flight, from the shared ledger."""
    from sqlalchemy import text

    from app.core.db import get_sessionmaker

    async with get_sessionmaker()() as s:
        credits = await s.scalar(
            text("select coalesce(sum(coalesce(charged_credits, reserved_credits)), 0) from besttime_usage")
        )
    return int(credits or 0)


def configure(fake, *, provider_latency_s: float, forecast_daily: int, forecast_monthly: int) -> None:
    """Benchmark settings. Limits are raised so that concurrency measures do not hit the abuse or budget limits, except
    in phase 6 where the forecast daily limit is set to 0 on purpose. Keys are synthetic and never leave the process."""
    from app.core.config import get_settings
    from app.domains.crowds.besttime import service

    s = get_settings()
    values = {
        "besttime_enabled": True,
        "besttime_api_key_private": type(s.besttime_api_key_private)("pri_" + "a" * 32),
        "besttime_api_key_public": type(s.besttime_api_key_public)("pub_" + "b" * 32),
        "besttime_singleflight_wait_seconds": 25.0,
        "besttime_forecast_daily_limit": forecast_daily,
        "besttime_forecast_monthly_limit": forecast_monthly,
        "besttime_query_daily_limit": 0,
        "besttime_query_monthly_limit": 0,
        "besttime_total_monthly_limit": forecast_monthly,
        "besttime_user_daily_triggers": 10**6,
        "besttime_ip_hourly_triggers": 10**6,
    }
    for k, v in values.items():
        setattr(s, k, v)
    fake.delay = provider_latency_s
    service.set_client(fake)
    service.reset_state()


async def run_benchmark(args: argparse.Namespace) -> dict:
    import httpx
    from sqlalchemy import event

    from app.core import ratelimit
    from app.core.db import get_engine
    from app.domains.crowds.besttime import service
    from app.main import app

    target = os.environ[TARGET_ENV]
    t_name = db_name(target)

    rng = random.Random(args.seed)
    result: dict = {
        "target_database": t_name,
        "provider": "FakeClient (test double, no network)",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "params": {k: v for k, v in vars(args).items() if k != "out"},
        "phases": {},
    }
    if args.migrate:
        migrate(target)
    ratelimit.reset_memory_store()
    fake = bench_client()
    configure(fake, provider_latency_s=0.0, forecast_daily=10**6, forecast_monthly=10**7)

    def _count(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001, ARG001
        box = QUERIES.get()
        if box is not None:
            box[0] += 1

    event.listen(get_engine().sync_engine, "before_cursor_execute", _count)

    picked = await pick_venues(args.venues_per_country)
    await reset_besttime()
    by_country: dict[str, list[uuid.UUID]] = {}
    for cc, i in picked:
        by_country.setdefault(cc, []).append(i)
    ids = [i for _, i in picked]
    rng.shuffle(ids)
    eligible = await callable_venues(ids)
    result["catalogue_sample"] = {
        "venues": len(ids),
        "countries": len(by_country),
        "provider_callable": len(eligible),
    }
    result["storage_bytes_before"] = await table_bytes(BESTTIME_TABLES)
    pg0 = postgres_usage()

    warm_n = int(len(ids) * args.warm_share)
    warm, cold = ids[:warm_n], ids[warm_n:]
    warm_set = set(warm)
    hot = [i for i in by_country[HOT_COUNTRY] if i in warm_set and i in eligible][: args.hot_venues]
    cold = [i for i in cold if i in eligible]
    n_u, n_q = args.uncached_samples, args.qn_samples
    if len(cold) < 2 * n_u + n_q + 2:
        raise SystemExit("too few cold venues: raise --venues-per-country or lower --uncached-samples / --qn-samples")
    p3, p4 = cold[:n_u], cold[n_u : n_u + n_q]
    p5_target, p5_origin = cold[n_u + n_q], cold[n_u + n_q + 1]
    p6 = cold[n_u + n_q + 2 : n_u + n_q + 2 + n_u]

    async def timed(c, url: str, params: dict) -> tuple[object, float, int]:  # noqa: ANN001
        box = [0]
        token = QUERIES.set(box)
        t0 = time.perf_counter()
        try:
            r = await c.get(url, params=params)
        finally:
            QUERIES.reset(token)
        return r, time.perf_counter() - t0, box[0]

    base = "http://bench"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=base, timeout=120) as c:
        # Phase 1: warm the shared cache (demand, not timed).
        before_calls = len(fake.calls)
        for did in warm:
            r = await c.get("/api/v1/crowds/conditions", params={"destination_id": str(did), "fetch": "demand"})
            assert r.status_code == 200, r.status_code
        result["phases"]["1_warm"] = {"venues": len(warm), "provider_calls": len(fake.calls) - before_calls}

        result["storage_bytes_after_warm"] = await table_bytes(BESTTIME_TABLES)

        # Phase 2: concurrency sweep for cached reads and cache-only Quiet Nearby.
        for label, pool in (("concentrated", hot), ("dispersed", warm)):
            for n_clients in CONCURRENCY:
                lat: dict[str, list[float]] = {"conditions_cache": [], "quiet_nearby_cache": [], "demand_warm": []}
                errors = 0
                # At least 200 requests per level, so that the 1-client percentiles rest on enough samples.
                per_client = max(args.requests_per_client, 200 // n_clients)
                calls0, demands = len(fake.calls), 0
                q: dict[str, list[int]] = {k: [] for k in lat}
                cred0 = await credits_spent()

                async def client_loop(seed_i: int, pool: list, lat: dict, q: dict, per_client: int) -> None:
                    nonlocal errors, demands
                    lr = random.Random(args.seed * 1000 + seed_i)
                    for _ in range(per_client):
                        did = str(lr.choice(pool))
                        roll = lr.random()
                        if roll < 0.70:
                            kind, url, params = "conditions_cache", "/api/v1/crowds/conditions", {"destination_id": did}
                        elif roll < 0.90:
                            kind, url, params = (
                                "quiet_nearby_cache",
                                "/api/v1/quiet-nearby",
                                {"destination_id": did, "fetch": "cache"},
                            )
                        else:
                            kind, url, params = (
                                "demand_warm",
                                "/api/v1/crowds/conditions",
                                {"destination_id": did, "fetch": "demand"},
                            )
                        resp, took, n_queries = await timed(c, url, params)
                        lat[kind].append(took)
                        q[kind].append(n_queries)
                        demands += kind == "demand_warm"
                        if resp.status_code != 200:
                            errors += 1

                wall0 = time.perf_counter()
                await asyncio.gather(*(client_loop(i, pool, lat, q, per_client) for i in range(n_clients)))
                wall = time.perf_counter() - wall0
                total = sum(len(v) for v in lat.values())
                cred1 = await credits_spent()
                result["phases"][f"2_{label}_{n_clients}_clients"] = {
                    "requests": total,
                    "errors": errors,
                    "throughput_rps": round(total / wall, 1) if wall else None,
                    "latency": {k: summary(v) for k, v in lat.items()},
                    "provider_calls": len(fake.calls) - calls0,
                    "demand_requests": demands,
                    "credits_charged": cred1 - cred0,
                    "db_queries_avg": {k: round(sum(v) / len(v), 1) for k, v in q.items() if v},
                    "db_queries_max": {k: max(v) for k, v in q.items() if v},
                }

        # Phase 3: uncached orchestration, sequential, with simulated provider latency.
        configure(
            fake, provider_latency_s=args.provider_latency_ms / 1000, forecast_daily=10**6, forecast_monthly=10**7
        )
        walls, local, nq, calls_before = [], [], [], len(fake.calls)
        for did in p3:
            c0 = len(fake.calls)
            r, wall, n_queries = await timed(
                c, "/api/v1/crowds/conditions", {"destination_id": str(did), "fetch": "demand"}
            )
            assert r.status_code == 200
            nq.append(n_queries)
            calls = len(fake.calls) - c0
            walls.append(wall)
            local.append(max(0.0, wall - calls * fake.delay))
        result["phases"]["3_uncached_sequential"] = {
            "wall": summary(walls),
            "local_processing": summary(local),
            "provider_calls": len(fake.calls) - calls_before,
            "simulated_provider_latency_ms": args.provider_latency_ms,
            "db_queries_max": max(nq),
        }

        # Phase 4: Quiet Nearby with limited enrichment, cold origins.
        # 4a: the neighbourhood is warm (phase 1). 4b: the shared cache is emptied before each request.
        for label, empty_cache in (
            ("4a_quiet_nearby_warm_neighbourhood", False),
            ("4b_quiet_nearby_empty_cache_enrichment", True),
        ):
            qn_calls, qn_credits, qn_walls, qn_local, nq, verified = [], [], [], [], [], 0
            total_credits = 0
            for did in p4:
                if empty_cache:
                    await reset_besttime()
                    service.reset_state()
                c0, cr0 = len(fake.calls), await credits_spent()
                r, wall, n_queries = await timed(
                    c, "/api/v1/quiet-nearby", {"destination_id": str(did), "fetch": "demand"}
                )
                assert r.status_code == 200
                calls = len(fake.calls) - c0
                qn_walls.append(wall)
                qn_local.append(max(0.0, wall - calls * fake.delay))
                qn_calls.append(calls)
                nq.append(n_queries)
                verified += r.json()["availability"] == "available"
                qn_credits.append(await credits_spent() - cr0)
                total_credits += qn_credits[-1]
            result["phases"][label] = {
                "requests": len(qn_walls),
                "wall": summary(qn_walls),
                "local_processing": summary(qn_local),
                "provider_calls_total": sum(qn_calls),
                "provider_calls_per_request_max": max(qn_calls),
                "requests_without_provider_call": qn_calls.count(0),
                "requests_with_verified_alternative": verified,
                "db_queries_avg": round(sum(nq) / len(nq), 1),
                "db_queries_max": max(nq),
                "credits_per_request_max": max(qn_credits),
                "credits_cap": 12,
                "cap_respected": max(qn_credits) <= 12,
                "credits_total": total_credits,
            }

        # Phase 5: deduplication, 100 identical concurrent demands on one cold venue.
        target = p5_target
        c0 = len(fake.calls)
        fake.delay = args.provider_latency_ms / 1000
        resps = await asyncio.gather(
            *(
                c.get("/api/v1/crowds/conditions", params={"destination_id": str(target), "fetch": "demand"})
                for _ in range(100)
            )
        )
        result["phases"]["5_dedup_100_identical"] = {
            "requests": 100,
            "non_200": sum(1 for r in resps if r.status_code != 200),
            "provider_calls": len(fake.calls) - c0,
            "expected_provider_calls": 2,
        }

        # Phase 5b: 50 identical concurrent Quiet Nearby demands for one cold origin share one capped run.
        await reset_besttime()
        service.reset_state()
        c0, cr0 = len(fake.calls), await credits_spent()
        resps = await asyncio.gather(
            *(
                c.get("/api/v1/quiet-nearby", params={"destination_id": str(p5_origin), "fetch": "demand"})
                for _ in range(50)
            )
        )
        result["phases"]["5b_dedup_50_identical_quiet_nearby"] = {
            "requests": 50,
            "non_200": sum(1 for r in resps if r.status_code != 200),
            "provider_calls": len(fake.calls) - c0,
            "credits": await credits_spent() - cr0,
            "credits_cap": 12,
        }

        # Phase 6: budget exhaustion. Cached venues keep working; cold venues must not call the provider.
        configure(fake, provider_latency_s=0.0, forecast_daily=0, forecast_monthly=0)
        c0 = len(fake.calls)
        exhausted = p6
        blocked_ok = 0
        for did in exhausted:
            r = await c.get("/api/v1/crowds/conditions", params={"destination_id": str(did), "fetch": "demand"})
            blocked_ok += r.status_code == 200
        cached = await c.get("/api/v1/crowds/conditions", params={"destination_id": str(p5_origin)})
        cached_ok = cached.status_code == 200 and cached.json()["items"][0]["source"] == "besttime"
        result["phases"]["6_budget_exhausted"] = {
            "demanded_cold_requests": len(exhausted),
            "non_200": len(exhausted) - blocked_ok,
            "provider_calls": len(fake.calls) - c0,
            "cached_read_still_200": cached_ok,
        }

    result["storage_bytes_after_run"] = await table_bytes(BESTTIME_TABLES)
    result["postgres"] = {"before": pg0, "after": postgres_usage()}
    result["resources"] = {
        "process_cpu_seconds": round(time.process_time(), 2),
        "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--venues-per-country", type=int, default=100)
    ap.add_argument("--warm-share", type=float, default=0.6, help="share of seeded venues warmed in phase 1")
    ap.add_argument("--hot-venues", type=int, default=20)
    ap.add_argument("--requests-per-client", type=int, default=20)
    ap.add_argument("--uncached-samples", type=int, default=20)
    ap.add_argument("--qn-samples", type=int, default=20)
    ap.add_argument("--provider-latency-ms", type=float, default=300.0, help="simulated provider time per call")
    ap.add_argument("--seed", type=int, default=20261226)
    ap.add_argument("--migrate", action="store_true", help="run alembic upgrade head on the scratch database first")
    args = ap.parse_args()

    if not os.environ.get(TARGET_ENV):
        raise SystemExit(f"set {TARGET_ENV} (never pass URLs on the command line)")
    check_target(os.environ[TARGET_ENV])
    bootstrap_env(os.environ[TARGET_ENV])
    import tests.conftest  # noqa: F401  (test environment: secrets, storage and signing keys for the app)

    result = asyncio.run(run_benchmark(args))
    Path(args.out).write_text(json.dumps(result, indent=1))
    print(json.dumps({"phases": list(result["phases"]), "out": str(args.out)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
