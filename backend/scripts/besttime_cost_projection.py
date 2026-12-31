"""Monthly BestTime cost projections. Projections, not measurements.

A Monte Carlo replay of ROVA's caching rules. Sprint 2 introduced the model; Sprint 4 extends it with Scenario C.
Scenario labels used in the Sprint 4 output:

* A, naive: every lookup forecasts by name and address (2 credits, 1 if unsupported) and calls live (1). No shared
  cache. Every week view forecasts again. Quiet Nearby makes origin plus 3 candidate lookups without any cache.
* B, Sprint 2 (`shared_demand`): mapping and shared live cache, one live call per venue per local clock hour with
  demand, 3-miss live cooldown (24 h) for venues without live data, typical week refreshed after 14 days, and
  Quiet Nearby walks the first 3 non-verified candidates of 10 (attempts count as slots, no early stop).
* C, Sprint 4 (`sprint4`): B plus the frozen Sprint 4 contract (CONTRACT_FREEZE.md, Sprint 4 working
  set; summary in docs/backend/INFRASTRUCTURE_COST_POLICY.md section 14.4):
  cache-first Quiet Nearby with early stop at the first low live reading, no enrichment when a low reading is already
  cached, up to 30 candidates walked where only candidates that can make a live call use a slot, one provider run per
  origin per local hour, a 12-credit request cap, and a 30-minute backoff after a failed live call.

Common mechanics (all shared-cache policies): an unsupported venue is re-matched after `--negative-cache-days`
(30, the `besttime_unsupported_cooldown_days` default; -1 means never re-matched, the Sprint 2 assumption). A
`--monthly-credit-cap` stops provider spend once the counted month reaches the cap (budget exhaustion).
Typical-week views cost 0 once the week is cached. Query credits stay at 0 in every scenario (no flow calls
`query_week` or Venue Search).

Demand profiles: typical (`--lookups-per-user`, `--week-share`, 1 Quiet Nearby request per participating user per
month) and higher (2.5x lookups, 50 % week views, 3 Quiet Nearby requests per participating user per month).
Geography: concentrated (Zipf over 2,000 venues, s = 1.1) and dispersed (Zipf over 100,000 venues, s = 0.5). These
match the Sprint 2 pools, so Scenario B reproduces the Sprint 2 table when run with `--negative-cache-days -1`.

Known model limits. A live reading counts as low with probability `--live-low-share` (assumed, drawn per venue).
Typical-week levels, provider timeouts and 429 responses are simplified: a timeout is one charged credit, a 429 is
not modelled. The Quiet Nearby candidate list is a fixed random list per origin, not the real PostGIS ordering.
`--calibrate` replays the 100-MAU DB simulation pools (40 concentrated / 500 dispersed) as in Sprint 2.

Prices (https://besttime.app/subscription/pricing, fetched 2026-12-25): Basic Usage $29/month minimum, $0.04/credit,
no live; Pro Usage $99/month + $0.009/credit for the first 10,000, $0.006 for 10,000-100,000, $0.001 above 100,000
(marginal tiers); Pro Venues $96/month for 50 unique venues/month. Rechecked against the Sprint 4 run: not rechecked
in Sprint 4 (no network call was made). Credit prices are the variable cost. `credit_cost_usd` excludes the base fee.

Usage: `python scripts/besttime_cost_projection.py --out <file.json> [--runs 3] [--qn-sweep]`.
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import random
from dataclasses import dataclass, replace
from pathlib import Path

HOURS = list(range(8, 20))
QN_MAX = 3  # ROVA_BESTTIME_QUIET_NEARBY_MAX_ENRICHMENTS
QN_CREDIT_CAP = 12  # Sprint 4 per-request cap (CONTRACT_FREEZE.md section 6, 12-credit guard)
QN_CANDIDATES_SPRINT2 = 10  # nearby alternatives ranked per request (Sprint 2 walk, API default limit)
QN_CANDIDATES_SPRINT4 = 30  # Sprint 4 walks up to 30 candidates, independent of the response limit
LIVE_BACKOFF_HOURS = 0.5  # besttime_temporary_cooldown_minutes default (30 minutes)


@dataclass(frozen=True)
class Scenario:
    name: str
    pool: int
    zipf_s: float
    neighbours: str = "popular"  # Quiet Nearby candidates: "popular" (Zipf) or "long_tail" (uniform over the pool)


@dataclass(frozen=True)
class Policy:
    name: str
    shared: bool = True  # shared mapping and live cache across users
    streak_cooldown: bool = True  # Sprint 2: venue without live data skipped for 24 h after `live_streak` misses
    skip_uncallable: bool = False  # Sprint 4: candidates that cannot make a live call use no slot
    qn_early_stop: bool = False  # Sprint 4: no enrichment when a low live reading is cached; stop at the first one
    qn_hour_marker: bool = False  # Sprint 4: one provider run per origin per local hour
    live_backoff: bool = False  # Sprint 4: 30-minute backoff after a failed live call
    qn_credit_cap: int | None = None  # Sprint 4: 12-credit per-request guard
    candidates: int = QN_CANDIDATES_SPRINT2
    carousel_demand: bool = False  # Sprint 2 app: each carousel favourite also sent a demand /quiet-nearby (Stage A)


POLICIES = {
    "naive": Policy("naive", shared=False, streak_cooldown=False, candidates=QN_CANDIDATES_SPRINT2),
    "shared": Policy("shared", streak_cooldown=False),
    "shared_demand": Policy("shared_demand", carousel_demand=True),
    "sprint4": Policy(
        "sprint4",
        skip_uncallable=True,
        qn_early_stop=True,
        qn_hour_marker=True,
        live_backoff=True,
        qn_credit_cap=QN_CREDIT_CAP,
        candidates=QN_CANDIDATES_SPRINT4,
    ),
    "sprint4_no_early_stop": Policy(
        "sprint4_no_early_stop",
        skip_uncallable=True,
        qn_early_stop=False,
        qn_hour_marker=True,
        live_backoff=True,
        qn_credit_cap=QN_CREDIT_CAP,
        candidates=QN_CANDIDATES_SPRINT4,
    ),
}


def zipf_weights(n: int, s: float) -> list[float]:
    return [1 / (r + 1) ** s for r in range(n)]


def simulate(
    mau: int, sc: Scenario, a: argparse.Namespace, seed: int, pol: Policy, warm: bool = False, qn_per_user: float = 0.0
) -> dict:
    """One simulated month. warm=True replays a previous month first (mappings, cooldowns and weeks persist) and
    reports only the second month. qn_per_user = Quiet Nearby requests (with a selected origin) per participating
    user per month."""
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
    neg_hours = None if a.negative_cache_days < 0 else a.negative_cache_days * 24
    week_hours = a.week_refresh_days * 24
    cap = a.monthly_credit_cap
    profile: dict[int, tuple[bool, bool]] = {}
    mapped: dict[int, float] = {}
    week_at: dict[int, float] = {}
    live_until: dict[int, float] = {}
    live_ok_until: dict[int, float] = {}
    backoff_until: dict[int, float] = {}
    streak: dict[int, int] = {}
    neighbours: dict[int, list[int]] = {}
    low: dict[int, bool] = {}
    qn_marker: set[tuple[int, int]] = set()
    cr = {"forecast_new": 0, "forecast_refresh": 0, "live": 0}
    calls = {"forecast_new": 0, "forecast_refresh": 0, "live": 0}
    qn = {"requests": 0, "credits": 0, "zero_credit": 0, "low_alternative": 0}
    qn_out = {"success": 0, "unknown": 0, "none": 0, "forecast_credits": 0, "live_credits": 0}
    st = {"all": 0, "blocked": 0, "guard_blocked": 0}
    req: dict = {"limit": None, "spent": 0, "active": False}
    unique: set[int] = set()
    hours: set[tuple[int, int]] = set()
    served = hits = 0

    def pick() -> int:
        return bisect.bisect(cum, rng.random() * tot)

    def ensure_profile(v: int) -> tuple[bool, bool]:
        if v not in profile:
            profile[v] = (rng.random() < a.supported_share, rng.random() < a.live_share)
        return profile[v]

    def is_low(v: int) -> bool:
        # Separate seeded draw, so the main random sequence (and the Sprint 2 reproduction) is unchanged.
        if v not in low:
            low[v] = random.Random(seed * 2_000_003 + v).random() < a.live_low_share
        return low[v]

    def spend(op: str, credits: int, count: bool) -> bool:
        if req["limit"] is not None and req["spent"] + credits > req["limit"]:
            st["guard_blocked"] += 1
            return False
        if count and cap and sum(cr.values()) + credits > cap:
            st["blocked"] += 1
            return False
        req["spent"] += credits
        st["all"] += credits
        if count:
            calls[op] += 1
            cr[op] += credits
            if req["active"]:
                qn_out["live_credits" if op == "live" else "forecast_credits"] += credits
        return True

    def match_due(v: int, t: float, supported: bool) -> bool:
        if v not in mapped:
            return True
        return (not supported) and neg_hours is not None and t - mapped[v] >= neg_hours

    def lookup(v: int, t: float, count: bool) -> bool:
        """ensure_fresh(want_live=True): match once, then live at most once per venue-hour. False if a budget block
        stopped the call."""
        if count:
            unique.add(v)
            hours.add((v, math.floor(t)))
        supported, has_live = ensure_profile(v)
        if match_due(v, t, supported):
            if not spend("forecast_new", 2 if supported else 1, count):
                return False
            mapped[v] = t
            week_at[v] = t
        if not supported or live_until.get(v, -1) > t:
            return True
        if pol.live_backoff and backoff_until.get(v, -1) > t:
            return True
        if not spend("live", 1, count):
            return False
        if a.failure_share and rng.random() < a.failure_share:
            # Timeout after send: the reservation is charged; no live state is written.
            if pol.live_backoff:
                backoff_until[v] = t + LIVE_BACKOFF_HOURS
            return True
        if has_live or not pol.streak_cooldown:
            live_until[v] = math.floor(t) + 1
            if has_live:
                live_ok_until[v] = live_until[v]
            streak[v] = 0
        else:
            streak[v] = streak.get(v, 0) + 1
            live_until[v] = t + 24 if streak[v] >= a.live_streak else math.floor(t) + 1
        return True

    def week_view(v: int, t: float, count: bool) -> None:
        supported, _ = ensure_profile(v)
        if count:
            unique.add(v)
        if match_due(v, t, supported):
            if spend("forecast_new", 2 if supported else 1, count):
                mapped[v] = t
                week_at[v] = t
        elif supported and t - week_at[v] > week_hours:
            if spend("forecast_refresh", 2, count):
                week_at[v] = t

    def candidates(origin: int) -> list[int]:
        if origin not in neighbours:
            nrng = random.Random(seed * 1_000_003 + origin)
            neighbours[origin] = [
                (bisect.bisect(cum, nrng.random() * tot) if sc.neighbours == "popular" else nrng.randrange(sc.pool))
                for _ in range(pol.candidates)
            ]
        return [n for n in neighbours[origin] if n != origin]

    def live_verified(n: int, t: float) -> bool:
        return live_ok_until.get(n, -1) > t

    def low_verified(n: int, t: float) -> bool:
        return live_verified(n, t) and is_low(n)

    def supported_estimate(n: int) -> bool:
        # Reporting only: a venue not yet profiled uses a separate seeded draw, so the main replay is unchanged.
        if n in profile:
            return profile[n][0]
        return random.Random(seed * 3_000_017 + n).random() < a.supported_share

    def classify(cands: list[int], t: float) -> str:
        """One Quiet Nearby answer. success: a verified low alternative. unknown: no verified low alternative, but a
        supported candidate whose crowd level is unknown. none: neither."""
        if any(low_verified(n, t) for n in cands):
            return "success"
        if any(supported_estimate(n) and not live_verified(n, t) for n in cands):
            return "unknown"
        return "none"

    def can_call_live(n: int, t: float) -> bool:
        supported, _ = ensure_profile(n)
        if n in mapped and not supported and not match_due(n, t, supported):
            return False
        if live_until.get(n, -1) > t:
            return False
        return not (pol.live_backoff and backoff_until.get(n, -1) > t)

    def qn_request(v: int, t: float, count: bool, hero: bool = True) -> None:
        hour = math.floor(t)
        if pol.qn_hour_marker and (v, hour) in qn_marker:
            if count:
                qn["requests"] += 1
                qn["zero_credit"] += 1
                qn["low_alternative"] += any(low_verified(n, t) for n in candidates(v))
                qn_out[classify(candidates(v), t)] += 1
            return  # the origin's hour is already spent: cache-only answer, no provider run
        req["limit"], req["spent"], req["active"] = pol.qn_credit_cap, 0, True
        before = st["all"]
        lookup(v, t, count)  # origin, through ensure_fresh under the request budget
        cands = candidates(v)
        if pol.qn_early_stop and any(low_verified(n, t) for n in cands):
            pass  # sufficient cached evidence: no enrichment
        else:
            slots = 0
            for n in cands:
                if pol.skip_uncallable:
                    if not can_call_live(n, t):
                        continue  # cached reading, cooldown, backoff or unmatched-unsupported: no slot used
                elif live_verified(n, t):
                    continue  # Sprint 2 walk: candidates with a live reading are skipped, slots are attempts
                if slots >= QN_MAX:
                    break
                b = st["all"]
                ok = lookup(n, t, count)
                if not pol.skip_uncallable or st["all"] > b:
                    slots += 1
                if not ok:
                    break  # budget blocked: stop enriching
                if pol.qn_early_stop and low_verified(n, t):
                    break
        spent = st["all"] - before
        if pol.qn_hour_marker and spent > 0:
            qn_marker.add((v, hour))
        req["limit"], req["active"] = None, False
        if count:
            qn["requests"] += 1
            qn["credits"] += spent
            qn["zero_credit"] += spent == 0
            qn["low_alternative"] += any(low_verified(n, t) for n in cands)
            qn_out[classify(cands, t)] += 1
        if hero and pol.carousel_demand:
            for _ in range(a.carousel_calls):
                qn_request(pick(), t, count, hero=False)

    for day, hour, kind in events:
        t = math.floor(day) * 24 + hour + (day % 1) * 0.999
        count = day >= start
        before = st["all"]
        v = pick()
        if count:
            served += 1
        if not pol.shared:  # naive
            if kind == "qn":  # origin + 3 candidates, each forecast + live, no cache
                spend("forecast_new", 2 * (1 + QN_MAX), count)
                spend("live", 1 + QN_MAX, count)
            else:
                spend("forecast_new", 2, count)
                if kind == "live":
                    spend("live", 1, count)
        elif kind == "week":
            week_view(v, t, count)
        elif kind == "live":
            lookup(v, t, count)
        else:
            qn_request(v, t, count)
        spent = st["all"] - before
        if count and spent == 0:
            hits += 1
    return {
        "users_requesting_crowd": users,
        "crowd_lookups": lookups,
        "typical_week_opens": weeks,
        "quiet_nearby_requests": qn["requests"],
        "quiet_nearby_credits": qn["credits"],
        "quiet_nearby_zero_credit_share": round(qn["zero_credit"] / qn["requests"], 3) if qn["requests"] else None,
        "quiet_nearby_low_alternative_share": round(qn["low_alternative"] / qn["requests"], 3)
        if qn["requests"]
        else None,
        "quiet_nearby_successes": qn_out["success"],
        "quiet_nearby_unknown": qn_out["unknown"],
        "quiet_nearby_none": qn_out["none"],
        "quiet_nearby_forecast_credits": qn_out["forecast_credits"],
        "quiet_nearby_live_credits": qn_out["live_credits"],
        "unique_venues": len(unique),
        "distinct_venue_hours": len(hours),
        "external_calls": calls,
        "external_calls_total": sum(calls.values()),
        "credits": cr,
        "credits_total": sum(cr.values()),
        "query_credits": 0,
        "cache_hit_ratio": round(hits / served, 3) if served else 0.0,
        "budget_blocked_requests": st["blocked"],
        "qn_guard_blocked": st["guard_blocked"],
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


def aggregate(runs: list[dict]) -> dict:
    """Mean over seeds for one policy and one month."""
    n = len(runs)
    mean = {
        k: round(sum(r[k] for r in runs) / n)
        for k in (
            "unique_venues",
            "distinct_venue_hours",
            "external_calls_total",
            "credits_total",
            "crowd_lookups",
            "users_requesting_crowd",
            "typical_week_opens",
            "quiet_nearby_requests",
            "quiet_nearby_credits",
            "quiet_nearby_successes",
            "quiet_nearby_unknown",
            "quiet_nearby_none",
            "quiet_nearby_forecast_credits",
            "quiet_nearby_live_credits",
            "budget_blocked_requests",
            "qn_guard_blocked",
        )
    }
    mean["cache_hit_ratio"] = round(sum(r["cache_hit_ratio"] for r in runs) / n, 3)
    z = [r["quiet_nearby_zero_credit_share"] for r in runs if r["quiet_nearby_zero_credit_share"] is not None]
    mean["qn_zero_credit_share"] = round(sum(z) / len(z), 3) if z else None
    lo = [r["quiet_nearby_low_alternative_share"] for r in runs if r["quiet_nearby_low_alternative_share"] is not None]
    mean["qn_low_alternative_share"] = round(sum(lo) / len(lo), 3) if lo else None
    mean["qn_credits_per_request"] = (
        round(mean["quiet_nearby_credits"] / mean["quiet_nearby_requests"], 2)
        if mean["quiet_nearby_requests"]
        else None
    )
    mean["credits_by_operation"] = {op: round(sum(r["credits"][op] for r in runs) / n) for op in runs[0]["credits"]}
    mean["external_calls_by_operation"] = {
        op: round(sum(r["external_calls"][op] for r in runs) / n) for op in runs[0]["external_calls"]
    }
    mean["query_credits"] = 0
    mean["qn_success_share"] = (
        round(mean["quiet_nearby_successes"] / mean["quiet_nearby_requests"], 3)
        if mean["quiet_nearby_requests"]
        else None
    )
    mean["qn_credits_per_success"] = (
        round(mean["quiet_nearby_credits"] / mean["quiet_nearby_successes"], 2)
        if mean["quiet_nearby_successes"]
        else None
    )
    # Marginal provider cost of the Quiet Nearby credits inside the month's tier schedule (base fee excluded).
    qn_usd = [pro_usage(r["credits_total"]) - pro_usage(r["credits_total"] - r["quiet_nearby_credits"]) for r in runs]
    mean["qn_provider_usd"] = round(sum(qn_usd) / n, 2)
    mean["qn_provider_usd_per_success"] = (
        round(mean["qn_provider_usd"] / mean["quiet_nearby_successes"], 4) if mean["quiet_nearby_successes"] else None
    )
    c = mean["credits_total"]
    mean["credit_cost_usd"] = round(pro_usage(c) - 99, 2)
    mean["pro_usage_usd"] = round(pro_usage(c), 2)
    mean["basic_usage_usd_no_live"] = round(basic_usage(c - mean["credits_by_operation"]["live"]), 2)
    mean["storage"] = storage_bytes(mean["unique_venues"], mean["external_calls_total"])
    return mean


def run(mau: int, sc: Scenario, a: argparse.Namespace, pol_name: str, warm: bool, qn_per_user: float) -> dict:
    pol = POLICIES[pol_name]
    res = aggregate([simulate(mau, sc, a, seed, pol, warm, qn_per_user) for seed in range(a.runs)])
    res["cost_per_mau_pro_usd"] = round(res["pro_usage_usd"] / mau, 4)
    return res


def saving(base: dict, new: dict) -> dict:
    n, m = base["credits_total"], new["credits_total"]
    return {
        "credits": n - m,
        "pct": round(100 * (n - m) / n, 1) if n else 0.0,
        "usd_credit_cost": round((pro_usage(n) - 99) - (pro_usage(m) - 99), 2),
        "external_calls": base["external_calls_total"] - new["external_calls_total"],
    }


DEMAND = {
    "typical": {"lookups_mult": 1.0, "week_share": None, "qn_per_user": 1.0},
    "higher": {"lookups_mult": 2.5, "week_share": 0.5, "qn_per_user": 3.0},
}


def with_args(a: argparse.Namespace, **kw) -> argparse.Namespace:
    return argparse.Namespace(**(vars(a) | kw))


def demand_args(a: argparse.Namespace, demand: str) -> argparse.Namespace:
    d = DEMAND[demand]
    return with_args(
        a,
        lookups_per_user=round(a.lookups_per_user * d["lookups_mult"]),
        week_share=d["week_share"] if d["week_share"] is not None else a.week_share,
    )


def scenario_matrix(a: argparse.Namespace, scen: dict[str, Scenario], maus: list[int]) -> list[dict]:
    rows = []
    for mau in maus:
        for geo, base_sc in scen.items():
            sc = replace(base_sc, pool=max(1, round(base_sc.pool * a.pool_scale)))
            for demand in DEMAND:
                ns = demand_args(a, demand)
                qpu = DEMAND[demand]["qn_per_user"]
                row: dict = {"mau": mau, "geography": geo, "demand": demand, "venue_pool": sc.pool}
                row["A_naive"] = run(mau, sc, ns, "naive", False, qpu)
                row["B_sprint2_month1"] = run(mau, sc, ns, "shared_demand", False, qpu)
                row["B_sprint2_steady"] = run(mau, sc, ns, "shared_demand", True, qpu)
                row["C_sprint4_month1"] = run(mau, sc, ns, "sprint4", False, qpu)
                row["C_sprint4_steady"] = run(mau, sc, ns, "sprint4", True, qpu)
                row["saving_C_vs_A_month"] = saving(row["A_naive"], row["C_sprint4_steady"])
                row["saving_C_vs_B_steady"] = saving(row["B_sprint2_steady"], row["C_sprint4_steady"])
                rows.append(row)
    return rows


SENSITIVITY = [
    # (parameter, value, overrides). Overrides apply to the scenario, the demand args or the Quiet Nearby rate.
    ("venue_pool_scale", 0.5, {"pool_scale": 0.5}),
    ("venue_pool_scale", 2.0, {"pool_scale": 2.0}),
    ("lookups_per_user", 5, {"lookups_per_user": 5}),
    ("lookups_per_user", 20, {"lookups_per_user": 20}),
    ("quiet_nearby_per_user", 0.0, {"qn_per_user": 0.0}),
    ("quiet_nearby_per_user", 3.0, {"qn_per_user": 3.0}),
    ("provider_supported_share", 0.3, {"supported_share": 0.3}),
    ("provider_supported_share", 0.9, {"supported_share": 0.9}),
    ("live_data_share", 0.1, {"live_share": 0.1}),
    ("live_data_share", 0.6, {"live_share": 0.6}),
    ("live_low_share", 0.15, {"live_low_share": 0.15}),
    ("live_low_share", 0.6, {"live_low_share": 0.6}),
    ("negative_cache_days", 0, {"negative_cache_days": 0}),
    ("negative_cache_days", 90, {"negative_cache_days": 90}),
    ("typical_week_refresh_days", 7, {"week_refresh_days": 7}),
    ("typical_week_refresh_days", 30, {"week_refresh_days": 30}),
    ("provider_failure_share", 0.05, {"failure_share": 0.05}),
    ("candidates_locality", "long_tail", {"neighbours": "long_tail"}),
    ("sprint2_app_carousel_calls_per_hero", 3, {"carousel_calls": 3}),
]
SENSITIVITY_POLICIES = ("naive", "shared_demand", "sprint4", "sprint4_no_early_stop")


def sensitivity(a: argparse.Namespace, scen: dict[str, Scenario], mau: int) -> list[dict]:
    """One parameter at a time, typical demand, steady month. Budget exhaustion uses absolute caps set from B's
    uncapped steady month, so the caps are the same for every policy."""
    rows = []
    for geo, base_sc in scen.items():
        base_sc = replace(base_sc, pool=max(1, round(base_sc.pool * a.pool_scale)))
        base_run = run(mau, base_sc, demand_args(a, "typical"), "shared_demand", True, DEMAND["typical"]["qn_per_user"])
        for param, value, ov in SENSITIVITY:
            ns = demand_args(a, "typical")
            sc = base_sc
            qpu = DEMAND["typical"]["qn_per_user"]
            if "pool_scale" in ov:
                sc = replace(sc, pool=max(1, round(sc.pool * ov["pool_scale"])))
            if "neighbours" in ov:
                sc = replace(sc, neighbours=ov["neighbours"])
            if "qn_per_user" in ov:
                qpu = ov["qn_per_user"]
            ns = with_args(ns, **{k: v for k, v in ov.items() if k not in ("pool_scale", "neighbours", "qn_per_user")})
            res = {p: run(mau, sc, ns, p, True, qpu) for p in SENSITIVITY_POLICIES}
            rows.append({"geography": geo, "parameter": param, "value": value, "mau": mau, "policies": res})
        for cap_frac in (0.5, 0.25):
            cap = round(base_run["credits_total"] * cap_frac)
            ns = with_args(demand_args(a, "typical"), monthly_credit_cap=cap)
            res = {p: run(mau, base_sc, ns, p, True, DEMAND["typical"]["qn_per_user"]) for p in SENSITIVITY_POLICIES}
            rows.append(
                {"geography": geo, "parameter": "monthly_credit_cap", "value": cap, "mau": mau, "policies": res}
            )
    return rows


def qn_sweep(a: argparse.Namespace, scen: dict[str, Scenario], maus: list[int]) -> list[dict]:
    """Quiet Nearby on top of the base workload: requests per participating user per month x candidate locality."""
    rows = []
    for mau in maus:
        for sc in scen.values():
            for mode in ("popular", "long_tail"):
                sc2 = replace(sc, neighbours=mode)
                for qpu in (0, 1, 3, 5):
                    row: dict = {"mau": mau, "scenario": sc.name, "candidates": mode, "qn_per_user": qpu}
                    row["naive"] = run(mau, sc2, a, "naive", False, qpu)
                    row["shared_demand_steady"] = run(mau, sc2, a, "shared_demand", True, qpu)
                    row["sprint4_steady"] = run(mau, sc2, a, "sprint4", True, qpu)
                    row["qn_worst_case_credits"] = QN_CREDIT_CAP * row["sprint4_steady"]["quiet_nearby_requests"]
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
    ap.add_argument("--live-low-share", type=float, default=0.33, help="assumed share of live readings that are low")
    ap.add_argument("--live-streak", type=int, default=3)
    ap.add_argument("--negative-cache-days", type=float, default=30, help="-1 = never re-match unsupported venues")
    ap.add_argument("--week-refresh-days", type=float, default=14)
    ap.add_argument("--monthly-credit-cap", type=int, default=0, help="0 = no cap (counted month)")
    ap.add_argument("--failure-share", type=float, default=0.0, help="share of live calls that time out")
    ap.add_argument("--pool-scale", type=float, default=1.0)
    ap.add_argument(
        "--carousel-calls", type=int, default=0, help="extra demand /quiet-nearby per hero call (Sprint 2 app)"
    )
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--maus", default="100,1000,10000,100000")
    ap.add_argument("--sensitivity-mau", type=int, default=1000)
    ap.add_argument("--no-sensitivity", action="store_true")
    ap.add_argument("--qn-sweep", action="store_true", help="Sprint 2 Quiet Nearby sweep (slow at 100,000 MAU)")
    ap.add_argument("--calibrate", action="store_true")
    a = ap.parse_args()

    if a.calibrate:
        scen = {"concentrated": Scenario("concentrated", 40, 1.1), "dispersed": Scenario("dispersed", 500, 0.0)}
        out = {"assumptions": vars(a), "results": []}
        for geo, sc in scen.items():
            row = {"mau": 100, "scenario": geo}
            for p in ("naive", "shared", "shared_demand"):
                row[p] = run(100, sc, a, p, False, 0.0)
            out["results"].append(row)
        Path(a.out).write_text(json.dumps(out, indent=1))
        return 0

    scen = {
        "concentrated": Scenario("concentrated", 2_000, 1.1),
        "dispersed": Scenario("dispersed", 100_000, 0.5),
    }
    maus = [int(x) for x in a.maus.split(",")]
    out = {
        "assumptions": vars(a) | {"pools": {k: vars(v) for k, v in scen.items()}, "demand_profiles": DEMAND},
        "scenario_matrix": scenario_matrix(a, scen, maus),
    }
    if not a.no_sensitivity:
        out["sensitivity"] = sensitivity(a, scen, a.sensitivity_mau)
    if a.qn_sweep:
        out["quiet_nearby_sweep"] = qn_sweep(a, scen, maus)
    Path(a.out).write_text(json.dumps(out, indent=1))
    for r in out["scenario_matrix"]:
        print(
            r["mau"],
            r["geography"],
            r["demand"],
            {k: r[k]["credits_total"] for k in ("A_naive", "B_sprint2_steady", "C_sprint4_steady")},
            "C vs B pct:",
            r["saving_C_vs_B_steady"]["pct"],
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
