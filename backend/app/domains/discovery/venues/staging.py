"""Per-run staging in PostGIS: geometry validation, country/admin attribution, deduplication and Type B
association. Staging tables are UNLOGGED, live in schema `venue_staging`, carry the run id in their name and
are dropped at the end of the run (or by the next run if this one was interrupted).

All geometry here is `geometry(…, 4326)` (WGS84 lon/lat). Distances and areas use `geography` casts, so
metres are correct worldwide. Final rows are written to `destinations` as `geography` (ADR-B003).
"""

from __future__ import annotations

import logging
import time
from collections import Counter
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domains.discovery.venues.config import Country, Rules
from app.domains.discovery.venues.extract import PLACE_LEVEL

log = logging.getLogger("rova.venues")
S = "venue_staging"
DEG_M = 28_000  # metres per degree used for a planar pre-filter; >= the true radius up to ~75 deg latitude

VENUE_COLS = [
    "osm_type",
    "osm_id",
    "version",
    "ts",
    "gkind",
    "wkb",
    "category",
    "subcategory",
    "sensitive",
    "name",
    "localized",
    "alt_names",
    "name_keys",
    "weak_keys",
    "website",
    "hours_raw",
    "hours",
    "wikidata",
    "addr_city",
    "filtered",
]
ASSOC_COLS = ["osm_type", "osm_id", "building", "name_keys", "wkb"]
ADMIN_COLS = ["osm_id", "level", "name", "iso", "name_en", "sub_iso", "wkb"]
MEMBER_COLS = ["rel_id", "way_id"]

FUNCTIONS = f"""
CREATE OR REPLACE FUNCTION {S}.try_valid(g geometry) RETURNS geometry LANGUAGE plpgsql IMMUTABLE AS $$
BEGIN
  RETURN ST_Multi(ST_CollectionExtract(ST_MakeValid(g, 'method=structure'), 3));
EXCEPTION WHEN OTHERS THEN RETURN NULL;
END $$;
CREATE OR REPLACE FUNCTION {S}.try_point(g geometry) RETURNS geometry LANGUAGE plpgsql IMMUTABLE AS $$
BEGIN
  RETURN ST_PointOnSurface(g);
EXCEPTION WHEN OTHERS THEN
  BEGIN RETURN ST_Centroid(ST_Envelope(g)); EXCEPTION WHEN OTHERS THEN RETURN NULL; END;
END $$;
"""


def t(run: int, kind: str) -> str:
    return f"{S}.{kind}_{int(run)}"


async def drop(conn: AsyncConnection, run: int) -> None:
    for k in ("v", "a", "adm", "admp", "m", "compat", "bvals", "tz", "vp", "nk", "pts"):
        await conn.execute(text(f"DROP TABLE IF EXISTS {t(run, k)}"))


async def drop_orphans(conn: AsyncConnection, keep: set[int]) -> list[str]:
    """Drop staging tables of runs that are not running any more (interrupted jobs)."""
    rows = (await conn.execute(text("select tablename from pg_tables where schemaname = :s"), {"s": S})).scalars().all()
    dropped = []
    for name in rows:
        try:
            rid = int(name.rsplit("_", 1)[1])
        except (IndexError, ValueError):
            continue
        if rid not in keep:
            await conn.execute(text(f'DROP TABLE IF EXISTS {S}."{name}"'))
            dropped.append(name)
    return dropped


async def create(conn: AsyncConnection, run: int) -> None:
    await conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {S}"))
    for stmt in FUNCTIONS.split("$$;\n")[:-1]:
        await conn.execute(text(stmt + "$$;"))
    await conn.execute(
        text(f"""
        CREATE UNLOGGED TABLE {t(run, "v")} (
          sid bigserial PRIMARY KEY, osm_type text NOT NULL, osm_id bigint NOT NULL, version int, ts timestamptz,
          gkind text NOT NULL, wkb bytea, category text NOT NULL, subcategory text, sensitive bool NOT NULL,
          name text NOT NULL, localized jsonb, alt_names text[], name_keys text[], weak_keys text[], website text,
          hours_raw text,
          hours jsonb, wikidata text, addr_city text, filtered text,
          geom geometry, rep geometry, boundary geometry, area_m2 float8, flags text[] NOT NULL DEFAULT '{{}}',
          b_type text NOT NULL DEFAULT 'none', b_conf text, b_ref text,
          country text, region text, region_ref bigint, district text, district_ref bigint, locality text,
          locality_ref bigint, tz text, primary_sid bigint, merge_kind text, reject text, dest_id uuid, link_kind text,
          content_hash text)""")
    )
    await conn.execute(
        text(f"""
        CREATE UNLOGGED TABLE {t(run, "a")} (aid bigserial PRIMARY KEY, osm_type text, osm_id bigint,
          building text, name_keys text[], wkb bytea, geom geometry, area_m2 float8)""")
    )
    await conn.execute(
        text(f"""
        CREATE UNLOGGED TABLE {t(run, "adm")} (osm_id bigint PRIMARY KEY, level int, name text, iso text,
          name_en text, sub_iso text, wkb bytea, geom geometry, pt geometry, country text, area_m2 float8)""")
    )
    await conn.execute(text(f"CREATE UNLOGGED TABLE {t(run, 'm')} (rel_id bigint, way_id bigint)"))


