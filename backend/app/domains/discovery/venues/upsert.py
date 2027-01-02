"""Write a staged run into `destinations`, `destination_osm_refs` and `places`.

Stable ids: every staged venue group (primary object + merged duplicates) is resolved to an existing
destination through `destination_osm_refs` first, then through an existing Wikidata destination
(`wikidata=` tag), then through a nearby non-OSM destination with the same name key, then through a withdrawn
venue whose OSM object is gone; only otherwise is a new id created.
Unchanged rows (same content hash) are only stamped as seen. Rows are never deleted: venues that
disappear from the source are marked `inactive` (`inactive_reason = source_removed` or `merged`) after a
complete, successful run, and only if the change is below a safety threshold. Venues an administrator
deactivated (status inactive without a source reason) are never reactivated by an import.

Withdrawal (FIX B): `inactive` without a source reason, a publication that is `unpublished` or `rejected`, or a
review as `publication.EXCLUDED_SUITABILITY` is an editorial decision, kept on the destination id. `source_removed`
alone is not one. So that a refresh cannot add a public copy, a hidden non-OSM record is still matched by name, and
a venue OSM has re-created under a new object id (a node redrawn as a way) keeps its destination id.

Merged venues: the import marks a venue `merged` when its OSM object now belongs to another venue. That grouping
comes from staging's de-duplication (equal names, compatible categories, a point within 100 m or inside a polygon),
so on its own it is not authoritative and moves no user record: the venue is then handled like a deactivation
without a replacement (a historical summary, `destination_available: false`, footprints keep their destination).
Users' records (`reassign_destination`) move (`reassign_merged`) only to a survivor a reviewer named: a `duplicate`
decision in `destination_duplicate_reviews` whose primary is the survivor. Every run sweeps all merged venues in the
transaction that marks them, so a decision recorded later, or an interrupted run, is picked up by the next run.

Opening hours: OpenStreetMap values are stored without `hours_verified_at`, so they are served as `unknown` until a
person reviews them (T07, FINDING-1006). Reviewed editorial hours keep their date.

Editorial content: every write below keeps the columns of the fields named in `destinations.editorial_fields`
(discovery/editorial.py) and keeps updating all others. A record of another source keeps its own
(source_id, source_ref) after it is linked to an OSM object, so a re-import of that source still finds it.

Load on the API during the write phase: destinations and destination_osm_refs are written in transactions of
`ROVA_VENUE_WRITE_BATCH` staging rows with an optional pause (`ROVA_VENUE_WRITE_PAUSE_MS`) between them, and
the importer's write transactions use `synchronous_commit = off` (`ROVA_VENUE_WRITE_ASYNC_COMMIT`). Asynchronous
commit can lose the last few hundred milliseconds of committed batches if PostgreSQL itself crashes; it never
corrupts data, and the run is then marked interrupted and re-run idempotently (stable ids, content hash).
"""

from __future__ import annotations

import asyncio
import uuid
from collections import Counter
from dataclasses import asdict
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import get_settings
from app.core.models import DataSource
from app.domains.discovery import publication
from app.domains.discovery.editorial import keep_sql
from app.domains.discovery.osm_ingestion import OSM_SOURCE
from app.domains.discovery.venues.classify import name_key
from app.domains.discovery.venues.config import Country, Rules
from app.domains.discovery.venues.staging import DEG_M, _rows, _x, t
from app.domains.engagement.service import reassign_destination
from app.domains.maps.osm_regions import OSM_SOURCE as OSM_BOUNDARY_SOURCE

MASS_DEACTIVATION_RATIO = 0.10
MASS_DEACTIVATION_MIN = 50


async def _begin_write(conn: AsyncConnection) -> None:
    """First statement of an importer write transaction: asynchronous commit when enabled (see module doc)."""
    if get_settings().venue_write_async_commit:
        await conn.execute(text("SET LOCAL synchronous_commit = off"))


