"""Coverage, storage, cost and query-benchmark reporting for the venue catalogue.

Every number comes from the database (`destinations`, `venue_ingestion_runs`, PostgreSQL size functions) or
from a benchmark measured at report time. Countries without a successful run are reported as not processed,
never estimated.
"""

from __future__ import annotations

import json
import os
import platform
import random
import statistics
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import text

from app.core.db import get_sessionmaker, lift_timeouts, utcnow
from app.domains.discovery.venues.config import registry, rules

SCENARIOS = [100_000, 500_000, 1_000_000, 5_000_000]
# Measured 2026-12-25: pg_dump -Fc of destinations, destination_osm_refs, places and venue_ingestion_runs was
# 1,604,867,132 bytes for 2,764 MB on disk (indexes are not dumped; they are rebuilt on restore).
BACKUP_RATIO = 0.58
TOP_ZONES = 5  # per-country timezone breakdown in the report


async def _rows(s: Any, sql: str, **p: Any) -> list[Any]:
    return list((await s.execute(text(sql), p)).all())


def _mb(b: float | None) -> float | None:
    return None if b is None else round(b / 1e6, 1)


async def coverage(s: Any) -> dict[str, Any]:
    reg = registry()
    runs = {
        r[0]: r
        for r in await _rows(
            s,
            """SELECT DISTINCT ON (extract_key) extract_key, id, status, finished_at, stats, source_sequence,
                      source_timestamp, error, rules_version
               FROM venue_ingestion_runs WHERE region_key IS NULL AND mode IN ('full', 'update')
               AND status <> 'skipped'
               ORDER BY extract_key, (status = 'succeeded') DESC, finished_at DESC NULLS LAST""",
        )
    }
    per = {
        r[0]: r
        for r in await _rows(
            s,
            """SELECT country_code, count(*),
                      count(*) FILTER (WHERE boundary_type = 'mapped'),
                      count(*) FILTER (WHERE boundary_type = 'associated'),
                      count(*) FILTER (WHERE boundary_type = 'none'),
                      sum(pg_column_size(d.*)),
                      count(*) FILTER (WHERE admin_region IS NOT NULL),
                      count(*) FILTER (WHERE locality IS NOT NULL),
                      count(*) FILTER (WHERE timezone IS NOT NULL)
               FROM destinations d JOIN data_sources s ON s.id = d.source_id
               WHERE s.key = 'osm-destinations' AND d.status = 'active' GROUP BY 1""",
        )
    }
    zones: dict[str, list[dict[str, Any]]] = {}
    for code, tz, n in await _rows(
        s,
        """SELECT country_code, timezone, count(*) FROM destinations d JOIN data_sources s ON s.id = d.source_id
           WHERE s.key = 'osm-destinations' AND d.status = 'active' GROUP BY 1, 2
           ORDER BY 1, 3 DESC, 2 NULLS LAST""",
    ):
        zones.setdefault(code, []).append({"timezone": tz, "venues": n})
    inactive = dict(
        await _rows(
            s,
            """SELECT country_code, count(*) FROM destinations d JOIN data_sources s ON s.id = d.source_id
               WHERE s.key = 'osm-destinations' AND d.status = 'inactive' GROUP BY 1""",
        )
    )
    rows = []
    for code, c in reg.countries.items():
        run = runs.get(c.extract)
        stats = (run[4] if run else None) or {}
        st = stats.get("staging", {})
        bc = st.get("by_country", {}).get(code, {})
        p = per.get(code)
        shared = len(reg.extracts[c.extract].countries) > 1
        status = "not_processed" if run is None else ("imported" if run[2] == "succeeded" else f"incomplete ({run[2]})")
        per_country_rejections = stats.get("rejected_staged_per_country", True)
        filtered = (
            (bc.get("filtered") or {})
            if per_country_rejections
            else stats.get("extract_passes", {}).get("rejected", {})
        )
        reused = stats.get("extract_passes", {}).get("reused_checkpoints", 0)
        not_recorded = not per_country_rejections and reused and not filtered  # filter pass skipped on retry
        bad_geom = sum(v for k, v in st.get("rejected", {}).items() if k in ("no_geometry", "invalid_coordinates"))
        n = p[1] if p else 0
        rows.append(
            {
                "country": c.name,
                "country_code": code,
                "import_status": status,
                "extract": c.extract,
                "extract_shared_with": [x for x in reg.extracts[c.extract].countries if x != code],
                "run_id": run[1] if run else None,
                "source_sequence": run[5] if run else None,
                "source_timestamp": run[6].isoformat() if run and run[6] else None,
                "total_imported_venues": n,
                "mapped_boundaries": p[2] if p else 0,
                "associated_boundaries": p[3] if p else 0,
                "point_only_venues": p[4] if p else 0,
                "boundary_coverage_pct": round(100 * (p[2] + p[3]) / n, 1) if n else None,
                "duplicates_merged": bc.get("merged_duplicates", 0) if run else None,
                "rejected_by_rules": sum(filtered.values()) if run and not not_recorded else None,
                "rejected_counted_over": "country" if per_country_rejections else "whole extract",
                "rejected_by_reason": filtered,
                "rejected_invalid_geometry": None if shared else bad_geom,
                "inactive_venues": inactive.get(code, 0),
                "with_admin_region_pct": round(100 * p[6] / n, 1) if n else None,
                "with_locality_pct": round(100 * p[7] / n, 1) if n else None,
                "with_timezone_pct": round(100 * p[8] / n, 1) if n else None,
                "rules_version": run[8] if run else None,
                "row_bytes": int(p[5]) if p else 0,
                "import_duration_s": stats.get("timings_s", {}).get("total") if run else None,
                "import_duration_shared_extract": shared,
                "last_successful_update": run[3].isoformat() if run and run[2] == "succeeded" and run[3] else None,
                "error": run[7] if run and run[2] != "succeeded" else None,
            }
        )
    tz_by_country = [
        {
            "country_code": code,
            "venues": sum(z["venues"] for z in zones.get(code, [])),
            "distinct_timezones": sum(1 for z in zones.get(code, []) if z["timezone"]),
            "without_timezone": sum(z["venues"] for z in zones.get(code, []) if z["timezone"] is None),
            "top_zones": [z for z in zones.get(code, []) if z["timezone"]][:TOP_ZONES],
        }
        for code in reg.countries
    ]
    return {"countries": rows, "timezones_by_country": tz_by_country}