async def copy(conn: AsyncConnection, run: int, kind: str, records: list[tuple]) -> None:
    table, cols = {
        "venue": ("v", VENUE_COLS),
        "assoc": ("a", ASSOC_COLS),
        "admin": ("adm", ADMIN_COLS),
        "member": ("m", MEMBER_COLS),
    }[kind]
    raw = await conn.get_raw_connection()
    if kind == "admin":
        # The area assembler can emit the same relation once only, but guard against re-delivery anyway.
        await raw.driver_connection.executemany(  # type: ignore[union-attr]
            f"INSERT INTO {t(run, 'adm')} ({', '.join(cols)}) VALUES ($1,$2,$3,$4,$5,$6,$7) ON CONFLICT DO NOTHING",
            records,
        )
        return
    await raw.driver_connection.copy_records_to_table(  # type: ignore[union-attr]
        f"{table}_{int(run)}", records=records, columns=cols, schema_name=S
    )


SLOW: list[dict[str, Any]] = []  # statements over 5 s in the current process, reported in run stats


async def _x(conn: AsyncConnection, sql: str, **params: Any) -> int:
    t0 = time.monotonic()
    res = await conn.execute(text(sql), params)
    if (dt := time.monotonic() - t0) > 5:
        SLOW.append({"seconds": round(dt, 1), "rows": res.rowcount, "sql": " ".join(sql.split())[:160]})
    return int(res.rowcount or 0)


async def _rows(conn: AsyncConnection, sql: str, **params: Any) -> list[Any]:
    return list((await conn.execute(text(sql), params)).all())


