"""Public export of ROVA's OpenStreetMap-derived venue database under the ODbL 1.0 (ROVA-OpenData).

Why: the venue catalogue is a Derivative Database of OpenStreetMap. Publicly using it (the app and API) requires
offering it to the public under the ODbL, free of charge over the internet, in machine-readable form (ODbL 4.4,
4.6). Licensing analysis and the boundary of what stays private: docs/backend/venues/OSM_LICENSING.md. How to run
and publish: docs/backend/venues/OPEN_DATA_EXPORT.md.

What is exported: every destination with OSM identity (`osm_type` set), active and inactive, with OSM-derived
columns only, and every place imported from OSM boundaries (`osm-boundaries`). Crowd data, user data, BestTime
data, ROVA curation (Hidden Gems), photos, descriptions and internal processing columns are never selected.

Output (one directory per release):

    manifest.json                       export metadata, sources, per-file sha256/bytes/feature counts
    SHA256SUMS                          checksums of every file under its release asset name
    LICENSE  ATTRIBUTION.md  README.md  SCHEMA.md
    venues/<CC>.geojsonl.gz             GeoJSON Lines, one Feature per venue, ordered by id
    venues/<CC>/part-0001.geojsonl.gz   ... when the country does not fit in one part (default 90 MiB compressed)
    places/<CC>.geojsonl.gz             same layout for places

The database is read in one REPEATABLE READ, READ ONLY transaction (a consistent snapshot even while a refresh
runs) through server-side cursors in batches; files are gzip-compressed incrementally, so memory use does not
depend on the number of venues. Identical database contents give byte-identical data files (fixed ordering,
fixed JSON layout, gzip mtime 0).
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from app.core.config import get_settings
from app.domains.discovery.osm_ingestion import OSM_SOURCE
from app.domains.discovery.venues.timezones import RELEASE_URL as TZ_RELEASE_URL
from app.domains.maps.osm_regions import OSM_SOURCE as OSM_BOUNDARY_SOURCE

DATASET_NAME = "ROVA OpenData: venues and places derived from OpenStreetMap"
EXPORT_FORMAT_VERSION = 1  # layout of the release directory and manifest.json
SCHEMA_VERSION = "1.0.0"  # feature properties (SCHEMA.md); minor = additive, major = breaking
MIB = 1024 * 1024
DEFAULT_MAX_PART_BYTES = 90 * MIB  # GitHub blocks files > 100 MiB in git and warns > 50 MiB
DEFAULT_BATCH = 2000
COORD_DECIMALS = 7  # ~1 cm; the API uses the same precision

ODBL_NAME = "Open Database License (ODbL) 1.0"
ODBL_URL = "https://opendatacommons.org/licenses/odbl/1-0/"
ODBL_TXT_URL = "https://opendatacommons.org/licenses/odbl/odbl-10.txt"
# SHA-256 of the official plain-text licence as fetched on 2026-12-25. A different hash means the published text
# changed: review it before shipping a new LICENSE.
ODBL_TXT_SHA256 = "607680718977f6f6c9607972afd98f208573f19251315ed1362a8589b51beaf5"
DBCL_URL = "https://opendatacommons.org/licenses/dbcl/1-0/"
OSM_COPYRIGHT_URL = "https://www.openstreetmap.org/copyright"
REPO_URL_PLACEHOLDER = "https://github.com/<OWNER>/ROVA-OpenData"
CONTACT_PLACEHOLDER = "<CONTACT EMAIL: to be provided by the ROVA founder before publication>"
UPDATE_CADENCE = (
    "A new release is published after the scheduled venue refreshes, at least every 7 days while the ROVA app is "
    "publicly available (venue refreshes run every 7 days for India and every 14 days for the other countries)."
)

# Rough size model for --dry-run (measured exports replace it): GeoJSON text per feature without coordinates,
# per coordinate pair at 7 decimals, and the gzip ratio of such text.
EST_PROPERTIES_BYTES = 700
EST_COORD_BYTES = 24
EST_GZIP_RATIO = 0.35


# --- Field definitions (single source for SCHEMA.md and the tests) ---------------------------------------------

VENUE_FIELDS: list[tuple[str, str, str]] = [
    (
        "id",
        "string (UUID)",
        "Feature id: the stable ROVA venue id, identical to `properties.rova_id`. It survives OSM edits, renames and "
        "the merging of duplicate OSM objects, so releases can be compared venue by venue.",
    ),
    (
        "geometry",
        "MultiPolygon or Point",
        "The venue boundary (full stored geometry, exterior rings counter-clockwise) when `boundary_type` is "
        "`mapped` or `associated`, otherwise the representative point. WGS84 longitude/latitude, 7 decimals.",
    ),
    ("rova_id", "string (UUID)", "Same as the Feature id."),
    ("osm_type", "string", "`node`, `way` or `relation`: the primary OSM object of the venue."),
    ("osm_id", "integer", "Id of the primary OSM object."),
    ("osm_version", "integer or null", "Version of the primary OSM object at the last import."),
    ("osm_url", "string", "https://www.openstreetmap.org/<osm_type>/<osm_id>"),
    (
        "osm_refs",
        "array of {type, id, role}",
        "Every OSM object currently resolved to this venue: `primary`, and `merged` duplicates (e.g. a point inside "
        "the venue's own polygon). May be empty for inactive venues whose objects now belong to another venue.",
    ),
    ("name", "string", "Name. From OSM `name` (Wikidata label when `record_source` is `wikidata`)."),
    ("alt_names", "array of string", "Other names from OSM (`alt_name`, `old_name`, `official_name`, ...)."),
    ("localized_names", "object", "Language code -> name, from OSM `name:<lang>` tags."),
    (
        "category",
        "string",
        "ROVA category (e.g. `beach`, `fort`, `religious_site`) assigned from the OSM tags (or from the Wikidata "
        "class when `record_source` is `wikidata`).",
    ),
    ("subcategory", "string or null", "Finer type from the OSM tags, e.g. `temple`, `church`."),
    ("country_code", "string", "ISO 3166-1 alpha-2 code of the country the venue was imported for."),
    ("admin_region", "string or null", "State or region, from OSM administrative boundaries."),
    ("locality", "string or null", "City or locality, from OSM administrative boundaries or `addr:city`."),
    ("place_id", "string (UUID) or null", "ROVA id of the place (in `places/`) the venue belongs to."),
    (
        "timezone",
        "string or null",
        "IANA timezone id at the venue location, computed from timezone-boundary-builder polygons (ODbL, derived "
        "from OpenStreetMap).",
    ),
    ("rep_point", "[longitude, latitude]", "Representative point of the venue (inside its polygon when it has one)."),
    (
        "boundary_type",
        "string",
        "`mapped`: the venue's own OSM polygon. `associated`: a building or site outline linked to a point venue by "
        "containment plus name or building-type evidence. `none`: point only.",
    ),
    ("boundary_confidence", "string or null", "`high`, `medium` or `low`; null when `boundary_type` is `none`."),
    ("boundary_source_ref", "string or null", "OSM object the geometry comes from, e.g. `way/123`."),
    ("boundary_flags", "array of string", "Geometry notes, e.g. `repaired`, `multi_component`, `oversized`."),
    ("boundary_area_m2", "number or null", "Area of the boundary in square metres."),
    ("boundary_updated_at", "string (UTC) or null", "When the stored geometry last changed."),
    ("website", "string or null", "Website from OSM (`website`, `contact:website`) or Wikidata."),
    ("opening_hours_raw", "string or null", "OSM `opening_hours` value as mapped (unverified)."),
    (
        "opening_hours",
        "array of {day, open, close} or null",
        "`opening_hours_raw` parsed by ROVA's strict subset parser (day 0 = Monday, local time). Null when the value "
        "does not parse; only hours parsed from OSM are exported.",
    ),
    ("status", "string", "`active` (shown in ROVA) or `inactive`."),
    (
        "inactive_reason",
        "string or null",
        "`source_removed` (deleted from OSM or no longer matching), `merged` (folded into another venue). Null on an "
        "inactive venue means it was deactivated by a ROVA administrator.",
    ),
    (
        "record_source",
        "string",
        "`openstreetmap`, or `wikidata` for a destination created from Wikidata (CC0) and enriched with OSM data: "
        "its name, category and location then come from Wikidata, the other fields from OSM.",
    ),
    ("record_source_ref", "string", "OSM reference (`way/123`) or Wikidata QID (`Q123`) of the record source."),
    ("source_updated_at", "string (UTC) or null", "Last edit of the primary OSM object."),
    ("last_synced_at", "string (UTC) or null", "Last import that confirmed the venue in the source."),
]

PLACE_FIELDS: list[tuple[str, str, str]] = [
    ("id", "string (UUID)", "Feature id: the stable ROVA place id (`place_id` of venues)."),
    (
        "geometry",
        "MultiPolygon or Point",
        "Administrative boundary as stored by ROVA (simplified from OSM: about 0.0001 degree tolerance, 0.001 for "
        "countries), otherwise the representative point.",
    ),
    ("rova_id", "string (UUID)", "Same as the Feature id."),
    ("kind", "string", "`country`, `state`, `district`, `city`, `town` or `area`."),
    ("name", "string", "Name from the OSM boundary relation."),
    ("admin_name", "string or null", "Name of the containing state or region, for districts and cities."),
    ("country_code", "string", "ISO 3166-1 alpha-2."),
    ("rep_point", "[longitude, latitude]", "Point on the surface of the boundary."),
    ("osm_ref", "string", "OSM boundary relation, e.g. `relation/123`."),
    ("osm_url", "string", "https://www.openstreetmap.org/<osm_ref>"),
    ("updated_at", "string (UTC) or null", "Last change of the stored place."),
]

# Columns that must never appear in the export (checked by tests/test_venue_open_data.py). They are ROVA product,
# crowd, user or processing data, or not from OpenStreetMap (see OSM_LICENSING.md, "Collective Database boundary").
EXCLUDED_PROPERTIES = (
    "is_hidden_gem",
    "geofence_radius_m",
    "crowd_contribution_eligible",
    "description",
    "description_source_id",
    "content_hash",
    "last_import_run_id",
    "hours_source_id",
    "hours_verified_at",
    "source_id",
    "population",
    "crowd",
    "photos",
    "primary_photo",
    "wishlist_count",
    "footprint_count",
)


# --- SQL (bind parameters only) ------------------------------------------------------------------------------

# `osm_place_re`: only places that are real OSM boundary relations are exported. Imports before 2026-12-25 also
# stored synthetic stand-ins with negative ids (`relation/-<state id>`, kind `country`: copies of the states used
# when a national relation cannot be assembled, staging.assign_admin). They are not OSM objects, duplicate the
# state places and would publish broken osm_url links.
_SOURCE_PARAMS = {
    "osm_key": OSM_SOURCE["key"],
    "bkey": OSM_BOUNDARY_SOURCE["key"],
    "osm_place_re": "^relation/[1-9][0-9]*$",
}

COUNTRIES_SQL = """
SELECT cc FROM (
  SELECT DISTINCT d.country_code AS cc FROM destinations d JOIN data_sources s ON s.id = d.source_id
  WHERE d.osm_type IS NOT NULL AND NOT s.is_simulated
  UNION
  SELECT DISTINCT p.country_code FROM places p JOIN data_sources s ON s.id = p.source_id
  WHERE s.key = :bkey AND NOT s.is_simulated AND p.source_ref ~ :osm_place_re
) c ORDER BY cc"""

VENUES_SQL = """
SELECT d.id::text, d.country_code, d.name, d.alt_names, d.localized_names::text, d.category, d.subcategory,
  d.admin_region, d.locality, CASE WHEN ps.key = :bkey AND pl.source_ref ~ :osm_place_re THEN d.place_id::text END,
  d.timezone,
  ST_X(d.location::geometry), ST_Y(d.location::geometry),
  CASE WHEN d.boundary IS NOT NULL THEN ST_AsGeoJSON(ST_ForcePolygonCCW(d.boundary::geometry), 7) END,
  d.boundary_type, d.boundary_confidence, d.boundary_source_ref, d.boundary_flags, d.boundary_area_m2,
  d.boundary_updated_at, d.website, d.opening_hours_raw,
  CASE WHEN hs.key = :osm_key THEN d.opening_hours::text END,
  d.status, d.inactive_reason, d.source_updated_at, d.last_synced_at,
  d.osm_type, d.osm_id, d.osm_version, s.key, d.source_ref,
  (SELECT json_agg(json_build_object('type', r.osm_type, 'id', r.osm_id, 'role', r.role)
                   ORDER BY r.role DESC, r.osm_type, r.osm_id)::text
     FROM destination_osm_refs r WHERE r.destination_id = d.id)
