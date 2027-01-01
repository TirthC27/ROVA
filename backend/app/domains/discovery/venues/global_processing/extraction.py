"""Lane A (spec 10, 11): read-only, chunked extraction of the catalogue."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domains.discovery.venues.global_processing.records import InputRecord

# Every table whose change would alter a result, or that processing must leave untouched (spec 34), with the key its
# checksum is ordered by. Same method as the catalogue baseline's verify_catalogue.sql.
CHECKSUM_TABLES = {
    "destinations": "x.id",
    "destination_osm_refs": "x.osm_type, x.osm_id",
    "places": "x.id",
    "data_sources": "x.id",
    "destination_publication": "x.destination_id",
    "destination_duplicate_reviews": "x.id",
    "destination_photos": "x.id",
    "besttime_venue_mappings": "x.destination_id",
    "besttime_usage": "x.id",
    "wishlist_items": "x.user_id, x.destination_id",
    "footprints": "x.id",
}
BENGALURU_CITY_REFS = tuple(f"relation/{n}" for n in range(19369533, 19369538))


@dataclass(frozen=True, slots=True)
class Partition:
    key: str  # "<country>-<00000>", stable for one input and chunk size
    country_code: str
    first_id: str
    last_id: str  # inclusive
    size: int
    ids: tuple[str, ...] | None = None  # set for a restricted (sample or incremental) run


@dataclass(frozen=True, slots=True)
class SourceSnapshot:
    snapshot_id: str  # digest of the row counts and checksums below
    total: int
    by_country: dict[str, int]
    checksums: dict[str, str]  # table -> md5 over ordered rows


async def snapshot(conn: AsyncConnection) -> SourceSnapshot:
    await conn.execute(text("SET LOCAL TimeZone = 'UTC'"))
    await conn.execute(text("SET LOCAL extra_float_digits = 1"))
    counts, checksums = {}, {}
    for table, order in CHECKSUM_TABLES.items():
        sql = f"SELECT count(*), md5(coalesce(string_agg(md5(x::text), '' ORDER BY {order}), '')) FROM public.{table} x"
        counts[table], checksums[table] = (await conn.execute(text(sql))).one()
    rows = await conn.execute(text("SELECT country_code, count(*) FROM public.destinations GROUP BY 1 ORDER BY 1"))
    by_country = {c: n for c, n in rows}
    digest = hashlib.sha256(json.dumps([counts, checksums], sort_keys=True).encode()).hexdigest()[:16]
    return SourceSnapshot(digest, counts["destinations"], by_country, checksums)


async def plan_partitions(
    conn: AsyncConnection, countries: Sequence[str] | None, chunk_size: int, ids: Sequence[str] | None = None
) -> list[Partition]:
    if chunk_size < 1:
        raise ValueError("chunk_size must be at least 1")
    sql = text("""
        WITH numbered AS (
            SELECT country_code, id::text AS id,
                   (row_number() OVER (PARTITION BY country_code ORDER BY id) - 1) / CAST(:size AS int) AS chunk
            FROM public.destinations
            WHERE (CAST(:countries AS text[]) IS NULL OR country_code = ANY(CAST(:countries AS text[])))
              AND (CAST(:ids AS uuid[]) IS NULL OR id = ANY(CAST(:ids AS uuid[])))
        )
        SELECT country_code, chunk, min(id), max(id), count(*),
               CASE WHEN CAST(:ids AS uuid[]) IS NULL THEN NULL ELSE array_agg(id ORDER BY id) END
        FROM numbered GROUP BY country_code, chunk ORDER BY country_code, chunk
    """)
    params = {
        "size": chunk_size,
        "countries": list(countries) if countries is not None else None,
        "ids": list(ids) if ids is not None else None,
    }
    return [
        Partition(f"{country}-{chunk:05d}", country, first, last, n, tuple(members) if members else None)
        for country, chunk, first, last, n, members in await conn.execute(sql, params)
    ]


_CHUNK_SQL = text("""
    SELECT d.id, d.name, d.category, d.country_code,
           ST_Y(d.location::geometry) AS lat, ST_X(d.location::geometry) AS lon,
           d.status, d.inactive_reason, d.subcategory, d.alt_names, d.localized_names, d.admin_region, d.locality,
           d.place_id, d.timezone, d.description, ds.key AS description_source_key, d.website, d.opening_hours,
           d.opening_hours_raw, hs.key AS hours_source_key, d.hours_verified_at, d.geofence_radius_m,
           d.crowd_contribution_eligible, d.boundary_type, d.boundary_confidence, d.boundary_source_ref,
           d.boundary_flags, d.boundary_area_m2, md5(ST_AsEWKB(d.boundary::geometry)) AS boundary_md5,
           d.osm_type, d.osm_id,
           ARRAY(SELECT r.osm_type || '/' || r.osm_id || ':' || r.role FROM public.destination_osm_refs r
                 WHERE r.destination_id = d.id ORDER BY 1) AS osm_refs,
           s.key AS source_key, d.source_ref, d.source_url, d.source_updated_at, d.content_hash, d.editorial_fields,
           pub.status AS publication_status, pub.visitor_suitability, pub.geo_checked_at IS NOT NULL AS geo_checked,
           ph.photo_count, ph.photo_attribution_complete,
           m.state AS provider_mapping_state, m.besttime_venue_id AS provider_venue_id,
           d.country_code = 'IN' AND EXISTS (
               SELECT 1 FROM public.places p
               WHERE p.source_ref = ANY(CAST(:bengaluru AS text[])) AND ST_Covers(p.boundary, d.location)
           ) AS in_bengaluru_city
    FROM public.destinations d
    LEFT JOIN public.data_sources s ON s.id = d.source_id
    LEFT JOIN public.data_sources ds ON ds.id = d.description_source_id
    LEFT JOIN public.data_sources hs ON hs.id = d.hours_source_id
    LEFT JOIN public.destination_publication pub ON pub.destination_id = d.id
    LEFT JOIN public.besttime_venue_mappings m ON m.destination_id = d.id
    CROSS JOIN LATERAL (
        SELECT count(*)::int AS photo_count,
               coalesce(bool_and(btrim(f.author) <> '' AND btrim(f.license_name) <> ''
                                 AND btrim(f.attribution_text) <> ''), true) AS photo_attribution_complete
        FROM public.destination_photos f WHERE f.destination_id = d.id
    ) ph
    WHERE d.country_code = :country
      AND d.id BETWEEN CAST(:first AS uuid) AND CAST(:last AS uuid)
      AND (CAST(:ids AS uuid[]) IS NULL OR d.id = ANY(CAST(:ids AS uuid[])))
    ORDER BY d.id