async def by_category(s: Any) -> list[dict[str, Any]]:
    labels = {c.code: (c.label, c.group) for c in rules().categories.values()}
    out = []
    for cat, n, m, a, none, sens in await _rows(
        s,
        """SELECT category, count(*), count(*) FILTER (WHERE boundary_type = 'mapped'),
                  count(*) FILTER (WHERE boundary_type = 'associated'),
                  count(*) FILTER (WHERE boundary_type = 'none'),
                  count(*) FILTER (WHERE NOT crowd_contribution_eligible)
           FROM destinations d JOIN data_sources s ON s.id = d.source_id
           WHERE s.key = 'osm-destinations' AND d.status = 'active' GROUP BY 1 ORDER BY 2 DESC""",
    ):
        label, group = labels.get(cat, (cat, "other"))
        out.append(
            {
                "category": cat,
                "label": label,
                "group": group,
                "venues": n,
                "mapped": m,
                "associated": a,
                "point_only": none,
                "boundary_coverage_pct": round(100 * (m + a) / n, 1),
                "not_crowd_contribution_eligible": sens,
            }
        )
    return out


async def storage(s: Any) -> dict[str, Any]:
    sizes = dict(
        await _rows(
            s,
            """SELECT 'database', pg_database_size(current_database())
               UNION ALL SELECT 'destinations_heap', pg_relation_size('destinations')
               UNION ALL SELECT 'destinations_toast', coalesce(pg_total_relation_size(
                   (SELECT reltoastrelid FROM pg_class WHERE relname = 'destinations')), 0)
               UNION ALL SELECT 'destinations_indexes', pg_indexes_size('destinations')
               UNION ALL SELECT 'destinations_total', pg_total_relation_size('destinations')
               UNION ALL SELECT 'idx_destinations_location (GiST)', pg_relation_size('idx_destinations_location')
               UNION ALL SELECT 'ix_destinations_name_trgm (GIN)', pg_relation_size('ix_destinations_name_trgm')
               UNION ALL SELECT 'destination_osm_refs_total', pg_total_relation_size('destination_osm_refs')
               UNION ALL SELECT 'places_total', pg_total_relation_size('places')
               UNION ALL SELECT 'venue_ingestion_runs_total', pg_total_relation_size('venue_ingestion_runs')""",
        )
    )
    n, nb, boundary_bytes, row_bytes, avg_with_b = (
        await _rows(
            s,
            """SELECT count(*), count(*) FILTER (WHERE boundary IS NOT NULL),
                      coalesce(sum(pg_column_size(boundary)), 0), sum(pg_column_size(d.*)),
                      avg(pg_column_size(d.*)) FILTER (WHERE boundary IS NOT NULL)
               FROM destinations d""",
        )
    )[0]
    refs = (await _rows(s, "SELECT count(*) FROM destination_osm_refs"))[0][0]
    total = sizes["destinations_total"] + sizes["destination_osm_refs_total"]
    per_venue = total / n if n else None
    projections = [
        {
            "venues": v,
            "destinations_and_refs_mb": _mb(per_venue * v) if per_venue else None,
            "estimated_backup_mb": _mb(per_venue * v * BACKUP_RATIO) if per_venue else None,
        }
        for v in SCENARIOS
    ]
    return {
        "bytes": sizes,
        "venues_total_rows": n,
        "venues_with_boundary": nb,
        "osm_ref_rows": refs,
        "boundary_bytes_total": int(boundary_bytes),
        "avg_boundary_bytes": round(boundary_bytes / nb) if nb else None,
        "avg_row_bytes_all": round(row_bytes / n) if n else None,
        "avg_row_bytes_with_boundary": round(float(avg_with_b)) if avg_with_b else None,
        "bytes_per_venue_incl_indexes_and_refs": round(per_venue) if per_venue else None,
        "projections": projections,
        "backup_note": f"Linear projection from the measured bytes per venue (table, TOAST, indexes, alias rows; "
        f"places excluded because they scale with admin areas). Estimated backup uses the measured ratio of a "
        f"compressed pg_dump (-Fc) to on-disk size, {int(BACKUP_RATIO * 100)} % (1,605 MB dump for 2,764 MB of "
        f"venue, alias, place and run tables, 2026-12-25).",
    }