FROM destinations d
JOIN data_sources s ON s.id = d.source_id
LEFT JOIN data_sources hs ON hs.id = d.hours_source_id
LEFT JOIN places pl ON pl.id = d.place_id
LEFT JOIN data_sources ps ON ps.id = pl.source_id
WHERE d.osm_type IS NOT NULL AND NOT s.is_simulated AND d.country_code = :cc
ORDER BY d.id"""

PLACES_SQL = """
SELECT p.id::text, p.kind, p.name, p.admin_name, p.country_code,
  ST_X(p.location::geometry), ST_Y(p.location::geometry),
  CASE WHEN p.boundary IS NOT NULL THEN ST_AsGeoJSON(ST_ForcePolygonCCW(p.boundary::geometry), 7) END,
  p.source_ref, p.updated_at
FROM places p JOIN data_sources s ON s.id = p.source_id
WHERE s.key = :bkey AND NOT s.is_simulated AND p.source_ref ~ :osm_place_re AND p.country_code = :cc
ORDER BY p.id"""

ESTIMATE_VENUES_SQL = """
SELECT d.country_code, count(*), count(*) FILTER (WHERE d.status = 'active'),
  coalesce(sum(CASE WHEN d.boundary IS NULL THEN 1 ELSE ST_NPoints(d.boundary::geometry) END), 0)