async def _pause() -> None:
    if (ms := get_settings().venue_write_pause_ms) > 0:
        await asyncio.sleep(ms / 1000)


async def source_ids(conn: AsyncConnection) -> tuple[Any, Any, Any]:
    for src in (OSM_SOURCE, OSM_BOUNDARY_SOURCE):
        await conn.execute(insert(DataSource).values(**src).on_conflict_do_nothing())
    ids = dict((await conn.execute(select(DataSource.key, DataSource.id))).all())
    return ids[OSM_SOURCE["key"]], ids[OSM_BOUNDARY_SOURCE["key"]], ids.get("wikidata")


async def _link_by_name(
    conn: AsyncConnection, run: int, rules: Rules, link_kind: str, records: list[tuple], by_area: bool = False
) -> int:
    """Give each still unmatched group the id of a record with the same name key and a compatible category nearby.
    A record is (id, name keys, category, lon, lat, boundary WKB or None, hidden). With `by_area`, a boundary that
    contains the other side's point also counts as nearby. An active record wins over a hidden one."""
    if not records:
        return 0
    v = t(run, "v")
    await _x(
        conn,
        "CREATE TEMP TABLE IF NOT EXISTS _xsrc (id uuid, keys text[], category text, geom geometry, "
        "area geometry, hidden boolean) ON COMMIT DROP",
    )
    await _x(conn, "TRUNCATE _xsrc")
    raw = await conn.get_raw_connection()
    await raw.driver_connection.executemany(  # type: ignore[union-attr]
        "INSERT INTO _xsrc VALUES ($1, $2, $3, ST_SetSRID(ST_MakePoint($4, $5), 4326), ST_GeomFromWKB($6, 4326), $7)",
        [(i, [k for k in keys if k], *rest) for i, keys, *rest in records],
    )
    return await _x(
        conn,
        f"""
        UPDATE {v} x SET dest_id = d.id, link_kind = :kind FROM (
          SELECT DISTINCT ON (m.sid) m.sid, m.id FROM (
            SELECT DISTINCT ON (o.id) o.id, o.hidden, x.sid, ST_Distance(o.geom, x.rep) AS dist FROM _xsrc o
            JOIN {v} x ON x.reject IS NULL AND x.primary_sid IS NULL AND x.dest_id IS NULL
              AND o.keys && x.name_keys
              AND ((ST_DWithin(o.geom, x.rep, :deg) AND ST_DWithin(geography(o.geom), geography(x.rep), :r))
                   OR (CAST(:by_area AS boolean) AND (ST_Covers(o.area, x.rep) OR ST_Covers(x.boundary, o.geom))))
            JOIN {t(run, "compat")} c ON c.a = o.category AND c.b = x.category
            WHERE NOT EXISTS (SELECT 1 FROM {v} y WHERE y.dest_id = o.id)
            ORDER BY o.id, ST_Distance(o.geom, x.rep)) m
          ORDER BY m.sid, m.hidden, m.dist) d
        WHERE x.sid = d.sid""",
        kind=link_kind,
        by_area=by_area,
        r=rules.cross_source_radius_m,
        deg=rules.cross_source_radius_m / DEG_M,
    )


