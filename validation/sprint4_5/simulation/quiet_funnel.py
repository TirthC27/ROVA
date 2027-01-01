"""Quiet Nearby funnel for DEF-06 (Sprint 4.5 validation). Read-only.

Run it against the harness database after a replay and before cleanup, so the synthetic accounts and their
presence rows are still present. It applies the application's own functions (`quiet.candidates`, `quiet.rank`,
`engine.conditions_for`, `service.fetchable_live`) to the end-of-replay cache. It writes nothing.

    ROVA_DATABASE_URL=postgresql+asyncpg://rova@127.0.0.1:55432/rova_s45 \
      backend/.venv/bin/python validation/sprint4_5/simulation/quiet_funnel.py \
      --plan <run>/evidence/i/plan_A_30d.json --out <run>/evidence/i/A_30d/quiet_funnel.json

Limits. The cache is read at the end of the replay, not at each request. The replay is shorter than every cache
lifetime (live readings last 60 minutes, the replay about 75 seconds), so no reading expires during the run.
An end-of-run reading therefore covers every request time. Counts are per Quiet Nearby request in the plan, using
the origin of each request. The rejection reasons are classified here with the same predicates `quiet.rank` uses.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import defer

from app.core.config import get_settings
from app.core.db import get_sessionmaker, utcnow
from app.core.geo import lat_expr, lon_expr
from app.domains.crowds import engine, quiet
from app.domains.crowds.besttime import credits
from app.domains.crowds.besttime import read as bt_read
from app.domains.crowds.besttime import service as besttime
from app.domains.crowds.besttime.matching import UNSUPPORTED_CATEGORIES
from app.domains.crowds.besttime.models import BestTimeUsage
from app.domains.discovery import service as discovery
from app.domains.discovery.models import Destination

RADIUS_M = 15_000  # the Quiet Nearby default (router `radius_m`)
OPEN_STATUSES = ("observed", "estimated")


def qn_origins(plan: dict[str, Any]) -> list[str]:
    """One origin id per planned Quiet Nearby request, in plan order."""
    out = []
    for user in plan["users"]:
        for e in user["events"]:
            if e["kind"] == "quiet_nearby_cache":
                out.append(e["venue_id"])
    return out


def classify(d: Destination, c: Any) -> str:
    """Closed-now exclusions, with the same predicates as `quiet.rank`. Other candidates are eligible."""
    hours = discovery.opening_hours(d, None)
    if hours.open_now is False or c.reason == "closed":
        return "excluded_closed"
    if c.reason == "typically_closed" and hours.open_now is not True:
        return "excluded_typically_closed"
    return "eligible"


async def origin_funnel(session: Any, origin_id: Any, now: Any, cache: dict[Any, dict[str, Any]]) -> dict[str, Any]:
    if origin_id in cache:
        return cache[origin_id]
    row = (
        await session.execute(
            select(
                Destination,
                lat_expr(Destination.location),
                lon_expr(Destination.location),
            )
            .where(Destination.id == origin_id)
            .options(defer(Destination.boundary))
        )
    ).first()
    if row is None:
        cache[origin_id] = {"missing_origin": 1}
        return cache[origin_id]
    origin, olat, olon = row
    origin_crowd = (await engine.conditions_for(session, [origin.id]))[origin.id]
    found = await quiet.candidates(session, olat, olon, RADIUS_M, origin)
    everything = await quiet.rank(session, found, RADIUS_M, origin, origin_crowd, None, len(found.rows) + 1)
    verification = {a.destination_id: a.verification for a in everything}
    ids = [d.id for d, *_ in found.rows]
    crowd = await engine.conditions_for(session, ids)
    live = await bt_read.cached_live(session, ids)
    maps = await besttime.mappings_for(session, ids)

    reasons: Counter[str] = Counter()
    support: Counter[str] = Counter()
    eligible: list[Destination] = []
    for d, *_ in found.rows:
        c = crowd[d.id]
        r = classify(d, c)
        reasons[r] += 1
        if r != "eligible":
            continue
        eligible.append(d)
        m = maps.get(d.id, (None, None))[0]
        if d.category in UNSUPPORTED_CATEGORIES:
            state = "unsupported_category"
        elif m is None:
            state = "never_matched"
        else:
            state = m.state
        support[state] += 1
        if m is not None and m.retry_after is not None and m.retry_after > now:
            support["negative_cache_active"] += 1
        lv = live.get(d.id)
        if lv is not None and lv.status in OPEN_STATUSES and lv.level is not None:
            reasons["eligible_valid_cached_live_reading"] += 1
            reasons[f"eligible_live_level_{lv.level}"] += 1
        # Rejection by rank: available evidence, but not a quieter alternative, or moderate with no comparable origin.
        if d.id not in verification:
            reasons["eligible_not_returned_by_rank"] += 1
        else:
            reasons[f"returned_{verification[d.id]}"] += 1
            if verification[d.id] == "unverified":
                reasons["returned_unknown_crowd"] += 1

    fetch = await besttime.fetchable_live(session, eligible, None) if eligible else []
    origin_ok = origin_crowd.status in OPEN_STATUSES and origin_crowd.level is not None
    out = {
        "pool_nearby": len(found.rows),
        "eligible": len(eligible),
        "supported_matched": support.get("matched", 0),
        "never_matched": support.get("never_matched", 0),
        "unsupported_category": support.get("unsupported_category", 0),
        "unsupported_mapping": support.get("unsupported", 0),
        "ambiguous_or_invalidated": support.get("ambiguous", 0) + support.get("invalidated", 0),
        "negative_cache_active": support.get("negative_cache_active", 0),
        "valid_cached_live_readings": reasons.get("eligible_valid_cached_live_reading", 0),
        "enrichment_candidates_fetchable_now": len(fetch),
        "origin_crowd_status": origin_crowd.status,
        "origin_crowd_basis": origin_crowd.basis,
        "origin_usable_evidence": origin_ok,
        "returned_verified_quieter": sum(1 for a in everything if a.verification == "verified_quieter"),
        "returned_verified_low": sum(1 for a in everything if a.verification == "verified_low"),
        "returned_unverified": sum(1 for a in everything if a.verification == "unverified"),
        "reasons": dict(reasons),
    }
    cache[origin_id] = out
    return out


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    plan = json.loads(args.plan.read_text())
    origins = qn_origins(plan)
    now = utcnow()
    cache: dict[Any, dict[str, Any]] = {}
    per_request: list[dict[str, Any]] = []
    async with get_sessionmaker()() as session:
        for oid in origins:
            per_request.append(await origin_funnel(session, uuid.UUID(oid), now, cache))
        budget = await credits.budget_state(session, now)
        rows = (
            await session.execute(
                select(
                    BestTimeUsage.created_at,
                    BestTimeUsage.charged_credits,
                    BestTimeUsage.status,
                    BestTimeUsage.trigger,
                    BestTimeUsage.operation,
                )
            )
        ).all()
    usage_by_status = Counter(r.status for r in rows)
    usage_by_trigger = Counter(f"{r.trigger}/{r.operation}" for r in rows)
    charged_by_trigger: Counter[str] = Counter()
    for r in rows:
        charged_by_trigger[r.trigger] += int(r.charged_credits or 0)
    charged = sum(int(r.charged_credits or 0) for r in rows)
    times = sorted(r.created_at for r in rows if r.created_at is not None)
    n = len(per_request)
    keys = [
        "pool_nearby",
        "eligible",
        "supported_matched",
        "never_matched",
        "unsupported_category",
        "unsupported_mapping",
        "ambiguous_or_invalidated",
        "negative_cache_active",
        "valid_cached_live_readings",
        "enrichment_candidates_fetchable_now",
        "returned_verified_quieter",
        "returned_verified_low",
        "returned_unverified",
    ]
    totals = {k: sum(p.get(k, 0) for p in per_request) for k in keys}
    origin_usable = sum(1 for p in per_request if p.get("origin_usable_evidence"))
    reason_totals: Counter[str] = Counter()
    for p in per_request:
        reason_totals.update(p.get("reasons", {}))
    result = {
        "schema": "rova-sprint4-5-quiet-funnel/1",
        "requests": n,
        "distinct_origins": len(cache),
        "per_request_mean": {k: round(totals[k] / n, 2) if n else None for k in keys},
        "totals": totals,
        "origin_usable_evidence_requests": origin_usable,
        "origin_crowd_status_histogram": dict(Counter(p.get("origin_crowd_status") for p in per_request)),
        "origin_crowd_basis_histogram": dict(Counter(str(p.get("origin_crowd_basis")) for p in per_request)),
        "reason_totals_over_requests": dict(reason_totals),
        "budget_state_at_end": budget,
        "besttime_usage_rows_by_status": dict(usage_by_status),
        "besttime_usage_rows_by_trigger_operation": dict(usage_by_trigger),
        "besttime_charged_credits_by_trigger": dict(charged_by_trigger),
        "besttime_charged_credits_total": charged,
        "besttime_usage_first_created_at": times[0].isoformat() if times else None,
        "besttime_usage_last_created_at": times[-1].isoformat() if times else None,
        "settings": {
            "forecast_daily_limit": get_settings().besttime_forecast_daily_limit,
            "forecast_monthly_limit": get_settings().besttime_forecast_monthly_limit,
            "total_monthly_limit": get_settings().besttime_total_monthly_limit,
            "quiet_nearby_max_enrichments": get_settings().besttime_quiet_nearby_max_enrichments,
            "crowd_min_cohort": get_settings().crowd_min_cohort,
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True, default=str) + "\n")
    print(
        json.dumps(
            {k: result[k] for k in ("requests", "distinct_origins", "per_request_mean")},
            indent=2,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