FROM destinations d JOIN data_sources s ON s.id = d.source_id
WHERE d.osm_type IS NOT NULL AND NOT s.is_simulated GROUP BY 1 ORDER BY 1"""

ESTIMATE_PLACES_SQL = """
SELECT p.country_code, count(*),
  coalesce(sum(CASE WHEN p.boundary IS NULL THEN 1 ELSE ST_NPoints(p.boundary::geometry) END), 0)
FROM places p JOIN data_sources s ON s.id = p.source_id
WHERE s.key = :bkey AND NOT s.is_simulated AND p.source_ref ~ :osm_place_re GROUP BY 1 ORDER BY 1"""

# Latest successful import per extract (and region): which OSM data the release contains.
RUNS_SQL = """
SELECT DISTINCT ON (extract_key, coalesce(region_key, '')) extract_key, region_key, countries, source_url,
  source_sequence, source_timestamp, finished_at
FROM venue_ingestion_runs WHERE status = 'succeeded' AND mode IN ('full', 'update')
ORDER BY extract_key, coalesce(region_key, ''), finished_at DESC"""

TZ_RELEASES_SQL = "SELECT DISTINCT release FROM timezone_areas ORDER BY 1"


# --- Feature encoding ----------------------------------------------------------------------------------------


def _ts(v: datetime | None) -> str | None:
    return v.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ") if v is not None else None


def _point(lon: float, lat: float) -> list[float]:
    return [round(lon, COORD_DECIMALS), round(lat, COORD_DECIMALS)]


def _json(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def _feature(fid: str, geometry_json: str | None, lon: float, lat: float, props: dict[str, Any]) -> bytes:
    geometry = geometry_json or _json({"type": "Point", "coordinates": _point(lon, lat)})
    return f'{{"type":"Feature","id":{_json(fid)},"geometry":{geometry},"properties":{_json(props)}}}\n'.encode()


def _record_source(key: str) -> str:
    return "openstreetmap" if key == OSM_SOURCE["key"] else key


def venue_feature(r: Any) -> bytes:
    """One VENUES_SQL row -> one GeoJSON Lines record (properties in VENUE_FIELDS order)."""
    (fid, cc, name, alt, loc, cat, sub, region, locality, place_id, tz, lon, lat, geom) = r[:14]
    (btype, bconf, bref, bflags, barea, bupd, website, hraw, hours, status, reason, src_upd, synced) = r[14:27]
    (otype, oid, over, src_key, src_ref, refs) = r[27:33]
    props = {
        "rova_id": fid,
        "osm_type": otype,
        "osm_id": oid,
        "osm_version": over,
        "osm_url": f"https://www.openstreetmap.org/{otype}/{oid}",
        "osm_refs": json.loads(refs) if refs else [],
        "name": name,
        "alt_names": list(alt or []),
        "localized_names": json.loads(loc) if loc else {},
        "category": cat,
        "subcategory": sub,
        "country_code": cc,
        "admin_region": region,
        "locality": locality,
        "place_id": place_id,
        "timezone": tz,
        "rep_point": _point(lon, lat),
        "boundary_type": btype,
        "boundary_confidence": bconf,
        "boundary_source_ref": bref,
        "boundary_flags": list(bflags or []),
        "boundary_area_m2": round(barea, 1) if barea is not None else None,
        "boundary_updated_at": _ts(bupd),
        "website": website,
        "opening_hours_raw": hraw,
        "opening_hours": json.loads(hours) if hours else None,
        "status": status,
        "inactive_reason": reason,
        "record_source": _record_source(src_key),
        "record_source_ref": src_ref,
        "source_updated_at": _ts(src_upd),
        "last_synced_at": _ts(synced),
    }
    return _feature(fid, geom, lon, lat, props)


def place_feature(r: Any) -> bytes:
    fid, kind, name, admin, cc, lon, lat, geom, ref, upd = r
    props = {
        "rova_id": fid,
        "kind": kind,
        "name": name,
        "admin_name": admin,
        "country_code": cc,
        "rep_point": _point(lon, lat),
        "osm_ref": ref,
        "osm_url": f"https://www.openstreetmap.org/{ref}",
        "updated_at": _ts(upd),
    }
    return _feature(fid, geom, lon, lat, props)


# --- Size-limited, deterministic gzip parts ------------------------------------------------------------------


def _deflate_bound(n: int) -> int:
    """Upper bound of the compressed size of n more input bytes plus the gzip trailer (zlib deflateBound)."""
    return n + (n >> 12) + (n >> 14) + (n >> 25) + 64


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(MIB):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class FileEntry:
    path: str  # relative to the release directory, '/' separated
    kind: str  # venues | places
    country: str
    part: int
    parts: int
    features: int
    bytes: int
    sha256: str

    @property
    def asset_name(self) -> str:
        """Flat name for a GitHub release asset (assets cannot contain directories)."""
        return self.path.replace("/", "-")


class PartWriter:
    """Writes GeoJSON Lines into gzip parts no larger than `max_bytes` (a single record larger than the limit gets
    a part of its own). The compressed size is tracked exactly by a zlib sync flush whenever the worst case could
    exceed the limit, which happens only close to the limit. One part is named `<kind>/<CC>.geojsonl.gz`; several
    are `<kind>/<CC>/part-0001.geojsonl.gz`, ..."""

    def __init__(self, root: Path, kind: str, country: str, max_bytes: int = DEFAULT_MAX_PART_BYTES) -> None:
        if max_bytes < 1024:
            raise ValueError("max_bytes must be at least 1024")
        self.root, self.kind, self.country, self.max_bytes = root, kind, country, max_bytes
        self._dir = root / kind / country
        self._parts: list[list[Any]] = []  # [path, features]
        self._raw: Any = None
        self._gz: gzip.GzipFile | None = None
        self._pending = 0  # bytes written since the last flush (not yet counted in raw.tell())

    def _open(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        path = self._dir / f"part-{len(self._parts) + 1:04d}.geojsonl.gz"
        self._raw = path.open("wb")
        self._gz = gzip.GzipFile(filename="", mode="wb", fileobj=self._raw, mtime=0)
        self._parts.append([path, 0])
        self._pending = 0

    def _close_part(self) -> None:
        assert self._gz is not None
        self._gz.close()
        self._raw.close()
        self._gz = self._raw = None

    def _exceeds(self, n: int) -> bool:
        if self._raw.tell() + _deflate_bound(self._pending + n) <= self.max_bytes:
            return False
        assert self._gz is not None
        self._gz.flush()  # Z_SYNC_FLUSH: everything written so far is now in the file
        self._pending = 0
        return self._raw.tell() + _deflate_bound(n) > self.max_bytes

    def write(self, line: bytes) -> None:
        if self._gz is None:
            self._open()
        elif self._parts[-1][1] > 0 and self._exceeds(len(line)):
            self._close_part()
            self._open()
        assert self._gz is not None
        self._gz.write(line)
        self._pending += len(line)
        self._parts[-1][1] += 1

    def finish(self) -> list[FileEntry]:
        if self._gz is not None:
            self._close_part()
        paths = [p for p, _ in self._parts]
        if len(paths) == 1:
            single = self.root / self.kind / f"{self.country}.geojsonl.gz"
            paths[0].replace(single)
            self._dir.rmdir()
            paths = [single]
        out = []
        for i, (path, (_, n)) in enumerate(zip(paths, self._parts, strict=True), start=1):
            out.append(
                FileEntry(
                    path=path.relative_to(self.root).as_posix(),
                    kind=self.kind,
                    country=self.country,
                    part=i,
                    parts=len(paths),
                    features=n,
                    bytes=path.stat().st_size,
                    sha256=sha256_file(path),
                )
            )
        return out


# --- Documents shipped with the database (ODbL 4.2: licence and notices with the database) -----------------------


def fetch_license_text(license_file: str | None = None, timeout: float = 30.0) -> str:
    """The official ODbL 1.0 plain text, from a local copy or opendatacommons.org, verified against the pinned
    SHA-256."""
    if license_file:
        raw = Path(license_file).read_bytes()
    else:
        import httpx

        r = httpx.get(ODBL_TXT_URL, timeout=timeout, follow_redirects=False)
        r.raise_for_status()
        raw = r.content
    digest = hashlib.sha256(raw).hexdigest()
    if digest != ODBL_TXT_SHA256:
        raise ValueError(
            f"ODbL text SHA-256 {digest} differs from the pinned {ODBL_TXT_SHA256}; review the published licence "
            "text and update ODBL_TXT_SHA256 in open_data.py"
        )
    return raw.decode()


def license_file_text(odbl_text: str) -> str:
    return (
        f"{DATASET_NAME}\n"
        "Contains information from OpenStreetMap, © OpenStreetMap contributors, "
        f"{OSM_COPYRIGHT_URL}\n\n"
        f"This database is made available under the {ODBL_NAME}: {ODBL_URL}\n"
        "The full licence text follows below, unmodified, as published at\n"
        f"{ODBL_TXT_URL} (SHA-256 {ODBL_TXT_SHA256}).\n\n"
        "Individual contents: any rights that ROVA holds in individual contents of the database are licensed under\n"
        f"the Database Contents License (DbCL) 1.0: {DBCL_URL}. Contents that come from OpenStreetMap remain\n"
        "subject to the rights of the OpenStreetMap contributors as made available by the OpenStreetMap Foundation\n"
        "under the ODbL 1.0. Values that come from Wikidata (records with record_source = wikidata) are CC0 1.0.\n\n"
        + "-" * 100
        + "\n\n"
        + odbl_text
    )


def attribution_md() -> str:
    return f"""# Attribution