async def resolve_ids(conn: AsyncConnection, run: int, rules: Rules, osm_src: Any, wd_src: Any, st: Counter) -> None:
    v = t(run, "v")
    live = "x.reject IS NULL"
    # (a) Known OSM objects. Prefer the destination whose primary ref is this group's primary object.
    await _x(
        conn,
        f"""
        UPDATE {v} p SET dest_id = d.destination_id, link_kind = 'osm_ref' FROM (
          SELECT DISTINCT ON (coalesce(x.primary_sid, x.sid)) coalesce(x.primary_sid, x.sid) AS psid,
                 r.destination_id
          FROM {v} x JOIN destination_osm_refs r ON r.osm_type = x.osm_type AND r.osm_id = x.osm_id
          JOIN destinations d ON d.id = r.destination_id
          WHERE {live}
          ORDER BY coalesce(x.primary_sid, x.sid), (r.role = 'primary' AND x.primary_sid IS NULL) DESC,
                   (r.role = 'primary') DESC, d.created_at, d.id) d
        WHERE p.sid = d.psid""",
    )
    # One destination can back only one group; later claimants become new venues (a split upstream).
    st["split_from_existing"] = await _x(
        conn,
        f"""
        UPDATE {v} x SET dest_id = NULL, link_kind = NULL FROM (
          SELECT y.sid, row_number() OVER (PARTITION BY y.dest_id
                 ORDER BY (y.osm_type || '/' || y.osm_id) = d.source_ref DESC, y.sid) AS rn
          FROM {v} y JOIN destinations d ON d.id = y.dest_id WHERE y.dest_id IS NOT NULL) r
        WHERE x.sid = r.sid AND r.rn > 1""",
    )
    # (b) Existing Wikidata destination with the same QID (enrich it; never duplicate it).
    if wd_src is not None:
        await _x(
            conn,
            f"""
            UPDATE {v} x SET dest_id = d.id, link_kind = 'wikidata' FROM destinations d
            WHERE {live} AND x.primary_sid IS NULL AND x.dest_id IS NULL AND x.wikidata IS NOT NULL
              AND d.source_id = :wd AND d.source_ref = x.wikidata
              AND NOT EXISTS (SELECT 1 FROM {v} y WHERE y.dest_id = d.id)""",
            wd=wd_src,
        )
    # (c) Nearby non-OSM destination with the same normalized name and a compatible category. Hidden ones count
    # (drafts, withdrawn or deactivated records), except a record whose import was rolled back.
    others = await _rows(
        conn,
        """
        SELECT id, name, category, ST_X(location::geometry), ST_Y(location::geometry), status <> 'active'
        FROM destinations d
        WHERE source_id <> :osm AND osm_type IS NULL AND (status = 'active' OR (inactive_reason IS NULL
          AND NOT coalesce((SELECT b.status = 'rolled_back' FROM curation_changes c
                            JOIN curation_batches b ON b.id = c.batch_id
                            WHERE c.table_name = 'destination_publication' AND c.row_key = d.id
                            ORDER BY c.id DESC LIMIT 1), false)))""",
        osm=osm_src,
    )
    st["linked_cross_source"] = await _link_by_name(
        conn,
        run,
        rules,
        "cross_source",
        [(i, [name_key(n, rules.stopwords)], cat, lon, lat, None, hidden) for i, n, cat, lon, lat, hidden in others],
    )
    # (d) A withdrawn venue none of whose OSM objects is in this extract: a new object with its name and category at
    # the same place is the same venue. Linked as `osm_ref`, so it is written like any other known venue and stays
    # withdrawn. A merged record has a survivor and an ordinary source removal gets a new id: neither is matched.
    withdrawn = await _rows(
        conn,
        f"""
        SELECT d.id, d.name, d.alt_names, d.category, ST_X(d.location::geometry), ST_Y(d.location::geometry),
          ST_AsBinary(d.boundary::geometry)
        FROM destinations d LEFT JOIN destination_publication p ON p.destination_id = d.id
        WHERE d.osm_type IS NOT NULL AND d.inactive_reason IS DISTINCT FROM 'merged'
          AND ((d.status = 'inactive' AND d.inactive_reason IS NULL) OR p.status = ANY(:statuses)
               OR p.visitor_suitability = ANY(:suitability))
          AND NOT EXISTS (SELECT 1 FROM destination_osm_refs r
                          JOIN {v} x ON x.osm_type = r.osm_type AND x.osm_id = r.osm_id AND {live}
                          WHERE r.destination_id = d.id)""",
        statuses=[publication.PublicationStatus.UNPUBLISHED.value, publication.PublicationStatus.REJECTED.value],
        suitability=[s.value for s in publication.EXCLUDED_SUITABILITY],
    )
    st["linked_withdrawn"] = await _link_by_name(
        conn,
        run,
        rules,
        "osm_ref",
        [
            (i, [name_key(n, rules.stopwords) for n in [name, *(alt or [])]], cat, lon, lat, area, True)
            for i, name, alt, cat, lon, lat, area in withdrawn
        ],
        by_area=True,
    )
    st["linked_wikidata"] = int((await _rows(conn, f"SELECT count(*) FROM {v} WHERE link_kind = 'wikidata'"))[0][0])
    await _x(
        conn,
        f"""UPDATE {v} SET dest_id = gen_random_uuid(), link_kind = 'new'
                       WHERE reject IS NULL AND primary_sid IS NULL AND dest_id IS NULL""",
    )
    # Merged members inherit their group's destination.
    await _x(
        conn,
        f"""UPDATE {v} m SET dest_id = p.dest_id FROM {v} p
                       WHERE m.primary_sid = p.sid AND m.reject IS NULL""",
    )
    await _x(conn, f"CREATE INDEX ON {v} (dest_id)")