NEARBY = """SELECT id, name, category, country_code, boundary_type,
                   ST_Distance(location, geography(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326))) AS d
            FROM destinations WHERE status = 'active'
              AND ST_DWithin(location, geography(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)), :r) {cat}
            ORDER BY d, id LIMIT 21"""
VIEWPORT = """SELECT id, name, category FROM destinations WHERE status = 'active'
              AND ST_Intersects(location, geography(ST_MakeEnvelope(:lon - 0.05, :lat - 0.05, :lon + 0.05,
                                                                     :lat + 0.05, 4326)))
              ORDER BY ST_Distance(location, geography(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326))), id LIMIT 51"""


async def _points(s: Any, n: int) -> list[tuple[float, float]]:
    pts = await _rows(
        s,
        """SELECT ST_Y(location::geometry), ST_X(location::geometry) FROM destinations
           WHERE status = 'active' AND random() < 0.01 LIMIT :n""",
        n=n * 3,
    )
    return random.Random(7).sample([(float(a), float(b)) for a, b in pts], min(n, len(pts)))


def _summ(lat_ms: list[float], errors: int, rows: list[int]) -> dict[str, Any]:
    q = statistics.quantiles(lat_ms, n=100)
    return {
        "queries": len(lat_ms),
        "median_ms": round(statistics.median(lat_ms), 2),
        "p95_ms": round(q[94], 2),
        "p99_ms": round(q[98], 2),
        "max_ms": round(max(lat_ms), 2),
        "errors": errors,
        "error_rate": round(errors / len(lat_ms), 4),
        "avg_rows": round(sum(rows) / max(len(rows), 1), 1),
    }