This database contains information from **OpenStreetMap**, which is made available under the
[Open Database License (ODbL) 1.0]({ODBL_URL}).

* **© OpenStreetMap contributors.** Copyright and licence: <{OSM_COPYRIGHT_URL}>. OpenStreetMap includes openly
  licensed data from national mapping agencies and other sources, credited on that page.
* **Timezone ids** (`timezone`) are computed from
  [timezone-boundary-builder](https://github.com/evansiroky/timezone-boundary-builder) (data: ODbL 1.0, derived
  from OpenStreetMap). The release used is listed in `manifest.json` (`sources.timezone_boundary_builder`).
* **Distribution:** OpenStreetMap extracts by [Geofabrik GmbH](https://download.geofabrik.de/), free download
  service. The extracts and replication sequence numbers used are listed in `manifest.json`
  (`sources.openstreetmap_extracts`).
* **Wikidata** ([CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)): name, category and location of
  records with `record_source` = `wikidata`. No attribution is required for CC0 data; it is credited for clarity.

## How to credit this database

When you publicly use a work produced from this database (a map, an app screen, an image), include a notice such
as:

> Contains information from ROVA OpenData and OpenStreetMap, which are made available under the
> Open Database License (ODbL). © OpenStreetMap contributors.

with "ROVA OpenData" linking to this repository, "OpenStreetMap" linking to <{OSM_COPYRIGHT_URL}> and
"Open Database License" linking to <{ODBL_URL}> (ODbL 4.3). If you publicly use a database derived from this one,
it must also be made available under the ODbL (ODbL 4.4 and 4.6).
"""


def readme_md(repo_url: str = REPO_URL_PLACEHOLDER, contact: str = CONTACT_PLACEHOLDER) -> str:
    return f"""# ROVA OpenData

{DATASET_NAME}. Published by ROVA under the [Open Database License (ODbL) 1.0]({ODBL_URL}).
Contains information from OpenStreetMap, © OpenStreetMap contributors (<{OSM_COPYRIGHT_URL}>).

ROVA is a travel discovery app. Its venue catalogue (beaches, forts, temples, parks, museums, viewpoints and other
destinations) is built from OpenStreetMap data, which makes it a derivative database of OpenStreetMap. ROVA offers
that derivative database here, free of charge and in machine-readable form, as the ODbL requires (sections 4.4
and 4.6).

* Repository: <{repo_url}>
* Contact: {contact}
* Licence: [`LICENSE`](LICENSE) (ODbL 1.0 full text). Attribution: [`ATTRIBUTION.md`](ATTRIBUTION.md).
* Field definitions: [`SCHEMA.md`](SCHEMA.md). Release history: `CHANGELOG.md`.

## What is in a release

Each GitHub release carries the data files as release assets and a `manifest.json` listing every file with its
SHA-256, size and feature count, the OpenStreetMap extracts and replication sequence numbers the data was built
from, and the timezone-boundary-builder release.

| Asset | Content |
|---|---|
| `venues-<CC>.geojsonl.gz`, `venues-<CC>-part-NNNN.geojsonl.gz` | Venues of one country (GeoJSON Lines, gzip) |
| `places-<CC>.geojsonl.gz` | Administrative places (country, states, districts, cities) of one country |
| `manifest.json`, `SHA256SUMS`, `LICENSE`, `ATTRIBUTION.md`, `SCHEMA.md`, `README.md` | Metadata and notices |

The asset names are the release paths with `/` replaced by `-` (`venues/US/part-0001.geojsonl.gz` becomes
`venues-US-part-0001.geojsonl.gz`). Large countries are split into numbered parts of at most 90 MiB.

Features are ordered by id, so consecutive releases can be compared line by line after decompression. Inactive
venues (removed from OpenStreetMap, merged into another venue, or deactivated by ROVA) are included with
`status` = `inactive` and an `inactive_reason`.

Verify downloads: `sha256sum -c SHA256SUMS --ignore-missing` in the download directory (`SHA256SUMS` is an asset
of every release); the same checksums are in `manifest.json`.

## Update cadence

{UPDATE_CADENCE} The release in public use is always the latest one; older releases stay available.

## How to cite

> ROVA OpenData, release <YYYY-MM-DD>, <{repo_url}>. Contains information from OpenStreetMap,
> © OpenStreetMap contributors, available under the Open Database License (ODbL) 1.0.

## What is not included, and why

The ROVA app combines this database with other, independent datasets. They are not part of this database and are
not published:

* crowd levels, crowd predictions and visit-time data (ROVA contributors and third-party providers such as
  BestTime);
* user data (accounts, saved places, footprints, photos, reports, votes);
* ROVA's own editorial curation (Hidden Gems selection) and product settings (geofence radii, crowd-contribution
  eligibility);