async def upsert_places(
    conn: AsyncConnection, run: int, countries: list[Country], region: str | None, bsrc: Any, st: Counter
) -> None:
    adm = t(run, "adm")
    rows = []
    for c in countries:
        roles = [(2, "country")] if region is None else []
        roles += [(lvl, "state") for lvl in c.region_levels]
        roles += [(lvl, "district") for lvl in c.district_levels]
        # The first locality level is the city/town level; further levels (villages, wards) are stored as areas.
        roles += [(lvl, "city" if i == 0 else "area") for i, lvl in enumerate(c.locality_levels)]
        rows += [f"('{c.code}', {lvl}, '{kind}')" for lvl, kind in roles]
    admp = t(run, "admp")
    await _begin_write(conn)
    region_filter = ""
    if region is not None:
        region_filter = f"""AND EXISTS (SELECT 1 FROM {admp} rp JOIN {adm} r ON r.osm_id = rp.osm_id
            WHERE r.name = :region AND r.country = a.country AND r.level = ANY(:rl)
              AND ST_Intersects(rp.geom, a.pt))"""
    n = await _x(
        conn,
        f"""
        INSERT INTO places (id, kind, name, admin_name, country_code, location, boundary, source_id, source_ref)
        SELECT gen_random_uuid(), k.kind, a.name,
          CASE WHEN k.kind IN ('district','city') THEN (
            SELECT r.name FROM {admp} rp JOIN {adm} r ON r.osm_id = rp.osm_id
            JOIN (VALUES {", ".join(rows)}) AS k2(cc, lvl, kind)
              ON k2.cc = r.country AND k2.lvl = r.level AND k2.kind = 'state'
            WHERE r.country = a.country AND ST_Intersects(rp.geom, a.pt)
            ORDER BY r.area_m2 LIMIT 1) END,
          a.country, geography(a.pt),
          geography(venue_staging.try_valid(ST_SimplifyPreserveTopology(a.geom,
            CASE WHEN k.kind = 'country' THEN 0.001 ELSE 0.0001 END))),
          :src, 'relation/' || a.osm_id
        FROM {adm} a JOIN (VALUES {", ".join(rows)}) AS k(cc, lvl, kind) ON k.cc = a.country AND k.lvl = a.level
        -- osm_id < 0: synthetic country stand-ins built from the states (staging.assign_admin), not OSM objects.
        WHERE a.name IS NOT NULL AND a.osm_id > 0 {region_filter}
        ON CONFLICT (source_id, source_ref) DO UPDATE SET kind = excluded.kind, name = excluded.name,
          admin_name = excluded.admin_name, country_code = excluded.country_code, location = excluded.location,
          boundary = excluded.boundary, updated_at = now()""",
        src=bsrc,
        region=region,
        rl=[lvl for c in countries for lvl in c.region_levels],
    )
    st["places_upserted"] = n