async def prepare_geometry(conn: AsyncConnection, run: int, rules: Rules, st: Counter) -> None:
    v, a, adm = t(run, "v"), t(run, "a"), t(run, "adm")
    await _x(conn, f"CREATE INDEX ON {v} (osm_type, osm_id)")
    # A closed way or multipolygon yields an area; its line/relation fallback row is then redundant.
    st["fallback_rows_superseded_by_area"] = await _x(
        conn,
        f"""
        DELETE FROM {v} x USING {v} ar WHERE x.osm_type = ar.osm_type AND x.osm_id = ar.osm_id
          AND x.gkind IN ('line','none') AND ar.gkind = 'area'""",
    )
    st["duplicate_source_rows"] = await _x(
        conn,
        f"""
        DELETE FROM {v} x USING {v} y WHERE x.osm_type = y.osm_type AND x.osm_id = y.osm_id
          AND x.gkind = y.gkind AND x.sid > y.sid""",
    )
    await _x(conn, f"UPDATE {v} SET reject = 'filtered' WHERE filtered IS NOT NULL")
    await _x(conn, f"UPDATE {v} SET geom = ST_SetSRID(ST_GeomFromWKB(wkb), 4326), wkb = NULL WHERE wkb IS NOT NULL")
    # Area-based notability (config notability_by_area_m2): reinstate large mapped footprints.
    for cat, min_m2 in rules.notability_by_area_m2.items():
        st[f"notable_by_area_{cat}"] = await _x(
            conn,
            f"""UPDATE {v} SET reject = NULL, filtered = NULL, flags = flags || '{{notable_by_area}}'
                WHERE reject = 'filtered' AND filtered = 'not_notable' AND gkind = 'area' AND category = :c
                  AND name_keys IS NOT NULL AND ST_Area(geography(geom)) >= :m""",
            c=cat,
            m=min_m2,
        )
    await _x(conn, f"UPDATE {v} SET reject = 'no_geometry' WHERE gkind = 'none' AND reject IS NULL")

    # --- Type A boundaries: validate, repair conservatively, reject unusable ---
    await _x(
        conn,
        f"""UPDATE {v} SET boundary = ST_Multi(geom) WHERE gkind = 'area' AND reject IS NULL AND ST_IsValid(geom)""",
    )
    await _x(
        conn,
        f"""
        UPDATE {v} SET flags = flags || '{{invalid_source}}', boundary = {S}.try_valid(geom)
        WHERE gkind = 'area' AND reject IS NULL AND boundary IS NULL""",
    )
    # A repair that changes the area by more than the threshold would draw a misleading boundary: reject it.
    st["boundary_repaired_rejected"] = await _x(
        conn,
        f"""
        UPDATE {v} SET boundary = NULL, flags = flags || '{{repair_rejected}}'
        WHERE 'invalid_source' = ANY(flags) AND (boundary IS NULL OR ST_IsEmpty(boundary)
          OR abs(ST_Area(boundary) - abs(ST_Area(geom))) > :ch * greatest(abs(ST_Area(geom)), 1e-12))""",
        ch=rules.boundary_repair_max_area_change,
    )
    st["boundary_repaired_kept"] = await _x(
        conn,
        f"""
        UPDATE {v} SET flags = flags || '{{repaired}}' WHERE 'invalid_source' = ANY(flags) AND boundary IS NOT NULL""",
    )
    await _x(conn, f"UPDATE {v} SET area_m2 = ST_Area(geography(boundary)) WHERE boundary IS NOT NULL")
    st["boundary_degenerate_rejected"] = await _x(
        conn,
        f"""
        UPDATE {v} SET boundary = NULL, flags = flags || '{{degenerate}}'
        WHERE boundary IS NOT NULL AND area_m2 < :m""",
        m=rules.boundary_min_area_m2,
    )
    maxima = ", ".join(f"('{c.code}', {c.max_boundary_km2 * 1e6})" for c in rules.categories.values())
    st["boundary_oversized_rejected"] = await _x(
        conn,
        f"""
        UPDATE {v} x SET boundary = NULL, flags = flags || '{{oversized}}'
        FROM (VALUES {maxima}) AS mx(code, max_m2)
        WHERE x.boundary IS NOT NULL AND mx.code = x.category AND x.area_m2 > mx.max_m2""",
    )
    await _x(
        conn,
        f"""UPDATE {v} SET flags = flags || '{{multi_component}}'
                       WHERE boundary IS NOT NULL AND ST_NumGeometries(boundary) > 1""",
    )
    await _x(conn, f"UPDATE {v} SET area_m2 = NULL WHERE boundary IS NULL")
    await _x(
        conn,
        f"""
        UPDATE {v} SET b_type = 'mapped', b_ref = osm_type || '/' || osm_id,
          b_conf = CASE WHEN flags && '{{repaired,multi_component}}' THEN 'medium' ELSE 'high' END
        WHERE boundary IS NOT NULL""",
    )

    # --- Representative point and coordinate validation ---
    await _x(conn, f"UPDATE {v} SET rep = geom WHERE gkind = 'point'")
    await _x(
        conn,
        f"""UPDATE {v} SET rep = {S}.try_point(coalesce(boundary, geom))
                       WHERE gkind <> 'point' AND geom IS NOT NULL""",
    )
    await _x(conn, f"UPDATE {v} SET flags = flags || '{{line_geometry}}' WHERE gkind = 'line'")
    st["invalid_coordinates"] = await _x(
        conn,
        f"""
        UPDATE {v} SET reject = 'invalid_coordinates' WHERE reject IS NULL AND (rep IS NULL OR ST_IsEmpty(rep)
          OR ST_X(rep) NOT BETWEEN -180 AND 180 OR ST_Y(rep) NOT BETWEEN -90 AND 90
          OR (abs(ST_X(rep)) < 1e-9 AND abs(ST_Y(rep)) < 1e-9))""",
    )
    await _x(conn, f"CREATE INDEX ON {v} USING gist (rep)")
    await _x(conn, f"CREATE INDEX ON {v} USING gist (boundary)")

    # --- Association candidates and admin areas ---
    await _x(conn, f"UPDATE {a} SET geom = ST_SetSRID(ST_GeomFromWKB(wkb), 4326), wkb = NULL")
    await _x(conn, f"UPDATE {a} SET geom = {S}.try_valid(geom) WHERE NOT ST_IsValid(geom)")
    await _x(conn, f"DELETE FROM {a} WHERE geom IS NULL OR ST_IsEmpty(geom)")
    await _x(conn, f"UPDATE {a} SET area_m2 = ST_Area(geography(geom))")
    await _x(
        conn,
        f"DELETE FROM {a} WHERE area_m2 > :mx OR area_m2 < :mn",
        mx=rules.association_max_area_m2,
        mn=rules.boundary_min_area_m2,
    )
    # An object both eligible and a candidate (e.g. rejected venue tags) never serves as someone else's outline.
    await _x(
        conn,
        f"DELETE FROM {a} x USING {v} y WHERE x.osm_type = y.osm_type AND x.osm_id = y.osm_id AND y.reject IS NULL",
    )
    await _x(conn, f"CREATE INDEX ON {a} USING gist (geom)")
    await _x(conn, f"UPDATE {adm} SET geom = ST_SetSRID(ST_GeomFromWKB(wkb), 4326), wkb = NULL")
    await _x(conn, f"UPDATE {adm} SET geom = {S}.try_valid(geom) WHERE NOT ST_IsValid(geom)")
    await _x(conn, f"DELETE FROM {adm} WHERE geom IS NULL OR ST_IsEmpty(geom)")
    await _x(conn, f"UPDATE {adm} SET area_m2 = ST_Area(geom), pt = {S}.try_point(geom)")  # planar area: ordering only
    await _x(
        conn,
        f"""CREATE UNLOGGED TABLE {t(run, "admp")} AS
                       SELECT osm_id, level, ST_Subdivide(geom, 256) AS geom FROM {adm}""",
    )
    await _x(conn, f"CREATE INDEX ON {t(run, 'admp')} USING gist (geom)")
    for tbl in (v, a, t(run, "admp")):
        await _x(conn, f"ANALYZE {tbl}")