* photos (Wikimedia Commons, each under its own licence) and descriptions (Wikidata);
* ROVA's software, import rules and scoring.

None of these contain OpenStreetMap data; they reference venues only by the ROVA id. ROVA's understanding,
based on the OpenStreetMap Foundation's Collective Database Guideline, is that they are independent databases
(together with this one, a collective database), so ODbL share-alike does not extend to them. Software is not
covered by the ODbL (section 2.3a).

## No warranty

The data is provided as is, without warranty of any kind (ODbL section 7). Boundaries are mapped data, not
verified entrances, operating perimeters or safety information. Opening hours are as mapped in OpenStreetMap and
may be out of date.

Corrections are best made directly in OpenStreetMap (<https://www.openstreetmap.org>); they reach this database
with the next refresh.
"""


def _fields_table(rows: list[tuple[str, str, str]]) -> str:
    out = ["| Field | Type | Description |", "|---|---|---|"]
    out += [f"| `{n}` | {t} | {d} |" for n, t, d in rows]
    return "\n".join(out)


def schema_md() -> str:
    return f"""# Schema (version {SCHEMA_VERSION})

Files are GeoJSON Lines (newline-delimited GeoJSON): one
[RFC 7946](https://datatracker.ietf.org/doc/html/rfc7946) GeoJSON `Feature` per line, UTF-8, `\\n` line ends,
gzip-compressed. Coordinates are WGS84 longitude, latitude with 7 decimals. Timestamps are UTC, ISO 8601
(`2026-12-25T10:39:00Z`). Missing values are `null` (arrays and objects are empty instead). Lines are ordered by
`id`. Schema versions: a minor version adds properties, a major version changes or removes them.

## Venues (`venues/<CC>...geojsonl.gz`)

{_fields_table(VENUE_FIELDS)}

## Places (`places/<CC>...geojsonl.gz`)

{_fields_table(PLACE_FIELDS)}

## How the OpenStreetMap data was transformed

The method of making the derived data (ODbL 4.6 b) in short; every step uses OpenStreetMap data only, except
where Wikidata is named.

* Venues are OSM objects selected and categorised by tag rules (tourism, historic, natural, leisure, amenity and
  related keys) with notability requirements; objects without a name, private or military objects are skipped.
* Duplicates are merged: a named point inside the venue's own polygon, and nearby objects with the same name and
  category. The merged objects are listed in `osm_refs` with role `merged`.
* `associated` boundaries link a point venue to the building or site polygon that contains it, when the name or
  the building type matches. Invalid polygons are repaired where possible (flag `repaired`); polygons above a
  per-category size limit are not stored (flag `oversized`).
* `admin_region`, `locality` and `place_id` come from the OSM administrative boundary that contains the
  representative point; `timezone` from the timezone-boundary-builder polygon that contains it.
* A venue that matches an existing Wikidata destination (by the OSM `wikidata` tag or by name within 300 m and a
  compatible category) is merged into it (`record_source` = `wikidata`).
* `opening_hours` is the OSM value parsed by a strict subset parser (`Mo-Su 09:00-17:30`, `24/7`, day ranges,
  several intervals, `off`); other values stay `null`.
"""


def write_docs(out_dir: Path, odbl_text: str, repo_url: str = REPO_URL_PLACEHOLDER) -> dict[str, str]:
    """Write LICENSE, ATTRIBUTION.md, README.md and SCHEMA.md; return {name: sha256}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    docs = {
        "LICENSE": license_file_text(odbl_text),
        "ATTRIBUTION.md": attribution_md(),
        "README.md": readme_md(repo_url),
        "SCHEMA.md": schema_md(),
    }
    for name, body in docs.items():
        (out_dir / name).write_text(body, encoding="utf-8")
    return {name: hashlib.sha256(body.encode()).hexdigest() for name, body in docs.items()}


# --- Export ----------------------------------------------------------------------------------------------------


@dataclass
class ExportOptions:
    out_dir: str
    countries: list[str] | None = None
    max_part_bytes: int = DEFAULT_MAX_PART_BYTES
    batch: int = DEFAULT_BATCH
    repo_url: str = REPO_URL_PLACEHOLDER


def _prepare_out_dir(out_dir: str) -> Path:
    out = Path(out_dir).resolve()
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} is not empty; export each release into a new directory")
    out.mkdir(parents=True, exist_ok=True)
    return out


def _write_manifest(out_dir: Path, manifest: dict[str, Any]) -> None:
    """manifest.json, then SHA256SUMS (`sha256sum -c` format, release asset names) covering every file."""
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=False) + "\n", encoding="utf-8"
    )
    sums = [(f["sha256"], f["asset_name"]) for f in manifest["files"]]
    sums += [(d["sha256"], d["path"]) for d in manifest["documents"]]
    sums.append((sha256_file(out_dir / "manifest.json"), "manifest.json"))
    (out_dir / "SHA256SUMS").write_text("".join(f"{h}  {n}\n" for h, n in sorted(sums, key=lambda x: x[1])))