async def run_benchmark(s: Any, n: int = 300) -> dict[str, Any]:
    """Database latency for the discovery query shapes, at random existing venue locations (populated areas),
    plus HTTP latency of GET /api/v1/destinations through the ASGI app (in-process, no network)."""
    pts = await _points(s, n)
    shapes = {
        "nearby_10km": (NEARBY.format(cat=""), {"r": 10_000}),
        "nearby_25km": (NEARBY.format(cat=""), {"r": 25_000}),
        "nearby_50km_3_categories": (
            NEARBY.format(cat="AND category = ANY(:cats)"),
            {"r": 50_000, "cats": ["beach", "fort", "museum"]},
        ),
        "viewport_0.1deg": (VIEWPORT, {}),
    }
    out: dict[str, Any] = {"sample_points": len(pts), "database": {}, "api": {}}
    for name, (sql, extra) in shapes.items():
        for la, lo in pts[:20]:  # warm-up
            await s.execute(text(sql), {"lat": la, "lon": lo, **extra})
        lat_ms, errors, nrows = [], 0, []
        for la, lo in pts:
            t0 = time.perf_counter()
            try:
                nrows.append(len((await s.execute(text(sql), {"lat": la, "lon": lo, **extra})).all()))
            except Exception:  # noqa: BLE001 - counted, never hidden
                errors += 1
                await s.rollback()
            lat_ms.append((time.perf_counter() - t0) * 1000)
        la, lo = pts[0]
        plan = (
            await s.execute(text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql), {"lat": la, "lon": lo, **extra})
        ).scalar()
        out["database"][name] = _summ(lat_ms, errors, nrows) | {
            "uses_gist_index": "idx_destinations_location" in json.dumps(plan),
            "plan_sample": _plan_summary(plan[0]["Plan"]),
            "plan_execution_ms": round(plan[0]["Execution Time"], 2),
        }
    out["api"] = await _api_benchmark(pts)
    return out


async def _api_benchmark(pts: list[tuple[float, float]]) -> dict[str, Any]:
    import httpx

    from app.main import app

    calls = {
        "GET /destinations r=25km limit=20": lambda la, lo: {"lat": la, "lon": lo, "radius_m": 25_000},
        "GET /destinations bbox 0.1deg": lambda la, lo: {"bbox": f"{lo - 0.05},{la - 0.05},{lo + 0.05},{la + 0.05}"},
    }
    out = {}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://bench") as c:
        for name, params in calls.items():
            for la, lo in pts[:20]:
                await c.get("/api/v1/destinations", params=params(la, lo))
            lat_ms, errors, nrows = [], 0, []
            for la, lo in pts:
                t0 = time.perf_counter()
                r = await c.get("/api/v1/destinations", params=params(la, lo))
                lat_ms.append((time.perf_counter() - t0) * 1000)
                if r.status_code != 200:
                    errors += 1
                else:
                    nrows.append(len(r.json()["items"]))
            out[name] = _summ(lat_ms, errors, nrows)
    return out


def _plan_summary(node: dict[str, Any], depth: int = 0) -> list[str]:
    label = node["Node Type"]
    if node.get("Index Name"):
        label += f" using {node['Index Name']}"
    elif node.get("Relation Name"):
        label += f" on {node['Relation Name']}"
    out = ["  " * depth + label]
    for ch in node.get("Plans", []):
        out += _plan_summary(ch, depth + 1)
    return out


