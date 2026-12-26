"""Controlled BestTime coverage sample (Sprint 2). The only script that sends real BestTime requests.

Runs real ROVA catalogue venues through the production path (`service.ensure_fresh`, trigger `coverage_test`), so
matching, the ledger, cooldowns and caching are exercised exactly as in the API. Sequential, one venue at a time,
with a hard credit cap checked against the ledger before every venue. Never run it in CI.

    ROVA_BESTTIME_ENABLED=true uv run python scripts/besttime_coverage.py --sample sample.json \
        --max-forecast 60 --max-query 5 --live-max 12 --out ../docs/backend/besttime/coverage_sample.json

sample.json: [{"country": "IN", "name": "Calangute Beach", "category": "beach", "admin_region": "Goa"}, ...]
The output holds ROVA ids and match evidence only: no BestTime payloads, ids, keys or user data.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import any_, func, literal, select  # noqa: E402

from app.core.db import dispose_engine, get_sessionmaker, utcnow  # noqa: E402
from app.domains.crowds.besttime import credits, service  # noqa: E402
from app.domains.crowds.besttime.models import BestTimeMapping, BestTimeUsage, BestTimeVenue  # noqa: E402
from app.domains.discovery.models import Destination  # noqa: E402


async def _find(session, item: dict) -> Destination | None:  # noqa: ANN001
    """Exact (case-insensitive) match on the OSM name, an alternative name or the English name. Largest venue wins."""
    n = item["name"].lower()
    q = select(Destination).where(
        Destination.status == "active",
        Destination.country_code == item["country"],
        (func.lower(Destination.name) == n)
        | (func.lower(Destination.localized_names["en"].astext) == n)
        | (literal(item["name"]) == any_(Destination.alt_names)),
    )
    if item.get("category"):
        q = q.where(Destination.category == item["category"])
    if item.get("admin_region"):
        q = q.where(Destination.admin_region == item["admin_region"])
    rows = (await session.scalars(q.order_by(Destination.boundary_area_m2.desc().nulls_last()).limit(1))).all()
    return rows[0] if rows else None


async def _spent(session) -> dict[str, int]:  # noqa: ANN001
    rows = (
        await session.execute(
            select(
                BestTimeUsage.bucket,
                func.sum(func.coalesce(BestTimeUsage.charged_credits, BestTimeUsage.reserved_credits)),
            )
            .where(BestTimeUsage.trigger == "coverage_test")
            .group_by(BestTimeUsage.bucket)
        )
    ).all()
    out = {"forecast": 0, "query": 0}
    out.update({b: int(n or 0) for b, n in rows})
    return out


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", required=True)
    ap.add_argument("--max-forecast", type=int, required=True, help="hard cap for this run (forecast bucket)")
    ap.add_argument("--max-query", type=int, default=0)
    ap.add_argument("--live-max", type=int, default=10, help="maximum live requests in this run")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if not service.configured():
        print("BestTime not configured (ROVA_BESTTIME_ENABLED and both keys required)", file=sys.stderr)
        return 2
    sample = json.loads(Path(a.sample).read_text())
    results: list[dict] = []
    client = service.get_client()
    async with get_sessionmaker()() as session:
        ks0 = await client.key_status()
        live_used = 0
        for item in sample:
            spent = await _spent(session)
            if spent["forecast"] + 2 + (1 if live_used < a.live_max else 0) > a.max_forecast:
                print(f"STOP: forecast cap {a.max_forecast} reached ({spent})")
                break
            dest = await _find(session, item)
            rec: dict = {k: item.get(k) for k in ("country", "name", "category", "popularity")}
            if dest is None:
                rec["result"] = "not_in_catalogue"
                results.append(rec)
                print(json.dumps(rec, ensure_ascii=False))
                continue
            rec.update(
                destination_id=str(dest.id),
                category=dest.category,
                locality=dest.locality,
                admin_region=dest.admin_region,
            )
            want_live = live_used < a.live_max
            before = len((await session.scalars(select(BestTimeUsage.id))).all())
            t0 = time.monotonic()
            out = await service.ensure_fresh(
                session, dest, service.Demand(trigger="coverage_test", want_live=want_live, enforce_abuse_limits=False)
            )
            rec["wall_ms"] = round((time.monotonic() - t0) * 1000)
            live_used += out.calls.count("live")
            m = await session.get(BestTimeMapping, dest.id, populate_existing=True)
            v = (
                await session.get(BestTimeVenue, m.besttime_venue_id, populate_existing=True)
                if m.besttime_venue_id
                else None
            )
            usage = (await session.scalars(select(BestTimeUsage).order_by(BestTimeUsage.id).offset(before))).all()
            checks = m.match_checks or {}
            rec.update(
                mapping_state=m.state,
                match_reasons=m.match_reasons,
                distance_m=checks.get("distance_m"),
                name_similarity=checks.get("name_similarity"),
                provider_type_verdict=checks.get("type_verdict"),
                provider_venue_type=v.venue_type if v else None,
                typical_week=bool(v and v.week),
                live_requested="live" in out.calls,
                live_available=bool(v and v.live_available) if "live" in out.calls else None,
                live_reason=(v.live or {}).get("reason") if v and "live" in out.calls else out.live_reason,
                calls=[
                    {
                        "op": u.operation,
                        "outcome": u.outcome,
                        "http": u.http_status,
                        "credits": u.charged_credits,
                        "ms": u.duration_ms,
                    }
                    for u in usage
                ],
            )
            results.append(rec)
            print(json.dumps(rec, ensure_ascii=False, default=str))
        await asyncio.sleep(5)
        ks1 = await client.key_status()
        await credits.record_balance(session, ks1.credits_forecast, ks1.credits_query)
        summary = {
            "run_at": utcnow().isoformat(),
            "ledger_estimate": await _spent(session),
            "provider_balance_before": {"forecast": ks0.credits_forecast, "query": ks0.credits_query},
            "provider_balance_after_5s": {"forecast": ks1.credits_forecast, "query": ks1.credits_query},
            "note": "BestTime updates the /keys balance with a delay; reconcile again later.",
        }
    Path(a.out).write_text(
        json.dumps({"summary": summary, "venues": results}, indent=1, ensure_ascii=False, default=str)
    )
    print(json.dumps(summary))
    await client.aclose()
    await dispose_engine()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