""")


def to_record(row: dict) -> InputRecord:
    values = dict(row)
    for key in ("alt_names", "boundary_flags", "osm_refs", "editorial_fields"):
        values[key] = tuple(values[key] or ())
    names = values["localized_names"]
    values["localized_names"] = dict(names) if names else {}
    return InputRecord(**values)


async def fetch_chunk(conn: AsyncConnection, partition: Partition, errors: dict | None = None) -> list[InputRecord]:
    """Records of the partition ordered by id. A row that cannot be read is returned with its identity only and
    its error type is put in `errors` (id -> reason)."""
    params = {
        "country": partition.country_code,
        "first": partition.first_id,
        "last": partition.last_id,
        "ids": list(partition.ids) if partition.ids else None,
        "bengaluru": list(BENGALURU_CITY_REFS),
    }
    out = []
    for row in (await conn.execute(_CHUNK_SQL, params)).mappings():
        try:
            out.append(to_record(row))
        except Exception as exc:  # noqa: BLE001 - isolated per record; the type only, messages may quote values
            if errors is not None:
                errors[row["id"]] = f"read:{type(exc).__name__}"
            out.append(
                InputRecord(
                    id=row["id"],
                    name=row["name"],
                    category=row["category"],
                    country_code=row["country_code"],
                    status=row["status"],
                    lat=row["lat"],
                    lon=row["lon"],
                    source_ref=row["source_ref"],
                )
            )
    return out
