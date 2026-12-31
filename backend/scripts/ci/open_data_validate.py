"""Independent validator for a ROVA-OpenData release directory (BLOCKERS B-31).

    uv run python scripts/ci/open_data_validate.py <export-dir>
    uv run python scripts/ci/open_data_validate.py <export-dir> --database-url "$ROVA_DATABASE_URL" \
        --json-out validation.json

Reads only the export directory, plus (with --database-url) read-only counts and identifiers from PostgreSQL. It
does not import the export code (app/domains/discovery/venues/open_data.py): the rules below are written from
RFC 7946, the shipped SCHEMA.md and docs/backend/venues/OSM_LICENSING.md, so a bug in the exporter cannot hide
itself here.

Checks:
* every line of every data file is one GeoJSON Feature (`type`, `id`, `geometry`, `properties` and nothing
  else); geometry is Point, Polygon or MultiPolygon with finite WGS84 coordinates in range; linear rings have at
  least 4 positions and are closed; exterior rings are counter-clockwise and holes clockwise (RFC 7946 3.1.6);
* properties are exactly the fields of SCHEMA.md, in that order, including the required ones pinned here; no
  forbidden key (ROVA product, crowd, user, BestTime or processing fields) at any nesting level; per-row value
  rules (status / inactive_reason, osm_url, boundary_type vs. geometry, country of the file, id order);
* no test or simulated data (names starting with `TEST`; with --database-url: no id from a simulated source);
* manifest.json: per-file path, asset name, part numbering, bytes, sha256 and feature counts match the files;
  totals, countries and document hashes match; no unlisted files; SHA256SUMS covers and matches every file;
* gzip integrity and mtime 0; file size limits (part cap, GitHub 100 MiB git limit, 2 GiB release asset limit);
* LICENSE ends with the official ODbL 1.0 text (pinned SHA-256); ATTRIBUTION.md and README.md contain
  "© OpenStreetMap contributors" and https://www.openstreetmap.org/copyright;
* private-data separation: no e-mail address or id of a user (with --database-url), no internal host names,
  local paths or database URLs anywhere in the export (data, manifest, documents);
* with --database-url: per-country feature counts equal the database rows that the export is defined to contain
  (destinations with OSM identity, active and inactive, from non-simulated sources; places of the osm-boundaries
  source), and every venue `place_id` refers to an exported place.

Exit code 0 when every check passes, 1 otherwise (the JSON report lists each failed check with samples).
"""

from __future__ import annotations

import argparse
import asyncio
import gzip
import hashlib
import io
import json
import math
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

# SHA-256 of https://opendatacommons.org/licenses/odbl/odbl-10.txt (official ODbL 1.0 plain text, 2026-12-25).
ODBL_TXT_SHA256 = "607680718977f6f6c9607972afd98f208573f19251315ed1362a8589b51beaf5"
LICENSE_SEPARATOR = "\n" + "-" * 100 + "\n\n"
OSM_ATTRIBUTION = "© OpenStreetMap contributors"
OSM_COPYRIGHT_URL = "https://www.openstreetmap.org/copyright"
MIB = 1024 * 1024
GIT_HARD_LIMIT = 100 * MIB
RELEASE_ASSET_LIMIT = 2 * 1024 * MIB
DOCUMENTS = ("ATTRIBUTION.md", "LICENSE", "README.md", "SCHEMA.md")

