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
    neighbours: str = "popular"  # Quiet Nearby candidates: "popular" (Zipf) or "long_tail" (uniform over the pool)


QN_MAX = 3  # ROVA_BESTTIME_QUIET_NEARBY_MAX_ENRICHMENTS
QN_CANDIDATES = 10  # nearby alternatives ranked per request (API default limit)


def zipf_weights(n: int, s: float) -> list[float]:
    return [1 / (r + 1) ** s for r in range(n)]


def simulate(
    mau: int, sc: Scenario, a: argparse.Namespace, seed: int, policy: str, warm: bool = False, qn_per_user: float = 0.0
) -> dict:
    """One simulated month. warm=True replays a previous month first (mappings, cooldowns and weeks persist) and
    reports only the second month. qn_per_user = Quiet Nearby requests (with a selected origin) per participating
    user per month; each enriches at most QN_MAX candidates without current evidence, as the API does."""
    import bisect

    rng = random.Random(seed)
    users = round(mau * a.crowd_share)
    lookups = users * a.lookups_per_user
    weeks = round(lookups * a.week_share)
    qns = round(users * qn_per_user)
    cum, tot = [], 0.0
    for w in zipf_weights(sc.pool, sc.zipf_s):
        tot += w
        cum.append(tot)
    months = 2 if warm else 1
    events = [(rng.random() * 30 * months, rng.choice(HOURS), "live") for _ in range(lookups * months)]
    events += [(rng.random() * 30 * months, rng.choice(HOURS), "week") for _ in range(weeks * months)]
    events += [(rng.random() * 30 * months, rng.choice(HOURS), "qn") for _ in range(qns * months)]
    events.sort()
    start = 30.0 if warm else 0.0
    profile: dict[int, tuple[bool, bool]] = {}
    mapped: set[int] = set()
    week_at: dict[int, float] = {}
    live_until: dict[int, float] = {}
    live_ok_until: dict[int, float] = {}
    streak: dict[int, int] = {}
    neighbours: dict[int, list[int]] = {}
    cr = {"forecast_new": 0, "forecast_refresh": 0, "live": 0}
    calls = {"forecast_new": 0, "forecast_refresh": 0, "live": 0}
    qn = {"requests": 0, "credits": 0, "zero_credit": 0}
    unique: set[int] = set()
    served = hits = 0

    def spend(op: str, credits: int, count: bool) -> None:
        if count:
            calls[op] += 1
            cr[op] += credits

    def pick() -> int:
        return bisect.bisect(cum, rng.random() * tot)

    def lookup(v: int, t: float, count: bool) -> None:
        """ensure_fresh(want_live=True): match once, then live at most once per venue-hour."""
        if count:
            unique.add(v)
        if v not in profile:
            profile[v] = (rng.random() < a.supported_share, rng.random() < a.live_share)
        supported, has_live = profile[v]
        if v not in mapped:
            mapped.add(v)
            spend("forecast_new", 2 if supported else 1, count)
            week_at[v] = t
        if not supported or live_until.get(v, -1) > t:
            return
        spend("live", 1, count)
        if has_live or policy == "shared":
            live_until[v] = math.floor(t) + 1
            if has_live:
                live_ok_until[v] = live_until[v]
            streak[v] = 0
        else:
            streak[v] = streak.get(v, 0) + 1
            live_until[v] = t + 24 if streak[v] >= a.live_streak else math.floor(t) + 1

    for day, hour, kind in events:
        t = math.floor(day) * 24 + hour + (day % 1) * 0.999
        count = day >= start
        before = sum(cr.values())
        v = pick()
        if count:
            served += 1
        if policy == "naive":
            if kind == "qn":  # origin + QN_MAX candidates, each forecast + live, no cache
                spend("forecast_new", 2 * (1 + QN_MAX), count)
                spend("live", 1 + QN_MAX, count)
            else:
                spend("forecast_new", 2, count)
                if kind == "live":
                    spend("live", 1, count)
        elif kind == "week":
            if count:
                unique.add(v)
            if v not in profile:
                profile[v] = (rng.random() < a.supported_share, rng.random() < a.live_share)
            if v not in mapped:  # typical-week demand matches without a live call (want_live=False)
                mapped.add(v)
                spend("forecast_new", 2 if profile[v][0] else 1, count)
                week_at[v] = t
            elif profile[v][0] and t - week_at[v] > 14 * 24:
                spend("forecast_refresh", 2, count)
                week_at[v] = t
        elif kind == "live":
            lookup(v, t, count)
        else:
            lookup(v, t, count)  # the origin
            if v not in neighbours:
                nrng = random.Random(seed * 1_000_003 + v)
                neighbours[v] = [
                    (bisect.bisect(cum, nrng.random() * tot) if sc.neighbours == "popular" else nrng.randrange(sc.pool))
                    for _ in range(QN_CANDIDATES)
                ]
            todo = [n for n in neighbours[v] if n != v and live_ok_until.get(n, -1) <= t][:QN_MAX]
            for n in todo:
                lookup(n, t, count)
        spent = sum(cr.values()) - before
        if count and kind == "qn":
            qn["requests"] += 1
            qn["credits"] += spent
            qn["zero_credit"] += spent == 0
        if count and spent == 0:
            hits += 1
    return {
        "users_requesting_crowd": users,
        "crowd_lookups": lookups,
        "typical_week_opens": weeks,
        "quiet_nearby_requests": qn["requests"],
        "quiet_nearby_credits": qn["credits"],
        "quiet_nearby_zero_credit_share": round(qn["zero_credit"] / qn["requests"], 3) if qn["requests"] else None,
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


def qn_sweep(a: argparse.Namespace, scen: dict[str, Scenario], maus: list[int]) -> list[dict]:
    """Quiet Nearby on top of the base workload: requests per participating user per month x candidate locality."""
    rows = []
    for mau in maus:
        for sc in scen.values():
            for mode in ("popular", "long_tail"):
                sc2 = Scenario(sc.name, sc.pool, sc.zipf_s, mode)
                for qpu in (0, 1, 3, 5):
                    row: dict = {"mau": mau, "scenario": sc.name, "candidates": mode, "qn_per_user": qpu}
                    for label, policy, warm in (
                        ("naive", "naive", False),
                        ("month1", "shared_demand", False),
                        ("steady", "shared_demand", True),
                    ):
                        runs = [simulate(mau, sc2, a, seed, policy, warm, qpu) for seed in range(a.runs)]
                        m = {
                            k: round(sum(r[k] for r in runs) / len(runs))
                            for k in (
                                "credits_total",
                                "quiet_nearby_requests",
                                "quiet_nearby_credits",
                                "external_calls_total",
                            )
                        }
                        m["cache_hit_ratio"] = round(sum(r["cache_hit_ratio"] for r in runs) / len(runs), 3)
                        z = [
                            r["quiet_nearby_zero_credit_share"]
                            for r in runs
                            if r["quiet_nearby_zero_credit_share"] is not None
                        ]
                        m["qn_zero_credit_share"] = round(sum(z) / len(z), 3) if z else None
                        m["qn_credits_per_request"] = (
                            round(m["quiet_nearby_credits"] / m["quiet_nearby_requests"], 2)
                            if m["quiet_nearby_requests"]
                            else None
                        )
                        m["pro_usage_usd"] = round(pro_usage(m["credits_total"]), 2)
                        row[label] = m
                    row["qn_worst_case_credits"] = 12 * row["steady"]["quiet_nearby_requests"]
                    rows.append(row)
    return rows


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
    if not a.calibrate:
        out["quiet_nearby"] = qn_sweep(a, scen, maus)
    Path(a.out).write_text(json.dumps(out, indent=1))
    for r in out.get("quiet_nearby", []):
        print(
            "QN",
            r["mau"],
            r["scenario"],
            r["candidates"],
            r["qn_per_user"],
            r["steady"]["credits_total"],
            r["steady"]["qn_credits_per_request"],
            r["steady"]["pro_usage_usd"],
        )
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