async def assign_admin(
    conn: AsyncConnection,
    run: int,
    countries: list[Country],
    region: str | None,
    st: Counter,
    configured: list[str] | None = None,
) -> None:
    """Country by OSM admin_level=2 boundary (ISO3166-1); region/district/locality by the configured levels."""
    v, adm, admp = t(run, "v"), t(run, "adm"), t(run, "admp")
    targets = [c.code for c in countries]
    found = {r[0] for r in await _rows(conn, f"SELECT DISTINCT iso FROM {adm} WHERE level = 2 AND iso IS NOT NULL")}
    missing = [c for c in targets if c not in found]
    for c in [c for c in countries if c.code in missing]:
        # The national relation could not be assembled (Geofabrik's India extract misses one of its 1,531
        # member ways). The country's first-level subdivisions, identified by their ISO 3166-2 code, then
        # stand in for the national area. Coastal tolerance still applies to venues just offshore.
        n = await _x(
            conn,
            f"""INSERT INTO {adm} (osm_id, level, name, iso, geom, pt, area_m2)
                SELECT -osm_id, 2, name, :cc, geom, pt, area_m2 FROM {adm}
                WHERE sub_iso = :cc AND level = ANY(:lv)""",
            cc=c.code,
            lv=c.region_levels,
        )
        if n:
            await _x(
                conn,
                f"""INSERT INTO {admp} SELECT osm_id, 2, ST_Subdivide(geom, 256) FROM {adm}
                    WHERE osm_id < 0 AND iso = :cc""",
                cc=c.code,
            )
            st[f"country_area_from_subdivisions_{c.code}"] = n
            missing.remove(c.code)
    if missing:
        raise RuntimeError(f"country boundary (admin_level=2) missing or unassemblable for {missing}")
    # Which country each admin area belongs to (by its interior point).
    await _x(conn, f"UPDATE {adm} SET country = iso WHERE level = 2")
    await _x(
        conn,
        f"""
        UPDATE {adm} x SET country = c.iso FROM (
          SELECT DISTINCT ON (x.osm_id) x.osm_id, a2.iso FROM {adm} x
          JOIN {admp} p ON ST_Intersects(p.geom, x.pt) AND p.level = 2
          JOIN {adm} a2 ON a2.osm_id = p.osm_id
          WHERE x.level <> 2 ORDER BY x.osm_id, a2.area_m2) c
        WHERE x.osm_id = c.osm_id""",
    )
    # Venue inside any level-2 polygon: that country (dropped later if not a target).
    await _x(
        conn,
        f"""
        UPDATE {v} x SET country = c.iso FROM (
          SELECT DISTINCT ON (x.sid) x.sid, a2.iso FROM {v} x
          JOIN {admp} p ON p.level = 2 AND ST_Intersects(p.geom, x.rep)
          JOIN {adm} a2 ON a2.osm_id = p.osm_id
          WHERE (x.reject IS NULL OR x.reject = 'filtered') ORDER BY x.sid, (a2.iso = ANY(:t)) DESC, a2.area_m2) c
        WHERE x.sid = c.sid""",
        t=targets,
    )
    # Not inside any country polygon (beaches and islets just past a coastline boundary): nearest target
    # country within 1 km. Never applied to venues inside another country's polygon.
    st["country_by_coastal_tolerance"] = await _x(
        conn,
        f"""
        UPDATE {v} x SET country = c.iso FROM (
          SELECT DISTINCT ON (x.sid) x.sid, a2.iso FROM {v} x
          JOIN {admp} p ON p.level = 2 AND ST_DWithin(p.geom, x.rep, 0.05)
          JOIN {adm} a2 ON a2.osm_id = p.osm_id AND a2.iso = ANY(:t)
          WHERE (x.reject IS NULL OR x.reject = 'filtered') AND x.country IS NULL
            AND ST_DWithin(geography(p.geom), geography(x.rep), 1000)
          ORDER BY x.sid, ST_Distance(geography(p.geom), geography(x.rep))) c
        WHERE x.sid = c.sid""",
        t=targets,
    )
    # Cross-border areas (e.g. Pangong Tso, India/China): the interior point lies in a country that no extract
    # serves, but part of the polygon is in a target country. The venue is kept for that country and its point
    # is moved into the target part; the full mapped boundary is kept. Never applied when the point lies in a
    # configured country (that country's own extract imports it).
    st["cross_border_relocated"] = await _x(
        conn,
        f"""
        UPDATE {v} x SET country = c.iso, rep = c.pt, flags = x.flags || '{{cross_border}}' FROM (
          SELECT DISTINCT ON (i.sid) i.sid, i.iso, {S}.try_point(i.part) AS pt,
                 sum(ST_Area(i.part)) OVER (PARTITION BY i.sid, i.iso) / nullif(ST_Area(i.boundary), 0) AS share
          FROM (SELECT x.sid, x.boundary, a2.iso,
                       ST_Intersection(x.boundary, p.geom) AS part
                FROM {v} x JOIN {admp} p ON p.level = 2 AND ST_Intersects(p.geom, x.boundary)
                JOIN {adm} a2 ON a2.osm_id = p.osm_id AND a2.iso = ANY(:t)
                WHERE x.reject IS NULL AND x.boundary IS NOT NULL
                  AND (x.country IS NULL OR NOT x.country = ANY(:cfg))
                  -- already imported by another configured country's extract (e.g. a US/Canada border lake whose
                  -- neighbour boundary is not assembled here): keep that assignment, never flip it per run
                  AND NOT EXISTS (SELECT 1 FROM destination_osm_refs r JOIN destinations d ON d.id = r.destination_id
                                  WHERE r.osm_type = x.osm_type AND r.osm_id = x.osm_id AND d.status = 'active'
                                    AND NOT d.country_code = ANY(:t))) i
          ORDER BY i.sid, ST_Area(i.part) DESC) c
        -- At least 25 % of the area must lie in the target country: slivers from imprecise borders, and features
        -- in neighbouring countries whose own boundary is not in the extract, are not enough. (Mostly-marine
        -- parks with a small land share are therefore not imported; see the venue README.)
        WHERE x.sid = c.sid AND c.pt IS NOT NULL AND c.share >= 0.25""",
        t=targets,
        cfg=configured or targets,
    )
    st["outside_target_countries"] = await _x(
        conn,
        f"""
        UPDATE {v} SET reject = :why
        WHERE (reject IS NULL OR reject = 'filtered') AND (country IS NULL OR NOT country = ANY(:t))""",
        t=targets,
        why="outside_region" if region is not None else "outside_target_countries",
    )
    for c in countries:
        for role, levels in (
            ("region", c.region_levels),
            ("district", c.district_levels),
            ("locality", c.locality_levels),
        ):
            for lvl in levels:  # in configured order of preference; the first level that contains the venue wins
                await _x(
                    conn,
                    f"""
                    UPDATE {v} x SET {role} = s.name, {role}_ref = s.osm_id FROM (
                      SELECT DISTINCT ON (x.sid) x.sid, a.name, a.osm_id FROM {v} x
                      JOIN {admp} p ON p.level = :lvl AND ST_Intersects(p.geom, x.rep)
                      JOIN {adm} a ON a.osm_id = p.osm_id AND a.country = :cc AND a.name IS NOT NULL
                      WHERE (x.reject IS NULL OR x.reject = 'filtered') AND x.country = :cc AND x.{role} IS NULL
                      ORDER BY x.sid, a.area_m2, a.osm_id) s
                    WHERE x.sid = s.sid""",
                    lvl=lvl,
                    cc=c.code,
                )
        # Coastal tolerance for region and district too: beaches just seaward of a state's land boundary
        # (Goa validation: Agonda Beach) take the nearest boundary of that level within 1 km.
        for role, levels in (("region", c.region_levels), ("district", c.district_levels)):
            if not levels:
                continue
            st[f"{role}_by_coastal_tolerance"] += await _x(
                conn,
                f"""
                UPDATE {v} x SET {role} = s.name, {role}_ref = s.osm_id FROM (
                  SELECT DISTINCT ON (x.sid) x.sid, a.name, a.osm_id FROM {v} x
                  JOIN {admp} p ON p.level = ANY(:lv) AND ST_DWithin(p.geom, x.rep, 0.05)
                  JOIN {adm} a ON a.osm_id = p.osm_id AND a.country = :cc AND a.name IS NOT NULL
                  WHERE (x.reject IS NULL OR x.reject = 'filtered') AND x.country = :cc AND x.{role} IS NULL
                    AND ST_DWithin(geography(p.geom), geography(x.rep), 1000)
                  ORDER BY x.sid, ST_Distance(geography(p.geom), geography(x.rep))) s
                WHERE x.sid = s.sid""",
                lv=levels,
                cc=c.code,
            )
    st["locality_from_admin_boundary"] = int(
        (await _rows(conn, f"SELECT count(*) FROM {v} WHERE reject IS NULL AND locality IS NOT NULL"))[0][0]
    )
    # OSM place polygons (place=city/town/village/…, configured per country): containment only. locality_ref stays
    # null, so place_id still points at an imported admin area.
    for c in countries:
        if not c.locality_places:
            continue
        st["locality_from_place_polygon"] += await _x(
            conn,
            f"""
            UPDATE {v} x SET locality = s.name FROM (
              SELECT DISTINCT ON (x.sid) x.sid, a.name FROM {v} x
              JOIN {admp} p ON p.level = :pl AND ST_Intersects(p.geom, x.rep)
              JOIN {adm} a ON a.osm_id = p.osm_id AND a.country = :cc AND a.name IS NOT NULL
              WHERE x.reject IS NULL AND x.country = :cc AND x.locality IS NULL
              ORDER BY x.sid, a.area_m2, a.osm_id) s
            WHERE x.sid = s.sid""",
            pl=PLACE_LEVEL,
            cc=c.code,
        )
    st["locality_from_addr_city"] = await _x(
        conn,
        f"""
        UPDATE {v} SET locality = left(addr_city, 200) WHERE reject IS NULL AND locality IS NULL
          AND addr_city IS NOT NULL""",
    )
    if region is not None:
        st["outside_region"] = await _x(
            conn,
            f"""
            UPDATE {v} SET reject = 'outside_region' WHERE (reject IS NULL OR reject = 'filtered')
              AND region IS DISTINCT FROM :r""",
            r=region,
        )