async def _engine(engine: AsyncEngine | None) -> tuple[AsyncEngine, bool]:
    if engine is not None:
        return engine, False
    return (
        create_async_engine(
            get_settings().database_url,
            pool_size=1,
            max_overflow=0,
            connect_args={"server_settings": {"application_name": "rova-open-data-export"}},
        ),
        True,
    )


async def _countries(conn: AsyncConnection, wanted: list[str] | None) -> list[str]:
    have = [r[0] for r in (await conn.execute(text(COUNTRIES_SQL), _SOURCE_PARAMS)).all()]
    return [c for c in have if wanted is None or c in wanted]


VENUE_STATUS_COL = 23  # index of d.status in VENUES_SQL


async def _stream(
    conn: AsyncConnection, sql: str, params: dict[str, Any], batch: int, writer: PartWriter, kind: str
) -> dict[str, int]:
    """Server-side cursor (asyncpg) read in batches of `batch` rows; each row is encoded and written at once."""
    encode = venue_feature if kind == "venues" else place_feature
    counts = {"features": 0, "active": 0, "inactive": 0}
    result = await conn.stream(text(sql).execution_options(yield_per=batch), params)
    async for rows in result.partitions(batch):
        for r in rows:
            writer.write(encode(r))
            counts["features"] += 1
            if kind == "venues":
                counts["active" if r[VENUE_STATUS_COL] == "active" else "inactive"] += 1
    return counts


