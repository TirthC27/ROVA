"""Offline coordinate → IANA timezone lookup (no API).

Data: timezone-boundary-builder (https://github.com/evansiroky/timezone-boundary-builder), land polygons
`timezones.geojson.zip`, ODbL 1.0 (derived from OpenStreetMap). Each release names the tzdata version it targets
(e.g. 2026f). Polygons are stored subdivided in `timezone_areas` for index-backed point lookups. The stored value
is an IANA identifier; daylight saving time is applied at read time by Python's `zoneinfo` from the tz database,
so no offsets are ever stored.

    uv run python scripts/venue_ingest.py timezones --zip timezones-2026f.geojson.zip --release 2026f
"""

from __future__ import annotations

import json
import time
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domains.discovery.venues import staging

RELEASE_URL = "https://github.com/evansiroky/timezone-boundary-builder/releases/download/{r}/timezones.geojson.zip"


def features(zip_path: Path) -> Any:
    """Streams features from the zipped FeatureCollection without holding the parsed file twice."""
    with zipfile.ZipFile(zip_path) as z:
        name = next(n for n in z.namelist() if n.endswith(".json") or n.endswith(".geojson"))
        data = json.loads(z.read(name))
    yield from data["features"]


async def load(conn: AsyncConnection, zip_path: Path, release: str, progress: Callable[[str], None] = print) -> int:
    """Replace `timezone_areas` with one release (single transaction: readers see the old or the new set)."""
    t0 = time.monotonic()
    await conn.execute(text("CREATE TEMP TABLE _tz_raw (tzid text, gj text) ON COMMIT DROP"))
    raw = await conn.get_raw_connection()
    batch: list[tuple[str, str]] = []
    n = 0
    for f in features(zip_path):
        batch.append((f["properties"]["tzid"], json.dumps(f["geometry"])))
        if len(batch) == 50:
            await raw.driver_connection.copy_records_to_table("_tz_raw", records=batch)  # type: ignore[union-attr]
            n += len(batch)
            batch = []
    if batch:
        await raw.driver_connection.copy_records_to_table("_tz_raw", records=batch)  # type: ignore[union-attr]
        n += len(batch)
    await conn.execute(text("DELETE FROM timezone_areas"))
    parts = (
        await conn.execute(
            text("""INSERT INTO timezone_areas (tzid, release, geom)
                    SELECT tzid, :r, ST_Subdivide(ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(gj), 4326)), 255)
                    FROM _tz_raw"""),
            {"r": release},
        )
    ).rowcount
    await conn.commit()
    await conn.execute(text("ANALYZE timezone_areas"))
    progress(f"timezones: {n} zones, {parts} indexed parts, release {release} ({time.monotonic() - t0:.0f}s)")
    return n


async def backfill(conn: AsyncConnection, progress: Callable[[str], None] = print) -> dict[str, Any]:
    """Set `destinations.timezone` for every destination from the loaded polygons (no source re-download).
    Venues farther than 25 km from any land timezone polygon keep their previous value."""
    t0 = time.monotonic()
    await conn.execute(text("CREATE TEMP TABLE _tzd (id uuid PRIMARY KEY, g geometry, tz text) ON COMMIT DROP"))
    await conn.execute(text("INSERT INTO _tzd SELECT id, location::geometry, NULL FROM destinations"))
    await conn.execute(text("CREATE INDEX ON _tzd USING gist (g)"))
    await conn.execute(text("ANALYZE _tzd"))
    counts = await staging.lookup_timezones(conn, "_tzd", "id", "x.g", "true")
    changed = (
        await conn.execute(
            text("""UPDATE destinations d SET timezone = z.tz FROM _tzd z
                    WHERE d.id = z.id AND z.tz IS NOT NULL AND d.timezone IS DISTINCT FROM z.tz""")
        )
    ).rowcount
    unresolved = (await conn.execute(text("SELECT count(*) FROM _tzd WHERE tz IS NULL"))).scalar()
    await conn.commit()
    out = {
        **counts,
        "destinations_changed": changed,
        "unresolved": unresolved,
        "seconds": round(time.monotonic() - t0, 1),
    }
    progress(f"timezone backfill: {out}")
    return out
