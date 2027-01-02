#!/usr/bin/env python3
"""Sprint 4.5 Stage J preparation: workload mix and previous Sprint 3 and Sprint 4 measurements.

Reads only recorded files in the repository. It runs no benchmark, starts no server and opens no database.

Writes (next to this script):
  workload_mix.json           Request mix per category, derived from the existing models, and the concurrency levels.
  previous_measurements.json  Sprint 3 and Sprint 4 recorded measurements, extracted from the recorded JSON and
                              markdown files, with the source of each value.

Usage (from the repository root):
  python3 validation/sprint4_5/benchmark/prepare_benchmark_inputs.py --repo .
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLIENTS = [1, 10, 50, 100]


def multiworker_rows(doc: dict, block: str) -> dict:
    """One row per (distribution, clients, worker count) from the recorded multiworker results."""
    rows = {}
    for workers, run in doc[block]["runs"].items():
        for dist in ("concentrated", "dispersed"):
            for c in CLIENTS:
                key = f"mixed_{dist}_{c}"
                r = run.get(key)
                if not r:
                    continue
                lat = r["latency"]
                rows[f"{dist}|{c}|{workers}"] = {
                    "requests": r["requests"],
                    "errors": r["errors"],
                    "throughput_rps": r["throughput_rps"],
                    "p50_ms": {k: v["p50_ms"] for k, v in lat.items()},
                    "p95_ms": {k: v["p95_ms"] for k, v in lat.items()},
                    "p99_ms": {k: v["p99_ms"] for k, v in lat.items()},
                    "server_cpu_pct": r["resources"]["server_cpu_pct"],
                    "postgres_cpu_pct": r["resources"]["postgres_cpu_pct"],
                    "db_connections_peak": r["resources"]["db_connections_peak"],
                    "server_rss_peak_mb": r["resources"]["server_rss_peak_mb"],
                    "db_queries_avg": r.get("db_queries_avg"),
                }
    return rows


def md_table(md: str, header_prefix: str) -> dict:
    """Header and rows of the first markdown table whose header line starts with header_prefix."""
    lines = md.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(header_prefix))
    header = [c.strip() for c in lines[start].strip().strip("|").split("|")]
    rows = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return {"header": header, "rows": rows}


def md_table_subset(md: str, header_prefix: str, limit: int | None) -> dict:
    table = md_table(md, header_prefix)
    rows = (
        [r for r in table["rows"] if r and r[0].replace(",", "").isdigit()] if limit is None else table["rows"][:limit]
    )
    return {"header": table["header"], "rows": rows}


def build(repo: Path) -> tuple[dict, dict]:
    mw = json.loads((repo / "docs/backend/crowd-intelligence/benchmark_results_sprint4_multiworker.json").read_text())
    single = json.loads((repo / "docs/backend/crowd-intelligence/benchmark_results_sprint4.json").read_text())
    tm = (repo / "docs/backend/geofencing/TEST_AND_MEASUREMENT.md").read_text(encoding="utf-8")
    cost4 = json.loads((repo / "docs/backend/crowd-intelligence/cost_projection_sprint4.json").read_text())
    workload = json.loads((repo / "backend/tests/fixtures/geofencing/workload.json").read_text())

    # Monthly request counts for the 100-user concentrated typical case, taken from the models.
    base = workload["variants"]["baseline"]
    row = next(
        r
        for r in cost4["scenario_matrix"]
        if r["mau"] == 100 and r["geography"] == "concentrated" and r["demand"] == "typical"
    )
    users = 100
    monthly = {
        "cached_crowd_reads": row["B_sprint2_steady"]["crowd_lookups"],
        "nearby_discovery": base["visits_per_user_per_month"] * users,
        "cache_only_quiet_nearby": row["B_sprint2_steady"]["quiet_nearby_requests"],
        "demand_retrieval": 0,
        "geofence_cell_downloads": int(
            base["cell_requests_per_refresh"]
            * (base["regional_recentres_per_user_per_month"] + base["intercity_trips_per_user_per_month"])
            * users
        ),
        "presence_submissions": int(users * base["visits_per_user_per_month"] * base["submissions_per_visit"]),
    }
    total = sum(monthly.values())
    model_shares = {k: round(v / total, 4) for k, v in monthly.items()}
    # Stage J stress mix: the Sprint 4 demand share (10 %) is not in the monthly model. The stress share is an
    # explicit assumption (5 %), and the other categories keep their model proportions.
    stress_demand = 0.05
    stress = {k: round(v * (1 - stress_demand), 4) for k, v in model_shares.items() if k != "demand_retrieval"}
    stress["demand_retrieval"] = stress_demand
    mix = {
        "schema": "rova-sprint4-5-workload-mix/1",
        "concurrency_levels": CLIENTS,
        "primary_baseline": "single uvicorn worker (production Dockerfile default); API and load generator in separate processes",
        "monthly_counts_100_mau_concentrated_typical": monthly,
        "monthly_counts_sources": {
            "cached_crowd_reads": "cost_projection_sprint4.json crowd_lookups (600; includes typical-week views)",
            "nearby_discovery": "assumption: one nearby search per visit (workload.json visits_per_user_per_month x 100)",
            "cache_only_quiet_nearby": "cost_projection_sprint4.json B_sprint2_steady quiet_nearby_requests (60)",
            "demand_retrieval": "0 in the monthly model (no fetch=demand flow). Stress share added below",
            "geofence_cell_downloads": "workload.json cell_requests_per_refresh x (regional recentres + intercity) x 100",
            "presence_submissions": "workload.json visits x submissions_per_visit x 100",
        },
        "model_shares": model_shares,
        "stage_j_mix": stress,
        "stage_j_mix_note": "Shares of requests. demand_retrieval is a stress assumption, not an observed rate.",
        "category_to_existing_script": {
            "nearby_discovery": {
                "script": None,
                "status": "GAP: no Sprint 3 or Sprint 4 benchmark covers GET /destinations",
            },
            "cached_crowd_reads": {
                "script": "backend/scripts/multiworker_bench.py",
                "covers": "mixed_* conditions_cache",
            },
            "cache_only_quiet_nearby": {
                "script": "backend/scripts/multiworker_bench.py",
                "covers": "mixed_* quiet_nearby_cache",
            },
            "mocked_demand_retrieval": {
                "script": "backend/scripts/multiworker_bench.py",
                "covers": "mixed_* demand_warm (mock provider)",
            },
            "geofence_cell_downloads": {
                "script": "backend/scripts/geofencing_measure/bench_cell_query.py",
                "covers": "GET /geofences, modes http",
            },
            "presence_submissions": {
                "script": None,
                "status": "GAP: the Sprint 3 presence closed-loop run is described in TEST_AND_MEASUREMENT.md section 4 but no runnable script is in the repository",
            },
        },
        "commands_for_later_step": {
            "multiworker_mix_1_10_50_100": 'cd backend && ROVA_BENCH_DATABASE_URL="$ROVA_BENCH_DATABASE_URL" uv run python scripts/multiworker_bench.py --workers 1 --clients 1 10 50 100 --out <run>/evidence/j/multiworker_1w.json',
            "geofence_cells_1_10_50_100": "cd backend && uv run python scripts/geofencing_measure/bench_cell_query.py --modes http --concurrency 1,10,50,100 --out <run>/evidence/j/cell_query_http.json",
        },
        "note_on_commands": "Commands are for the later step. This preparation runs neither. ROVA_BENCH_DATABASE_URL must point at a scratch database that agent A1 owns. Its value is never printed.",
    }

    prev = {
        "schema": "rova-sprint4-5-previous-measurements/1",
        "note": "Recorded values only. Each block names its source file. Sandbox measurements with a mock provider, not SLAs.",
        "sprint4_multiworker_current": {
            "source": "docs/backend/crowd-intelligence/benchmark_results_sprint4_multiworker.json, block 'after' (app commit 5c9d0cb)",
            "rows": multiworker_rows(mw, "after"),
        },
        "sprint4_multiworker_pre_optimisation": {
            "source": "same file, block 'before_761423d' (commit 761423d)",
            "rows": multiworker_rows(mw, "before_761423d"),
        },
        "sprint4_single_process_superseded": {
            "source": "docs/backend/crowd-intelligence/benchmark_results_sprint4.json phases 2_*",
            "rows": {
                f"{key.split('_')[1]}|{key.split('_')[2]}": {
                    "throughput_rps": phase["throughput_rps"],
                    "errors": phase["errors"],
                    "latency": phase["latency"],
                }
                for key, phase in single["phases"].items()
                if key.startswith("2_")
            },
        },
        "sprint3_cell_download_http": {
            "source": "docs/backend/geofencing/TEST_AND_MEASUREMENT.md section 4.5, table of 200 requests with Accept-Encoding gzip, cells 'After' columns (P50 / P95 / P99 ms)",
            **md_table_subset(tm, "| Cell | 1 client, before", 3),
            "note": "First three rows only (Goa, Mumbai, Mumbai 2). Each cell is 'P50 / P95 / P99' in ms, in the column order of the header.",
        },
        "sprint3_presence_closed_loop": {
            "source": "docs/backend/geofencing/TEST_AND_MEASUREMENT.md section 4 presence table (rows start with the user count)",
            **md_table_subset(tm, "| Users | Distribution", None),
            "paced_10_rps": "Paced at 10 requests per second for 600 requests: P50 16.31 ms, P95 18.68 ms, P99 19.45 ms (same document)",
        },
        "sprint3_policy_section_13_2": {
            "source": "docs/backend/INFRASTRUCTURE_COST_POLICY.md section 13.2 table: presence closed loop about 200 per second; P95 18.7 ms at 10 per second paced",
        },
    }
    return mix, prev


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=".", help="repository root")
    args = ap.parse_args()
    mix, prev = build(Path(args.repo).resolve())
    (HERE / "workload_mix.json").write_text(json.dumps(mix, indent=1) + "\n", encoding="utf-8")
    (HERE / "previous_measurements.json").write_text(json.dumps(prev, indent=1) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "stage_j_mix": mix["stage_j_mix"],
                "previous_rows": {k: len(v.get("rows", {})) for k, v in prev.items() if isinstance(v, dict)},
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