def _registry_url(extract: str) -> str | None:
    from app.domains.discovery.venues.config import registry

    ex = registry().extracts.get(extract)
    return ex.url if ex else None


async def _sources(conn: AsyncConnection, countries: list[str]) -> dict[str, Any]:
    runs = []
    for ex, region, ccs, url, seq, ts, finished in (await conn.execute(text(RUNS_SQL))).all():
        if not set(ccs or []) & set(countries):
            continue
        runs.append(
            {
                "extract": ex,
                "region": region,
                "countries": sorted(ccs or []),
                # Local file paths (imports from --pbf) are not published; such runs read a local copy of the
                # registry's Geofabrik extract, whose public URL is given instead.
                "url": url if url and url.startswith("https://") else _registry_url(ex),
                "url_source": "run" if url and url.startswith("https://") else "registry (local copy imported)",
                "replication_sequence": seq,
                "replication_timestamp": _ts(ts),
                "imported_at": _ts(finished),
            }
        )
    releases = [r[0] for r in (await conn.execute(text(TZ_RELEASES_SQL))).all()]
    return {
        "openstreetmap_extracts": runs,
        "timezone_boundary_builder": [
            {"release": r, "url": TZ_RELEASE_URL.format(r=r), "license": "ODbL 1.0"} for r in releases
        ],
    }


