"""Sprint 3 resource measurement harness (SPEC_V2 §23, directive §6).

Every metric in the output has a `basis`:
  measured   read from this run (payload bytes from the serialiser, or database and API reads in database mode)
  simulated  computed from the workload fixture under explicit assumptions
  projected  simulated volumes multiplied by the price inputs in workload.json

Modes:
  simulate (default)  no database and no network. Payload sizes are measured locally. Everything else is simulated or
                      projected. Metrics that need a running host are reported as TODO-SPRINT3-FILL.
  database            read-only checks against a PostgreSQL URL taken from an environment variable. Writes only TEMP
                      tables. Not run in Stage C. Run it once the restored catalogue is released by the database owner.

Usage:
  python3 backend/scripts/geofencing_measure/run.py --help
  python3 backend/scripts/geofencing_measure/run.py --scale 100 --variant all --out <outside-repo>/measurements/x.json
  python3 backend/scripts/geofencing_measure/run.py --mode database --scale 1000 --api-base http://127.0.0.1:8000 \
      --database-url-env ROVA_DATABASE_URL --out <outside-repo>/measurements/db-1000.json

The output path must be outside the repository. Measurement files are run artifacts and are never committed.
Database URLs and environment values are read but never printed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import resource
import statistics
import sys
import time
import uuid
from pathlib import Path
from urllib import error, parse, request

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
FIXTURES = HERE.parents[1] / "tests" / "fixtures" / "geofencing"
TODO = "TODO-SPRINT3-FILL"
HOURS_PER_MONTH = 730.0
SECONDS_PER_MONTH = HOURS_PER_MONTH * 3600.0
PEAK_FACTOR = 10.0  # policy §14 assumption: peak hour 10x daily average. Assumption, not measured.


def metric(mid: str, name: str, value, unit: str, basis: str, method: str, todo: str | None = None) -> dict:
    return {"id": mid, "name": name, "value": value, "unit": unit, "basis": basis, "method": method, "todo": todo}


# ------------------------------------------------------------------ measured payloads (both modes)


def example_event_body() -> dict:
    """The request body of contract.md §5, with a fixed identifier and window. Field names only; no coordinates."""
    return {
        "venue_id": str(uuid.UUID("5a1e0000-0000-4000-8000-00000000aaaa")),
        "event_id": str(uuid.UUID("5a1e0000-0000-4000-8000-00000000bbbb")),
        "boundary_version": "0123456789abcdef",
        "event_type": "presence_heartbeat",
        "observation_window": "2026-12-26T10:05:00Z",
        "accuracy_band": "high",
    }


def example_event_response() -> dict:
    """Response fields named in contract.md §5. Values are representative, not captured from a server."""
    return {
        "event_id": str(uuid.UUID("5a1e0000-0000-4000-8000-00000000bbbb")),
        "status": "accepted",
        "expires_at": "2026-12-26T10:50:00Z",
        "next_heartbeat_seconds": 1800,
        "server_time": "2026-12-26T10:05:12Z",
    }


def compact_bytes(obj) -> int:
    return len(json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def measured_payloads() -> list[dict]:
    req = compact_bytes(example_event_body())
    resp = compact_bytes(example_event_response())
    return [
        metric(
            "P1",
            "Presence event request body",
            req,
            "bytes",
            "measured",
            "compact JSON of the contract 0.9.0 request, serialised by this process",
        ),
        metric(
            "P2",
            "Presence event response body (accepted)",
            resp,
            "bytes",
            "measured",
            "compact JSON with the contract 0.9.0 response fields, serialised by this process",
        ),
        metric(
            "P3",
            "Boundary response per Goa cell, restored catalogue",
            "8-17 kB",
            "bytes",
            "measured",
            "contract.md §4 Stage B measurement (sandbox, 2026-12-26). Re-measure in database mode (GET /geofences)",
        ),
        metric(
            "P4",
            "Boundary response per Mumbai cell, restored catalogue",
            "30-114 kB",
            "bytes",
            "measured",
            "contract.md §4 Stage B measurement (sandbox, 2026-12-26)",
        ),
        metric(
            "P5",
            "Boundary response, densest mapped cell",
            700_000,
            "bytes",
            "measured",
            "contract.md §4 Stage B measurement (sandbox). Re-measured by bench_cell_query.py",
        ),
    ]


# ------------------------------------------------------------------ simulated and projected (simulate mode)


def load_workload() -> dict:
    return json.loads((FIXTURES / "workload.json").read_text(encoding="utf-8"))


def variant_cache_hit(variant: dict) -> float:
    return float(variant["cache_hit_rate"])


def cell_bytes_for(variant: dict, workload: dict) -> float:
    """Average boundary response per cell request, from the measured ranges in workload.json (midpoints)."""
    m = workload["contract_measured_inputs"]
    goa = sum(m["goa_cell_geojson_kb"]) / 2.0
    mum = sum(m["mumbai_cell_geojson_kb"]) / 2.0
    kind = variant["distribution"]["type"]
    if kind == "concentrated":
        kb = goa
    elif kind == "dispersed":
        kb = (goa + mum) / 2.0  # assumption: mix of Goa-like and Mumbai-like density
    else:
        kb = (goa + mum) / 2.0
    return kb * 1000.0


def simulate_variant(users: int, name: str, variant: dict, workload: dict) -> list[dict]:
    share = float(variant["participating_share"])
    visits_per_user = float(variant["visits_per_user_per_month"])
    visit_hours = float(variant["avg_visit_hours"])
    subs_per_visit = int(variant["submissions_per_visit"])
    trips = float(variant["intercity_trips_per_user_per_month"])
    recentres = float(variant["regional_recentres_per_user_per_month"])
    per_refresh = int(variant["cell_requests_per_refresh"])
    hit = variant_cache_hit(variant)
    st = workload["storage_assumptions"]
    pre = f"[{name}]"
    prefix = f"{name}:"

    active_users = users * share
    visits_month = active_users * visits_per_user
    submissions_month = visits_month * subs_per_visit
    submissions_avg_s = submissions_month / SECONDS_PER_MONTH
    concurrent_visits = visits_month / HOURS_PER_MONTH * visit_hours  # Little's law

    cell_requests_month = active_users * trips * per_refresh * (1.0 - hit)
    refreshes_month = active_users * (trips + recentres)
    reg_ops_upper = refreshes_month * (80 + 80 + 2)  # remove up to 80 + add up to 80 + regional, per refresh
    cell_bytes = cell_bytes_for(variant, workload)

    req_bytes = compact_bytes(example_event_body()) + st["http_overhead_bytes_per_request"]
    resp_bytes = compact_bytes(example_event_response()) + st["http_overhead_bytes_per_request"]
    inbound_gb = submissions_month * req_bytes / 1e9
    outbound_gb = (
        submissions_month * resp_bytes + cell_requests_month * (cell_bytes + st["http_overhead_bytes_per_request"])
    ) / 1e9

    presence_rows = concurrent_visits
    presence_bytes = presence_rows * st["venue_presence_row_bytes"] * (1 + st["index_overhead_ratio"])
    events_48h = submissions_month / HOURS_PER_MONTH * st["event_retention_hours"]
    events_bytes = events_48h * st["presence_events_row_bytes"] * (1 + st["index_overhead_ratio"])

    venues_per_device = min(
        st["device_cache_max_venues"], 163
    )  # 163 = Goa 9-cell count (contract §2) as representative
    device_cache_bytes = venues_per_device * st["device_cache_bytes_per_venue"]

    prices = workload["prices_usd_month"]
    egress_gb = max(0.0, outbound_gb - prices["egress_free_gb_month"])
    egress_cost = egress_gb * prices["egress_usd_per_gb"]
    base = _plan_base(users, prices)

    return [
        metric(
            prefix + "users",
            f"{pre} participating users (simulated population)",
            users,
            "users",
            "simulated",
            "scale argument of run.py; the population is simulated, not observed",
        ),
        metric(
            prefix + "submissions_month",
            f"{pre} presence submissions per month",
            round(submissions_month),
            "req/month",
            "simulated",
            "users x share x visits x submissions per visit (SPEC_V2 §23 arithmetic)",
        ),
        metric(
            prefix + "submissions_avg_s",
            f"{pre} presence submissions, average",
            round(submissions_avg_s, 4),
            "req/s",
            "simulated",
            "submissions per month / 2,628,000 s",
        ),
        metric(
            prefix + "submissions_peak_s",
            f"{pre} presence submissions, peak (assumed 10x average)",
            round(submissions_avg_s * PEAK_FACTOR, 4),
            "req/s",
            "projected",
            "policy §14 peak assumption (not measured)",
        ),
        metric(
            prefix + "geofence_refreshes_month",
            f"{pre} regional refreshes per month",
            round(refreshes_month),
            "refreshes/month",
            "simulated",
            "users x (intercity trips + re-centres); re-centres are assumptions",
        ),
        metric(
            prefix + "native_registration_ops_upper",
            f"{pre} native registration operations, upper bound",
            round(reg_ops_upper),
            "ops/month",
            "simulated",
            "refreshes x (80 removals + 80 additions + 2 regional)",
        ),
        metric(
            prefix + "cell_requests_month",
            f"{pre} boundary cell requests per month",
            round(cell_requests_month),
            "requests/month",
            "simulated",
            f"users x trips x {per_refresh} cells x (1 - cache hit {hit})",
            TODO,
        ),
        metric(
            prefix + "cache_hit_rate",
            f"{pre} regional cache hit rate used",
            hit,
            "ratio",
            "simulated",
            "workload assumption; replace with the device measurement",
            TODO,
        ),
        metric(
            prefix + "presence_rows_concurrent",
            f"{pre} current presence rows (one per contributor)",
            round(presence_rows),
            "rows",
            "simulated",
            "Little's law: visits per hour x average visit hours",
        ),
        metric(
            prefix + "presence_table_bytes",
            f"{pre} sensitive.venue_presence size estimate",
            round(presence_bytes),
            "bytes",
            "simulated",
            "rows x row estimate x (1 + index overhead); replace with pg_total_relation_size",
            TODO,
        ),
        metric(
            prefix + "presence_events_bytes",
            f"{pre} sensitive.presence_events size estimate (48 h)",
            round(events_bytes),
            "bytes",
            "simulated",
            "events per 48 h x row estimate x (1 + index overhead)",
            TODO,
        ),
        metric(
            prefix + "device_cache_bytes",
            f"{pre} device boundary cache per user (at most 2,000 venues)",
            round(device_cache_bytes),
            "bytes",
            "simulated",
            "representative 163 venues x bytes per venue (contract §2 Goa)",
        ),
        metric(
            prefix + "inbound_gb_month",
            f"{pre} inbound transfer (client to server)",
            round(inbound_gb, 4),
            "GB/month",
            "projected",
            "requests x compact request bytes + HTTP overhead assumption (inbound is free on AWS)",
        ),
        metric(
            prefix + "outbound_gb_month",
            f"{pre} outbound transfer (server to client)",
            round(outbound_gb, 4),
            "GB/month",
            "projected",
            "responses + cell responses x average cell bytes",
        ),
        metric(
            prefix + "egress_cost",
            f"{pre} egress above the 100 GB free allowance",
            round(egress_cost, 2),
            "USD/month",
            "projected",
            "(outbound - 100 GB) x $0.1093/GB ap-south-1 (policy §13.2); shared free tier not subtracted",
        ),
        metric(
            prefix + "infra_cost_plan_a",
            f"{pre} infrastructure, Plan A (AWS credit-supported), host range",
            base["plan_a"],
            "USD/month",
            "projected",
            "policy §13.2 and §14 prices; host range only, egress added in the next row",
        ),
        metric(
            prefix + "infra_cost_plan_b",
            f"{pre} infrastructure, Plan B (lowest cost), host range",
            base["plan_b"],
            "USD/month",
            "projected",
            "policy §13.2 and §14 prices; host range only",
        ),
        metric(
            prefix + "aggregation_time",
            f"{pre} presence aggregation time",
            TODO,
            "ms",
            "measured",
            "database mode only (temp-table benchmark)",
            TODO,
        ),
        metric(
            prefix + "api_latency",
            f"{pre} API P50/P95/P99 latency",
            TODO,
            "ms",
            "measured",
            "database mode only, against a running server on the target host",
            TODO,
        ),
        metric(
            prefix + "peak_cpu_memory",
            f"{pre} peak CPU and memory of the API host",
            TODO,
            "cores / MiB",
            "measured",
            "host metrics during the load test, not this process",
            TODO,
        ),
        metric(
            prefix + "battery",
            f"{pre} battery consumption",
            "not measurable here",
            "-",
            "measured",
            "physical device only (PHYSICAL_DEVICE_CHECKLIST)",
            TODO,
        ),
    ]


def _plan_base(users: int, prices: dict) -> dict:
    if users <= 1000:
        a = prices["plan_a_100_1000"]
        b = prices["plan_b_100_1000"]
    elif users <= 10000:
        a = prices["plan_a_10000"]
        b = prices["plan_b_10000"]
    else:
        a = prices["plan_a_100000"]
        b = prices["plan_b_100000"]
    return {"plan_a": _range(a), "plan_b": _range(b)}


def _range(price: dict):
    if price["low"] is None:
        return "not priced (policy §14: to be priced)"
    return [price["low"], price["high"]]


# ------------------------------------------------------------------ database mode (not run in Stage C)


def db_metrics(args, users: int) -> list[dict]:  # pragma: no cover - requires a released PostgreSQL
    import asyncio

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    url = os.environ.get(args.database_url_env)
    if not url:
        raise SystemExit(f"environment variable {args.database_url_env} is not set")  # never print the value

    async def run() -> list[dict]:
        engine = create_async_engine(url, pool_size=2)
        out: list[dict] = []
        try:
            async with engine.connect() as conn:
                rels = {
                    "destinations": "destinations",
                    "crowd_observations": "sensitive.crowd_observations",
                    "crowd_aggregates": "crowd_aggregates",
                    "venue_presence": "sensitive.venue_presence",
                    "presence_events": "sensitive.presence_events",
                }
                for label, rel in rels.items():
                    size = (
                        await conn.execute(text("select pg_total_relation_size(to_regclass(:r))"), {"r": rel})
                    ).scalar()
                    idx = (await conn.execute(text("select pg_indexes_size(to_regclass(:r))"), {"r": rel})).scalar()
                    out.append(
                        metric(
                            f"DB-{label}",
                            f"{label} total size",
                            size,
                            "bytes",
                            "measured",
                            "pg_total_relation_size (null if the table does not exist)",
                        )
                    )
                    out.append(
                        metric(f"DB-{label}-idx", f"{label} index size", idx, "bytes", "measured", "pg_indexes_size")
                    )

                # Aggregation benchmark on TEMP tables only. It never touches sensitive.* or venue tables.
                await conn.execute(
                    text(
                        "create temp table bench_presence (contributor_hash bytea, "
                        "destination_id uuid, expires_at timestamptz) on commit preserve rows"
                    )
                )
                await conn.execute(
                    text(
                        "insert into bench_presence select decode(md5(g::text), 'hex'), "
                        "gen_random_uuid(), now() + (random() * interval '45 minutes') "
                        "from generate_series(1, :n) g"
                    ),
                    {"n": users},
                )
                await conn.execute(text("analyze bench_presence"))
                times = []
                for _ in range(5):
                    t = time.perf_counter()
                    await conn.execute(
                        text(
                            "select destination_id, count(distinct contributor_hash) from bench_presence "
                            "where expires_at > now() group by destination_id"
                        )
                    )
                    times.append((time.perf_counter() - t) * 1000)
                out.append(
                    metric(
                        "DB-agg",
                        f"presence aggregation over {users} rows, P50",
                        round(statistics.median(times), 2),
                        "ms",
                        "measured",
                        "temp-table benchmark, 5 runs; compare with the implemented query",
                        TODO,
                    )
                )
                row_bytes = (
                    await conn.execute(
                        text("select pg_total_relation_size('bench_presence')::float / count(*) from bench_presence")
                    )
                ).scalar()
                out.append(
                    metric(
                        "DB-row",
                        "temp row size including overhead",
                        round(float(row_bytes), 1),
                        "bytes",
                        "measured",
                        "pg_total_relation_size / rows of a 3-column temp table",
                    )
                )
                await conn.rollback()
        finally:
            await engine.dispose()
        return out

    return asyncio.run(run())


def api_latency(api_base: str, samples: int, cell: str) -> list[dict]:  # pragma: no cover - requires a server
    if samples > 500:
        raise SystemExit("keep samples at or below 500 (the public geofence limit is 600 per hour per IP)")
    url = api_base.rstrip("/") + "/api/v1/geofences?" + parse.urlencode({"cell": cell})
    times, sizes, errors = [], [], 0
    for _ in range(samples):
        t = time.perf_counter()
        try:
            with request.urlopen(url, timeout=10) as resp:  # noqa: S310 - operator-supplied base URL
                body = resp.read()
            sizes.append(len(body))
        except error.HTTPError as exc:
            errors += 1
            if exc.code == 429:
                break
        times.append((time.perf_counter() - t) * 1000)
    if not times:
        return [metric("API-geofence", "GET /geofences latency", "no successful samples", "ms", "measured", url, TODO)]

    def pct(p: float) -> float:
        s = sorted(times)
        return round(s[min(len(s) - 1, max(0, math.ceil(p / 100 * len(s)) - 1))], 2)

    return [
        metric(
            "API-geofence-latency",
            "GET /geofences P50/P95/P99",
            {"p50": pct(50), "p95": pct(95), "p99": pct(99)},
            "ms",
            "measured",
            f"{len(times)} sequential requests from this process; errors {errors}",
            None,
        ),
        metric(
            "API-geofence-bytes",
            "GET /geofences response size (median)",
            int(statistics.median(sizes)) if sizes else None,
            "bytes",
            "measured",
            "body length of the same responses",
        ),
    ]


# ------------------------------------------------------------------ main


def build(args) -> dict:
    workload = load_workload()
    variants = workload["variants"]
    names = list(variants) if args.variant == "all" else [args.variant]
    results: list[dict] = list(measured_payloads())
    for name in names:
        results.extend(simulate_variant(args.scale, name, variants[name], workload))
    if args.mode == "database":
        results.extend(db_metrics(args, args.scale))
        if args.api_base:
            results.extend(api_latency(args.api_base, args.samples, args.cell))
    cpu = resource.getrusage(resource.RUSAGE_SELF)
    results.append(
        metric(
            "H-cpu",
            "harness process CPU time (this process only)",
            round(cpu.ru_utime + cpu.ru_stime, 2),
            "s",
            "measured",
            "resource.getrusage; not the API host",
        )
    )
    return {
        "generated_at": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": args.mode,
        "scale_users": args.scale,
        "variant": args.variant,
        "environment": "sandbox (not production hardware); database and API values only in database mode",
        "basis_legend": {
            "measured": "read in this run",
            "simulated": "computed from workload assumptions",
            "projected": "simulated volumes x price inputs",
        },
        "fixture": "backend/tests/fixtures/geofencing/workload.json",
        "results": results,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Sprint 3 geofencing resource measurement harness (SPEC_V2 §23).")
    p.add_argument("--scale", type=int, required=True, help="participating users, for example 100, 1000, 10000, 100000")
    p.add_argument(
        "--variant",
        default="baseline",
        choices=[
            "baseline",
            "high_travel",
            "concentrated_regional",
            "internationally_dispersed",
            "frequent_intercity",
            "all",
        ],
    )
    p.add_argument("--mode", choices=["simulate", "database"], default="simulate")
    p.add_argument("--out", type=Path, required=True, help="output JSON path, outside the repository")
    p.add_argument("--api-base", default=None, help="database mode: base URL of a running backend")
    p.add_argument(
        "--database-url-env",
        default="ROVA_DATABASE_URL",
        help="database mode: name of the environment variable that holds the URL (value never printed)",
    )
    p.add_argument("--samples", type=int, default=200, help="database mode: API samples (max 500)")
    p.add_argument("--cell", default="g1:1055:2537", help="database mode: cell for the API latency sample")
    args = p.parse_args(argv)
    if args.scale <= 0:
        p.error("--scale must be positive")
    out = args.out.resolve()
    if out == REPO_ROOT or REPO_ROOT in out.parents:
        p.error("--out must be outside the repository; measurement files are never committed")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    report = build(args)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {args.out} with {len(report['results'])} results (mode={args.mode}, scale={args.scale})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