def same(a: str, b: str) -> str:
    """Name evidence: a shared full name key, or (same category only) a shared key without category nouns."""
    return f"({a}.name_keys && {b}.name_keys OR ({a}.category = {b}.category AND {a}.weak_keys && {b}.weak_keys))"


async def deduplicate(conn: AsyncConnection, run: int, rules: Rules, st: Counter) -> None:
    """Conservative merges. Every merge needs a shared normalized name key AND compatible categories, plus
    one structural signal: relation membership, polygon overlap, point-in-polygon, or point proximity."""
    v, m, cp, vp = t(run, "v"), t(run, "m"), t(run, "compat"), t(run, "vp")
    pairs = rules.compatible_pairs()
    # Subdivided copies of the boundaries keep point-in-polygon tests cheap for very large polygons
    # (national parks, long coastlines) and let the GiST index do the work.
    await _x(conn, f"DROP TABLE IF EXISTS {vp}")
    await _x(
        conn,
        f"""CREATE UNLOGGED TABLE {vp} AS SELECT sid, ST_Subdivide(boundary, 256) AS geom FROM {v}
            WHERE boundary IS NOT NULL AND reject IS NULL""",
    )
    await _x(conn, f"CREATE INDEX ON {vp} USING gist (geom)")
    await _x(conn, f"ANALYZE {vp}")
    await _x(conn, f"ANALYZE {v}")
    await _x(conn, f"CREATE UNLOGGED TABLE {cp} (a text, b text, PRIMARY KEY (a, b))")
    await conn.execute(text(f"INSERT INTO {cp} VALUES (:a, :b)"), [{"a": x, "b": y} for x, y in sorted(pairs)])
    # 1. A way that is a member of an eligible relation representing the same venue.
    st["merged_relation_member"] = await _x(
        conn,
        f"""
        UPDATE {v} w SET primary_sid = r.sid, merge_kind = 'relation_member'
        FROM {m} mm, {v} r, {cp} c
        WHERE w.osm_type = 'way' AND w.osm_id = mm.way_id AND r.osm_type = 'relation' AND r.osm_id = mm.rel_id
          AND w.reject IS NULL AND r.reject IS NULL AND w.primary_sid IS NULL
          AND {same("w", "r")} AND c.a = w.category AND c.b = r.category""",
    )
    # 2. Two polygons for the same venue (duplicate mapping): the smaller merges into the larger. Candidate
    #    pairs come from bounding boxes + name + category first; the exact overlap is computed only for them.
    st["merged_polygon_duplicate"] = await _x(
        conn,
        f"""
        WITH cand AS MATERIALIZED (
          SELECT small.sid AS small_sid, big.sid AS big_sid, big.area_m2 AS big_area
          FROM {v} small JOIN {v} big ON small.boundary && big.boundary AND small.sid <> big.sid
          JOIN {cp} c ON c.a = small.category AND c.b = big.category
          WHERE small.boundary IS NOT NULL AND big.boundary IS NOT NULL
            AND small.reject IS NULL AND big.reject IS NULL AND small.primary_sid IS NULL AND big.primary_sid IS NULL
            AND {same("small", "big")}
            AND (small.area_m2 < big.area_m2 OR (small.area_m2 = big.area_m2 AND small.sid > big.sid))),
        ok AS (
          SELECT DISTINCT ON (c.small_sid) c.small_sid, c.big_sid FROM cand c
          JOIN {v} small ON small.sid = c.small_sid JOIN {v} big ON big.sid = c.big_sid
          WHERE ST_Area(ST_Intersection(small.boundary, big.boundary)) >= :ratio * ST_Area(small.boundary)
          ORDER BY c.small_sid, c.big_area DESC)
        UPDATE {v} s SET primary_sid = ok.big_sid, merge_kind = 'polygon_duplicate' FROM ok
        WHERE s.sid = ok.small_sid""",
        ratio=rules.polygon_overlap_ratio,
    )
    # 3. A point (or line) inside the polygon of the same venue.
    # Eligible point venues only (most staged rows are rejected or outside the target area).
    pts = t(run, "pts")
    await _x(conn, f"DROP TABLE IF EXISTS {pts}")
    await _x(
        conn,
        f"""CREATE UNLOGGED TABLE {pts} AS SELECT sid, rep, category, name_keys, weak_keys FROM {v}
            WHERE boundary IS NULL AND reject IS NULL AND primary_sid IS NULL""",
    )
    await _x(conn, f"CREATE INDEX ON {pts} USING gist (rep)")
    await _x(conn, f"ANALYZE {pts}")
    st["merged_point_in_polygon"] = await _x(
        conn,
        f"""
        UPDATE {v} pv SET primary_sid = d.poly, merge_kind = 'point_in_polygon' FROM (
          SELECT DISTINCT ON (p.sid) p.sid AS psid, a.sid AS poly
          FROM {pts} p JOIN {vp} part ON ST_Intersects(part.geom, p.rep) AND part.sid <> p.sid
          JOIN {v} a ON a.sid = part.sid
          JOIN {cp} c ON c.a = p.category AND c.b = a.category
          WHERE a.reject IS NULL AND a.primary_sid IS NULL AND {same("p", "a")}
          ORDER BY p.sid, a.area_m2) d
        WHERE pv.sid = d.psid""",
    )
    await _x(conn, f"DROP TABLE IF EXISTS {pts}")
    # A merged node marks where mappers put the venue's label; prefer it over a computed interior point.
    await _x(
        conn,
        f"""
        UPDATE {v} a SET rep = d.rep FROM (
          SELECT DISTINCT ON (primary_sid) primary_sid, rep FROM {v}
          WHERE merge_kind = 'point_in_polygon' AND osm_type = 'node' ORDER BY primary_sid, sid) d
        WHERE a.sid = d.primary_sid""",
    )
    # 4. Nearby points with the same name key and compatible category (e.g. a duplicated node). Joined on
    #    name-key equality first (hash join), then distance, so the cost does not grow with point density.
    nk = t(run, "nk")
    await _x(conn, f"DROP TABLE IF EXISTS {nk}")
    await _x(
        conn,
        f"""CREATE UNLOGGED TABLE {nk} AS
            SELECT sid, k, false AS weak, category, rep FROM {v}, unnest(name_keys) k
            WHERE boundary IS NULL AND reject IS NULL AND primary_sid IS NULL
            UNION ALL
            SELECT sid, k, true, category, rep FROM {v}, unnest(weak_keys) k
            WHERE boundary IS NULL AND reject IS NULL AND primary_sid IS NULL""",
    )
    await _x(conn, f"ANALYZE {nk}")
    st["merged_point_duplicate"] = await _x(
        conn,
        f"""
        UPDATE {v} p SET primary_sid = d.keep, merge_kind = 'point_duplicate' FROM (
          SELECT a.sid AS psid, min(b.sid) AS keep FROM {nk} a
          JOIN {nk} b ON b.k = a.k AND b.weak = a.weak AND b.sid < a.sid
          JOIN {cp} c ON c.a = a.category AND c.b = b.category
          WHERE (NOT a.weak OR a.category = b.category)
            AND ST_DWithin(geography(a.rep), geography(b.rep), :r)
          GROUP BY a.sid) d
        WHERE p.sid = d.psid""",
        r=rules.point_merge_radius_m,
    )
    await _x(conn, f"DROP TABLE IF EXISTS {nk}")
    await _x(conn, f"CREATE INDEX ON {v} (primary_sid) WHERE primary_sid IS NOT NULL")
    await _x(conn, f"ANALYZE {v}")
    for _ in range(10):  # resolve chains (a -> b -> c) to the final primary
        n = await _x(
            conn,
            f"""UPDATE {v} x SET primary_sid = y.primary_sid FROM {v} y
                WHERE x.primary_sid = y.sid AND y.primary_sid IS NOT NULL AND x.primary_sid IS NOT NULL""",
        )
        if not n:
            break
    # A generic "tourist attraction" primary takes the specific category of a merged member.
    await _x(
        conn,
        f"""
        UPDATE {v} pr SET category = d.category, subcategory = coalesce(pr.subcategory, d.subcategory),
          sensitive = pr.sensitive OR d.sensitive FROM (
          SELECT DISTINCT ON (primary_sid) primary_sid, category, subcategory, sensitive FROM {v}
          WHERE primary_sid IS NOT NULL AND category <> 'tourist_attraction' ORDER BY primary_sid, sid) d
        WHERE pr.sid = d.primary_sid AND pr.category = 'tourist_attraction'""",
    )
    await _x(
        conn,
        f"""
        UPDATE {v} pr SET sensitive = true FROM {v} m
        WHERE m.primary_sid = pr.sid AND m.sensitive AND NOT pr.sensitive""",
    )


