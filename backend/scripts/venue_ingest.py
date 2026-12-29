"""OSM venue ingestion CLI (the only entry point for venue imports). Needs `uv sync --group ingest`.

    # one validation region, a dry run first
    uv run --group ingest python scripts/venue_ingest.py run --region goa --dry-run
    uv run --group ingest python scripts/venue_ingest.py run --region goa
    # one country, several countries (sequential, one extract at a time), or every configured country
    uv run --group ingest python scripts/venue_ingest.py run --country IN
    uv run --group ingest python scripts/venue_ingest.py run --countries GB,FR,DE
    uv run --group ingest python scripts/venue_ingest.py run --all
    # scheduled refresh (cron/systemd timer, e.g. daily): only extracts whose refresh_days have elapsed and
    # whose Geofabrik sequence number advanced since the last successful run
    uv run --group ingest python scripts/venue_ingest.py scheduled
    # at most N due extracts per invocation (smallest first); hosts call scripts/venue_refresh.sh instead,
    # which adds a host lock, retries and a JSON run log (deploy/venue-refresh/README.md)
    uv run --group ingest python scripts/venue_ingest.py scheduled --max-extracts 1
    uv run python scripts/venue_ingest.py status
    uv run python scripts/venue_ingest.py report --out-dir ../docs/backend/venues

Works against ROVA_DATABASE_URL. Temporary files go to --work-dir (default ROVA_VENUE_WORK_DIR or ./var/osm);
downloaded extracts are deleted after a successful run unless --keep-extract. A file passed with --pbf is
never deleted.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select, text  # noqa: E402

from app.core.db import dispose_engine, get_sessionmaker, utcnow  # noqa: E402
from app.domains.discovery.models import VenueIngestionRun  # noqa: E402
from app.domains.discovery.venues import pipeline, report, schedule  # noqa: E402
from app.domains.discovery.venues.config import registry, rules, rules_digest  # noqa: E402


def _extracts(a: argparse.Namespace) -> list[str]:
    reg = registry()
    if a.region:
        return [reg.regions[a.region].extract]
    if a.extract:
        return [a.extract]
    if a.all:
        codes = list(reg.countries)
    else:
        codes = [c.strip().upper() for c in (a.countries or a.country or "").split(",") if c.strip()]
    for c in codes:
        if c in reg.excluded:
            raise SystemExit(f"{c} is excluded: {reg.excluded[c]}")
        if c not in reg.countries:
            raise SystemExit(f"unknown country {c}; add it to countries.yaml")
    if not codes:
        raise SystemExit("choose --region, --extract, --country, --countries or --all")
    return [e.key for e in reg.extracts_for(codes)]


def _result(key: str, status: str, t0: float, started: str, res: dict | None = None, **extra: object) -> dict:
    """Per-extract outcome printed by `run`/`scheduled` and read by scripts/venue_refresh.sh."""
    out: dict = {"extract": key, "status": status, "started_at": started, "finished_at": utcnow().isoformat()}
    out["elapsed_s"] = round(time.monotonic() - t0, 1)
    if res:
        out["run_id"] = res.get("run_id")
        for k in ("timings_s", "peak_rss_bytes", "cpu_user_s", "cpu_system_s", "peak_temp_disk_bytes"):
            if k in res:
                out[k] = res[k]
        if "source" in res:
            out["source_bytes"] = res["source"].get("bytes")
    return {**out, **extra}


async def _last_run_id(key: str, since: str) -> int | None:
    async with get_sessionmaker()() as s:
        return await s.scalar(
            text(
                "SELECT max(id) FROM venue_ingestion_runs WHERE extract_key = :k AND started_at >= "
                "CAST(:t AS timestamptz)"
            ),
            {"k": key, "t": since},
        )


async def _run_extracts(a: argparse.Namespace, keys: list[str], mode: str | None = None) -> tuple[int, list]:
    failures = 0
    results = []
    for key in keys:
        opts = pipeline.Options(
            extract=key,
            region=a.region,
            mode=mode or ("dry_run" if a.dry_run else "update" if getattr(a, "update", False) else "full"),
            pbf=a.pbf,
            work_dir=a.work_dir,
            keep_extract=a.keep_extract,
            force=a.force,
            allow_mass_deactivation=a.allow_mass_deactivation,
            keep_staging=getattr(a, "keep_staging", False),
        )
        t0, started = time.monotonic(), utcnow().isoformat()
        try:
            res = await pipeline.run(opts)
            results.append(_result(key, res["status"], t0, started, res))
        except pipeline.ResourceConstraint as exc:
            failures += 1
            results.append(_result(key, "blocked", t0, started, constraint=str(exc)))
            print(f"{key}: BLOCKED by resource constraint: {exc}", file=sys.stderr)
        except Exception as exc:  # noqa: BLE001 - recorded in venue_ingestion_runs; continue with the next extract
            failures += 1
            err = f"{type(exc).__name__}: {exc}"[:500]
            results.append(_result(key, "failed", t0, started, run_id=await _last_run_id(key, started), error=err))
            print(f"{key}: FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
    return (1 if failures else 0), results


def _emit(a: argparse.Namespace, payload: dict) -> None:
    line = json.dumps(payload, default=str)
    print(line)
    if getattr(a, "result_file", None):
        Path(a.result_file).write_text(line + "\n")


async def cmd_run(a: argparse.Namespace) -> int:
    rc, results = await _run_extracts(a, _extracts(a))
    _emit(a, {"command": "run", "results": results})
    return rc


async def cmd_scheduled(a: argparse.Namespace) -> int:
    reg = registry()
    codes = [c.strip().upper() for c in a.countries.split(",")] if a.countries else list(reg.countries)
    async with get_sessionmaker()() as s:
        due = await schedule.due_extracts(s, reg, codes, rules().version, rules_digest(), utcnow())
        sizes = await schedule.known_sizes(s, due)
    ordered = schedule.order_due(due, sizes)
    selected = schedule.order_due(due, sizes, a.max_extracts)
    plan = {"due": ordered, "selected": selected, "deferred": ordered[len(selected) :], "known_bytes": sizes}
    print(json.dumps({"scheduled": plan}), flush=True)
    if not selected:
        print("nothing due" if not due else f"{len(due)} due, none selected (--max-extracts)", flush=True)
        _emit(a, {"command": "scheduled", **plan, "results": []})
        return 0
    a.region, a.all, a.country = None, False, None
    rc, results = await _run_extracts(a, selected, mode="update")
    _emit(a, {"command": "scheduled", **plan, "results": results})
    return rc


async def cmd_status(_: argparse.Namespace) -> int:
    async with get_sessionmaker()() as s:
        rows = (await s.scalars(select(VenueIngestionRun).order_by(VenueIngestionRun.id.desc()).limit(40))).all()
    for r in rows:
        tot = (r.stats or {}).get("timings_s", {}).get("total")
        print(
            f"{r.id:>5} {r.extract_key:<28} {r.region_key or '-':<6} {r.mode:<8} {r.status:<10} "
            f"seq={r.source_sequence} {r.started_at:%Y-%m-%d %H:%M} total={tot}s {(r.error or '')[:80]}"
        )
    return 0


async def cmd_timezones(a: argparse.Namespace) -> int:
    """Load an IANA timezone polygon release and set destinations.timezone from it."""
    from app.core.db import get_engine, lift_timeouts
    from app.domains.discovery.venues import timezones

    async with get_engine().connect() as conn:
        await lift_timeouts(conn)  # the backfill updates every destination in one statement
        if a.zip:
            await timezones.load(conn, Path(a.zip), a.release)
        print(json.dumps(await timezones.backfill(conn)))
    return 0


async def cmd_report(a: argparse.Namespace) -> int:
    out = await report.build(Path(a.out_dir), benchmark=a.benchmark)  # noqa: ASYNC240
    print(json.dumps({"written": out}, indent=1))
    return 0


async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    for name in ("run", "scheduled"):
        p = sub.add_parser(name)
        g = p.add_mutually_exclusive_group(required=name == "run")
        g.add_argument("--region", help="validation region from countries.yaml (e.g. goa)")
        g.add_argument("--extract")
        g.add_argument("--country")
        g.add_argument("--countries", help="comma-separated ISO codes")
        g.add_argument("--all", action="store_true")
        p.add_argument("--dry-run", action="store_true")
        p.add_argument("--update", action="store_true", help="skip when the source has not changed since the last run")
        p.add_argument("--pbf", help="existing local .osm.pbf to use instead of downloading")
        p.add_argument("--work-dir", default=os.environ.get("ROVA_VENUE_WORK_DIR", "./var/osm"))
        p.add_argument("--keep-extract", action="store_true")
        p.add_argument("--force", action="store_true", help="refresh even if the source has not changed")
        p.add_argument("--allow-mass-deactivation", action="store_true")
        p.add_argument("--keep-staging", action="store_true", help="keep staging tables for inspection")
        p.add_argument("--result-file", help="also write the final JSON result line to this file")
        if name == "scheduled":
            p.add_argument("--max-extracts", type=int, help="process at most N due extracts (smallest first)")
    sub.add_parser("status")
    p = sub.add_parser("timezones", help="load timezone polygons (optional) and set destination timezones")
    p.add_argument("--zip", help="timezone-boundary-builder timezones.geojson.zip")
    p.add_argument("--release", default="unknown", help="release tag, e.g. 2026f")
    p = sub.add_parser("report")
    p.add_argument("--out-dir", default="../docs/backend/venues")
    p.add_argument("--benchmark", action="store_true", help="also benchmark geospatial queries")
    a = ap.parse_args()
    if a.command == "scheduled":
        a.region = a.extract = a.country = None
        a.all = False
    try:
        return await {
            "run": cmd_run,
            "scheduled": cmd_scheduled,
            "status": cmd_status,
            "report": cmd_report,
            "timezones": cmd_timezones,
        }[a.command](a)
    finally:
        await dispose_engine()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