COLUMNS = """id, name, category, location, country_code, timezone, place_id, source_id, source_ref, source_url,
  opening_hours, hours_source_id, hours_verified_at, geofence_radius_m, status, osm_type, osm_id, osm_version,
  subcategory, alt_names, localized_names, admin_region, locality, website, opening_hours_raw, boundary,
  boundary_type, boundary_confidence, boundary_source_ref, boundary_flags, boundary_area_m2, boundary_updated_at,
  source_updated_at, last_synced_at, last_import_run_id, content_hash, inactive_reason,
  crowd_contribution_eligible, updated_at"""


def _select(run: int, osm_src: Any, bsrc: Any, lo: int, hi: int) -> str:
    v, tz = t(run, "v"), t(run, "tz")
    return f"""
        SELECT x.dest_id, left(x.name, 200), x.category, geography(x.rep), x.country,
          coalesce(x.tz, (SELECT z.tz FROM {tz} z WHERE z.cc = x.country AND z.region = x.region),
                   (SELECT z.tz FROM {tz} z WHERE z.cc = x.country AND z.region IS NULL
                      AND (NOT z.multi OR x.region IS NOT NULL))),
          (SELECT p.id FROM places p WHERE p.source_id = '{bsrc}' AND p.source_ref = 'relation/' ||
             coalesce(x.locality_ref, x.district_ref, x.region_ref)),
          '{osm_src}'::uuid, x.osm_type || '/' || x.osm_id,
          'https://www.openstreetmap.org/' || x.osm_type || '/' || x.osm_id,
          x.hours, CASE WHEN x.hours IS NOT NULL THEN '{osm_src}'::uuid END,
          NULL::timestamptz, -- hours_verified_at: nobody reviewed imported hours (T07, FINDING-1006)
          CASE WHEN x.category IN ('beach','nature_reserve') THEN 400 ELSE 200 END, 'active',
          x.osm_type, x.osm_id, x.version, x.subcategory, x.alt_names,
          x.localized, x.region, x.locality, x.website, x.hours_raw, geography(x.boundary), x.b_type, x.b_conf,
          x.b_ref, nullif(x.flags, '{{}}'), x.area_m2, CASE WHEN x.boundary IS NOT NULL THEN now() END, x.ts,
          now(), {int(run)}, x.content_hash, NULL, NOT x.sensitive, now()
        FROM {v} x WHERE x.reject IS NULL AND x.primary_sid IS NULL AND x.link_kind IN ('osm_ref','new')
          AND x.sid >= {lo} AND x.sid < {hi}
          -- Unchanged venues were stamped just before; the upsert below would skip them (content hash) but still
          -- lock each row and evaluate the lookups, so leave them out.
          AND NOT EXISTS (SELECT 1 FROM destinations e WHERE e.id = x.dest_id AND e.content_hash = x.content_hash)"""


