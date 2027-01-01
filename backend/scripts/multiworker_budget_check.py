"""Can several API workers bypass the 12-credit Quiet Nearby cap or the global credit budget? Mock provider only.

Fires concurrent paid-enrichment Quiet Nearby requests at `uvicorn --workers N` and reads the answer from the credit
ledger (`besttime_usage`). Low limits are set only in the environment of the scratch-database server; production
limits are untouched. Exits 1 on any violation, including a scenario that never reached the limit it tests.

Usage (from backend/, after `createdb -T rova rova_bench`):
  ROVA_BENCH_DATABASE_URL=<scratch url> python scripts/multiworker_budget_check.py --workers 1 2 4 --out <file.json>
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

import asyncpg

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multiworker_bench as mb  # noqa: E402

cb = mb.cb
CAP = 12
HUGE = 10**6
# name: (limits, which limit binds)
SCENARIOS = {
    "per_request_cap": ({}, None),
    "same_origin": ({}, None),
    "daily_limit": ({"forecast_daily": 37, "forecast_monthly": HUGE, "total_monthly": HUGE}, 37),
    "monthly_limit": ({"forecast_daily": HUGE, "forecast_monthly": 31, "total_monthly": HUGE}, 31),
    "total_monthly_limit": ({"forecast_daily": HUGE, "forecast_monthly": HUGE, "total_monthly": 29}, 29),
}


async def scenario(name: str, workers: int, v: dict) -> dict:
    limits, binding = SCENARIOS[name]
    origins = [v["cold"][0]] * 100 if name == "same_origin" else v["cold"][:100]
    await mb.reset()
    async with mb.server(workers, cb.BACKEND, limits) as srv:
        async with mb.client(srv, len(origins)) as c:
            rs = await asyncio.gather(
                *(
                    mb.get(c, mb.QUIET, {"destination_id": did, "fetch": "demand"}, delay_ms=100, rid=f"r{k}")
                    for k, did in enumerate(origins)
                )
            )
        events = srv.read_events()
    conn = await asyncpg.connect(mb.pg_dsn(os.environ[cb.TARGET_ENV]))
    rows = await conn.fetch(
        "select id, bucket, coalesce(charged_credits, reserved_credits) c, reserved_credits, "
        "created_at >= date_trunc('day', now(), 'UTC') today from besttime_usage"
    )
    await conn.close()
    cost = {r["id"]: r["c"] for r in rows}
    per_request: dict[str, int] = {}
    for e in events:
        if "usage_id" in e:
            per_request[e["request"]] = per_request.get(e["request"], 0) + cost[e["usage_id"]]
    totals = await mb.ledger()
    out = {
        "workers": workers,
        "requests": len(rs),
        "errors": sum(not mb.ok(x[0]) for x in rs),
        "workers_used": len({x[3] for x in rs}),
        "provider_calls": sum("call" in e for e in events),
        "ledger_rows": len(rows),
        "credits_today": sum(r["c"] for r in rows if r["today"]),
        "credits_month": sum(r["c"] for r in rows),
        "binding_limit": binding,
        "max_credits_per_request": max(per_request.values(), default=0),
        "requests_that_paid": len(per_request),
        "blocked_budget": totals["blocked_budget"],
    }
    checks = {
        # The scenario must have gone through the real paid path against the mock: no call means the harness, not
        # the budget logic, stopped it (for example an unauthenticated caller), and the other checks prove nothing.
        "provider_calls_made": out["provider_calls"] > 0 and out["ledger_rows"] > 0,
        "no_errors": out["errors"] == 0,
        "operation_cap": out["max_credits_per_request"] <= CAP,
        "every_call_in_ledger": out["provider_calls"] == out["ledger_rows"],
        "every_ledger_row_attributed": sum(per_request.values()) == out["credits_month"],
    }
    if binding:
        checks["budget_not_exceeded"] = out["credits_month"] <= binding and out["credits_today"] <= binding
        # The largest reservation is 2 credits, so a binding limit must be filled to within 1.
        checks["limit_was_reached"] = out["credits_month"] >= binding - 1 and out["blocked_budget"] > 0
    elif name == "same_origin":
        checks["one_shared_run"] = out["credits_month"] <= CAP and out["requests_that_paid"] == 1
    else:
        checks["cap_was_reached"] = out["max_credits_per_request"] == CAP
    if workers > 1:
        checks["several_workers_served"] = out["workers_used"] > 1
    return out | {"checks": checks, "passed": all(checks.values())}


async def run(args: argparse.Namespace) -> dict:
    v = await mb.venues(20261226)
    await mb.sign_in()  # paid demand needs a signed-in caller since contract 0.12.0 (DEF-02)
    result: dict = {"cap": CAP, "scenarios": {}}
    for w in args.workers:
        for name in SCENARIOS:
            await mb.wait_for_hour(2)
            r = await scenario(name, w, v)
            result["scenarios"][f"{name}@{w}"] = r
            failed = [k for k, good in r["checks"].items() if not good]
            print(
                f"{name:20} workers={w} passed={r['passed']} max/request={r['max_credits_per_request']} "
                f"month={r['credits_month']} limit={r['binding_limit']} calls={r['provider_calls']} "
                f"blocked={r['blocked_budget']} errors={r['errors']} {failed or ''}",
                flush=True,
            )
    result["passed"] = all(r["passed"] for r in result["scenarios"].values())
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4])
    args = ap.parse_args()
    mb.setup()
    result = asyncio.run(run(args))
    Path(args.out).write_text(json.dumps(result, indent=1))
    print("PASSED" if result["passed"] else "FAILED")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