async def associate(conn: AsyncConnection, run: int, rules: Rules, st: Counter) -> None:
    """Type B: a point venue inside a building/site outline, with name evidence (medium confidence) or, for an
    unnamed outline, a category-compatible building value and no other venue inside it (low confidence)."""
    v, a, bv = t(run, "v"), t(run, "a"), t(run, "bvals")
    await _x(conn, f"CREATE UNLOGGED TABLE {bv} (category text, building text)")
    vals = [(c, b) for c, bs in rules.association_building_values.items() for b in bs]
    if vals:
        await conn.execute(text(f"INSERT INTO {bv} VALUES (:c, :b)"), [{"c": c, "b": b} for c, b in vals])
    base = "x.reject IS NULL AND x.primary_sid IS NULL AND x.boundary IS NULL"
    st["associated_by_name"] = await _x(
        conn,
        f"""
        UPDATE {v} x SET boundary = d.geom, area_m2 = d.area_m2, b_type = 'associated', b_conf = 'medium',
          b_ref = d.ref, flags = x.flags || '{{associated_by_name}}' FROM (
          SELECT DISTINCT ON (x.sid) x.sid, c.geom, c.area_m2, c.osm_type || '/' || c.osm_id AS ref
          FROM {v} x JOIN {a} c ON ST_Intersects(c.geom, x.rep)
          WHERE {base} AND c.name_keys && x.name_keys ORDER BY x.sid, c.area_m2) d
        WHERE x.sid = d.sid""",
    )
    st["associated_by_building_type"] = await _x(
        conn,
        f"""
        UPDATE {v} x SET boundary = d.geom, area_m2 = d.area_m2, b_type = 'associated', b_conf = 'low',
          b_ref = d.ref, flags = x.flags || '{{associated_by_building_type}}' FROM (
          SELECT DISTINCT ON (x.sid) x.sid, c.geom, c.area_m2, c.osm_type || '/' || c.osm_id AS ref
          FROM {v} x JOIN {a} c ON ST_Intersects(c.geom, x.rep) AND c.name_keys IS NULL
          JOIN {bv} b ON b.category = x.category AND b.building = c.building
          WHERE {base}
            AND (SELECT count(*) FROM {v} o WHERE o.reject IS NULL AND ST_Intersects(c.geom, o.rep)) = 1
          ORDER BY x.sid, c.area_m2) d
        WHERE x.sid = d.sid""",
    )
    await _x(conn, f"UPDATE {v} SET boundary = ST_Multi(boundary) WHERE b_type = 'associated'")