async def write_destinations(
    conn: AsyncConnection,
    run: int,
    osm_src: Any,
    bsrc: Any,
    st: Counter,
    heartbeat: Any = None,
    batch: int | None = None,
) -> None:
    v = t(run, "v")
    batch = batch or get_settings().venue_write_batch
    lo, hi = (await _rows(conn, f"SELECT coalesce(min(sid), 0), coalesce(max(sid), 0) + 1 FROM {v}"))[0]
    await _begin_write(conn)
    # Free a primary source_ref held by a destination that this run supersedes (unique constraint).
    st["superseded_source_ref"] = await _x(
        conn,
        f"""
        UPDATE destinations d SET source_ref = left(d.source_ref || '#superseded-' || {int(run)}, 200),
          status = 'inactive', inactive_reason = 'merged'
        FROM {v} x WHERE x.reject IS NULL AND x.primary_sid IS NULL AND d.source_id = :s
          AND d.source_ref = x.osm_type || '/' || x.osm_id AND d.id <> x.dest_id""",
        s=osm_src,
    )
    await conn.commit()
    reactivate = "CASE WHEN d.status = 'inactive' AND d.inactive_reason IS NULL THEN 'inactive' ELSE 'active' END"

    def hours(column: str) -> str:  # only hours with no source or an OSM source follow OSM; editorial ones stay
        incoming = (
            f"CASE WHEN d.hours_source_id IS NULL OR d.hours_source_id = excluded.source_id "
            f"THEN excluded.{column} ELSE d.{column} END"
        )
        return keep_sql(column, incoming)

    def same_source(column: str) -> str:
        return f"CASE WHEN d.source_id = excluded.source_id THEN excluded.{column} ELSE d.{column} END"

    for start in range(lo, hi, batch):
        end = start + batch
        await _begin_write(conn)
        # Unchanged venues: stamp as seen (and reactivate if the source had removed them before).
        st["unchanged"] += await _x(
            conn,
            f"""
            UPDATE destinations d SET last_synced_at = now(), last_import_run_id = {int(run)},
              status = {reactivate}, inactive_reason = NULL
            FROM {v} x WHERE d.id = x.dest_id AND x.reject IS NULL AND x.primary_sid IS NULL
              AND x.link_kind = 'osm_ref' AND d.content_hash = x.content_hash
              AND x.sid >= {start} AND x.sid < {end}""",
        )
        res = await _rows(
            conn,
            f"""
            WITH up AS (
              INSERT INTO destinations AS d ({COLUMNS}) {_select(run, osm_src, bsrc, start, end)}
              ON CONFLICT (id) DO UPDATE SET name = {keep_sql("name", "excluded.name")},
                category = {keep_sql("category", "excluded.category")},
                location = {keep_sql("location", "excluded.location")}, country_code = excluded.country_code,
                timezone = {keep_sql("timezone", "coalesce(excluded.timezone, d.timezone)")},
                place_id = excluded.place_id, source_ref = {same_source("source_ref")},
                source_url = {same_source("source_url")},
                opening_hours = {hours("opening_hours")},
                hours_source_id = {hours("hours_source_id")},
                hours_verified_at = {hours("hours_verified_at")},
                status = {reactivate}, osm_type = excluded.osm_type, osm_id = excluded.osm_id,
                osm_version = excluded.osm_version, subcategory = excluded.subcategory,
                alt_names = {keep_sql("alt_names", "excluded.alt_names")},
                localized_names = excluded.localized_names,
                admin_region = {keep_sql("admin_region", "excluded.admin_region")},
                locality = {keep_sql("locality", "excluded.locality")}, website = excluded.website,
                opening_hours_raw = excluded.opening_hours_raw, boundary = excluded.boundary,
                boundary_type = excluded.boundary_type, boundary_confidence = excluded.boundary_confidence,
                boundary_source_ref = excluded.boundary_source_ref, boundary_flags = excluded.boundary_flags,
                boundary_area_m2 = excluded.boundary_area_m2,
                boundary_updated_at = CASE WHEN md5(coalesce(ST_AsBinary(d.boundary), '')) =
                    md5(coalesce(ST_AsBinary(excluded.boundary), '')) THEN d.boundary_updated_at ELSE now() END,
                source_updated_at = excluded.source_updated_at, last_synced_at = now(),
                last_import_run_id = excluded.last_import_run_id, content_hash = excluded.content_hash,
                inactive_reason = NULL, crowd_contribution_eligible =
                  {keep_sql("crowd_contribution_eligible", "excluded.crowd_contribution_eligible")},
                updated_at = now()
              WHERE d.content_hash IS DISTINCT FROM excluded.content_hash
              RETURNING (xmax = 0) AS inserted,
                (boundary_updated_at IS NOT NULL AND boundary_updated_at >= now()) AS boundary_touched)
            SELECT inserted, boundary_touched, count(*) FROM up GROUP BY 1, 2""",
        )
        for inserted, btouched, n in res:
            st["inserted" if inserted else "updated"] += int(n)
            if not inserted and btouched:
                st["boundary_changed"] += int(n)
        await conn.commit()
        st["write_batches"] += 1
        if heartbeat:
            await heartbeat()
        await _pause()
    # Linked Wikidata / cross-source destinations: add OSM identity and geometry, keep their own content.
    # Hours are filled only where nobody else owns them: an empty value with a non-OSM source was cleared on purpose.
    fill_hours = (
        "d.opening_hours IS NULL AND x.hours IS NOT NULL AND "
        f"(d.hours_source_id IS NULL OR d.hours_source_id = '{osm_src}'::uuid)"
    )

    def filled(column: str, value: str) -> str:
        return keep_sql(column, f"CASE WHEN {fill_hours} THEN {value} ELSE d.{column} END")

    await _begin_write(conn)
    st["enriched_existing"] = await _x(
        conn,
        f"""
        UPDATE destinations d SET osm_type = x.osm_type, osm_id = x.osm_id, osm_version = x.version,
          subcategory = coalesce(d.subcategory, x.subcategory),
          alt_names = {keep_sql("alt_names", "x.alt_names")}, localized_names = x.localized,
          admin_region = {keep_sql("admin_region", "x.region")}, locality = {keep_sql("locality", "x.locality")},
          timezone = {keep_sql("timezone", "coalesce(x.tz, d.timezone)")},
          website = coalesce(d.website, x.website), opening_hours_raw = x.hours_raw,
          opening_hours = {filled("opening_hours", "x.hours")},
          hours_source_id = {filled("hours_source_id", f"'{osm_src}'::uuid")},
          hours_verified_at = {filled("hours_verified_at", "NULL::timestamptz")},
          boundary = geography(x.boundary), boundary_type = x.b_type, boundary_confidence = x.b_conf,
          boundary_source_ref = x.b_ref, boundary_flags = nullif(x.flags, '{{}}'), boundary_area_m2 = x.area_m2,
          boundary_updated_at = CASE WHEN d.content_hash IS DISTINCT FROM x.content_hash THEN now()
                                     ELSE d.boundary_updated_at END,
          source_updated_at = x.ts, last_synced_at = now(), last_import_run_id = {int(run)},
          content_hash = x.content_hash,
          crowd_contribution_eligible =
            {keep_sql("crowd_contribution_eligible", "d.crowd_contribution_eligible AND NOT x.sensitive")}
        FROM {v} x WHERE d.id = x.dest_id AND x.reject IS NULL AND x.primary_sid IS NULL
          AND x.link_kind IN ('wikidata','cross_source')""",
    )
    await conn.commit()
    for start in range(lo, hi, batch):
        await _begin_write(conn)
        st["osm_refs_upserted"] += await _x(
            conn,
            f"""
            INSERT INTO destination_osm_refs (osm_type, osm_id, destination_id, role, last_import_run_id)
            SELECT osm_type, osm_id, dest_id, CASE WHEN primary_sid IS NULL THEN 'primary' ELSE 'merged' END,
              {int(run)}
            FROM {v} WHERE reject IS NULL AND dest_id IS NOT NULL AND sid >= {start} AND sid < {start + batch}
            ON CONFLICT (osm_type, osm_id) DO UPDATE SET destination_id = excluded.destination_id,
              role = excluded.role, last_import_run_id = excluded.last_import_run_id""",
        )
        await conn.commit()
        await _pause()