async def host_info(s: Any) -> dict[str, Any]:
    pg = (await _rows(s, "SELECT version(), postgis_lib_version()"))[0]
    settings = dict(
        await _rows(
            s,
            """SELECT name, setting || coalesce(unit, '') FROM pg_settings WHERE name IN
               ('shared_buffers','work_mem','maintenance_work_mem','effective_cache_size','random_page_cost',
                'max_parallel_workers_per_gather')""",
        )
    )
    mem = None
    try:
        mem = int(Path("/proc/meminfo").read_text().split()[1]) * 1024  # noqa: ASYNC240
    except (OSError, ValueError, IndexError):
        pass
    return {
        "cpus": os.cpu_count(),
        "memory_bytes": mem,
        "platform": platform.platform(),
        "postgres": pg[0].split(",")[0],
        "postgis": pg[1],
        "pg_settings": settings,
    }


async def build(out_dir: Path, benchmark: bool = True) -> list[str]:
    async with get_sessionmaker()() as s:
        await lift_timeouts(s)  # whole-catalogue statements (operator CLI)
        await s.execute(text("ANALYZE destinations"))
        data: dict[str, Any] = {"generated_at": utcnow().isoformat(), "host": await host_info(s)}
        data |= await coverage(s)
        data["by_category"] = await by_category(s)
        data["storage"] = await storage(s)
        data["runs"] = [
            {
                "id": r[0],
                "extract": r[1],
                "region": r[2],
                "mode": r[3],
                "status": r[4],
                "started_at": r[5].isoformat(),
                "finished_at": r[6].isoformat() if r[6] else None,
                "timings_s": (r[7] or {}).get("timings_s"),
                "source_bytes": r[8],
                "peak_rss_bytes": (r[7] or {}).get("peak_rss_bytes"),
                "peak_temp_disk_bytes": (r[7] or {}).get("peak_temp_disk_bytes"),
                "filtered_bytes": (r[7] or {}).get("filtered_bytes"),
                "staging_bytes": (r[7] or {}).get("staging_bytes"),
                "error": (r[9] or "")[:200] or None,
            }
            for r in await _rows(
                s,
                """SELECT id, extract_key, region_key, mode, status, started_at, finished_at, stats, source_bytes,
                          error FROM venue_ingestion_runs ORDER BY id""",
            )
        ]
        if benchmark:
            # Two back-to-back passes over the same points: first from the current cache state, then steady state.
            data["benchmark_first_pass"] = await run_benchmark(s)
            data["benchmark"] = await run_benchmark(s)
    out_dir.mkdir(parents=True, exist_ok=True)  # noqa: ASYNC240
    jpath = out_dir / "coverage_report.json"
    jpath.write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str))  # noqa: ASYNC240
    mpath = out_dir / "COVERAGE_REPORT.md"
    mpath.write_text(markdown(data))  # noqa: ASYNC240
    return [str(jpath), str(mpath)]


def _n(v: Any) -> str:
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:,.1f}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


