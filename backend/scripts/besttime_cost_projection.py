"""Monthly BestTime cost projections (Sprint 2). Projections, not measurements.

A Monte Carlo replay of ROVA's caching rules (same rules as app/domains/crowds/besttime/service.py):
* first demand for a venue: forecast by name+address, 2 credits if supported, 1 if not (then a 30-day cooldown);
* live: at most one call per venue per local clock hour with demand (shared cache); a venue without live data stops
  live checks for 24 h after `--live-streak` consecutive misses;
* typical week: refreshed on demand when older than 14 days (2 credits reserved; pricing page says 1);
* queries: none (the week arrives with the forecast).
Naive baseline: every lookup forecasts by name+address (2) and calls live (1), every week view forecasts again (2).
"Shared cache only": mapping + shared cache, but no live-unavailable cooldown and no closed-hour skip.

`--calibrate` replays the 100-MAU DB simulation pools (40 venues concentrated / 500 dispersed, uniform hours 08-20)
so the model can be compared with scripts/besttime_workload_sim.py.

Prices (https://besttime.app/subscription/pricing, fetched 2026-12-25): Basic Usage $29/month minimum, $0.04/credit,
no live; Pro Usage $99/month + $0.009/credit for the first 10,000, $0.006 for 10,000-100,000, $0.001 above 100,000
(marginal tiers); Pro Venues $96/month for 50 unique venues/month.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path

HOURS = list(range(8, 20))


@dataclass
class Scenario:
    name: str
    pool: int
    zipf_s: float


def zipf_weights(n: int, s: float) -> list[float]:
    return [1 / (r + 1) ** s for r in range(n)]


def simulate(mau: int, sc: Scenario, a: argparse.Namespace, seed: int, policy: str, warm: bool = False) -> dict:
    """One simulated month. warm=True replays a previous month first (mappings, cooldowns and weeks persist) and
    reports only the second month: the steady state of an app whose venues were already matched."""
    import bisect

    rng = random.Random(seed)
    users = round(mau * a.crowd_share)
    lookups = users * a.lookups_per_user
    weeks = round(lookups * a.week_share)
    cum, tot = [], 0.0
    for w in zipf_weights(sc.pool, sc.zipf_s):
        tot += w
        cum.append(tot)
    months = 2 if warm else 1
    events = [(rng.random() * 30 * months, rng.choice(HOURS), "live") for _ in range(lookups * months)]
    events += [(rng.random() * 30 * months, rng.choice(HOURS), "week") for _ in range(weeks * months)]
    events.sort()
    start = 30.0 if warm else 0.0
    profile: dict[int, tuple[bool, bool]] = {}
    mapped: set[int] = set()
    week_at: dict[int, float] = {}
    live_until: dict[int, float] = {}
    streak: dict[int, int] = {}
    cr = {"forecast_new": 0, "forecast_refresh": 0, "live": 0}
    calls = {"forecast_new": 0, "forecast_refresh": 0, "live": 0}
    unique: set[int] = set()
    served = hits = 0

    def spend(op: str, credits: int, count: bool) -> None:
        if count:
            calls[op] += 1
            cr[op] += credits

    for day, hour, kind in events:
        v = bisect.bisect(cum, rng.random() * tot)
        t = math.floor(day) * 24 + hour + (day % 1) * 0.999
        count = day >= start
        if count:
            unique.add(v)
            served += 1
        before = sum(calls.values())
        if policy == "naive":
            spend("forecast_new", 2, count)
            if kind == "live":
                spend("live", 1, count)
            continue
        if v not in profile:
            profile[v] = (rng.random() < a.supported_share, rng.random() < a.live_share)
        supported, has_live = profile[v]
        if v not in mapped:
            mapped.add(v)
            spend("forecast_new", 2 if supported else 1, count)
            week_at[v] = t
        elif supported and kind == "week" and t - week_at[v] > 14 * 24:
            spend("forecast_refresh", 2, count)
            week_at[v] = t
        elif supported and kind == "live" and live_until.get(v, -1) <= t:
            spend("live", 1, count)
            if has_live or policy == "shared":
                live_until[v] = math.floor(t) + 1
                streak[v] = 0
            else:
                streak[v] = streak.get(v, 0) + 1
                live_until[v] = t + 24 if streak[v] >= a.live_streak else math.floor(t) + 1
        if count and sum(calls.values()) == before:
            hits += 1
    return {
        "users_requesting_crowd": users,
        "crowd_lookups": lookups,
        "typical_week_opens": weeks,
        "unique_venues": len(unique),
        "external_calls": calls,
        "external_calls_total": sum(calls.values()),
        "credits": cr,
        "credits_total": sum(cr.values()),
        "cache_hit_ratio": round(hits / served, 3) if served else 0.0,
    }


def pro_usage(credits: int) -> float:
    c = max(credits, 0)
    t1 = min(c, 10_000) * 0.009
    t2 = min(max(c - 10_000, 0), 90_000) * 0.006
    t3 = max(c - 100_000, 0) * 0.001
    return 99 + t1 + t2 + t3


def basic_usage(credits: int) -> float:
    return max(29.0, credits * 0.04)


def storage_bytes(unique_venues: int, calls_total: int) -> dict:
    # Measured in the simulation DB (2026-12-25): ~2.3 KB per besttime_venues row incl. indexes, ~0.8 KB per mapping,
    # ~0.37 KB per ledger row, ~0.22 KB per demand row. Ledger rows are kept; venue data is overwritten in place.
    return {
        "db_bytes_venues_and_mappings": unique_venues * (2300 + 800),
        "db_bytes_ledger_per_month": calls_total * 370,
        "db_bytes_demand_per_month": unique_venues * 30 * 220,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--crowd-share", type=float, default=0.6)
    ap.add_argument("--lookups-per-user", type=int, default=10)
    ap.add_argument("--week-share", type=float, default=0.35)
    ap.add_argument("--supported-share", type=float, default=0.6)
    ap.add_argument("--live-share", type=float, default=0.3)
    ap.add_argument("--live-streak", type=int, default=3)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--calibrate", action="store_true")
    a = ap.parse_args()
    if a.calibrate:
        scen = {"concentrated": Scenario("concentrated", 40, 1.1), "dispersed": Scenario("dispersed", 500, 0.0)}
        maus = [100]
    else:
        scen = {
            "concentrated": Scenario("concentrated", 2_000, 1.1),
            "dispersed": Scenario("dispersed", 100_000, 0.5),
        }
        maus = [100, 1_000, 10_000, 100_000]
    out = {"assumptions": vars(a) | {"pools": {k: vars(v) for k, v in scen.items()}}, "results": []}
    for mau in maus:
        for sc in scen.values():
            row = {"mau": mau, "scenario": sc.name}
            for policy, warm in (
                ("naive", False),
                ("shared", False),
                ("shared_demand", False),
                ("shared_demand_steady", True),
            ):
                runs = [simulate(mau, sc, a, seed, policy.replace("_steady", ""), warm) for seed in range(a.runs)]
                mean = {
                    k: round(sum(r[k] for r in runs) / len(runs))
                    for k in (
                        "unique_venues",
                        "external_calls_total",
                        "credits_total",
                        "crowd_lookups",
                        "users_requesting_crowd",
                        "typical_week_opens",
                    )
                }
                mean["cache_hit_ratio"] = round(sum(r["cache_hit_ratio"] for r in runs) / len(runs), 3)
                mean["credits_by_operation"] = {
                    op: round(sum(r["credits"][op] for r in runs) / len(runs)) for op in runs[0]["credits"]
                }
                c = mean["credits_total"]
                mean["pro_usage_usd"] = round(pro_usage(c), 2)
                mean["pro_usage_usd_with_50pct_discount_if_it_covers_everything"] = round(pro_usage(c) / 2, 2)
                mean["basic_usage_usd_no_live"] = round(basic_usage(c - mean["credits_by_operation"]["live"]), 2)
                mean["cost_per_mau_pro_usd"] = round(pro_usage(c) / mau, 4)
                mean["storage"] = storage_bytes(mean["unique_venues"], mean["external_calls_total"])
                row[policy] = mean
            n, sd = row["naive"]["credits_total"], row["shared_demand"]["credits_total"]
            row["savings_vs_naive"] = {
                "credits": n - sd,
                "pct": round(100 * (n - sd) / n, 1) if n else 0,
                "usd_pro_usage": round(pro_usage(n) - pro_usage(sd), 2),
            }
            out["results"].append(row)
    Path(a.out).write_text(json.dumps(out, indent=1))
    for r in out["results"]:
        print(
            r["mau"],
            r["scenario"],
            {p: (r[p]["credits_total"], r[p]["pro_usage_usd"]) for p in ("naive", "shared", "shared_demand")},
            r["savings_vs_naive"],
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