async def decided_survivors(
    conn: AsyncConnection, merged_ids: list[uuid.UUID] | None = None
) -> list[tuple[uuid.UUID, uuid.UUID]]:
    """(merged venue, survivor) for venues marked `merged` whose survivor a reviewer named: the
    primary of a reviewed `duplicate` decision on the pair (review.decide_duplicate), followed through later reviewed
    merges to an active venue. Which venue the import's de-duplication folded the OSM object into
    (`destination_osm_refs`) does not count, since that rests on names and distance. No decision, more than one
    decision naming different survivors, a loop, or no active venue at the end: no pair. `merged_ids` limits the
    result to those venues."""
    rows = await _rows(
        conn,
        """
        WITH RECURSIVE decided AS (
          SELECT d.id AS from_id, r.primary_destination_id AS to_id
          FROM destinations d JOIN destination_duplicate_reviews r ON d.id IN (r.destination_a, r.destination_b)
          WHERE d.status = 'inactive' AND d.inactive_reason = 'merged' AND r.state = 'duplicate'
            AND r.reviewed_at IS NOT NULL AND r.primary_destination_id IS NOT NULL
            AND r.primary_destination_id <> d.id),
        edge AS (
          SELECT from_id, (array_agg(to_id))[1] AS to_id FROM decided
          GROUP BY from_id HAVING count(DISTINCT to_id) = 1),
        link AS (
          SELECT from_id AS merged_id, to_id AS next_id, ARRAY[from_id] AS seen FROM edge
          UNION ALL
          SELECT l.merged_id, e.to_id, l.seen || e.from_id
          FROM link l JOIN edge e ON e.from_id = l.next_id
          WHERE e.to_id <> ALL (l.seen || e.from_id))
        SELECT l.merged_id, l.next_id FROM link l JOIN destinations s ON s.id = l.next_id AND s.status = 'active'
        WHERE CAST(:ids AS uuid[]) IS NULL OR l.merged_id = ANY(CAST(:ids AS uuid[]))
        ORDER BY l.merged_id""",
        ids=merged_ids,
    )
    return [(r[0], r[1]) for r in rows]


