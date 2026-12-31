"""Simulated monthly BestTime workload through the real API, service, cache and ledger (mocked provider, no credits).

A simulated clock replaces `utcnow` in the BestTime modules so one process can replay a month of crowd lookups in
seconds. The provider is a fake whose venue outcomes are drawn once per venue (supported share, live share), which
are inputs taken from the real coverage sample. Output: JSON with demand, cache and credit metrics per scenario.

    uv run python scripts/besttime_workload_sim.py --db-url postgresql+asyncpg://rova@127.0.0.1:55434/rova_sim \
        --out ../docs/backend/besttime/workload_sim.json

Assumptions (configurable): MAU 100, 60 % use crowd information, 10 lookups each per month (600 lookups); 35 % of
lookups also open the typical week; lookups fall in venue-local hours 08:00-20:00. Scenarios: concentrated (Zipf over
40 popular venues in one region) and dispersed (uniform over 500 venues in 14 countries).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import statistics
import sys
import time
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

COUNTRIES = ["IN", "US", "GB", "CA", "AU", "AE", "SG", "MY", "PH", "FR", "DE", "NL", "ES", "IT"]


class SimClock:
    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now


def build_fake(clock: SimClock, supported: float, live_share: float, seed: int):  # noqa: ANN201
    from app.domains.crowds.besttime import client as bt_client
    from app.domains.crowds.besttime.types import ForecastResult, LiveReading, ProviderVenue

    fix = json.loads((Path(__file__).resolve().parents[1] / "tests/besttime/fixtures/forecast_ok.json").read_text())
    base_venue = bt_client.parse_venue(fix["venue_info"])
    week = bt_client.parse_week(fix["analysis"], base_venue.timezone)
    days = tuple(
        replace(d, hours=tuple(None if h is None and i < 7 else (h or 40) for i, h in enumerate(d.hours)))
        for d in week.days
    )
    week = replace(week, days=days, timezone="UTC")

    class Fake:
        def __init__(self) -> None:
            self.calls: dict[str, int] = {}
            self.rng = random.Random(seed)
            self.profile: dict[str, tuple[bool, bool]] = {}
            self.coords: dict[str, tuple[float, float]] = {}
            self.live_profile: dict[str, bool] = {}

        def _p(self, key: str) -> tuple[bool, bool]:
            if key not in self.profile:
                self.profile[key] = (self.rng.random() < supported, self.rng.random() < live_share)
            return self.profile[key]

        async def forecast_new(self, q):  # noqa: ANN001, ANN202
            self.calls["forecast_new"] = self.calls.get("forecast_new", 0) + 1
            ok, _ = self._p(q.name)
            lat, lon = self.coords[q.name]
            vid = "ven_SIM_" + uuid.uuid5(uuid.NAMESPACE_DNS, q.name).hex
            if not ok:
                return ForecastResult(
                    "forecast_unavailable",
                    ProviderVenue(vid, q.name, None, None, None, None, None),
                    None,
                    404,
                    None,
                    900,
                )
            v = replace(
                base_venue,
                venue_id=vid,
                name=q.name,
                lat=lat,
                lon=lon,
                timezone="UTC",
                address=q.address,
                venue_type="TOURIST_DESTINATION",
            )
            return ForecastResult("ok", v, week, 200, None, 900)

        async def forecast_refresh(self, venue_id):  # noqa: ANN001, ANN202
            self.calls["forecast_refresh"] = self.calls.get("forecast_refresh", 0) + 1
            return ForecastResult("ok", replace(base_venue, venue_id=venue_id, timezone="UTC"), week, 200, None, 600)

        async def live(self, venue_id, now=None):  # noqa: ANN001, ANN202
            self.calls["live"] = self.calls.get("live", 0) + 1
            n = clock()
            start = n.replace(minute=0, second=0, microsecond=0)
            has_live = self.live_profile.setdefault(venue_id, self.rng.random() < live_share)  # per venue
            return LiveReading(
                has_live,
                None if has_live else "live_unavailable",
                45 if has_live else None,
                50,
                -5 if has_live else None,
                start,
                start + timedelta(hours=1),
                start + timedelta(hours=1),
                True,
                None,
                "UTC",
                None,
                200,
                None,
                400,
            )

    return Fake()


async def run_scenario(name: str, args: argparse.Namespace) -> dict:
    import httpx
    from sqlalchemy import func, select, text

    from app.core.config import get_settings
    from app.core.db import get_sessionmaker
    from app.domains.crowds.besttime import credits, read, service
    from app.domains.crowds.besttime.models import BestTimeCounter, BestTimeUsage
    from app.main import app
    from tests import factories as f

    rng = random.Random(args.seed)
    start = datetime(2027, 1, 4, 0, 0, tzinfo=UTC)
    clock = SimClock(start)
    for mod in (service, credits, read):
        mod.utcnow = clock  # type: ignore[attr-defined]
    s = get_settings()
    for k, v in {
        "besttime_enabled": True,
        "besttime_forecast_daily_limit": 10**6,
        "besttime_forecast_monthly_limit": 10**6,
        "besttime_query_daily_limit": 10**6,
        "besttime_query_monthly_limit": 10**6,
        "besttime_total_monthly_limit": 10**7,
        "rate_limit_enabled": False,
        "besttime_singleflight_wait_seconds": 2.0,
    }.items():
        object.__setattr__(s, k, v)
    object.__setattr__(s, "besttime_api_key_private", type(s.besttime_api_key_private)("pri_sim"))
    object.__setattr__(s, "besttime_api_key_public", type(s.besttime_api_key_public)("pub_sim"))
    fake = build_fake(clock, args.supported_share, args.live_share, args.seed)
    service.set_client(fake)
    service.reset_state()

    sm = get_sessionmaker()
    async with sm() as session:
        await session.execute(
            text(
                "TRUNCATE besttime_usage, besttime_counters, besttime_venue_mappings, "
                "besttime_venues, besttime_demand_daily, besttime_inflight, "
                "besttime_budget_alerts, destinations CASCADE"
            )
        )
        await session.commit()
        n_venues = 40 if name == "concentrated" else 500
        ids = []
        for i in range(n_venues):
            cc = "IN" if name == "concentrated" else COUNTRIES[i % len(COUNTRIES)]
            lat, lon = 10 + (i // 50) * 0.5 + (i % 50) * 0.01, 70 + (i % 50) * 0.01
            vname = f"SIM {name} Fort {i}"
            did = await f.destination(session, vname, lat, lon, "fort")
            await f.raw(
                session,
                "update destinations set name=:n, country_code=:c, locality='Simtown', "
                "admin_region='Simregion' where id=:i",
                n=vname,
                c=cc,
                i=did,
            )
            fake.coords[vname] = (lat, lon)
            ids.append(did)
        await session.commit()

    users = round(args.mau * args.crowd_share)
    lookups = users * args.lookups_per_user
    if name == "concentrated":
        weights = [1 / (r + 1) ** 1.1 for r in range(n_venues)]
    else:
        weights = [1.0] * n_venues
    times = sorted(start + timedelta(days=rng.random() * 30) for _ in range(lookups))
    times = [t.replace(hour=8 + rng.randrange(12)) for t in times]
    times.sort()
    lat_cached: list[float] = []
    lat_uncached: list[float] = []
    statuses: dict[str, int] = {}
    venue_hours: set[tuple] = set()
    qn_requests = qn_calls = 0
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://sim") as http:
        for t in times:
            clock.now = t
            did = rng.choices(ids, weights)[0]
            venue_hours.add((did, t.replace(minute=0, second=0, microsecond=0)))
            before = sum(fake.calls.values())
            t0 = time.perf_counter()
            r = await http.get("/api/v1/crowds/conditions", params={"destination_id": str(did), "fetch": "demand"})
            ms = (time.perf_counter() - t0) * 1000
            (lat_uncached if sum(fake.calls.values()) > before else lat_cached).append(ms)
            item = r.json()["items"][0]
            key = item["status"] if item["status"] != "unavailable" else f"unavailable:{item['reason']}"
            statuses[key] = statuses.get(key, 0) + 1
            if rng.random() < args.qn_per_user / args.lookups_per_user:
                before_qn = sum(fake.calls.values())
                await http.get("/api/v1/quiet-nearby", params={"destination_id": str(did), "fetch": "demand"})
                qn_requests += 1
                qn_calls += sum(fake.calls.values()) - before_qn
            if rng.random() < args.week_share:
                await http.get("/api/v1/crowds/typical-week", params={"destination_id": str(did), "fetch": "demand"})
    async with sm() as session:
        usage = dict(
            (
                await session.execute(
                    select(BestTimeUsage.operation, func.sum(BestTimeUsage.charged_credits)).group_by(
                        BestTimeUsage.operation
                    )
                )
            ).all()
        )
        counters = {
            op: dict(zip(credits.COUNTER_FIELDS, map(int, row), strict=True))
            for op, *row in (
                await session.execute(
                    select(
                        BestTimeCounter.operation,
                        *[func.sum(getattr(BestTimeCounter, c)) for c in credits.COUNTER_FIELDS],
                    ).group_by(BestTimeCounter.operation)
                )
            ).all()
        }
        unique = await session.scalar(text("select count(distinct destination_id) from besttime_demand_daily"))
    credits_used = int(sum(int(v or 0) for v in usage.values()))
    week_lookups = round(lookups * args.week_share)
    naive = lookups * 3 + week_lookups * 2  # no mapping or cache: name/address forecast (2) + live (1) every time
    upstream = sum(fake.calls.values())
    return {
        "scenario": name,
        "simulated": True,
        "venues_in_pool": n_venues,
        "users_requesting_crowd": users,
        "crowd_lookups": lookups,
        "typical_week_opens": week_lookups,
        "unique_venues_requested": int(unique or 0),
        "distinct_venue_hours_with_live_demand": len(venue_hours),
        "quiet_nearby_requests": qn_requests,
        "quiet_nearby_upstream_calls": qn_calls,
        "supported_venues": sum(1 for ok, _ in fake.profile.values() if ok),
        "live_venues": sum(1 for v in fake.live_profile.values() if v),
        "upstream_calls": dict(fake.calls),
        "upstream_calls_total": upstream,
        "credits_by_operation": {k: int(v or 0) for k, v in usage.items()},
        "credits_total": credits_used,
        "naive_credits_no_cache": naive,
        "credits_avoided": naive - credits_used,
        "credits_avoided_pct": round(100 * (naive - credits_used) / naive, 1),
        "requests_total": lookups + week_lookups,
        "requests_served_without_upstream": lookups + week_lookups - upstream,
        "cache_hit_ratio": round((lookups + week_lookups - upstream) / (lookups + week_lookups), 3),
        "counters": counters,
        "response_status": statuses,
        "latency_ms_cached_median": round(statistics.median(lat_cached), 2) if lat_cached else None,
        "latency_ms_uncached_median_mocked": round(statistics.median(lat_uncached), 2) if lat_uncached else None,
        "assumptions": {
            "mau": args.mau,
            "crowd_share": args.crowd_share,
            "lookups_per_user": args.lookups_per_user,
            "week_share": args.week_share,
            "supported_share": args.supported_share,
            "live_share": args.live_share,
        },
    }


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db-url", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mau", type=int, default=100)
    ap.add_argument("--crowd-share", type=float, default=0.6)
    ap.add_argument("--lookups-per-user", type=int, default=10)
    ap.add_argument("--week-share", type=float, default=0.35)
    ap.add_argument("--supported-share", type=float, default=0.6)
    ap.add_argument("--live-share", type=float, default=0.3)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--scenarios", default="concentrated,dispersed")
    ap.add_argument("--qn-per-user", type=float, default=0.0, help="Quiet Nearby requests per participating user/month")
    args = ap.parse_args()
    os.environ["ROVA_DATABASE_URL"] = args.db_url
    os.environ.setdefault("ROVA_LOG_LEVEL", "WARNING")
    out = [await run_scenario(n, args) for n in args.scenarios.split(",")]
    from app.core.db import dispose_engine

    await dispose_engine()
    Path(args.out).write_text(json.dumps(out, indent=1))
    for r in out:
        print(
            json.dumps(
                {
                    k: r[k]
                    for k in (
                        "scenario",
                        "unique_venues_requested",
                        "upstream_calls",
                        "credits_total",
                        "naive_credits_no_cache",
                        "credits_avoided_pct",
                        "cache_hit_ratio",
                    )
                }
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