async def export(
    opts: ExportOptions,
    odbl_text: str,
    engine: AsyncEngine | None = None,
    progress: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Write one complete release into `opts.out_dir` (which must be empty or absent) and return the manifest.
    `manifest.json` is written last: a directory without it is an incomplete export and must not be published."""
    out = _prepare_out_dir(opts.out_dir)
    t0 = time.monotonic()
    engine, own = await _engine(engine)
    files: list[FileEntry] = []
    totals = {"venues": 0, "venues_active": 0, "venues_inactive": 0, "places": 0}
    try:
        async with engine.connect() as c:
            conn = await c.execution_options(isolation_level="REPEATABLE READ", postgresql_readonly=True)
            async with conn.begin():
                countries = await _countries(conn, opts.countries)
                for cc in countries:
                    params = {**_SOURCE_PARAMS, "cc": cc}
                    for kind, sql in (("venues", VENUES_SQL), ("places", PLACES_SQL)):
                        w = PartWriter(out, kind, cc, opts.max_part_bytes)
                        n = await _stream(conn, sql, params, opts.batch, w, kind)
                        written = w.finish() if n["features"] else []
                        files += written
                        if kind == "venues":
                            totals["venues"] += n["features"]
                            totals["venues_active"] += n["active"]
                            totals["venues_inactive"] += n["inactive"]
                        else:
                            totals["places"] += n["features"]
                        size = sum(f.bytes for f in written)
                        progress(
                            f"{kind} {cc}: {n['features']:,} features, {len(written)} file(s), {size / MIB:.1f} MiB"
                        )
                sources = await _sources(conn, countries)
    finally:
        if own:
            await engine.dispose()
    docs = write_docs(out, odbl_text, opts.repo_url)
    manifest = {
        "dataset": DATASET_NAME,
        "export_format_version": EXPORT_FORMAT_VERSION,
        "schema_version": SCHEMA_VERSION,
        "exported_at": _ts(datetime.now(UTC)),
        "license": {
            "name": ODBL_NAME,
            "url": ODBL_URL,
            "contents_license": {"name": "Database Contents License (DbCL) 1.0", "url": DBCL_URL},
        },
        "attribution": "© OpenStreetMap contributors",
        "attribution_url": OSM_COPYRIGHT_URL,
        "repository": opts.repo_url,
        "countries": sorted({f.country for f in files}),
        "totals": totals,
        "sources": sources,
        "files": [
            {
                "path": f.path,
                "asset_name": f.asset_name,
                "kind": f.kind,
                "country": f.country,
                "part": f.part,
                "parts": f.parts,
                "features": f.features,
                "bytes": f.bytes,
                "sha256": f.sha256,
            }
            for f in sorted(files, key=lambda f: f.path)
        ],
        "documents": [{"path": name, "sha256": digest} for name, digest in sorted(docs.items())],
    }
    _write_manifest(out, manifest)
    progress(f"export complete: {totals} in {time.monotonic() - t0:.0f}s -> {out}")
    return manifest


async def estimate(
    countries: list[str] | None = None,
    max_part_bytes: int = DEFAULT_MAX_PART_BYTES,
    engine: AsyncEngine | None = None,
) -> dict[str, Any]:
    """Dry run: feature counts and estimated compressed sizes per country (rough model; nothing is written)."""
    engine, own = await _engine(engine)
    try:
        async with engine.connect() as conn:
            venues = (await conn.execute(text(ESTIMATE_VENUES_SQL))).all()
            places = (await conn.execute(text(ESTIMATE_PLACES_SQL), _SOURCE_PARAMS)).all()
    finally:
        if own:
            await engine.dispose()

    def est(features: int, points: int) -> int:
        return int((features * EST_PROPERTIES_BYTES + points * EST_COORD_BYTES) * EST_GZIP_RATIO)

    out: dict[str, Any] = {}
    for cc, n, active, points in venues:
        if countries is None or cc in countries:
            b = est(int(n), int(points))
            out.setdefault(cc, {})["venues"] = {
                "features": int(n),
                "active": int(active),
                "inactive": int(n) - int(active),
                "coordinates": int(points),
                "estimated_bytes": b,
                "estimated_parts": max(1, math.ceil(b / max_part_bytes)),
            }
    for cc, n, points in places:
        if countries is None or cc in countries:
            b = est(int(n), int(points))
            out.setdefault(cc, {})["places"] = {
                "features": int(n),
                "coordinates": int(points),
                "estimated_bytes": b,
                "estimated_parts": max(1, math.ceil(b / max_part_bytes)),
            }
    total = sum(
        v.get("venues", {}).get("estimated_bytes", 0) + v.get("places", {}).get("estimated_bytes", 0)
        for v in out.values()
    )
    return {"countries": out, "estimated_total_bytes": total, "max_part_bytes": max_part_bytes}