async def reassign_merged(conn: AsyncConnection, st: Counter) -> None:
    """Move users' records from merged venues to their decided survivors. Idempotent; the caller commits."""
    pairs = await decided_survivors(conn)
    for merged_id, survivor_id in pairs:
        counts = await reassign_destination(conn, merged_id, survivor_id)
        st.update({f"reassigned_{k}": v for k, v in asdict(counts).items() if v})
    st["merged_with_survivor"] = len(pairs)


async def deactivate_missing(
    conn: AsyncConnection,
    run: int,
    osm_src: Any,
    countries: list[str],
    region: str | None,
    allow_mass: bool,
    st: Counter,
) -> None:
    scope = (
        "d.source_id = :s AND d.country_code = ANY(:cc) AND d.status = 'active' AND "
        f"d.last_import_run_id IS DISTINCT FROM {int(run)}"
    )
    params: dict[str, Any] = {"s": osm_src, "cc": countries}
    if region is not None:
        scope += " AND d.admin_region = :r"
        params["r"] = region
    missing = int((await _rows(conn, f"SELECT count(*) FROM destinations d WHERE {scope}", **params))[0][0])
    seen = int(
        (await _rows(conn, f"SELECT count(*) FROM {t(run, 'v')} WHERE reject IS NULL AND primary_sid IS NULL"))[0][0]
    )
    st["missing_from_source"] = missing
    limit = max(MASS_DEACTIVATION_MIN, int(MASS_DEACTIVATION_RATIO * max(seen, 1)))
    if missing > limit and not allow_mass:
        st["deactivation_skipped_over_threshold"] = missing
        await reassign_merged(conn, st)  # venues merged earlier, including by this run's superseded step
        await conn.commit()
        return
    await _begin_write(conn)
    st["deactivated_merged"] = await _x(
        conn,
        f"""
        UPDATE destinations d SET status = 'inactive', inactive_reason = 'merged', updated_at = now()
        WHERE {scope} AND NOT EXISTS (SELECT 1 FROM destination_osm_refs r WHERE r.destination_id = d.id)""",
        **params,
    )
    st["deactivated_source_removed"] = await _x(
        conn,
        f"""
        UPDATE destinations d SET status = 'inactive', inactive_reason = 'source_removed', updated_at = now()
        WHERE {scope}""",
        **params,
    )
    await reassign_merged(conn, st)  # same transaction as the 'merged' marks above
    await conn.commit()