def markdown(d: dict[str, Any]) -> str:  # noqa: C901 - a linear document builder
    gen = datetime.fromisoformat(d["generated_at"]).strftime("%Y-%m-%d %H:%M UTC")
    h = d["host"]
    L = [
        "# Venue coverage report",
        "",
        f"Generated {gen} by `scripts/venue_ingest.py report` from the database. Source: OpenStreetMap "
        "(© OpenStreetMap contributors, ODbL 1.0) via Geofabrik extracts. Machine-readable copy: "
        "`coverage_report.json`.",
        "",
        f"Environment: {h['cpus']} vCPU, {_n(_mb(h['memory_bytes']))} MB RAM, {h['postgres']}, PostGIS "
        f"{h['postgis']} (Kiro Cloud sandbox, local disk; not a production server).",
        "",
        "**Boundary types.** *Mapped*: the venue's own OSM polygon. *Associated*: a building or site outline "
        "linked to a point venue by containment plus name or building-type evidence. *Point-only*: no reliable "
        "boundary. None of these is a verified entrance, operating perimeter or geofence.",
        "",
        "## Countries",
        "",
        "| Country | Code | Import status | Venues | Mapped | Associated | Point-only | Boundary coverage % "
        "| Timezone % | Duplicates merged | Rejected by rules | Invalid geometry | Venue rows (MB) "
        "| Import duration (s) | Last successful update (UTC) | Rules version |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|",
    ]
    for r in d["countries"]:
        dur = _n(r["import_duration_s"]) + (" (shared)" if r["import_duration_shared_extract"] else "")
        rej = _n(r["rejected_by_rules"]) + ("¹" if r["rejected_counted_over"] == "whole extract" else "")
        L.append(
            f"| {r['country']} | {r['country_code']} | {r['import_status']} | {_n(r['total_imported_venues'])} "
            f"| {_n(r['mapped_boundaries'])} | {_n(r['associated_boundaries'])} | {_n(r['point_only_venues'])} "
            f"| {_n(r['boundary_coverage_pct'])} | {_n(r['with_timezone_pct'])} | {_n(r['duplicates_merged'])} "
            f"| {rej} | {_n(r['rejected_invalid_geometry'])} | {_n(_mb(r['row_bytes']))} | {dur} "
            f"| {(r['last_successful_update'] or '—')[:16].replace('T', ' ')} | {_n(r['rules_version'])} |"
        )
    keys = ("total_imported_venues", "mapped_boundaries", "associated_boundaries", "point_only_venues")
    tot = {k: sum(r[k] or 0 for r in d["countries"]) for k in keys}
    cov = 100 * (tot["mapped_boundaries"] + tot["associated_boundaries"]) / max(tot["total_imported_venues"], 1)
    L += [
        f"| **All** | | | **{tot['total_imported_venues']:,}** | {tot['mapped_boundaries']:,} "
        f"| {tot['associated_boundaries']:,} | {tot['point_only_venues']:,} | {cov:.1f} | | | | | | | | | |",
        "",
        "* *Rejected by rules*: candidate objects filtered by `venue_rules.yaml` (no name, not notable, private "
        "access, military, residential, business names…). ¹ Counted over the whole extract (single-country "
        "extracts include a border margin; rejected objects are not staged per country there). A dash means "
        "the count was not recorded because the run resumed from filter checkpoints of an interrupted run.",
        "* *Invalid geometry*: relations without assemblable geometry and invalid coordinates (not split by "
        "country for the shared Malaysia/Singapore extract).",
        "* Malaysia and Singapore share one extract and one run; the duration is that run.",
        "* *Venue rows (MB)*: on-disk size of the country's venue rows, indexes excluded.",
        "* *Timezone %*: active venues with an IANA timezone. *Rules version*: `venue_rules.yaml` version of the "
        "run reported for the country.",
        "",
        "### Attribution coverage",
        "",
        "| Code | With state/region % | With locality % | Timezone % | Inactive (removed/merged) | Rules version |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in d["countries"]:
        L.append(
            f"| {r['country_code']} | {_n(r['with_admin_region_pct'])} | {_n(r['with_locality_pct'])} "
            f"| {_n(r['with_timezone_pct'])} | {_n(r['inactive_venues'])} | {_n(r['rules_version'])} |"
        )
    L += [
        "",
        "### Timezones by country (top zones)",
        "",
        f"Active venues per IANA timezone, the {TOP_ZONES} most frequent zones per country.",
        "",
        "| Code | Venues | Distinct zones | Without timezone | Top zones (venues) |",
        "|---|---:|---:|---:|---|",
    ]
    for t in d.get("timezones_by_country", []):
        top = ", ".join(f"{z['timezone']} ({z['venues']:,})" for z in t["top_zones"]) or "—"
        L.append(
            f"| {t['country_code']} | {_n(t['venues'])} | {_n(t['distinct_timezones'])} "
            f"| {_n(t['without_timezone'])} | {top} |"
        )
    L += [
        "",
        "## Categories (all countries)",
        "",
        "| Category | Group | Venues | Mapped | Associated | Point-only | Boundary coverage % "
        "| Not crowd-contribution eligible |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for c in d["by_category"]:
        L.append(
            f"| {c['label']} (`{c['category']}`) | {c['group']} | {c['venues']:,} | {c['mapped']:,} "
            f"| {c['associated']:,} | {c['point_only']:,} | {c['boundary_coverage_pct']} "
            f"| {c['not_crowd_contribution_eligible']:,} |"
        )
    s = d["storage"]
    L += ["", "## Storage (measured)", "", "| Object | MB |", "|---|---:|"]
    L += [f"| {k} | {_mb(v)} |" for k, v in s["bytes"].items()]
    L += [
        "",
        f"* Venue rows: {s['venues_total_rows']:,} (active and inactive); with a boundary: "
        f"{s['venues_with_boundary']:,}; OSM alias rows: {s['osm_ref_rows']:,}.",
        f"* Average row: {s['avg_row_bytes_all']} bytes (all), {s['avg_row_bytes_with_boundary']} bytes (with a "
        f"boundary); average stored boundary: {s['avg_boundary_bytes']} bytes.",
        f"* **{s['bytes_per_venue_incl_indexes_and_refs']} bytes per venue** including indexes and alias rows.",
        "",
        "| Capacity scenario (venues) | destinations + refs (MB) | Estimated compressed backup (MB) |",
        "|---:|---:|---:|",
    ]
    L += [
        f"| {p['venues']:,} | {_n(p['destinations_and_refs_mb'])} | {_n(p['estimated_backup_mb'])} |"
        for p in s["projections"]
    ]
    L += ["", s["backup_note"]]
    if "benchmark" in d:
        b = d["benchmark"]
        L += [
            "",
            "## Query benchmark (measured on the imported data)",
            "",
            f"{b['sample_points']} random existing venue locations per query shape, after 20 warm-up queries. "
            "Database: SQL executed through asyncpg on a local socket. API: full FastAPI request through the "
            "ASGI app in-process (includes summaries, category labels, photo and crowd-condition lookups; no "
            "network). Two passes over the same points run back to back; the first starts from the cache state "
            "at report time (cold after a restart or a large unrelated workload).",
        ]
        for title, bench in (("First pass", d.get("benchmark_first_pass")), ("Second pass (steady state)", b)):
            if not bench:
                continue
            L += [
                "",
                f"### {title}",
                "",
                "| Query | Median ms | P95 ms | P99 ms | Max ms | Avg rows | Error rate | GiST index used |",
                "|---|---:|---:|---:|---:|---:|---:|---|",
            ]
            for k, v in bench["database"].items():
                L.append(
                    f"| DB {k} | {v['median_ms']} | {v['p95_ms']} | {v['p99_ms']} | {v['max_ms']} "
                    f"| {v['avg_rows']} | {v['error_rate']} | {_n(v['uses_gist_index'])} |"
                )
            for k, v in bench["api"].items():
                L.append(
                    f"| API {k} | {v['median_ms']} | {v['p95_ms']} | {v['p99_ms']} | {v['max_ms']} "
                    f"| {v['avg_rows']} | {v['error_rate']} | (same SQL) |"
                )
        for k, v in b["database"].items():
            L += [
                "",
                f"Plan, `{k}` (EXPLAIN ANALYZE, {v['plan_execution_ms']} ms):",
                "",
                "```",
                *v["plan_sample"],
                "```",
            ]
    L += [
        "",
        "## Runs",
        "",
        "| Run | Extract | Region | Mode | Status | Total s | Source MB | Filtered MB | Staging MB | Peak RSS MB |",
        "|---:|---|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in d["runs"]:
        L.append(
            f"| {r['id']} | {r['extract']} | {r['region'] or ''} | {r['mode']} | {r['status']} "
            f"| {_n((r['timings_s'] or {}).get('total'))} | {_n(_mb(r['source_bytes']))} "
            f"| {_n(_mb(r['filtered_bytes']))} | {_n(_mb(r['staging_bytes']))} | {_n(_mb(r['peak_rss_bytes']))} |"
        )
    return "\n".join(L) + "\n"