# Minimum fields a consumer relies on; SCHEMA.md must list them and every feature must carry them.
REQUIRED = {
    "venues": [
        "rova_id",
        "osm_type",
        "osm_id",
        "osm_url",
        "osm_refs",
        "name",
        "category",
        "country_code",
        "rep_point",
        "boundary_type",
        "status",
        "inactive_reason",
        "record_source",
        "record_source_ref",
    ],
    "places": ["rova_id", "kind", "name", "country_code", "rep_point", "osm_ref", "osm_url"],
}
# Keys that must never appear (exact names), and fragments that no key may contain (OSM_LICENSING.md section 3).
FORBIDDEN_KEYS = {
    "is_hidden_gem",
    "geofence_radius_m",
    "content_hash",
    "last_import_run_id",
    "crowd_contribution_eligible",
    "description",
    "description_source_id",
    "photos",
    "primary_photo",
    "hours_source_id",
    "hours_verified_at",
    "source_id",
}
FORBIDDEN_KEY_FRAGMENTS = ("crowd", "user", "wishlist", "footprint", "besttime", "best_time", "photo", "hidden_gem")
# Text that must not appear anywhere in the export: internal hosts, local paths, connection strings, secrets.
INTERNAL_PATTERNS = {
    "local_path": re.compile(r"(?<![\w.])/(?:projects|home|root|tmp|srv|opt|var/lib)/[\w.-]"),
    "file_url": re.compile(r"\bfile://", re.I),
    "localhost": re.compile(r"\blocalhost\b|(?<![\w.])(?:127\.0\.0\.1|0\.0\.0\.0)(?![\w.])", re.I),
    "db_url": re.compile(r"\bpostgres(?:ql)?(?:\+\w+)?://", re.I),
    "internal_host": re.compile(r"\b[\w-]+\.(?:internal|local|lan|corp)\b(?![\w-])", re.I),
    "rova_internal": re.compile(r"rova_test|rova_restore|osm-work|\.runtime/|ROVA_[A-Z_]{4,}"),
}
# BestTime (crowd/visit-time provider) must not appear in data or the manifest. README.md names it on purpose in
# "What is not included", so prose documents are exempt from this one pattern.
BESTTIME_RE = re.compile(r"best[\s_-]?time", re.I)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
DATA_PATH_RE = re.compile(r"^(venues|places)/([A-Z]{2})(?:\.geojsonl\.gz|/part-(\d{4})\.geojsonl\.gz)$")
SAMPLES = 5


# --- SCHEMA.md ---------------------------------------------------------------------------------------------------


def schema_fields(schema_md: str) -> dict[str, list[str]]:
    """Field names of the `## Venues` and `## Places` tables, minus the Feature-level `id` and `geometry`."""
    out: dict[str, list[str]] = {}
    section = None
    for line in schema_md.splitlines():
        if line.startswith("## "):
            title = line[3:].strip().lower()
            section = "venues" if title.startswith("venues") else "places" if title.startswith("places") else None
            continue
        m = re.match(r"^\| `([a-z_0-9]+)` \|", line)
        if section and m and m.group(1) not in ("id", "geometry"):
            out.setdefault(section, []).append(m.group(1))
    return out


# --- Per-file worker -------------------------------------------------------------------------------------------


class Report:
    def __init__(self) -> None:
        self.errors: Counter[str] = Counter()
        self.samples: dict[str, list[str]] = {}

    def fail(self, check: str, sample: str) -> None:
        self.errors[check] += 1
        lst = self.samples.setdefault(check, [])
        if len(lst) < SAMPLES:
            lst.append(sample[:300])


def _signed_area(ring: list[list[float]]) -> float:
    s = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:], strict=False):
        s += x1 * y2 - x2 * y1
    return s / 2


def _check_position(p: Any) -> bool:
    return (
        isinstance(p, list)
        and len(p) == 2
        and all(isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v) for v in p)
        and -180 <= p[0] <= 180
        and -90 <= p[1] <= 90
    )


def _check_polygon(poly: Any, fid: str, rep: Report, stats: Counter[str]) -> None:
    if not isinstance(poly, list) or not poly:
        rep.fail("polygon_structure", fid)
        return
    for i, ring in enumerate(poly):
        stats["rings"] += 1
        stats["positions"] += len(ring) if isinstance(ring, list) else 0
        if not isinstance(ring, list) or len(ring) < 4:
            rep.fail("ring_too_short", fid)
            continue
        if not all(_check_position(p) for p in ring):
            rep.fail("coordinate_out_of_range", fid)
            continue
        if ring[0] != ring[-1]:
            rep.fail("ring_not_closed", fid)
            continue
        if any(abs(b[0] - a[0]) > 180 for a, b in zip(ring, ring[1:], strict=False)):
            stats["antimeridian_rings"] += 1  # orientation in lon/lat is undefined; reported, not judged
            continue
        area = _signed_area(ring)
        if area == 0:
            rep.fail("ring_zero_area", fid)
        elif i == 0 and area < 0:
            rep.fail("exterior_ring_clockwise", fid)
        elif i > 0:
            stats["holes"] += 1
            if area > 0:
                rep.fail("hole_counter_clockwise", fid)