TZ_NEAREST_M = 25_000  # venues just offshore of the land timezone polygons (beaches, islets, piers)


async def lookup_timezones(conn: AsyncConnection, table: str, id_col: str, geom_sql: str, where: str) -> dict[str, int]:
    """Set `tz` from IANA timezone polygons (`timezone_areas`): containing polygon, else nearest within 25 km.
    Returns counts by method. Empty dict when no timezone release is loaded."""
    if not (await _rows(conn, "SELECT EXISTS (SELECT 1 FROM timezone_areas)"))[0][0]:
        return {}
    contained = await _x(
        conn,
        f"""UPDATE {table} x SET tz = z.tzid FROM (
              SELECT DISTINCT ON (x.{id_col}) x.{id_col} AS k, a.tzid FROM {table} x
              JOIN timezone_areas a ON ST_Intersects(a.geom, {geom_sql}) WHERE {where}
              ORDER BY x.{id_col}, a.tzid) z
            WHERE x.{id_col} = z.k""",
    )
    nearest = await _x(
        conn,
        f"""UPDATE {table} x SET tz = z.tzid FROM (
              SELECT x.{id_col} AS k, n.tzid FROM {table} x
              CROSS JOIN LATERAL (SELECT a.tzid, a.geom FROM timezone_areas a
                                  WHERE ST_DWithin(a.geom, {geom_sql}, :deg)
                                  ORDER BY a.geom <-> {geom_sql} LIMIT 1) n
              WHERE {where} AND x.tz IS NULL
                AND ST_DWithin(geography(n.geom), geography({geom_sql}), :m)) z
            WHERE x.{id_col} = z.k""",
        m=TZ_NEAREST_M,
        deg=TZ_NEAREST_M / DEG_M,  # planar pre-filter >= 25 km up to ~75 deg latitude
    )
    return {"timezone_from_polygon": contained, "timezone_from_nearest_polygon": nearest}


