"""Sprint 4 crowd benchmark (task section 16). Mock provider, synthetic demand, no BestTime request of any kind.

Prepared in Stage C, run in Stage E. Nothing here is a measurement until it has been run and its JSON output filed.

What it does
* Seeds a SCRATCH database (name must contain `test` or `bench`, never `rova`) with destinations copied from the
  development catalogue. Catalogue IDs and coordinates are kept; names become `BENCH nnnnn` so no venue name is
  published. The source connection is opened read-only and only SELECTs run against it.
* Installs tests.besttime.test_service.FakeClient as the BestTime client. FakeClient counts calls and sleeps for
  `--provider-latency-ms` per call to stand in for provider response time. The real client is never constructed.
* Runs the phases in the order below and writes one JSON document to `--out` (keep it outside the repository or
  under docs/backend/crowd-intelligence only if small; see the results template).

Phases
1. Warm the shared cache for the warm subset (no latency recorded).
2. Concentrated traffic (20 hot venues in one country) and dispersed traffic (all seeded venues, 14 countries), at
   1, 10, 50 and 100 concurrent clients. Mix: cached destination state, cache-only Quiet Nearby, one demand
   request per client on a warmed venue (must cost zero provider calls).
3. Uncached orchestration, sequential, on cold venues. Local time = wall time minus simulated provider time.
4. Quiet Nearby with limited enrichment, sequential, cold origins. Records provider calls and reserved credits per
   request; the 12-credit cap is checked against `besttime_usage`.
5. Deduplication: N identical concurrent demands on one cold venue; provider calls must be 1 forecast and 1 live.
6. Budget exhaustion: forecast daily limit 0; demanded cold venues must make no call.
7. Storage growth of BestTime tables and resource use (process CPU seconds and peak RSS).

Usage (from backend/, after the operator has migrated the scratch database to head):
  ROVA_BENCH_DATABASE_URL=<scratch url> ROVA_BENCH_SOURCE_DATABASE_URL=<read-only catalogue url> \
  python scripts/crowd_benchmark.py --out <file.json> [--venues-per-country 50] [--requests-per-client 20]

Nothing is printed except counts, timings and database names. URLs and settings are never echoed.
"""

from __future__ import annotations

import argparse
import asyncio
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
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

COUNTRIES = ["IN", "US", "GB", "CA", "AU", "AE", "SG", "MY", "PH", "FR", "DE", "NL", "ES", "IT"]
CONCURRENCY = (1, 10, 50, 100)
TARGET_ENV = "ROVA_BENCH_DATABASE_URL"
SOURCE_ENV = "ROVA_BENCH_SOURCE_DATABASE_URL"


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


async def read_catalogue(source_url: str, per_country: int) -> list[dict]:
    """Read-only sample of active catalogue venues, `per_country` per supported country, ordered by id."""
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    eng = create_async_engine(source_url, pool_size=2)
    rows: list[dict] = []
    try:
        async with eng.connect() as c:
            await c.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
            for cc in COUNTRIES:
                res = await c.execute(
                    text(
                        "select id, category, country_code, timezone, source_ref, "
                        "ST_Y(location::geometry) as lat, ST_X(location::geometry) as lon "
                        "from destinations where status = 'active' and country_code = :cc order by id limit :n"
                    ),
                    {"cc": cc, "n": per_country},
                )
                rows.extend(dict(r._mapping) for r in res)
            await c.rollback()
    finally:
        await eng.dispose()
    return rows


async def seed(target_rows: list[dict]) -> list[uuid.UUID]:
    from app.core.db import get_sessionmaker
    from app.domains.discovery.models import Destination
    from tests import factories as f

    ids: list[uuid.UUID] = []
    async with get_sessionmaker()() as s:
        sid = await f.source(s, key="benchmark-catalogue")
        for i, r in enumerate(target_rows):
            d = Destination(
                id=uuid.UUID(str(r["id"])),
                name=f"BENCH {i:05d}",
                category=r["category"],
                location=f"SRID=4326;POINT({r['lon']} {r['lat']})",
                geofence_radius_m=200,
                country_code=r["country_code"],
                timezone=r["timezone"],
                is_hidden_gem=False,
                source_id=sid,
                source_ref=f"bench:{r['id']}",
            )
            s.add(d)
            ids.append(d.id)
        await s.commit()
    return ids