def _check_geometry(g: Any, fid: str, rep: Report, stats: Counter[str]) -> str | None:
    if not isinstance(g, dict) or set(g) != {"type", "coordinates"}:
        rep.fail("geometry_structure", fid)
        return None
    t = g["type"]
    stats[f"geometry_{t}"] += 1
    if t == "Point":
        if not _check_position(g["coordinates"]):
            rep.fail("coordinate_out_of_range", fid)
    elif t == "Polygon":
        _check_polygon(g["coordinates"], fid, rep, stats)
    elif t == "MultiPolygon":
        if not isinstance(g["coordinates"], list) or not g["coordinates"]:
            rep.fail("polygon_structure", fid)
        else:
            for poly in g["coordinates"]:
                _check_polygon(poly, fid, rep, stats)
    else:
        rep.fail("geometry_type_not_allowed", f"{fid} {t}")
    return t


def _walk_keys(v: Any, path: str = "") -> list[str]:
    out = []
    if isinstance(v, dict):
        for k, sub in v.items():
            out.append(f"{path}{k}")
            out += _walk_keys(sub, f"{path}{k}.")
    elif isinstance(v, list):
        for sub in v:
            out += _walk_keys(sub, path)
    return out


def _forbidden(key_path: str) -> bool:
    key = key_path.rsplit(".", 1)[-1].lower()
    if key_path.startswith("properties.localized_names."):
        return False  # language codes (name:<lang>), values checked as text
    return key in FORBIDDEN_KEYS or any(f in key for f in FORBIDDEN_KEY_FRAGMENTS)


def _check_venue(p: dict[str, Any], fid: str, gtype: str | None, rep: Report, stats: Counter[str]) -> None:
    stats[f"status_{p.get('status')}"] += 1
    stats[f"boundary_{p.get('boundary_type')}"] += 1
    if p.get("osm_type") not in ("node", "way", "relation") or not isinstance(p.get("osm_id"), int) or p["osm_id"] <= 0:
        rep.fail("venue_osm_identity", fid)
    elif p.get("osm_url") != f"https://www.openstreetmap.org/{p['osm_type']}/{p['osm_id']}":
        rep.fail("venue_osm_url", fid)
    status, reason = p.get("status"), p.get("inactive_reason")
    if status not in ("active", "inactive"):
        rep.fail("venue_status", fid)
    if status == "active" and reason is not None:
        rep.fail("active_with_inactive_reason", fid)
    if reason not in (None, "source_removed", "merged"):
        rep.fail("venue_inactive_reason_value", f"{fid} {reason}")
    if p.get("record_source") not in ("openstreetmap", "wikidata"):
        rep.fail("venue_record_source", f"{fid} {p.get('record_source')}")
    btype = p.get("boundary_type")
    if btype not in ("mapped", "associated", "none"):
        rep.fail("venue_boundary_type", fid)
    elif (btype == "none") != (gtype == "Point"):
        rep.fail("boundary_type_geometry_mismatch", f"{fid} {btype} {gtype}")
    if btype == "none" and p.get("boundary_confidence") is not None:
        rep.fail("point_with_boundary_confidence", fid)
    refs = p.get("osm_refs")
    if not isinstance(refs, list) or any(
        not isinstance(r, dict)
        or set(r) != {"type", "id", "role"}
        or r["role"] not in ("primary", "merged")
        or r["type"] not in ("node", "way", "relation")
        or not isinstance(r["id"], int)
        or r["id"] <= 0
        for r in refs
    ):
        rep.fail("venue_osm_refs", fid)
    elif status == "active" and not any(r["role"] == "primary" for r in refs):
        rep.fail("active_without_primary_ref", fid)
    if not isinstance(p.get("alt_names"), list) or not isinstance(p.get("localized_names"), dict):
        rep.fail("venue_name_types", fid)
    pid = p.get("place_id")
    if pid is not None and not UUID_RE.fullmatch(pid):
        rep.fail("venue_place_id_format", fid)