async def finalize(conn: AsyncConnection, run: int, countries: list[Country], st: Counter | None = None) -> None:
    v, tz = t(run, "v"), t(run, "tz")
    res = await lookup_timezones(conn, v, "sid", "x.rep", "x.reject IS NULL AND x.primary_sid IS NULL")
    if st is not None:
        st.update(res or {"timezone_polygons_not_loaded": 1})
    await _x(conn, f"CREATE UNLOGGED TABLE {tz} (cc text, region text, tz text, multi bool)")
    rows = []
    for c in countries:
        rows.append({"cc": c.code, "r": None, "z": c.timezone, "m": bool(c.timezone_by_region)})
        rows += [{"cc": c.code, "r": r, "z": z, "m": True} for r, z in c.timezone_by_region.items()]
    await conn.execute(text(f"INSERT INTO {tz} VALUES (:cc, :r, :z, :m)"), rows)
    await _x(
        conn,
        f"""
        UPDATE {v} SET content_hash = md5(concat_ws('|', category, subcategory, sensitive, name, localized::text,
          array_to_string(alt_names, ';'), website, hours_raw, wikidata, region, district, locality, b_type,
          b_conf, b_ref, array_to_string(flags, ','), country, version, tz,
          encode(ST_AsBinary(ST_SnapToGrid(rep, 1e-7)), 'hex'),
          md5(coalesce(encode(ST_AsBinary(boundary), 'hex'), ''))))
        WHERE reject IS NULL AND primary_sid IS NULL""",
    )


async def summary(conn: AsyncConnection, run: int) -> dict[str, Any]:
    v = t(run, "v")
    out: dict[str, Any] = {}

    async def kv(sql: str) -> dict[str, int]:
        return {str(k): int(n) for k, n in await _rows(conn, sql)}

    out["staged"] = await kv(f"SELECT gkind, count(*) FROM {v} GROUP BY 1")
    out["rejected"] = await kv(f"SELECT reject, count(*) FROM {v} WHERE reject IS NOT NULL GROUP BY 1")
    out["merged"] = await kv(
        f"SELECT merge_kind, count(*) FROM {v} WHERE primary_sid IS NOT NULL AND reject IS NULL GROUP BY 1"
    )
    out["venues_by_boundary_type"] = await kv(
        f"SELECT b_type, count(*) FROM {v} WHERE reject IS NULL AND primary_sid IS NULL GROUP BY 1"
    )
    out["boundary_flags"] = await kv(
        f"SELECT f, count(*) FROM {v}, unnest(flags) f WHERE reject IS NULL AND primary_sid IS NULL GROUP BY 1"
    )
    by_country: dict[str, Any] = {}
    for cc, b_type, n in await _rows(
        conn, f"SELECT country, b_type, count(*) FROM {v} WHERE reject IS NULL AND primary_sid IS NULL GROUP BY 1, 2"
    ):
        by_country.setdefault(cc, {}).setdefault("venues", {})[b_type] = int(n)
    for cc, n in await _rows(
        conn, f"SELECT country, count(*) FROM {v} WHERE reject IS NULL AND primary_sid IS NOT NULL GROUP BY 1"
    ):
        by_country.setdefault(cc, {})["merged_duplicates"] = int(n)
    for cc, why, n in await _rows(
        conn, f"SELECT country, filtered, count(*) FROM {v} WHERE reject = 'filtered' GROUP BY 1, 2"
    ):
        by_country.setdefault(cc, {}).setdefault("filtered", {})[why] = int(n)
    out["by_country"] = by_country
    return out
