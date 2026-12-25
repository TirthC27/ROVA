"""Database steps of the Docker timezone validation (B-34), run INSIDE the production image.

    docker run --rm --network host -e PYTHONPATH=/app -e ROVA_DATABASE_URL=... -v backend/scripts/ci:/ci:ro \
        -v out:/out [-v tz.zip:/data/tz.zip:ro] rova-api:ci python /ci/tz_db_checks.py <command> ...

Commands:
  load --zip Z --release R      timezones.load() of the release into timezone_areas
  seed                          TEST data source + TEST venues (timezone NULL) from tz_expectations.VENUES
  backfill --out F              timezones.backfill(), then assert every TEST venue's timezone
  recheck --out F               after a restore: backfill must change nothing, venues and a point lookup still match
  set-hours --spec F --out F    verified opening hours for the API check (spec computed outside the container)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

import tz_expectations as E
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine

from app.core.config import get_settings
from app.domains.discovery.venues import timezones

NS = uuid.UUID("5f0d6c2e-6a43-4c1e-9d55-b34000000000")  # deterministic TEST ids (stable across dump/restore)


def vid(key: str) -> uuid.UUID:
    return uuid.uuid5(NS, key)


async def source_id(conn: AsyncConnection) -> uuid.UUID:
    await conn.execute(
        text("""INSERT INTO data_sources (id, key, name, kind, license_name, attribution_text, is_simulated)
                VALUES (:id, :k, 'TEST CI timezone validation', 'destinations', 'TEST data (CI only, not published)',
                        'TEST', false)
                ON CONFLICT (key) DO NOTHING"""),
        {"id": vid("source"), "k": E.DATA_SOURCE_KEY},
    )
    return (
        await conn.execute(text("SELECT id FROM data_sources WHERE key = :k"), {"k": E.DATA_SOURCE_KEY})
    ).scalar_one()


async def seed(conn: AsyncConnection) -> dict:
    sid = await source_id(conn)
    for key, name, lat, lon, cc, _tz in E.VENUES:
        await conn.execute(
            text("""INSERT INTO destinations (id, name, category, location, country_code, timezone, source_id,
                                              source_ref)
                    VALUES (:id, :name, :cat, ST_GeogFromText(:wkt), :cc, NULL, :sid, :ref)
                    ON CONFLICT (source_id, source_ref) DO NOTHING"""),
            {
                "id": vid(key),
                "name": name,
                "cat": "island" if key in E.REMOTE else "monument",
                "wkt": f"SRID=4326;POINT({lon} {lat})",
                "cc": cc,
                "sid": sid,
                "ref": f"test:{key}",
            },
        )
    await conn.commit()
    return {"venues": len(E.VENUES), "source_id": str(sid)}


async def venue_timezones(conn: AsyncConnection) -> dict[str, str | None]:
    rows = (
        await conn.execute(
            text("""SELECT d.source_ref, d.timezone FROM destinations d JOIN data_sources s ON s.id = d.source_id
                    WHERE s.key = :k"""),
            {"k": E.DATA_SOURCE_KEY},
        )
    ).all()
    return {r[0].removeprefix("test:"): r[1] for r in rows}


async def remote_detail(conn: AsyncConnection, key: str, lat: float, lon: float) -> dict:
    """Nearest land timezone polygon and its distance, to document why a remote venue stays NULL."""
    r = (
        await conn.execute(
            text("""SELECT a.tzid, round(ST_Distance(geography(a.geom), geography(p.g))::numeric / 1000, 1) AS km
                    FROM (SELECT ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) AS g) p
                    CROSS JOIN LATERAL (SELECT tzid, geom FROM timezone_areas
                                        ORDER BY geom <-> p.g LIMIT 20) a
                    ORDER BY km LIMIT 1"""),
            {"lat": lat, "lon": lon},
        )
    ).first()
    return {
        "nearest_land_tzid": r[0] if r else None,
        "nearest_land_km": float(r[1]) if r else None,
        "with_oceans_dataset_would_give": E.WITH_OCEANS.get(key),
    }


async def assert_venues(conn: AsyncConnection) -> tuple[list[dict], list[str]]:
    got = await venue_timezones(conn)
    rows, failures = [], []
    for key, name, lat, lon, cc, exp in E.VENUES:
        obs = got.get(key)
        row = {
            "key": key,
            "name": name,
            "lat": lat,
            "lon": lon,
            "country": cc,
            "expected": exp,
            "observed": obs,
            "ok": obs == exp,
        }
        if key in E.REMOTE:
            row |= await remote_detail(conn, key, lat, lon)
        rows.append(row)
        if obs != exp:
            failures.append(f"{key}: expected {exp}, got {obs}")
    return rows, failures


async def run(cmd: str, a: argparse.Namespace) -> int:
    engine = create_async_engine(get_settings().database_url)
    out: dict = {"command": cmd, "at": datetime.now(UTC).isoformat()}
    failures: list[str] = []
    try:
        async with engine.connect() as conn:
            if cmd == "load":
                n = await timezones.load(conn, a.zip, a.release)
                r = (
                    await conn.execute(
                        text("""SELECT count(*), count(DISTINCT tzid), min(release), max(release)
                                                 FROM timezone_areas""")
                    )
                ).one()
                out |= {"zones": n, "parts": r[0], "distinct_tzids": r[1], "release": [r[2], r[3]]}
                if r[1] != n or r[2] != a.release or r[3] != a.release:
                    failures.append(f"timezone_areas mismatch: {tuple(r)} vs {n} zones / {a.release}")
            elif cmd == "seed":
                out |= await seed(conn)
            elif cmd in ("backfill", "recheck"):
                before = await venue_timezones(conn)
                out["backfill"] = await timezones.backfill(conn)
                rows, failures = await assert_venues(conn)
                out["venues"] = rows
                if cmd == "backfill":
                    expect_changed = sum(1 for k, *_rest, tz in E.VENUES if tz is not None and before.get(k) != tz)
                    if out["backfill"].get("destinations_changed") != expect_changed:
                        failures.append(
                            f"backfill changed {out['backfill'].get('destinations_changed')}, expected {expect_changed}"
                        )
                else:
                    if out["backfill"].get("destinations_changed") != 0:
                        failures.append(f"backfill after restore changed {out['backfill']['destinations_changed']}")
                    if not out["backfill"].get("timezone_from_polygon"):
                        failures.append("no polygon lookups after restore (timezone_areas empty or unusable?)")
                    # A point that is not a TEST venue: Tokyo Station.
                    tz = (
                        (
                            await conn.execute(
                                text("""SELECT tzid FROM timezone_areas
                            WHERE ST_Intersects(geom, ST_SetSRID(ST_MakePoint(139.7671, 35.6812), 4326))""")
                            )
                        )
                        .scalars()
                        .all()
                    )
                    out["point_lookup_tokyo"] = tz
                    if tz != ["Asia/Tokyo"]:
                        failures.append(f"Tokyo point lookup returned {tz}")
            elif cmd == "set-hours":
                spec = json.loads(a.spec.read_text())
                sid = await source_id(conn)
                for key, item in spec["venues"].items():
                    n = (
                        await conn.execute(
                            text("""UPDATE destinations SET opening_hours = CAST(:h AS jsonb), hours_source_id = :sid,
                                       hours_verified_at = now() WHERE id = :id"""),
                            {"h": json.dumps(item["hours"]), "sid": sid, "id": vid(key)},
                        )
                    ).rowcount
                    if n != 1:
                        failures.append(f"set-hours {key}: {n} rows")
                await conn.commit()
                out["updated"] = sorted(spec["venues"])
                out["ids"] = {k: str(vid(k)) for k in spec["venues"]}
            else:
                raise SystemExit(f"unknown command {cmd}")
    finally:
        await engine.dispose()
    out["failures"] = failures
    out["ok"] = not failures
    if getattr(a, "out", None):
        a.out.write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps(out, indent=2, default=str))
    for f in failures:
        print("FAIL:", f)
    return 0 if not failures else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("load")
    p.add_argument("--zip", type=Path, required=True)
    p.add_argument("--release", required=True)
    p.add_argument("--out", type=Path)
    p = sub.add_parser("seed")
    p.add_argument("--out", type=Path)
    for c in ("backfill", "recheck"):
        p = sub.add_parser(c)
        p.add_argument("--out", type=Path)
    p = sub.add_parser("set-hours")
    p.add_argument("--spec", type=Path, required=True)
    p.add_argument("--out", type=Path)
    a = ap.parse_args()
    return asyncio.run(run(a.cmd, a))


if __name__ == "__main__":
    sys.exit(main())