def _check_place(p: dict[str, Any], fid: str, rep: Report, stats: Counter[str]) -> None:
    stats[f"kind_{p.get('kind')}"] += 1
    ref = p.get("osm_ref")
    if not isinstance(ref, str) or not re.fullmatch(r"(relation|way|node)/[1-9]\d*", ref):
        rep.fail("place_osm_ref", fid)
    elif p.get("osm_url") != f"https://www.openstreetmap.org/{ref}":
        rep.fail("place_osm_url", fid)


def validate_file(task: dict[str, Any]) -> dict[str, Any]:
    """Validate one data file. Returns counts, stats, errors and the id sets needed for cross-file checks."""
    path, kind, country = Path(task["file"]), task["kind"], task["country"]
    fields: list[str] = task["fields"]
    private_ids: set[str] = set(task["private_ids"])
    private_emails: set[str] = set(task["private_emails"])
    simulated_ids: set[str] = set(task["simulated_ids"])
    rep, stats = Report(), Counter()
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    gzip_mtime = int.from_bytes(raw[4:8], "little") if raw[:2] == b"\x1f\x8b" else None
    ids: list[str] = []
    place_refs: set[str] = set()
    emails: Counter[str] = Counter()
    internal: Counter[str] = Counter()
    internal_samples: dict[str, list[str]] = {}
    prev = ""
    n = 0
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
            for lineno, line in enumerate(gz, start=1):
                n += 1
                loc = f"{path.name}:{lineno}"
                if not line.endswith(b"\n"):
                    rep.fail("line_without_newline", loc)
                text = line.decode("utf-8")
                try:
                    feat = json.loads(text)
                except json.JSONDecodeError:
                    rep.fail("invalid_json", loc)
                    continue
                if not isinstance(feat, dict) or set(feat) != {"type", "id", "geometry", "properties"}:
                    rep.fail("feature_keys", loc)
                    continue
                fid = feat["id"]
                if feat["type"] != "Feature":
                    rep.fail("feature_type", loc)
                if not isinstance(fid, str) or not UUID_RE.fullmatch(fid):
                    rep.fail("feature_id_format", loc)
                    continue
                if fid <= prev:
                    rep.fail("ids_not_strictly_increasing", fid)
                prev = fid
                ids.append(fid)
                p = feat["properties"]
                if not isinstance(p, dict):
                    rep.fail("properties_not_object", fid)
                    continue
                keys = list(p)
                if keys != fields:
                    if set(keys) != set(fields):
                        extra, missing = sorted(set(keys) - set(fields)), sorted(set(fields) - set(keys))
                        rep.fail("properties_differ_from_schema", f"{fid} extra={extra} missing={missing}")
                    else:
                        rep.fail("properties_order_differs_from_schema", fid)
                for kp in _walk_keys(feat):
                    if _forbidden(kp):
                        rep.fail("forbidden_key", f"{fid} {kp}")
                if p.get("rova_id") != fid:
                    rep.fail("rova_id_differs_from_feature_id", fid)
                if p.get("country_code") != country:
                    rep.fail("country_differs_from_file", f"{fid} {p.get('country_code')}")
                if not _check_position(p.get("rep_point")):
                    rep.fail("rep_point_out_of_range", fid)
                name = p.get("name")
                if not isinstance(name, str) or not name.strip():
                    rep.fail("missing_name", fid)
                elif name.startswith("TEST"):
                    rep.fail("test_data_name", f"{fid} {name}")
                if fid in simulated_ids:
                    rep.fail("simulated_source_row", fid)
                gtype = _check_geometry(feat["geometry"], fid, rep, stats)
                if kind == "venues":
                    _check_venue(p, fid, gtype, rep, stats)
                    if p.get("place_id"):
                        place_refs.add(p["place_id"])
                else:
                    _check_place(p, fid, rep, stats)
                # Text scans over the whole line (values included).
                for m in EMAIL_RE.findall(text):
                    emails[m.lower()] += 1
                    if m.lower() in private_emails:
                        rep.fail("user_email", f"{fid} {m}")
                if private_ids:
                    for u in UUID_RE.findall(text):
                        if u in private_ids:
                            rep.fail("user_id", f"{fid} {u}")
                if BESTTIME_RE.search(text):
                    rep.fail("besttime_in_data", fid)
                for label, rx in INTERNAL_PATTERNS.items():
                    hit = rx.search(text)
                    if hit:
                        internal[label] += 1
                        lst = internal_samples.setdefault(label, [])
                        if len(lst) < SAMPLES:
                            lst.append(f"{fid} …{text[max(0, hit.start() - 60) : hit.end() + 60]}…")
    except (OSError, EOFError, UnicodeDecodeError) as exc:
        rep.fail("gzip_or_utf8_error", f"{path.name}: {exc}")
    return {
        "path": task["path"],
        "kind": kind,
        "country": country,
        "bytes": len(raw),
        "sha256": sha,
        "gzip_mtime": gzip_mtime,
        "features": n,
        "first_id": ids[0] if ids else None,
        "last_id": ids[-1] if ids else None,
        "ids": ids if kind == "places" else [],
        "place_refs": sorted(place_refs),
        "stats": dict(stats),
        "errors": dict(rep.errors),
        "samples": rep.samples,
        "emails": dict(emails.most_common(20)),
        "email_lines": sum(emails.values()),
        "internal": dict(internal),
        "internal_samples": internal_samples,
    }


