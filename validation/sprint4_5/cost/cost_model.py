#!/usr/bin/env python3
"""Sprint 4.5 Stage L: projected monthly expenses at 100, 1,000, 10,000 and 100,000 MAU (spec section 17).

Reuses the existing models. It does not run a new Monte Carlo and makes no provider call.
  - BestTime credits and Pro Usage cost: docs/backend/crowd-intelligence/cost_projection_sprint4.json (Sprint 4
    scenario C, steady and first-month rows), priced with backend/scripts/besttime_cost_projection.py `pro_usage`.
  - Hosting (Plan A and Plan B) and Sprint 3 allocation: cost/cost_inputs.json, copied from
    INFRASTRUCTURE_COST_POLICY.md sections 14.3.5 to 14.3.7.

Monthly active users (MAU) are not simultaneous clients. This model takes MAU only.

Optional measured inputs (`--measured`): a JSON file with the Stage I 100-user run, one entry per profile:
  {"concentrated": {"forecast_credits": n, "live_credits": n, "query_credits": n, "cache_hit_ratio": x,
                    "active_users": 100, "period_days": 30}, "dispersed": {...}}
The measured run is a comparison only. Linear extrapolation from 100 users ignores the extra cache sharing that larger
audiences give, so it is reported as a separate upper-bound line.

Usage:
  python3 cost_model.py --sprint4-projection <repo>/docs/backend/crowd-intelligence/cost_projection_sprint4.json \
      --backend-scripts <repo>/backend/scripts --out <run>/evidence/c1/cost/cost_projection.json \
      --md <run>/evidence/c1/cost/cost_projection.md [--measured <file>]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAUS = [100, 1000, 10000, 100000]
GEOS = ["concentrated", "dispersed"]
SCENARIOS = {"steady": "C_sprint4_steady", "month1": "C_sprint4_month1"}


def load_pro_usage(scripts: Path):
    """Import the existing `pro_usage` function from the cost model script. Nothing else from it is used."""
    spec = importlib.util.spec_from_file_location("besttime_cost_projection", scripts / "besttime_cost_projection.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module  # dataclasses needs the module registered before execution
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True  # do not leave a __pycache__ file in the repository
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module.pro_usage


def hosting_lines(inputs: dict, mau: int) -> dict:
    """Plan A and Plan B hosting lines from the policy. Egress uses the low end of the policy range; refresh lines
    are excluded from the lines sum and only appear in the stated totals."""
    tier = inputs["hosting"]["tiers"][str(mau)]
    a, b = tier["plan_a"], tier["plan_b"]
    egress_low = a.get("egress_above_100gb_free", a.get("egress_above_100gb_free_low", 0.0))
    egress_high = a.get("egress_above_100gb_free", a.get("egress_above_100gb_free_high", 0.0))
    a_lines_sum = (
        sum(v for k, v in a.items() if not k.startswith("stated_") and "refresh" not in k and "egress" not in k)
        + egress_low
    )
    return {
        "plan_a_compute": next(v for k, v in a.items() if k.startswith("compute")),
        "plan_b_compute": next(v for k, v in b.items() if k.startswith("compute")),
        "plan_a_egress_low": egress_low,
        "plan_a_egress_high": egress_high,
        "plan_a_total_low": a["stated_total_low"],
        "plan_a_total_high": a["stated_total_high"],
        "plan_a_lines_sum_without_refresh": round(a_lines_sum, 2),
        "plan_a_refresh_low": a.get("venue_refresh_low", 0.0),
        "plan_b_total": b["stated_total"],
    }


def rows_index(matrix: list[dict]) -> dict:
    return {(r["mau"], r["geography"], r["demand"]): r for r in matrix}


def scale_block(inputs: dict, rows: dict, pro_usage, mau: int, geo: str, demand: str, scen: str) -> dict:
    row = rows[(mau, geo, demand)][SCENARIOS[scen]]
    cbo = row["credits_by_operation"]
    forecast = cbo.get("forecast_new", 0) + cbo.get("forecast_refresh", 0)
    live = cbo.get("live", 0)
    total_credits = forecast + live
    qn_credits = row.get("quiet_nearby_forecast_credits", 0) + row.get("quiet_nearby_live_credits", 0)
    base = inputs["besttime"]["pro_usage_base_usd_month"]
    recomputed = round(pro_usage(total_credits), 2)
    host = hosting_lines(inputs, mau)
    s3 = inputs["sprint3_geofencing_allocation"]
    storage = row.get("storage", {})
    return {
        "mau": mau,
        "geography": geo,
        "demand": demand,
        "scenario": scen,
        "besttime": {
            "forecast_credits": forecast,
            "live_credits": live,
            "query_credits": row.get("query_credits", 0),
            "quiet_nearby_credits_within_total": qn_credits,
            "cache_hit_ratio": row.get("cache_hit_ratio"),
            "external_calls_total": sum(row.get("external_calls_by_operation", {}).values()),
            "pro_usage_base_usd": base,
            "credit_cost_usd": row.get("credit_cost_usd"),
            "pro_usage_usd": row["pro_usage_usd"],
            "pro_usage_recomputed_check_usd": recomputed,
            "pro_usage_check_matches_model": abs(recomputed - row["pro_usage_usd"]) < 0.02,
            "basic_usage_alternative_usd_no_live": row.get("basic_usage_usd_no_live"),
        },
        "provider_expense_usd": row["pro_usage_usd"],
        "hosting": host,
        "plan_a_combined_total_low_usd": round(host["plan_a_total_low"] + row["pro_usage_usd"], 2),
        "plan_a_combined_total_high_usd": round(host["plan_a_total_high"] + row["pro_usage_usd"], 2),
        "plan_b_combined_total_usd": round(host["plan_b_total"] + row["pro_usage_usd"], 2),
        "sprint3_geofencing_allocated_usd_subset": {
            "plan_a": s3["plan_a"][str(mau)],
            "plan_b": s3["plan_b"][str(mau)],
            "note": "Already inside the hosting totals. Not added to the combined totals.",
        },
        "storage_gb_reference_not_priced_separately": {
            "venues_and_mappings": round(storage.get("db_bytes_venues_and_mappings", 0) / 1e9, 4),
            "ledger_per_month": round(storage.get("db_bytes_ledger_per_month", 0) / 1e9, 4),
            "demand_per_month": round(storage.get("db_bytes_demand_per_month", 0) / 1e9, 4),
        },
        "cost_per_mau_pro_usd": round(row["pro_usage_usd"] / mau, 4),
    }


def measured_comparison(measured: dict, geo: str, pro_usage) -> dict | None:
    """Linear extrapolation of the measured 100-user run. Upper bound: it ignores the cache sharing that larger
    audiences give. Labelled as a comparison, not as the projection."""
    m = measured.get(geo)
    if not m:
        return None
    users = m["active_users"]
    out = {}
    for mau in MAUS:
        forecast = round(m["forecast_credits"] / users * mau)
        live = round(m["live_credits"] / users * mau)
        query = round(m["query_credits"] / users * mau)
        out[str(mau)] = {
            "forecast_credits": forecast,
            "live_credits": live,
            "query_credits": query,
            "pro_usage_usd": round(pro_usage(forecast + live), 2),  # includes the base fee, as in the Sprint 4 rows
        }
    return {
        "cache_hit_ratio_measured": m.get("cache_hit_ratio"),
        "active_users_measured": users,
        "linear_upper_bound_by_mau": out,
    }


def build(args) -> dict:
    inputs = json.loads((HERE / "cost_inputs.json").read_text(encoding="utf-8"))
    sprint4 = json.loads(Path(args.sprint4_projection).read_text(encoding="utf-8"))
    pro_usage = load_pro_usage(Path(args.backend_scripts))
    rows = rows_index(sprint4["scenario_matrix"])
    scen_list = []
    for mau in MAUS:
        for geo in GEOS:
            for demand in ("typical", "higher"):
                for scen in SCENARIOS:
                    scen_list.append(scale_block(inputs, rows, pro_usage, mau, geo, demand, scen))
    measured = None
    if args.measured:
        measured = json.loads(Path(args.measured).read_text(encoding="utf-8"))
        measured_out = {geo: measured_comparison(measured, geo, pro_usage) for geo in GEOS}
    else:
        measured_out = {"status": "not provided: run after the Stage I replay with --measured"}
    checks = {
        "pro_usage_recomputed_matches_model_rows": all(
            s["besttime"]["pro_usage_check_matches_model"] for s in scen_list
        ),
        "hosting_stated_total_low_vs_lines": {
            str(m): round(
                hosting_lines(inputs, m)["plan_a_lines_sum_without_refresh"]
                + hosting_lines(inputs, m)["plan_a_refresh_low"]
                - hosting_lines(inputs, m)["plan_a_total_low"],
                2,
            )
            for m in MAUS
        },
        "hosting_check_note": "Difference in USD between the policy's lines plus the low refresh cost and the stated low total. 0.00 or within 0.01 to 0.02 is rounding in the policy.",
    }
    return {
        "schema": "rova-sprint4-5-cost-projection/1",
        "monthly_expenses_usd_are": "projections only. Actual monetary expenditure in this sprint: 0.00 (nothing purchased).",
        "sources": {
            "sprint4_projection": Path(args.sprint4_projection).name,
            "cost_inputs": "cost/cost_inputs.json",
            "pro_usage_function": "backend/scripts/besttime_cost_projection.py (pro_usage)",
        },
        "price_verification_date": inputs["price_verification"]["date"],
        "scenarios": scen_list,
        "measured_comparison": measured_out,
        "checks": checks,
    }


def render_md(doc: dict) -> str:
    lines = [
        "# Stage L projected monthly expenses (USD per month)",
        "",
        "Projections only. Actual spend in this sprint: 0.00. Prices verified " + doc["price_verification_date"] + ".",
        "",
        "| MAU | Geography | Demand | Forecast credits | Live credits | Query credits | BestTime Pro Usage | Plan A hosting | Plan B hosting | Plan A combined | Plan B combined |",
        "|---:|---|---|---:|---:|---:|---:|---|---:|---|---:|",
    ]
    for s in doc["scenarios"]:
        if s["scenario"] != "steady":
            continue
        b, h = s["besttime"], s["hosting"]
        lines.append(
            f"| {s['mau']:,} | {s['geography']} | {s['demand']} | {b['forecast_credits']:,} | {b['live_credits']:,} | "
            f"{b['query_credits']:,} | {b['pro_usage_usd']:,.2f} | {h['plan_a_total_low']:,.2f} to {h['plan_a_total_high']:,.2f} | "
            f"{h['plan_b_total']:,.2f} | {s['plan_a_combined_total_low_usd']:,.2f} to {s['plan_a_combined_total_high_usd']:,.2f} | "
            f"{s['plan_b_combined_total_usd']:,.2f} |"
        )
    lines += [
        "",
        "Steady-state rows (cache warm) are shown. First-month rows are in the JSON file. Sprint 3 allocated "
        "geofencing cost is inside the hosting columns and is not added again.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sprint4-projection", required=True)
    ap.add_argument("--backend-scripts", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", required=True)
    ap.add_argument("--measured", default=None)
    args = ap.parse_args(argv)
    doc = build(args)
    Path(args.out).write_text(json.dumps(doc, indent=1), encoding="utf-8")
    Path(args.md).write_text(render_md(doc), encoding="utf-8")
    print(
        json.dumps(
            {
                "scenarios": len(doc["scenarios"]),
                "checks": {k: v for k, v in doc["checks"].items() if isinstance(v, bool)},
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