async def reset_target() -> None:
    from sqlalchemy import text

    from app.core.db import get_sessionmaker
    from tests.conftest import KEEP

    async with get_sessionmaker()() as s:
        rows = (
            await s.execute(
                text("select schemaname||'.'||tablename from pg_tables where schemaname in ('public','sensitive')")
            )
        ).scalars()
        tables = [t for t in rows if t.split(".")[1] not in KEEP]
        if tables:
            await s.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))
        await s.commit()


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
    from app.main import app
    from tests.besttime.test_service import FakeClient

    target = os.environ[TARGET_ENV]
    source = os.environ[SOURCE_ENV]
    t_name = db_name(target)
    if db_name(source) == t_name:
        raise SystemExit("source and target must be different databases")

    rng = random.Random(args.seed)
    result: dict = {
        "target_database": t_name,
        "source_database": db_name(source),
        "provider": "FakeClient (test double, no network)",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "params": {k: v for k, v in vars(args).items() if k != "out"},
        "phases": {},
    }
    if args.migrate:
        migrate(target)
    await reset_target()
    ratelimit.reset_memory_store()

    fake = FakeClient()
    configure(fake, provider_latency_s=0.0, forecast_daily=10**6, forecast_monthly=10**7)

    queries = {"n": 0}

    def _count(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001, ARG001
        queries["n"] += 1

    event.listen(get_engine().sync_engine, "before_cursor_execute", _count)

    rows = await read_catalogue(source, args.venues_per_country)
    result["catalogue_sample"] = {"venues": len(rows), "countries": len({r["country_code"] for r in rows})}
    rng.shuffle(rows)
    ids = await seed(rows)
    result["storage_bytes_after_seed"] = await table_bytes(
        ("besttime_venues", "besttime_venue_mappings", "besttime_usage")
    )

    warm_n = int(len(ids) * args.warm_share)
    warm, cold = ids[:warm_n], ids[warm_n:]
    by_country: dict[str, list[uuid.UUID]] = {}
    for r, i in zip(rows, ids, strict=True):
        by_country.setdefault(r["country_code"], []).append(i)
    hot_country = max(by_country, key=lambda c: len(by_country[c]))
    warm_set = set(warm)
    hot = [i for i in by_country[hot_country] if i in warm_set][: args.hot_venues]
    n_u, n_q = args.uncached_samples, args.qn_samples
    if len(cold) < 2 * n_u + n_q + 2:
        raise SystemExit("too few cold venues: raise --venues-per-country or lower --uncached-samples / --qn-samples")
    p3, p4 = cold[:n_u], cold[n_u : n_u + n_q]
    p5_target = cold[n_u + n_q]
    p6 = cold[n_u + n_q + 1 : n_u + n_q + 1 + n_u]

    base = "http://bench"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=base, timeout=120) as c:
        # Phase 1: warm the shared cache (demand, not timed).
        before_calls = len(fake.calls)
        for did in warm:
            r = await c.get("/api/v1/crowds/conditions", params={"destination_id": str(did), "fetch": "demand"})
            assert r.status_code == 200, r.status_code
        result["phases"]["1_warm"] = {"venues": len(warm), "provider_calls": len(fake.calls) - before_calls}

        # Phase 2: concurrency sweep for cached reads and cache-only Quiet Nearby.
        for label, pool in (("concentrated", hot), ("dispersed", warm)):
            for n_clients in CONCURRENCY:
                lat: dict[str, list[float]] = {"conditions_cache": [], "quiet_nearby_cache": [], "demand_warm": []}
                errors = 0
                calls0, q0 = len(fake.calls), queries["n"]
                cred0 = await credits_spent()

                async def client_loop(seed_i: int, pool: list, lat: dict) -> None:
                    nonlocal errors
                    lr = random.Random(args.seed * 1000 + seed_i)
                    for _ in range(args.requests_per_client):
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
                        t0 = time.perf_counter()
                        resp = await c.get(url, params=params)
                        lat[kind].append(time.perf_counter() - t0)
                        if resp.status_code != 200:
                            errors += 1

                wall0 = time.perf_counter()
                await asyncio.gather(*(client_loop(i, pool, lat) for i in range(n_clients)))
                wall = time.perf_counter() - wall0
                total = sum(len(v) for v in lat.values())
                cred1 = await credits_spent()
                result["phases"][f"2_{label}_{n_clients}_clients"] = {
                    "requests": total,
                    "errors": errors,
                    "throughput_rps": round(total / wall, 1) if wall else None,
                    "latency": {k: summary(v) for k, v in lat.items()},
                    "provider_calls": len(fake.calls) - calls0,
                    "credits_charged": cred1 - cred0,
                    "db_queries_per_request": round((queries["n"] - q0) / total, 2) if total else None,
                }

        # Phase 3: uncached orchestration, sequential, with simulated provider latency.
        configure(
            fake, provider_latency_s=args.provider_latency_ms / 1000, forecast_daily=10**6, forecast_monthly=10**7
        )
        walls, local, calls_before = [], [], len(fake.calls)
        for did in p3:
            c0 = len(fake.calls)
            t0 = time.perf_counter()
            r = await c.get("/api/v1/crowds/conditions", params={"destination_id": str(did), "fetch": "demand"})
            wall = time.perf_counter() - t0
            assert r.status_code == 200
            calls = len(fake.calls) - c0
            walls.append(wall)
            local.append(max(0.0, wall - calls * fake.delay))
        result["phases"]["3_uncached_sequential"] = {
            "wall": summary(walls),
            "local_processing": summary(local),
            "provider_calls": len(fake.calls) - calls_before,
            "simulated_provider_latency_ms": args.provider_latency_ms,
        }

        # Phase 4: Quiet Nearby with limited enrichment, cold origins.
        qn_calls, qn_credits, qn_walls = 0, [], []
        cred0 = await credits_spent()
        for did in p4:
            c0, cr0 = len(fake.calls), await credits_spent()
            t0 = time.perf_counter()
            r = await c.get("/api/v1/quiet-nearby", params={"destination_id": str(did), "fetch": "demand"})
            qn_walls.append(time.perf_counter() - t0)
            assert r.status_code == 200
            qn_calls += len(fake.calls) - c0
            qn_credits.append(await credits_spent() - cr0)
        result["phases"]["4_quiet_nearby_limited_enrichment"] = {
            "requests": len(qn_walls),
            "wall": summary(qn_walls),
            "provider_calls_total": qn_calls,
            "credits_per_request_max": max(qn_credits) if qn_credits else None,
            "credits_cap": 12,
            "cap_respected": bool(qn_credits) and max(qn_credits) <= 12,
            "credits_total": await credits_spent() - cred0,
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

        # Phase 6: budget exhaustion. Cached venues keep working; cold venues must not call the provider.
        configure(fake, provider_latency_s=0.0, forecast_daily=0, forecast_monthly=0)
        c0 = len(fake.calls)
        exhausted = p6
        blocked_ok = 0
        for did in exhausted:
            r = await c.get("/api/v1/crowds/conditions", params={"destination_id": str(did), "fetch": "demand"})
            blocked_ok += r.status_code == 200
        cached_ok = (
            await c.get("/api/v1/crowds/conditions", params={"destination_id": str(warm[0])})
        ).status_code == 200
        result["phases"]["6_budget_exhausted"] = {
            "demanded_cold_requests": len(exhausted),
            "non_200": len(exhausted) - blocked_ok,
            "provider_calls": len(fake.calls) - c0,
            "cached_read_still_200": cached_ok,
        }

    result["storage_bytes_after_run"] = await table_bytes(
        ("besttime_venues", "besttime_venue_mappings", "besttime_usage")
    )
    result["resources"] = {
        "process_cpu_seconds": round(time.process_time(), 2),
        "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--venues-per-country", type=int, default=50)
    ap.add_argument("--warm-share", type=float, default=0.6, help="share of seeded venues warmed in phase 1")
    ap.add_argument("--hot-venues", type=int, default=20)
    ap.add_argument("--requests-per-client", type=int, default=20)
    ap.add_argument("--uncached-samples", type=int, default=20)
    ap.add_argument("--qn-samples", type=int, default=20)
    ap.add_argument("--provider-latency-ms", type=float, default=300.0, help="simulated provider time per call")
    ap.add_argument("--seed", type=int, default=20261226)
    ap.add_argument("--migrate", action="store_true", help="run alembic upgrade head on the scratch database first")
    args = ap.parse_args()

    for env in (TARGET_ENV, SOURCE_ENV):
        if not os.environ.get(env):
            raise SystemExit(f"set {env} (never pass URLs on the command line)")
    check_target(os.environ[TARGET_ENV])
    bootstrap_env(os.environ[TARGET_ENV])
    import tests.conftest  # noqa: F401  (test environment: secrets, storage and signing keys for the app)

    result = asyncio.run(run_benchmark(args))
    Path(args.out).write_text(json.dumps(result, indent=1))
    print(json.dumps({"phases": list(result["phases"]), "out": str(args.out)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