# --- Database (read-only) --------------------------------------------------------------------------------------

DB_VENUES = """
SELECT d.country_code, count(*), count(*) FILTER (WHERE d.status = 'active'),
  count(*) FILTER (WHERE d.status <> 'active')
FROM destinations d JOIN data_sources s ON s.id = d.source_id
WHERE d.osm_type IS NOT NULL AND NOT s.is_simulated GROUP BY 1 ORDER BY 1"""
# Places: rows of the osm-boundaries source that are OSM relations. Synthetic stand-ins with negative ids (copies
# of states used as a missing national area by older imports) are not OSM objects and are counted separately.
DB_PLACES = """
SELECT p.country_code, count(*) FILTER (WHERE p.source_ref ~ '^relation/[1-9][0-9]*$'),
  count(*) FILTER (WHERE p.source_ref !~ '^relation/[1-9][0-9]*$')
FROM places p JOIN data_sources s ON s.id = p.source_id
WHERE s.key = 'osm-boundaries' AND NOT s.is_simulated GROUP BY 1 ORDER BY 1"""
DB_SIMULATED = """
SELECT d.id::text FROM destinations d JOIN data_sources s ON s.id = d.source_id WHERE s.is_simulated
UNION ALL SELECT p.id::text FROM places p JOIN data_sources s ON s.id = p.source_id WHERE s.is_simulated"""
DB_TEST_NAMES = "SELECT count(*) FROM destinations WHERE name LIKE 'TEST%'"
DB_PRIVATE = {
    "ids": ["SELECT id::text FROM users"],
    "emails": [
        "SELECT lower(email) FROM auth_identities WHERE email IS NOT NULL",
        "SELECT lower(contact_email) FROM creator_applications WHERE contact_email IS NOT NULL",
        "SELECT lower(contact_email) FROM support_requests WHERE contact_email IS NOT NULL",
    ],
}


async def read_database(url: str) -> dict[str, Any]:
    import asyncpg

    conn = await asyncpg.connect(url.replace("postgresql+asyncpg://", "postgresql://"))
    try:
        async with conn.transaction(isolation="repeatable_read", readonly=True):
            venues = {r[0]: {"features": r[1], "active": r[2], "inactive": r[3]} for r in await conn.fetch(DB_VENUES)}
            place_rows = await conn.fetch(DB_PLACES)
            places = {r[0]: r[1] for r in place_rows}
            synthetic_places = {r[0]: r[2] for r in place_rows if r[2]}
            simulated = [r[0] for r in await conn.fetch(DB_SIMULATED)]
            test_names = await conn.fetchval(DB_TEST_NAMES)
            private: dict[str, list[str]] = {"ids": [], "emails": []}
            for k, sqls in DB_PRIVATE.items():
                for sql in sqls:
                    private[k] += [r[0] for r in await conn.fetch(sql)]
    finally:
        await conn.close()
    return {
        "venues": venues,
        "places": places,
        "synthetic_places_not_exported": synthetic_places,
        "simulated_ids": simulated,
        "test_name_rows": test_names,
        "private_ids": private["ids"],
        "private_emails": private["emails"],
    }


# --- Release-level checks --------------------------------------------------------------------------------------


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(MIB):
            h.update(chunk)
    return h.hexdigest()


