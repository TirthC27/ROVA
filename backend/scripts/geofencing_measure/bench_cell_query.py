"""Benchmark the final geofence cell query on the densest cells of the restored catalogue (directive §4).

Read-only. The database is only read. EXPLAIN ANALYZE runs inside a transaction that is rolled back.

  python3 backend/scripts/geofencing_measure/bench_cell_query.py --plan-only --top 5
      prints the cells and query parameters. It does not open a database connection (safe to run anytime).

  python3 backend/scripts/geofencing_measure/bench_cell_query.py --top 5 --repeat 20 \
      --database-url-env ROVA_DATABASE_URL --out <outside-repo>/measurements/densest_cells.json

Each result is labelled measured. The database URL is read from the named environment variable and never printed.
Stage C did not execute the database path: the first run belongs to the Stage 5 measurement step.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
SQL_PATH = HERE / "geofence_cell_query.sql"
TOL_M = 5.0
MAX_RADIUS_M = 2500.0
CELL_LIMIT = 1000

# Cells selected by the same predicate as delivery (before the radius cut), ranked by count. One-off read.
DENSEST_SQL = """
SELECT floor((ST_Y(d.location::geometry) + 90) * 10)::int AS cell_a,
       floor((ST_X(d.location::geometry) + 180) * 10)::int AS cell_b,
       count(*) AS venues
FROM destinations d
WHERE d.status = 'active'
  AND d.crowd_contribution_eligible
  AND d.boundary_type = 'mapped'
  AND d.boundary_confidence IN ('high', 'medium')
  AND ST_IsValid(d.boundary::geometry)
GROUP BY 1, 2
ORDER BY venues DESC
LIMIT :top
"""

REFERENCE_CELLS = [(1055, 2537), (1089, 2528)]  # Goa Baga/Calangute cell and Mumbai CSMVS cell (contract §2)


def cell_envelope(a: int, b: int) -> dict:
    pad = 0.001
    return {
        "cell_a": a,
        "cell_b": b,
        "env_w": b / 10 - 180 - pad,
        "env_s": a / 10 - 90 - pad,
        "env_e": (b + 1) / 10 - 180 + pad,
        "env_n": (a + 1) / 10 - 90 + pad,
        "tol_deg": TOL_M / 111320,
        "max_radius_m": MAX_RADIUS_M,
        "cell_limit": CELL_LIMIT + 1,
        "disabled_categories": [],
        "disabled_ids": [],
    }


def cell_id(a: int, b: int) -> str:
    return f"g1:{a}:{b}"


def percentile(values: list[float], p: float) -> float:
    s = sorted(values)
    return round(s[min(len(s) - 1, max(0, math.ceil(p / 100 * len(s)) - 1))], 3)


def plan_indices_used(plan_node: dict) -> set[str]:
    found: set[str] = set()
    if isinstance(plan_node, dict):
        if "Index Name" in plan_node:
            found.add(plan_node["Index Name"])
        for v in plan_node.values():
            if isinstance(v, (dict, list)):
                found |= plan_indices_used(v)
    elif isinstance(plan_node, list):
        for item in plan_node:
            found |= plan_indices_used(item)
    return found


async def run_benchmark(args, cells: list[tuple[int, int]]) -> dict:  # pragma: no cover - needs a database
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    url = os.environ.get(args.database_url_env)
    if not url:
        raise SystemExit(f"environment variable {args.database_url_env} is not set")  # value never printed
    sql = text(SQL_PATH.read_text(encoding="utf-8"))
    engine = create_async_engine(url, pool_size=2)
    rows_out = []
    try:
        async with engine.connect() as conn:
            for a, b in cells:
                params = cell_envelope(a, b)
                await conn.execute(text("SET LOCAL statement_timeout = '60s'"))
                times, rows, bytes_out, radii = [], 0, 0, []
                for i in range(args.repeat + 2):
                    t = time.perf_counter()
                    result = (await conn.execute(sql, params)).all()
                    elapsed = (time.perf_counter() - t) * 1000
                    if i >= 2:  # two warm-up runs
                        times.append(elapsed)
                    rows = len(result)
                    bytes_out = sum(len(r.geometry_geojson or "") for r in result)
                    radii = [r.radius_m for r in result]
                explain = (
                    await conn.execute(text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql.text), params)
                ).scalar()
                if isinstance(explain, str):
                    explain = json.loads(explain)
                plan = explain[0]["Plan"]
                rows_out.append(
                    {
                        "cell": cell_id(a, b),
                        "basis": "measured",
                        "eligible_rows_returned": rows,
                        "truncated_at_cell_limit": rows > CELL_LIMIT,
                        "geojson_bytes_total": bytes_out,
                        "wall_ms_p50": percentile(times, 50),
                        "wall_ms_p95": percentile(times, 95),
                        "wall_ms_p99": percentile(times, 99),
                        "wall_ms_median": round(statistics.median(times), 3),
                        "explain_execution_ms": round(explain[0]["Execution Time"], 3),
                        "indices_used": sorted(plan_indices_used(plan)),
                        "radius_m_max": max(radii) if radii else None,
                    }
                )
            await conn.rollback()
    finally:
        await engine.dispose()
    return {"cells": rows_out}


async def densest_cells(args) -> list[tuple[int, int]]:  # pragma: no cover - needs a database
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    url = os.environ.get(args.database_url_env)
    if not url:
        raise SystemExit(f"environment variable {args.database_url_env} is not set")
    engine = create_async_engine(url, pool_size=1)
    try:
        async with engine.connect() as conn:
            res = (await conn.execute(text(DENSEST_SQL), {"top": args.top})).all()
            return [(int(r.cell_a), int(r.cell_b)) for r in res]
    finally:
        await engine.dispose()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Densest-cell benchmark for the Sprint 3 geofence cell query.")
    p.add_argument("--top", type=int, default=5, help="number of densest cells to benchmark")
    p.add_argument("--repeat", type=int, default=20, help="timed runs per cell (after two warm-up runs)")
    p.add_argument("--plan-only", action="store_true", help="print cells and parameters; no database access")
    p.add_argument("--database-url-env", default="ROVA_DATABASE_URL")
    p.add_argument("--out", type=Path, default=None, help="JSON output path, outside the repository")
    args = p.parse_args(argv)
    if args.out is not None:
        out = args.out.resolve()
        if out == REPO_ROOT or REPO_ROOT in out.parents:
            p.error("--out must be outside the repository")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.plan_only:
        cells = REFERENCE_CELLS
        print(
            json.dumps(
                {
                    "reference_cells": [{"cell": cell_id(a, b), **cell_envelope(a, b)} for a, b in cells],
                    "densest_cells_query": "resolved at run time (top N by eligible count before the radius cut)",
                    "sql_file": SQL_PATH.name,
                },
                indent=2,
            )
        )
        return 0
    if args.repeat < 5:
        raise SystemExit("use at least 5 timed runs")
    cells = asyncio.run(densest_cells(args)) + [c for c in REFERENCE_CELLS]
    cells = list(dict.fromkeys(cells))
    report = {
        "basis": "measured",
        "sql_file": SQL_PATH.name,
        "parameters": {"tolerance_m": TOL_M, "max_monitor_radius_m": MAX_RADIUS_M, "cell_limit": CELL_LIMIT},
        "environment": "sandbox; PostgreSQL from the restored catalogue (not production hardware)",
        **asyncio.run(run_benchmark(args, cells)),
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