def validate(root: Path, db: dict[str, Any] | None, max_part_bytes: int, workers: int) -> dict[str, Any]:
    rep = Report()
    checks: dict[str, Any] = {}
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    schema_md = (root / "SCHEMA.md").read_text(encoding="utf-8")
    fields = schema_fields(schema_md)
    for kind, req in REQUIRED.items():
        missing = [f for f in req if f not in fields.get(kind, [])]
        if missing:
            rep.fail("schema_missing_required_fields", f"{kind}: {missing}")
        for name in fields.get(kind, []):
            if _forbidden(name):
                rep.fail("schema_lists_forbidden_field", f"{kind}.{name}")
    checks["schema_fields"] = fields

    # Files on disk vs. manifest
    on_disk = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    data_on_disk = {p for p in on_disk if p.startswith(("venues/", "places/"))}
    listed = {f["path"]: f for f in manifest["files"]}
    for p in sorted(data_on_disk - set(listed)):
        rep.fail("data_file_not_in_manifest", p)
    for p in sorted(set(listed) - data_on_disk):
        rep.fail("manifest_file_missing", p)
    expected_other = {"manifest.json", "SHA256SUMS", *DOCUMENTS}
    for p in sorted(on_disk - data_on_disk - expected_other):
        rep.fail("unexpected_file", p)
    for p in sorted(expected_other - on_disk):
        rep.fail("missing_release_file", p)

    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for f in manifest["files"]:
        m = DATA_PATH_RE.match(f["path"])
        if not m or m.group(1) != f["kind"] or m.group(2) != f["country"]:
            rep.fail("manifest_path_format", f["path"])
            continue
        if f["asset_name"] != f["path"].replace("/", "-"):
            rep.fail("manifest_asset_name", f["path"])
        single = m.group(3) is None
        if single != (f["parts"] == 1) or (not single and int(m.group(3)) != f["part"]):
            rep.fail("manifest_part_numbering", f["path"])
        groups.setdefault((f["kind"], f["country"]), []).append(f)
    for (kind, cc), fs in groups.items():
        if sorted(f["part"] for f in fs) != list(range(1, len(fs) + 1)) or any(f["parts"] != len(fs) for f in fs):
            rep.fail("manifest_part_set", f"{kind}/{cc}")

    # Per-file validation (parallel)
    db = db or {}
    tasks = [
        {
            "file": str(root / f["path"]),
            "path": f["path"],
            "kind": f["kind"],
            "country": f["country"],
            "fields": fields.get(f["kind"], []),
            "private_ids": db.get("private_ids", []),
            "private_emails": db.get("private_emails", []),
            "simulated_ids": db.get("simulated_ids", []),
        }
        for f in sorted(manifest["files"], key=lambda f: -f["bytes"])
        if (root / f["path"]).is_file()
    ]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        results = sorted(pool.map(validate_file, tasks), key=lambda r: r["path"])

    stats: Counter[str] = Counter()
    per_country: dict[str, dict[str, int]] = {}
    place_ids: set[str] = set()
    place_refs: set[str] = set()
    emails: Counter[str] = Counter()
    internal: Counter[str] = Counter()
    internal_samples: dict[str, list[str]] = {}
    files_out = []
    for r in results:
        f = listed[r["path"]]
        for check, count in r["errors"].items():
            rep.errors[check] += count
            rep.samples.setdefault(check, [])
            rep.samples[check] = (rep.samples[check] + r["samples"].get(check, []))[:SAMPLES]
        if r["bytes"] != f["bytes"]:
            rep.fail("manifest_bytes", r["path"])
        if r["sha256"] != f["sha256"]:
            rep.fail("manifest_sha256", r["path"])
        if r["features"] != f["features"]:
            rep.fail("manifest_features", f"{r['path']} manifest={f['features']} file={r['features']}")
        if r["gzip_mtime"] != 0:
            rep.fail("gzip_mtime_not_zero", f"{r['path']} {r['gzip_mtime']}")
        if r["bytes"] > max_part_bytes:
            rep.fail("file_above_part_cap", f"{r['path']} {r['bytes']}")
        if r["bytes"] > GIT_HARD_LIMIT:
            rep.fail("file_above_github_100mib", r["path"])
        if r["bytes"] > RELEASE_ASSET_LIMIT:
            rep.fail("file_above_release_asset_limit", r["path"])
        stats.update(r["stats"])
        c = per_country.setdefault(r["country"], {"venues": 0, "venues_active": 0, "venues_inactive": 0, "places": 0})
        if r["kind"] == "venues":
            c["venues"] += r["features"]
            c["venues_active"] += r["stats"].get("status_active", 0)
            c["venues_inactive"] += r["stats"].get("status_inactive", 0)
        else:
            c["places"] += r["features"]
        place_ids.update(r["ids"])
        place_refs.update(r["place_refs"])
        emails.update(r["emails"])
        internal.update(r["internal"])
        for k, v in r["internal_samples"].items():
            internal_samples[k] = (internal_samples.get(k, []) + v)[:SAMPLES]
        files_out.append({k: r[k] for k in ("path", "bytes", "sha256", "features", "first_id", "last_id")})

    # Order across parts of one country
    by_group: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in results:
        by_group.setdefault((r["kind"], r["country"]), []).append(r)
    for (kind, cc), rs in by_group.items():
        rs.sort(key=lambda r: r["path"])
        for a, b in zip(rs, rs[1:], strict=False):
            if a["last_id"] and b["first_id"] and a["last_id"] >= b["first_id"]:
                rep.fail("ids_not_increasing_across_parts", f"{kind}/{cc}")

    dangling = sorted(place_refs - place_ids)
    for pid in dangling[:SAMPLES]:
        rep.fail("venue_place_id_not_exported", pid)
    if len(dangling) > SAMPLES:
        rep.errors["venue_place_id_not_exported"] += len(dangling) - SAMPLES

    # Manifest totals, countries, documents
    totals = {
        k: sum(c[k] for c in per_country.values()) for k in ("venues", "venues_active", "venues_inactive", "places")
    }
    if manifest.get("totals") != totals:
        rep.fail("manifest_totals", f"manifest={manifest.get('totals')} files={totals}")
    if manifest.get("countries") != sorted(per_country):
        rep.fail("manifest_countries", str(manifest.get("countries")))
    docs = {d["path"]: d["sha256"] for d in manifest.get("documents", [])}
    if set(docs) != set(DOCUMENTS):
        rep.fail("manifest_documents", str(sorted(docs)))
    for name, digest in docs.items():
        if (root / name).is_file() and _sha256(root / name) != digest:
            rep.fail("document_sha256", name)
    if manifest.get("attribution") != OSM_ATTRIBUTION or manifest.get("attribution_url") != OSM_COPYRIGHT_URL:
        rep.fail("manifest_attribution", str(manifest.get("attribution")))

    # SHA256SUMS
    name_to_path = {f["asset_name"]: f["path"] for f in manifest["files"]}
    name_to_path.update({n: n for n in (*DOCUMENTS, "manifest.json")})
    seen = set()
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", line)
        if not m:
            rep.fail("sha256sums_format", line)
            continue
        digest, name = m.groups()
        seen.add(name)
        path = name_to_path.get(name)
        if path is None:
            rep.fail("sha256sums_unknown_name", name)
        elif not (root / path).is_file() or _sha256(root / path) != digest:
            rep.fail("sha256sums_mismatch", name)
    for name in sorted(set(name_to_path) - seen):
        rep.fail("sha256sums_missing_entry", name)

    # Licence and attribution
    lic = (root / "LICENSE").read_text(encoding="utf-8")
    head, sep, body = lic.partition(LICENSE_SEPARATOR)
    odbl_sha = hashlib.sha256(body.encode("utf-8")).hexdigest() if sep else None
    if odbl_sha != ODBL_TXT_SHA256:
        rep.fail("license_text_sha256", str(odbl_sha))
    for name in ("ATTRIBUTION.md", "README.md"):
        t = (root / name).read_text(encoding="utf-8")
        if OSM_ATTRIBUTION not in t or OSM_COPYRIGHT_URL not in t:
            rep.fail("attribution_notice_missing", name)
    if OSM_ATTRIBUTION not in head or OSM_COPYRIGHT_URL not in head:
        rep.fail("attribution_notice_missing", "LICENSE header")

    # Text scans of manifest and documents (data lines are scanned in the workers)
    for name in ("manifest.json", "SHA256SUMS", *DOCUMENTS):
        if name == "LICENSE":
            text = head  # the official licence text itself is pinned by hash
        else:
            text = (root / name).read_text(encoding="utf-8")
        for label, rx in INTERNAL_PATTERNS.items():
            for hit in rx.finditer(text):
                context = text[max(0, hit.start() - 40) : hit.end() + 40]
                rep.fail(f"internal_reference_in_{label}", f"{name}: …{context}…")
        if name in ("manifest.json", "SHA256SUMS") and BESTTIME_RE.search(text):
            rep.fail("besttime_in_manifest", name)
        for m in EMAIL_RE.findall(text):
            rep.fail("email_in_release_document", f"{name}: {m}")
    # Data-line hits: internal host/path patterns are failures; e-mail addresses are reported for review
    # (OpenStreetMap values such as `website` may legitimately contain public contact addresses) and fail only
    # when they belong to a ROVA user (checked in the workers).
    for label, count in internal.items():
        rep.errors[f"internal_reference_in_data_{label}"] += count
        rep.samples[f"internal_reference_in_data_{label}"] = internal_samples.get(label, [])

    # Database comparison
    db_cmp: dict[str, Any] | None = None
    if db:
        db_cmp = {"countries": {}, "test_name_rows_in_db": db["test_name_rows"]}
        db_countries = sorted(set(db["venues"]) | set(db["places"]))
        if db_countries != sorted(per_country):
            rep.fail("db_country_set", f"db={db_countries} export={sorted(per_country)}")
        for cc in db_countries:
            v = db["venues"].get(cc, {"features": 0, "active": 0, "inactive": 0})
            e = per_country.get(cc, {"venues": 0, "venues_active": 0, "venues_inactive": 0, "places": 0})
            row = {
                "db_venues": v["features"],
                "export_venues": e["venues"],
                "db_active": v["active"],
                "export_active": e["venues_active"],
                "db_inactive": v["inactive"],
                "export_inactive": e["venues_inactive"],
                "db_places": db["places"].get(cc, 0),
                "export_places": e["places"],
            }
            row["match"] = (
                row["db_venues"] == row["export_venues"]
                and row["db_active"] == row["export_active"]
                and row["db_inactive"] == row["export_inactive"]
                and row["db_places"] == row["export_places"]
            )
            if not row["match"]:
                rep.fail("db_count_mismatch", f"{cc} {row}")
            db_cmp["countries"][cc] = row
        db_cmp["synthetic_places_not_exported"] = db["synthetic_places_not_exported"]
        db_cmp["simulated_ids_in_db"] = len(db["simulated_ids"])
        db_cmp["user_ids_checked"] = len(db["private_ids"])
        db_cmp["user_emails_checked"] = len(db["private_emails"])

    checks.update(
        {
            "files": files_out,
            "per_country": per_country,
            "totals": totals,
            "geometry_stats": dict(sorted(stats.items())),
            "license_odbl_text_sha256": odbl_sha,
            "venue_place_refs": len(place_refs),
            "dangling_place_refs": len(dangling),
            "emails_in_data": {"lines_with_email": sum(emails.values()), "top": dict(emails.most_common(10))},
            "database": db_cmp,
        }
    )
    return {
        "export_dir": root.name,
        "ok": not rep.errors,
        "failed_checks": dict(rep.errors),
        "failure_samples": rep.samples,
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("export_dir")
    p.add_argument("--database-url", help="compare counts with this database (read-only)")
    p.add_argument("--max-part-mib", type=float, default=90.0, help="part size cap in MiB (default 90)")
    p.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    p.add_argument("--json-out", help="write the full report here")
    a = p.parse_args(argv)
    root = Path(a.export_dir).resolve()
    if not (root / "manifest.json").is_file():
        print(f"{root}: no manifest.json (incomplete export)", file=sys.stderr)
        return 1
    db = asyncio.run(read_database(a.database_url)) if a.database_url else None
    report = validate(root, db, int(a.max_part_mib * MIB), a.workers)
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = {k: report[k] for k in ("ok", "failed_checks", "failure_samples")}
    summary["totals"] = report["checks"]["totals"]
    summary["geometry_stats"] = report["checks"]["geometry_stats"]
    summary["database"] = report["checks"]["database"]
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
