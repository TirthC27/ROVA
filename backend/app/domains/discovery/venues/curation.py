"""Editorial destination import (T04, FINDING-3000): the 53-column template into `destinations`, publication records,
photos and duplicate candidates.

* One transaction per file under one advisory lock. Any invalid row rolls the whole file back. A dry run does the
  same writes and always rolls back.
* Blank cells preserve stored data. Only an `operation = clear` row removes values, and only for the cells holding
  `__CLEAR__`.
* Identity is `destination_id`, `destination_osm_refs` or (editorial source, `editorial_source_ref`). Identifiers that
  disagree abort the file. Names are never used to find a record.
* Written values that a catalogue refresh would overwrite are listed in `destinations.editorial_fields`.
* Every apply records pre and post images in `curation_batches`/`curation_changes` (same transaction) and in a
  protected file outside Git. Rollback restores only the columns the batch changed and refuses when one of them was
  changed again since. It never deletes a destination.
* No network access: photo URLs are stored, never fetched, and no provider is called.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import re
import subprocess
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from zoneinfo import available_timezones

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utcnow
from app.core.models import DataSource
from app.domains.discovery import editorial, publication
from app.domains.discovery.ingestion import SOURCES as INGESTION_SOURCES
from app.domains.discovery.publication import PublicationError, PublicationStatus
from app.domains.discovery.venues import hygiene
from app.domains.discovery.venues.classify import name_key
from app.domains.discovery.venues.config import rules
from app.domains.discovery.venues.curation_contract import (
    CURATION_LOCK_KEY,
    EDITORIAL_HOURS_SOURCE,
    EDITORIAL_SOURCE,
    EDITORIAL_SOURCES,
    TEMPLATE_COLUMNS,
    Operation,
)
from app.domains.discovery.venues.geo_validation import is_sensitive

CLEAR = "__CLEAR__"
MAX_BYTES, MAX_ROWS = 5_000_000, 5_000
SAME_POINT_M = 1.0  # the template stores 6 decimals (about 0.1 m)
REGION_TOLERANCE_M = 1_000  # admin boundaries follow the coastline; beaches sit on or just beyond it

IDENTITY = {"import_key", "operation", "destination_id", "osm_type", "osm_id", "editorial_source_key",
            "editorial_source_ref", "expected_catalogue_name"}  # fmt: skip
PHOTO = {c for c in TEMPLATE_COLUMNS if c.startswith("photo_")}
PHOTO_DB = {
    "photo_url": "url", "photo_thumbnail_url": "thumbnail_url", "photo_width": "width", "photo_height": "height",
    "photo_position": "position", "photo_author": "author", "photo_license_name": "license_name",
    "photo_license_url": "license_url", "photo_attribution_text": "attribution_text",
    "photo_source_page_url": "source_page_url",
}  # fmt: skip
PUBLICATION_DB = {
    "launch_wave": "launch_wave", "cluster_code": "launch_area_code", "boundary_class": "boundary_class",
    "hours_evidence_ref": "hours_evidence_ref", "closure_or_season_rule": "closure_rule",
    "geo_checked_by": "geo_checked_by", "geo_checked_at": "geo_checked_at", "content_reviewed_by": "reviewed_by",
    "content_reviewed_at": "reviewed_at", "review_note": "review_note",
}  # fmt: skip
CLEARABLE = {"description", "opening_hours_json", "locality_display", "alt_names_add", "closure_or_season_rule",
             "review_note", "hours_evidence_ref", "boundary_class", "launch_wave", "cluster_code",
             "photo_url"}  # fmt: skip
MAX_LEN = {
    "import_key": 64, "editorial_source_ref": 200, "display_name": 200, "locality_display": 200, "admin_region": 200,
    "description": 2000, "hours_evidence_ref": 500, "photo_url": 1000, "photo_thumbnail_url": 1000,
    "photo_author": 300, "photo_license_name": 100, "photo_license_url": 500, "photo_attribution_text": 600,
    "photo_source_ref": 500, "photo_source_page_url": 1000, "launch_wave": 8, "cluster_code": 48,
    "closure_or_season_rule": 500, "geo_checked_by": 120, "content_reviewed_by": 120, "review_note": 1000,
}  # fmt: skip
URL_COLUMNS = ("photo_url", "photo_thumbnail_url", "photo_license_url", "photo_source_page_url")
COMMONS_SOURCE = "wikimedia-commons"
COMMONS = INGESTION_SOURCES[COMMONS_SOURCE]
# Licences that do not allow commercial reuse or modification (thumbnails and crops), or grant no reuse at all.
UNUSABLE_LICENCE = re.compile(
    r"(?<![a-z])(nc|nd)(?![a-z])|non[- ]?commercial|no[- ]?deriv|all rights reserved|fair use", re.IGNORECASE
)
BESTTIME_STATES = {"not_tested": None, "mapped": "matched", "unmapped": "unmapped", "unsupported": "unsupported"}

# table -> (key column, columns of a pre/post image). Table and column names are code constants, never input.
TABLES: dict[str, tuple[str, tuple[str, ...]]] = {
    "destinations": ("id", (
        "name", "category", "description", "description_source_id", "location", "geofence_radius_m", "opening_hours",
        "hours_source_id", "hours_verified_at", "alt_names", "locality", "admin_region", "timezone",
        "crowd_contribution_eligible", "editorial_fields", "status",
    )),
    "destination_publication": ("destination_id", (
        "destination_id", "status", "launch_area_code", "launch_wave", "source_id", "visitor_suitability",
        "boundary_class", "hours_evidence_ref", "closure_rule", "geo_checked_by", "geo_checked_at", "reviewed_by",
        "reviewed_at", "review_note", "status_changed_by", "published_at", "unpublished_at", "created_at",
    )),
    "destination_photos": ("id", (
        "id", "destination_id", "url", "thumbnail_url", "width", "height", "author", "license_name", "license_url",
        "attribution_text", "source_id", "source_ref", "source_page_url", "position", "created_at",
    )),
    "destination_duplicate_reviews": ("id", (
        "id", "destination_a", "destination_b", "state", "primary_destination_id", "evidence", "reviewed_by",
        "reviewed_at", "note", "created_at",
    )),
    "destination_classifications": ("destination_id", (  # written by processed.py
        "destination_id", "batch_id", "run_id", "rule_version", "content_hash", "processing_status",
        "publication_recommendation", "visitor_suitability", "access_restriction", "residential_class", "confidence",
        "rule_id", "proposed_category", "secondary_flags", "hold_reason",
    )),
}  # fmt: skip
TOUCHES_UPDATED_AT = {"destinations", "destination_publication"}


class CurationError(Exception):
    """The command cannot run (lock held, unknown batch, unprotected recovery directory)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class RowError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass
class Row:
    line: int
    cells: dict[str, str]  # non-blank cells only
    values: dict[str, Any] = field(default_factory=dict)  # parsed values of non-blank, non-clear cells
    clears: set[str] = field(default_factory=set)
    op: Operation | None = None
    errors: list[dict[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    destination_id: uuid.UUID | None = None
    created: bool = False
    changes: dict[tuple[str, str, str], dict[str, Any]] = field(default_factory=dict)

    @property
    def import_key(self) -> str:
        return self.cells.get("import_key", "")

    def error(self, code: str, message: str) -> None:
        self.errors.append({"code": code, "message": message})

    def report(self) -> dict[str, Any]:
        action = "error" if self.errors else "create" if self.created else "change" if self.changes else "unchanged"
        return {
            "line": self.line,
            "import_key": self.import_key,
            "operation": self.cells.get("operation"),
            "destination_id": str(self.destination_id) if self.destination_id else None,
            "action": action,
            "changes": list(self.changes.values()),
            "warnings": self.warnings,
            "errors": self.errors,
        }


# --- Parsing and validation without the database ------------------------------------------------------------------


def _uuid(value: str) -> uuid.UUID:
    return uuid.UUID(value.strip())


def _int(value: str, lo: int, hi: int) -> int:
    if not re.fullmatch(r"-?\d+", value) or not lo <= int(value) <= hi:
        raise ValueError(f"an integer from {lo} to {hi}")
    return int(value)


def _number(value: str) -> float:
    n = float(value)
    if not math.isfinite(n):
        raise ValueError("a finite number")
    return n


@cache
def _timezones() -> frozenset[str]:
    return frozenset(available_timezones())


def _when(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    parsed = parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    if parsed > utcnow():
        raise ValueError("a date that is not in the future")
    return parsed


def _list(value: str) -> list[str]:
    return list(dict.fromkeys(p.strip() for p in re.split(r"[;|]", value) if p.strip()))


def _one_of(*options: str):  # noqa: ANN202
    def parse(value: str) -> str:
        if value not in options:
            raise ValueError("one of " + ", ".join(options))
        return value

    return parse


def _yes_no(value: str) -> bool:
    return _one_of("yes", "no", "true", "false")(value.lower()) in ("yes", "true")


def _hours(value: str) -> list[dict[str, Any]]:
    spec = 'a non-empty JSON list of {"day": 0-6, "open": "HH:MM", "close": "HH:MM"}'
    weekly = json.loads(value)
    if not isinstance(weekly, list) or not weekly:
        raise ValueError(spec)
    time = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
    for h in weekly:
        if not (
            isinstance(h, dict)
            and set(h) == {"day", "open", "close"}
            and type(h["day"]) is int
            and 0 <= h["day"] <= 6
            and isinstance(h["open"], str)
            and isinstance(h["close"], str)
            and time.fullmatch(h["open"])
            and (time.fullmatch(h["close"]) or h["close"] == "24:00")
            and h["open"] != h["close"]
        ):
            raise ValueError(spec)
    ordered = sorted(weekly, key=lambda h: (h["day"], h["open"], h["close"]))
    if any(a == b for a, b in zip(ordered, ordered[1:], strict=False)):
        raise ValueError("opening periods without repeats")
    return ordered


PARSERS = {
    "destination_id": _uuid,
    "parent_destination_id": _uuid,
    "duplicate_ids_to_review": lambda v: [_uuid(p) for p in _list(v)],
    "osm_type": _one_of("node", "way", "relation"),
    "osm_id": lambda v: _int(v, 1, 2**63 - 1),
    "publication_status": _one_of(*(s.value for s in PublicationStatus)),
    "alt_names_add": _list,
    "lat": _number,
    "lon": _number,
    "boundary_type_current": _one_of("mapped", "associated", "none"),
    "boundary_class": _one_of("A", "B", "C", "D"),
    "geofence_radius_m": lambda v: _int(v, 25, 3000),
    "crowd_contribution_eligible": _yes_no,
    "opening_hours_json": _hours,
    "hours_state": _one_of("verified", "unknown"),
    "hours_verified_at": _when,
    "geo_checked_at": _when,
    "content_reviewed_at": _when,
    "photo_width": lambda v: _int(v, 1, 100_000),
    "photo_height": lambda v: _int(v, 1, 100_000),
    "photo_position": lambda v: _int(v, 0, 32_767),
    "besttime_identity_state": _one_of(*BESTTIME_STATES),
}


def parse(data: bytes) -> list[Row]:
    """The template rows. A file that is not the 53-column template is refused as a whole."""
    if len(data) > MAX_BYTES:
        raise CurationError("file_too_large", f"the file is larger than {MAX_BYTES} bytes")
    try:
        lines = list(csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True))
    except (UnicodeDecodeError, csv.Error) as exc:
        raise CurationError("unreadable_file", f"not a UTF-8 CSV file: {type(exc).__name__}") from exc
    header = [h.strip() for h in lines[0]] if lines else []
    if sorted(header) != sorted(TEMPLATE_COLUMNS):
        missing = sorted(set(TEMPLATE_COLUMNS) - set(header))
        unknown = sorted(set(header) - set(TEMPLATE_COLUMNS))
        repeated = sorted({h for h in header if header.count(h) > 1})
        raise CurationError(
            "not_the_template", f"header must be the 53 template columns; {missing=} {unknown=} {repeated=}"
        )
    rows: list[Row] = []
    for number, line in enumerate(lines[1:], start=2):
        cells = {h: v.strip() for h, v in zip(header, line, strict=False) if v.strip()}
        if not any(v.strip() for v in line):
            continue
        row = Row(number, cells)
        if len(line) != len(header):
            row.error("wrong_cell_count", f"expected {len(header)} cells, found {len(line)}")
        rows.append(row)
    if not rows or len(rows) > MAX_ROWS:
        raise CurationError("row_count", f"the file needs 1 to {MAX_ROWS} data rows")
    seen: set[str] = set()
    for row in rows:
        _validate(row)
        if row.op and row.op != Operation.ADD_PHOTO:
            key = f"{row.op}:{row.import_key}"
            if key in seen:
                row.error("duplicate_import_key", "import_key is repeated for the same operation")
            seen.add(key)
    return rows


def _validate(row: Row) -> None:
    c = row.cells
    if "import_key" not in c:
        row.error("missing_value", "import_key is required")
    try:
        row.op = Operation(c.get("operation", ""))
    except ValueError:
        row.error("unknown_operation", "operation must be " + ", ".join(o.value for o in Operation))
        return
    for column, raw in c.items():
        if raw == CLEAR:
            row.clears.add(column)
            continue
        if any(ord(ch) < 32 and ch not in "\n\r\t" for ch in raw):
            row.error("invalid_value", f"{column} contains control characters")
        if len(raw) > MAX_LEN.get(column, 10_000):
            row.error("too_long", f"{column} is longer than {MAX_LEN[column]} characters")
        try:
            row.values[column] = PARSERS.get(column, str)(raw)
        except (ValueError, TypeError) as exc:
            expected = str(exc) if column in PARSERS else "valid"
            row.error("invalid_value", f"{column} must be {expected}"[:300])
    v = row.values
    for column in ("geo_checked_by", "content_reviewed_by"):
        if "@" in c.get(column, "") or re.search(r"\d{7}", c.get(column, "")):
            row.error("personal_data", f"{column} takes a role or initials, not contact details")
    for column in URL_COLUMNS:
        if column in v:
            url = urlsplit(v[column])
            if url.scheme != "https" or not url.hostname or url.username or url.password:
                row.error("invalid_url", f"{column} must be an https URL without credentials")
    for a, b in (("geo_checked_by", "geo_checked_at"), ("content_reviewed_by", "content_reviewed_at"),
                 ("lat", "lon"), ("osm_type", "osm_id"), ("editorial_source_key", "editorial_source_ref"),
                 ("photo_width", "photo_height")):  # fmt: skip
        if (a in c) != (b in c):
            row.error("incomplete", f"{a} and {b} go together")
    if any(len(n) > 200 for n in v.get("alt_names_add", [])):
        row.error("too_long", "each alternative name is at most 200 characters")
    if row.op == Operation.CLEAR:
        _validate_clear(row)
        return
    if row.clears:
        row.error("clear_outside_clear_operation", f"{CLEAR} is only allowed with operation clear")
    if row.op == Operation.ADD_PHOTO:
        if extra := sorted(set(c) - IDENTITY - PHOTO):
            row.error("unsupported_columns", f"add_photo writes photo columns only; also filled: {', '.join(extra)}")
        if not PHOTO & set(c):
            row.error("missing_value", "add_photo needs the photo columns")
    if PHOTO & set(c) and not ("photo_source_key" in c and "photo_source_ref" in c):
        row.error("missing_value", "a photo needs photo_source_key and photo_source_ref")
    _validate_content(row)
    if row.op == Operation.CREATE_NEW:
        if banned := sorted({"destination_id", "osm_type", "osm_id"} & set(c)):
            row.error("unsupported_columns", f"create_new does not write {', '.join(banned)}")
        if c.get("editorial_source_key", EDITORIAL_SOURCE) != EDITORIAL_SOURCE:
            row.error("invalid_value", f"a new record's editorial_source_key is {EDITORIAL_SOURCE}")
        needed = ["editorial_source_key", "editorial_source_ref", "display_name", "lat", "lon", "admin_region",
                  "country_code", "timezone", "geo_checked_by", "geo_checked_at", "content_reviewed_by",
                  "content_reviewed_at"]  # fmt: skip
        if missing := [n for n in needed if n not in c]:
            row.error("missing_value", f"create_new needs approval and sourced data: {', '.join(missing)}")
        if "category" not in c and "category_override" not in c:
            row.error("missing_value", "create_new needs a category")
        if c.get("boundary_type_current", "none") != "none":
            row.error("unsupported_columns", "the import writes no boundary geometry")
    else:
        if not ({"destination_id", "osm_id", "editorial_source_ref"} & set(c)):
            row.error("missing_identity", "destination_id, an OSM reference or an editorial reference is required")
        if row.op == Operation.UPDATE_EXISTING and "expected_catalogue_name" not in c:
            row.error("missing_value", "update_existing needs expected_catalogue_name")


def _validate_content(row: Row) -> None:
    c = row.cells
    if "description" in c and "description_source_key" not in c:
        row.error("missing_source", "a description needs description_source_key")
    if "opening_hours_json" in c:
        needed = ("hours_source_key", "hours_verified_at", "hours_evidence_ref")
        if missing := [n for n in needed if n not in c]:
            row.error("unverified_hours", f"opening hours need {', '.join(missing)}")
        if c.get("hours_state") == "unknown":
            row.error("invalid_value", "hours_state unknown contradicts opening_hours_json")
    else:
        if "hours_source_key" in c or "hours_verified_at" in c:
            row.error("incomplete", "hours_source_key and hours_verified_at go with opening_hours_json")
        if c.get("hours_state") == "verified":
            row.error("incomplete", "hours_state verified needs opening_hours_json")
    if c.get("hours_source_key", EDITORIAL_HOURS_SOURCE) != EDITORIAL_HOURS_SOURCE:
        row.error("invalid_value", f"hours_source_key is {EDITORIAL_HOURS_SOURCE}")
    if "lat" in row.values and "lon" in row.values:
        for problem in hygiene.coordinate_problems(row.values["lat"], row.values["lon"]):
            row.error(problem.code, problem.detail)
    if UNUSABLE_LICENCE.search(c.get("photo_license_name", "")):
        row.error("licence_not_reusable", "a photograph needs a licence that allows commercial use and modification")
    if "country_code" in c and not re.fullmatch(r"[A-Z]{2}", c["country_code"]):
        row.error("invalid_value", "country_code must be two capital letters")
    if "timezone" in c and c["timezone"] not in _timezones():
        row.error("invalid_value", "timezone must be an IANA identifier")


def _validate_clear(row: Row) -> None:
    c = row.cells
    if not row.clears:
        row.error("nothing_to_clear", f"a clear row marks each field to clear with {CLEAR}")
    allowed = set(IDENTITY) | row.clears
    for column in sorted(row.clears):
        if column == "description_source_key" and "description" in row.clears:
            continue
        if column not in CLEARABLE:
            row.error("not_clearable", f"{column} cannot be cleared")
    if "opening_hours_json" in row.clears:
        allowed.add("hours_source_key")
        if c.get("hours_source_key", EDITORIAL_HOURS_SOURCE) not in (EDITORIAL_HOURS_SOURCE, CLEAR):
            row.error("invalid_value", f"hours_source_key is {EDITORIAL_HOURS_SOURCE}")
    if "photo_url" in row.clears:
        allowed |= {"photo_source_key", "photo_source_ref"}
        if not ("photo_source_key" in c and "photo_source_ref" in c):
            row.error("missing_value", "clearing a photo needs its photo_source_key and photo_source_ref")
    if extra := sorted(set(c) - allowed):
        row.error("unsupported_columns", f"a clear row writes nothing else; also filled: {', '.join(extra)}")
    if not ({"destination_id", "osm_id", "editorial_source_ref"} & set(c)):
        row.error("missing_identity", "destination_id, an OSM reference or an editorial reference is required")


# --- Database helpers ----------------------------------------------------------------------------------------------


def _json_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    raise TypeError(type(value).__name__)


def _json(value: Any) -> str:
    return json.dumps(value, default=_json_value)


def _select_list(table: str) -> str:
    return ", ".join("location::text AS location" if c == "location" else c for c in TABLES[table][1])


async def _snapshot(session: AsyncSession, table: str, key: Any, lock: bool = False) -> dict[str, Any] | None:
    column = TABLES[table][0]
    sql = f"SELECT {_select_list(table)} FROM {table} WHERE {column} = :k{' FOR UPDATE' if lock else ''}"  # noqa: S608
    return await session.scalar(text(f"SELECT to_jsonb(s) FROM ({sql}) s"), {"k": key})  # noqa: S608


async def _normalized(session: AsyncSession, table: str, values: dict[str, Any]) -> dict[str, Any]:
    """`values` in the exact representation a snapshot would show, so unchanged values compare equal."""
    columns = ", ".join("location::text AS location" if c == "location" else c for c in values)
    sql = f"SELECT to_jsonb(s) FROM (SELECT {columns} FROM jsonb_populate_record(NULL::{table}, CAST(:j AS jsonb))) s"  # noqa: S608
    return await session.scalar(text(sql), {"j": _json(values)})


async def _sql_update(session: AsyncSession, table: str, key: Any, values: dict[str, Any]) -> None:
    sets = ", ".join(f"{c} = r.{c}" for c in values)
    if table in TOUCHES_UPDATED_AT:
        sets += ", updated_at = now()"
    sql = (
        f"UPDATE {table} t SET {sets} FROM jsonb_populate_record(NULL::{table}, CAST(:j AS jsonb)) r "  # noqa: S608
        f"WHERE t.{TABLES[table][0]} = :k"
    )
    await session.execute(text(sql), {"j": _json(values), "k": key})


async def _sql_insert(session: AsyncSession, table: str, values: dict[str, Any]) -> None:
    columns = ", ".join(values)
    sql = (
        f"INSERT INTO {table} ({columns}) SELECT {columns} FROM jsonb_populate_record(NULL::{table}, CAST(:j AS jsonb))"  # noqa: S608
    )
    await session.execute(text(sql), {"j": _json(values)})


async def _scalar(session: AsyncSession, sql: str, **params: Any) -> Any:
    return await session.scalar(text(sql), params)


async def _begin(session: AsyncSession, read_only: bool = False) -> None:
    await session.execute(text("SET TRANSACTION READ ONLY" if read_only else "SET LOCAL lock_timeout = '30s'"))
    await session.execute(text("SET LOCAL TimeZone = 'UTC'"))  # one representation of timestamps in images
    if not read_only and not await _scalar(
        session, "SELECT pg_try_advisory_xact_lock(hashtext(:k))", k=CURATION_LOCK_KEY
    ):
        raise CurationError("concurrent_curation", "another editorial import or rollback is running; retry later")


async def register_sources(session: AsyncSession) -> None:
    """The three editorial `data_sources` rows and Wikimedia Commons (so a Commons photograph is credited to it);
    repeatable, existing rows are left as they are."""
    for key, values in (EDITORIAL_SOURCES | {COMMONS_SOURCE: COMMONS}).items():
        await session.execute(insert(DataSource).values(key=key, **values).on_conflict_do_nothing())


async def _sources(session: AsyncSession) -> dict[str, tuple[uuid.UUID, str]]:
    rows = await session.execute(
        select(DataSource.key, DataSource.id, DataSource.kind).where(DataSource.is_simulated.is_(False))
    )
    return {key: (ident, kind) for key, ident, kind in rows}


async def _resolve(session: AsyncSession, row: Row) -> uuid.UUID:
    """The one destination all identifiers of the row agree on."""
    v = row.values
    found: dict[str, set[uuid.UUID]] = {}
    if "destination_id" in v:
        sql = "SELECT id FROM destinations WHERE id = :id"
        found["destination_id"] = set((await session.scalars(text(sql), {"id": v["destination_id"]})).all())
    if "osm_id" in v:
        sql = (
            "SELECT destination_id FROM destination_osm_refs WHERE osm_type = :t AND osm_id = :i "
            "UNION SELECT id FROM destinations WHERE osm_type = :t AND osm_id = :i"
        )
        found["OSM reference"] = set((await session.scalars(text(sql), {"t": v["osm_type"], "i": v["osm_id"]})).all())
    if "editorial_source_ref" in v:
        sql = (
            "SELECT d.id FROM destinations d JOIN data_sources s ON s.id = d.source_id "
            "WHERE s.key = :k AND d.source_ref = :r"
        )
        params = {"k": v["editorial_source_key"], "r": v["editorial_source_ref"]}
        found["editorial reference"] = set((await session.scalars(text(sql), params)).all())
    if unknown := [name for name, ids in found.items() if not ids]:
        code = "destination_not_found" if len(unknown) == len(found) else "identity_mismatch"
        raise RowError(code, f"no destination matches the {' or the '.join(unknown)}")
    common = set.intersection(*found.values())
    if len(common) != 1:
        raise RowError("ambiguous_identity", f"the {', '.join(found)} do not name exactly one destination")
    return common.pop()


# --- Applying rows ---------------------------------------------------------------------------------------------------


class _Writer:
    def __init__(self, session: AsyncSession, actor: str, photo_hosts: Iterable[str]) -> None:
        self.session = session
        self.actor = actor
        self.photo_hosts = {h.strip().lower() for h in photo_hosts if h.strip()}
        self.sources: dict[str, tuple[uuid.UUID, str]] = {}
        # (table, key) -> image before the batch first touched it (None: the batch created it)
        self.touched: dict[tuple[str, str], dict[str, Any] | None] = {}
        self.statuses: list[tuple[Row, uuid.UUID, str]] = []

    async def setup(self) -> None:
        await register_sources(self.session)
        self.sources = await _sources(self.session)

    # -- primitives ---------------------------------------------------------------------------------------------

    async def _show(self, column: str, value: Any) -> Any:
        if column == "location" and value:
            sql = "SELECT json_build_array(ST_Y(g), ST_X(g)) FROM (SELECT CAST(:v AS geography)::geometry AS g) q"
            return await _scalar(self.session, sql, v=value)
        return value

    async def _note(self, row: Row, table: str, key: Any, column: str, before: Any, after: Any) -> None:
        entry = row.changes.setdefault(
            (table, str(key), column),
            {"table": table, "field": column, "before": await self._show(column, before), "after": None},
        )
        entry["after"] = await self._show(column, after)

    async def update(self, row: Row, table: str, key: Any, values: dict[str, Any]) -> None:
        if not values:
            return
        current = await _snapshot(self.session, table, key, lock=True)
        new = await _normalized(self.session, table, values)
        changed = {c: values[c] for c in values if new[c] != current[c]}
        if not changed:
            return
        self.touched.setdefault((table, str(key)), current)
        await _sql_update(self.session, table, key, changed)
        for column in changed:
            await self._note(row, table, key, column, current[column], new[column])

    async def insert(self, row: Row, table: str, key: Any, values: dict[str, Any]) -> None:
        await _sql_insert(self.session, table, values)
        self.touched[(table, str(key))] = None
        image = await _snapshot(self.session, table, key)
        for column in values:
            if column in TABLES[table][1] and image[column] is not None:
                await self._note(row, table, key, column, None, image[column])

    async def delete(self, row: Row, table: str, key: Any) -> None:
        current = await _snapshot(self.session, table, key, lock=True)
        self.touched.setdefault((table, str(key)), current)
        await self.session.execute(text(f"DELETE FROM {table} WHERE {TABLES[table][0]} = :k"), {"k": key})  # noqa: S608
        await self._note(row, table, key, "row", {c: current[c] for c in ("source_ref", "url")}, None)

    async def protect(self, row: Row, dest: uuid.UUID, fields: Iterable[str]) -> None:
        current = await _snapshot(self.session, "destinations", dest, lock=True)
        merged = editorial.merge_fields(current["editorial_fields"], fields)
        if set(merged) != set(current["editorial_fields"]):
            await self.update(row, "destinations", dest, {"editorial_fields": merged})

    async def _was(self, dest: uuid.UUID, column: str, value: str) -> bool:
        """Whether an earlier import replaced `value` in this column (so a re-run of the same file still matches)."""
        sql = (
            "SELECT EXISTS (SELECT 1 FROM curation_changes WHERE table_name = 'destinations' AND row_key = :k "
            "AND pre_image ->> :c = :v)"
        )
        return await _scalar(self.session, sql, k=dest, c=column, v=value)

    def source(self, key: str, kind: str) -> uuid.UUID:
        ident, actual = self.sources.get(key, (None, None))
        if ident is None or actual != kind:
            raise RowError("unknown_source", f"{key} is not a registered {kind} data source")
        return ident

    # -- one row ------------------------------------------------------------------------------------------------

    async def apply(self, row: Row) -> None:
        if row.op == Operation.CREATE_NEW:
            dest = await self._find_or_create(row)
        else:
            dest = await _resolve(self.session, row)
        row.destination_id = dest
        current = await _snapshot(self.session, "destinations", dest, lock=True)
        if not row.created:
            await self._guards(row, dest, current)
        if row.op == Operation.CLEAR:
            await self._clear(row, dest, current)
            return
        if row.op != Operation.ADD_PHOTO:
            await self._fields(row, dest, current)
            await self._publication(row, dest)
            await self._duplicates(row, dest)
        if PHOTO & set(row.cells):
            await self._photo(row, dest)

    async def _find_or_create(self, row: Row) -> uuid.UUID:
        v = row.values
        await self._check_category(v.get("category_override") or v["category"])
        source = self.source(EDITORIAL_SOURCE, "destinations")
        existing = await _scalar(
            self.session,
            "SELECT id FROM destinations WHERE source_id = :s AND source_ref = :r",
            s=source,
            r=v["editorial_source_ref"],
        )
        if existing:
            return existing
        await self._check_new_place(row)
        category = v.get("category_override") or v["category"]
        sensitive = category in rules().categories and rules().categories[category].sensitive
        eligible = v.get("crowd_contribution_eligible", not sensitive)
        dest = uuid.uuid4()
        # Inactive until published: with the publication filter off, an active record would be public at once.
        await self.insert(
            row,
            "destinations",
            dest,
            {
                "id": dest,
                "name": v["display_name"],
                "category": category,
                "location": f"SRID=4326;POINT({v['lon']} {v['lat']})",
                "country_code": v["country_code"],
                "timezone": v["timezone"],
                "admin_region": v["admin_region"],
                "source_id": source,
                "source_ref": v["editorial_source_ref"],
                "geofence_radius_m": v.get(
                    "geofence_radius_m", 400 if category in ("beach", "nature_reserve") else 200
                ),
                "status": "inactive",
                "crowd_contribution_eligible": eligible,
                "editorial_fields": editorial.merge_fields(
                    [], ["location", "admin_region", "timezone"] + ([] if eligible else ["crowd_contribution_eligible"])
                ),
            },
        )
        row.created = True
        return dest

    async def _check_category(self, code: str) -> None:
        if not await _scalar(self.session, "SELECT 1 FROM destination_categories WHERE code = :c", c=code):
            raise RowError("unknown_category", f"category {code[:32]} does not exist")

    async def _check_region(self, lat: float, lon: float, country: str, region: str) -> None:
        sql = (
            "SELECT bool_or(ST_DWithin(boundary, CAST(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) AS geography), :m)) "
            "FROM places WHERE kind = 'state' AND country_code = :cc AND name = :r AND boundary IS NOT NULL"
        )
        inside = await _scalar(self.session, sql, lat=lat, lon=lon, cc=country, r=region, m=REGION_TOLERANCE_M)
        if inside is False:  # None: no boundary of that region is loaded
            raise RowError("outside_region", f"the point is not inside {region}")

    async def _check_new_place(self, row: Row) -> None:
        v = row.values
        await self._check_region(v["lat"], v["lon"], v["country_code"], v["admin_region"])
        stopwords = rules().stopwords
        names = [v["display_name"], *v.get("alt_names_add", [])]
        keys = {name_key(n, stopwords) for n in names} - {None}
        sql = (
            "SELECT id, name, alt_names FROM destinations WHERE (status = 'active' OR inactive_reason IS NULL) "
            "AND ST_DWithin(location, CAST(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) AS geography), :r)"
        )
        near = await self.session.execute(
            text(sql), {"lat": v["lat"], "lon": v["lon"], "r": rules().cross_source_radius_m}
        )
        listed = set(v.get("duplicate_ids_to_review", [])) | {v.get("parent_destination_id")}
        clashes = [
            str(ident)
            for ident, name, alt in near
            if ident not in listed and keys & {name_key(n, stopwords) for n in [name, *(alt or [])]}
        ]
        if clashes:
            raise RowError(
                "possible_duplicate",
                f"same name nearby: {', '.join(sorted(clashes))}; update that record, or list it in "
                "duplicate_ids_to_review",
            )

    async def _guards(self, row: Row, dest: uuid.UUID, current: dict[str, Any]) -> None:
        """Columns that mirror the catalogue must match it, which catches a wrong database or a stale file."""
        v = row.values
        expected = v.get("expected_catalogue_name")
        if (
            expected
            and current["name"] not in (expected, v.get("display_name"))
            and not await self._was(dest, "name", expected)
        ):
            raise RowError("name_mismatch", "expected_catalogue_name is not the stored name of this destination")
        category = v.get("category")
        if (
            row.op == Operation.UPDATE_EXISTING
            and category
            and current["category"] not in (category, v.get("category_override"))
            and not await self._was(dest, "category", category)
        ):
            raise RowError("category_mismatch", "category is not the stored category; use category_override")
        stored = await _scalar(
            self.session, "SELECT json_build_array(country_code, boundary_type) FROM destinations WHERE id = :i", i=dest
        )
        if "country_code" in v and v["country_code"] != stored[0]:
            raise RowError("country_mismatch", "country_code differs from the stored record and cannot be changed")
        if "boundary_type_current" in v and v["boundary_type_current"] != stored[1]:
            row.warnings.append(f"boundary_type_current is out of date: the stored boundary type is {stored[1]}")
        claimed = BESTTIME_STATES.get(v.get("besttime_identity_state", "not_tested"))
        if claimed:
            state = await _scalar(
                self.session, "SELECT state FROM besttime_venue_mappings WHERE destination_id = :i", i=dest
            )
            if state != claimed:
                raise RowError("provider_owned", "besttime_identity_state is set by the BestTime service only")

    async def _fields(self, row: Row, dest: uuid.UUID, current: dict[str, Any]) -> None:
        v, new = row.values, row.op == Operation.CREATE_NEW
        values: dict[str, Any] = {}
        protect: set[str] = set()
        checked = "geo_checked_at" in v

        if "display_name" in v:
            values["name"] = v["display_name"]
            protect.add("name")
        category = v.get("category_override") or (v.get("category") if new else None)
        if category:
            await self._check_category(category)
            values["category"] = category
            protect.add("category")
        if "lat" in v:
            sql = (
                "SELECT ST_Distance(location, CAST(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) AS geography)) "
                "FROM destinations WHERE id = :i"
            )
            if await _scalar(self.session, sql, lat=v["lat"], lon=v["lon"], i=dest) > SAME_POINT_M:
                if not checked:
                    raise RowError("unchecked_coordinates", "lat/lon differ from the record; record geo_checked_by/at")
                region = v.get("admin_region") or current["admin_region"]
                if region:
                    country = await _scalar(self.session, "SELECT country_code FROM destinations WHERE id = :i", i=dest)
                    await self._check_region(v["lat"], v["lon"], country, region)
                values["location"] = f"SRID=4326;POINT({v['lon']} {v['lat']})"
                protect.add("location")
        for column in ("admin_region", "timezone"):
            if column in v and v[column] != current[column]:
                if current[column] is not None and not checked:
                    raise RowError(
                        "unchecked_correction", f"{column} differs from the record; record geo_checked_by/at"
                    )
                values[column] = v[column]
                protect.add(column)
        if "locality_display" in v:
            values["locality"] = v["locality_display"]
            protect.add("locality")
        if "alt_names_add" in v:
            values["alt_names"] = list(dict.fromkeys([*(current["alt_names"] or []), *v["alt_names_add"]]))
            protect.add("alt_names")
        if "geofence_radius_m" in v:
            values["geofence_radius_m"] = v["geofence_radius_m"]
        if "crowd_contribution_eligible" in v:
            if v["crowd_contribution_eligible"] and not current["crowd_contribution_eligible"]:
                raise RowError("restriction", "the import cannot relax a crowd contribution restriction")
            if not v["crowd_contribution_eligible"] and current["crowd_contribution_eligible"]:
                values["crowd_contribution_eligible"] = False
                protect.add("crowd_contribution_eligible")
        if "description" in v:
            key = v["description_source_key"]
            if key != EDITORIAL_SOURCE and self.sources.get(key, (None, None))[1] != "destinations":
                raise RowError("unknown_source", "description_source_key is not a registered destinations source")
            values["description"] = v["description"]
            values["description_source_id"] = self.source(key, "destinations")
            protect.add("description")
        elif "description_source_key" in v:
            ident = self.sources.get(v["description_source_key"], (None, None))[0]
            if ident is None or str(ident) != current["description_source_id"]:
                raise RowError("unsupported_write", "description_source_key changes only together with a description")
        if "opening_hours_json" in v:
            values["opening_hours"] = v["opening_hours_json"]
            values["hours_source_id"] = self.source(EDITORIAL_HOURS_SOURCE, "hours")
            values["hours_verified_at"] = v["hours_verified_at"]
            protect.add("opening_hours")
        elif v.get("hours_state") == "unknown" and current["opening_hours"]:
            if current["hours_source_id"] != str(self.sources.get(EDITORIAL_HOURS_SOURCE, (None, None))[0]):
                row.warnings.append("stored opening hours are kept; to remove them use operation clear")
        await self._check_sensitive(row, dest, current, values)
        await self.update(row, "destinations", dest, values)
        await self.protect(row, dest, protect)

    async def _check_sensitive(
        self, row: Row, dest: uuid.UUID, current: dict[str, Any], values: dict[str, Any]
    ) -> None:
        """A row must not leave a sensitive place open to crowd contribution, by asking for it or by recategorising.
        Publication checks this once; a later import of a published record would not be checked again."""
        category = values.get("category", current["category"])
        if not (row.values.get("crowd_contribution_eligible") or category != current["category"]):
            return
        if not values.get("crowd_contribution_eligible", current["crowd_contribution_eligible"]):
            return
        subcategory = await _scalar(self.session, "SELECT subcategory FROM destinations WHERE id = :i", i=dest)
        if is_sensitive(category, subcategory):
            raise RowError(
                "sensitive_crowd_contribution",
                "a sensitive destination takes no first-party crowd data; set crowd_contribution_eligible to no",
            )

    async def _publication_row(self, row: Row, dest: uuid.UUID) -> None:
        if await _snapshot(self.session, "destination_publication", dest, lock=True) is None:
            await self.insert(
                row,
                "destination_publication",
                dest,
                {
                    "destination_id": dest,
                    "status": PublicationStatus.DRAFT.value,
                    "source_id": self.source(EDITORIAL_SOURCE, "destinations"),
                },
            )

    async def _publication(self, row: Row, dest: uuid.UUID) -> None:
        v = row.values
        values = {column: v[cell] for cell, column in PUBLICATION_DB.items() if cell in v}
        if not values and "publication_status" not in v:
            return
        if "cluster_code" in v:
            # The code only; centre, boundary, aliases and `supported` are set by whoever defines the area.
            created = await _scalar(
                self.session,
                "INSERT INTO launch_areas (code, name, country_code, admin_region) "
                "SELECT :c, :c, country_code, admin_region FROM destinations WHERE id = :i ON CONFLICT DO NOTHING "
                "RETURNING code",
                c=v["cluster_code"],
                i=dest,
            )
            if created:
                await self._note(row, "launch_areas", created, "code", None, created)
        await self._publication_row(row, dest)
        await self.update(row, "destination_publication", dest, values)
        if "publication_status" in v:
            self.statuses.append((row, dest, v["publication_status"]))

    async def _review_pair(self, row: Row, dest: uuid.UUID, other: uuid.UUID) -> dict[str, Any]:
        if other == dest or not await _scalar(self.session, "SELECT 1 FROM destinations WHERE id = :i", i=other):
            raise RowError("unknown_related_destination", f"{other} is not another destination")
        a, b = sorted((dest, other))
        sql = "SELECT id FROM destination_duplicate_reviews WHERE destination_a = :a AND destination_b = :b"
        ident = await _scalar(self.session, sql, a=a, b=b)
        if ident is None:
            await hygiene.record_duplicate_candidate(
                self.session, a, b, {"source": "editorial_import", "import_key": row.import_key}
            )
            ident = await _scalar(self.session, sql, a=a, b=b)
            self.touched[("destination_duplicate_reviews", str(ident))] = None
            await self._note(row, "destination_duplicate_reviews", ident, "pair", None, [str(a), str(b)])
        return await _snapshot(self.session, "destination_duplicate_reviews", ident, lock=True)

    async def _duplicates(self, row: Row, dest: uuid.UUID) -> None:
        v = row.values
        for other in v.get("duplicate_ids_to_review", []):
            await self._review_pair(row, dest, other)
        if "parent_destination_id" not in v:
            return
        parent = v["parent_destination_id"]
        if "content_reviewed_at" not in v:
            raise RowError("not_reviewed", "parent_destination_id is a review decision; record content_reviewed_by/at")
        pair = await self._review_pair(row, dest, parent)
        if pair["state"] == "parent_child" and pair["primary_destination_id"] == str(parent):
            return
        if pair["state"] != "pending":
            raise RowError("review_conflict", "this pair already has a different review decision")
        await self.update(
            row,
            "destination_duplicate_reviews",
            uuid.UUID(pair["id"]),
            {
                "state": "parent_child",
                "primary_destination_id": parent,
                "reviewed_by": v["content_reviewed_by"],
                "reviewed_at": v["content_reviewed_at"],
            },
        )

    async def _photo_row(self, row: Row, dest: uuid.UUID) -> tuple[uuid.UUID, str, uuid.UUID | None]:
        source = self.source(row.values["photo_source_key"], "photos")
        ref = row.values["photo_source_ref"]
        ident = await _scalar(
            self.session,
            "SELECT id FROM destination_photos WHERE destination_id = :d AND source_id = :s AND source_ref = :r",
            d=dest,
            s=source,
            r=ref,
        )
        return source, ref, ident

    async def _photo(self, row: Row, dest: uuid.UUID) -> None:
        v = row.values
        for cell in ("photo_url", "photo_thumbnail_url"):
            if cell in v and urlsplit(v[cell]).hostname not in self.photo_hosts:
                raise RowError("photo_host_not_approved", f"{cell} is not on an approved photo host (--photo-host)")
        source, ref, ident = await self._photo_row(row, dest)
        values = {column: v[cell] for cell, column in PHOTO_DB.items() if cell in v}
        if ident is None:
            needed = ["photo_url", "photo_author", "photo_license_name", "photo_attribution_text"]
            if v.get("photo_license_name", "").upper().startswith("CC BY"):
                needed.append("photo_license_url")  # the licence requires a link to itself
            if v["photo_source_key"] == COMMONS_SOURCE:
                needed.append("photo_source_page_url")  # the file page is the licence evidence
            if missing := [n for n in needed if n not in v]:
                raise RowError("missing_licence_data", f"a new photo needs {', '.join(missing)}")
            if "position" not in values:
                sql = "SELECT coalesce(max(position) + 1, 0) FROM destination_photos WHERE destination_id = :d"
                values["position"] = await _scalar(self.session, sql, d=dest)
            ident = uuid.uuid4()
            await self.insert(
                row,
                "destination_photos",
                ident,
                {"id": ident, "destination_id": dest, "source_id": source, "source_ref": ref, **values},
            )
        else:
            await self.update(row, "destination_photos", ident, values)
        await self.protect(row, dest, ["photos"])

    async def _clear(self, row: Row, dest: uuid.UUID, current: dict[str, Any]) -> None:
        values: dict[str, Any] = {}
        protect: set[str] = set()
        if "description" in row.clears:
            values |= {"description": None, "description_source_id": None}
            protect.add("description")
        if "opening_hours_json" in row.clears:
            # The editorial source stays on the empty value, so no refresh refills it from OpenStreetMap.
            values |= {
                "opening_hours": None,
                "hours_verified_at": None,
                "hours_source_id": self.source(EDITORIAL_HOURS_SOURCE, "hours"),
            }
            protect.add("opening_hours")
        if "locality_display" in row.clears:
            values["locality"] = None
            protect.add("locality")
        if "alt_names_add" in row.clears:
            values["alt_names"] = None
            protect.add("alt_names")
        await self.update(row, "destinations", dest, values)
        await self.protect(row, dest, protect)
        notes = {column: None for cell, column in PUBLICATION_DB.items() if cell in row.clears}
        if notes and await _snapshot(self.session, "destination_publication", dest, lock=True):
            await self.update(row, "destination_publication", dest, notes)
        if "photo_url" in row.clears:
            _, _, ident = await self._photo_row(row, dest)
            if ident is not None:
                await self.delete(row, "destination_photos", ident)
            await self.protect(row, dest, ["photos"])

    # -- publication status, after every row wrote its review record and duplicate candidates ----------------------

    async def _rolled_back(self, dest: uuid.UUID) -> bool:
        sql = (
            "SELECT b.status = 'rolled_back' FROM curation_changes c JOIN curation_batches b ON b.id = c.batch_id "
            "WHERE c.table_name = 'destination_publication' AND c.row_key = :k ORDER BY c.id DESC LIMIT 1"
        )
        return bool(await _scalar(self.session, sql, k=dest))

    async def publish(self, row: Row, dest: uuid.UUID, target: str) -> None:
        before = await _snapshot(self.session, "destination_publication", dest, lock=True)
        # Before `set_status`, which would deactivate the record without recording it for rollback. Also when the
        # publication status already matches: such a record can still be active.
        if target in (PublicationStatus.UNPUBLISHED, PublicationStatus.REJECTED):
            await self._set_own_status(row, dest, "active", "inactive")
        if before["status"] != target:
            await self._change_status(row, dest, before, target)

    async def _set_own_status(self, row: Row, dest: uuid.UUID, old: str, new: str) -> None:
        """A record this import created is active only while published: with the publication filter off, an active
        record is public."""
        if await publication.follows_publication(self.session, dest, old):
            await self.update(row, "destinations", dest, {"status": new})

    async def _change_status(self, row: Row, dest: uuid.UUID, before: dict[str, Any], target: str) -> None:
        demotion = target in ("draft", "in_review") and before["status"] not in ("draft", "in_review")
        if demotion and not await self._rolled_back(dest):
            row.warnings.append(
                f"publication_status {target} not applied: the record is {before['status']}; "
                "use unpublished to withdraw it"
            )
            return
        if target == PublicationStatus.PUBLISHED:
            await self._set_own_status(row, dest, "inactive", "active")
        self.touched.setdefault(("destination_publication", str(dest)), before)
        self.session.expire_all()
        try:
            await publication.set_status(self.session, dest, PublicationStatus(target), self.actor)
        except PublicationError as exc:
            raise RowError("publication_blocked", str(exc)[:500]) from exc
        after = await _snapshot(self.session, "destination_publication", dest)
        for column in ("status", "published_at", "unpublished_at"):
            if before[column] != after[column]:
                await self._note(row, "destination_publication", dest, column, before[column], after[column])

    async def warn_blockers(self, rows: list[Row]) -> None:
        """Publication blockers run only on publishing, so report them for published records this file edited or
        listed as possible duplicates. The records stay published: withdrawing one is the reviewer's decision."""
        self.session.expire_all()
        published = "SELECT 1 FROM destination_publication WHERE destination_id = :i AND status = 'published'"
        for row in rows:
            if row.errors or not row.changes:
                continue
            for ident in (row.destination_id, *row.values.get("duplicate_ids_to_review", [])):
                if not await _scalar(self.session, published, i=ident):
                    continue
                if blockers := await hygiene.publication_blockers(self.session, ident):
                    found = "; ".join(f"{b.code}: {b.detail}" for b in blockers)
                    row.warnings.append(f"{ident} stays published but has publication blockers: {found}"[:500])

    async def images(self) -> list[dict[str, Any]]:
        out = []
        for (table, key), pre in self.touched.items():
            post = await _snapshot(self.session, table, uuid.UUID(key)) or {"_deleted": True}
            if pre != post:
                out.append({"table_name": table, "row_key": key, "pre_image": pre, "post_image": post})
        return out


def _reject_contradictions(rows: list[Row]) -> None:
    """Two rows of one file must not write the same thing: which one wins would depend on their order."""
    seen: set[tuple[Any, ...]] = set()
    written: dict[tuple[uuid.UUID | None, str], int] = {}
    for row in rows:
        if row.destination_id is None:
            continue
        if row.op != Operation.ADD_PHOTO:
            key: tuple[Any, ...] = (row.op, row.destination_id)
            if key in seen:
                row.error("destination_repeated", "another row of this file has the same operation and destination")
            seen.add(key)
        if "photo_source_ref" in row.cells:
            key = (row.destination_id, row.cells.get("photo_source_key"), row.cells["photo_source_ref"])
            if key in seen:
                row.error("photo_repeated", "another row of this file writes the same photograph")
            seen.add(key)
        if row.op != Operation.CLEAR:
            written.update({(row.destination_id, column): row.line for column in row.values})
    for row in rows:
        for column in row.clears - {"photo_url"}:
            if line := written.get((row.destination_id, column)):
                row.error("contradicting_rows", f"{column} is cleared here and written on line {line}")


async def _guarded(session: AsyncSession, row: Row, step: Any) -> None:
    """Run one row step in a savepoint so one invalid row does not hide the errors of the others."""
    try:
        async with session.begin_nested():
            await step()
    except RowError as exc:
        row.error(exc.code, str(exc))
    except IntegrityError as exc:
        cause = getattr(exc.orig, "__cause__", None)
        row.error("database_constraint", f"violates {getattr(cause, 'constraint_name', None) or 'a constraint'}")


# --- Recovery files --------------------------------------------------------------------------------------------------


def recovery_directory(path: Path) -> Path:
    """Create `path` with owner-only access. Refuses a directory that Git would pick up."""
    path = path.expanduser().resolve()
    for parent in (path, *path.parents):
        if (parent / ".git").exists():
            try:
                ignored = subprocess.run(  # noqa: S603
                    ["git", "-C", str(parent), "check-ignore", "-q", str(path / "batch.json")],  # noqa: S607
                    capture_output=True,
                    check=False,
                ).returncode
            except OSError:
                ignored = 1
            if ignored != 0:
                raise CurationError("recovery_dir_in_git", f"{path} is inside a Git work tree and is not ignored")
            break
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.chmod(0o700)
    return path


def _write_private(path: Path, payload: dict[str, Any]) -> None:
    """Atomic, owner-only, flushed to disk before it returns."""
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(_json(payload))
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


# --- Commands ----------------------------------------------------------------------------------------------------


def _summary(rows: list[Row]) -> dict[str, int]:
    reports = [r.report()["action"] for r in rows]
    return {
        "rows": len(rows),
        **{k: reports.count(k) for k in ("create", "change", "unchanged", "error")},
        "warnings": sum(len(r.warnings) for r in rows),
    }


async def run_import(
    session: AsyncSession,
    data: bytes,
    file_name: str,
    *,
    apply: bool = False,
    actor: str = "dry-run",
    recovery_dir: Path | None = None,
    photo_hosts: Iterable[str] = (),
) -> dict[str, Any]:
    """Dry run (default) or apply one template file. `session` must have no transaction open."""
    rows = parse(data)
    if apply:
        if not actor.strip() or len(actor) > 120:
            raise CurationError("actor_required", "--apply needs an actor (a role or initials, at most 120 characters)")
        if recovery_dir is None:
            raise CurationError("recovery_dir_required", "--apply needs a recovery directory")
        recovery_dir = recovery_directory(recovery_dir)
    digest = hashlib.sha256(data).hexdigest()
    batch_id: uuid.UUID | None = None
    recovery: dict[str, Any] | None = None
    try:
        await _begin(session)
        writer = _Writer(session, actor, photo_hosts)
        await writer.setup()
        # New records first, so add_photo rows of the same file can refer to them.
        for row in sorted(rows, key=lambda r: r.op != Operation.CREATE_NEW):
            if not row.errors:
                await _guarded(session, row, lambda row=row: writer.apply(row))
        _reject_contradictions(rows)
        for row, dest, target in writer.statuses:
            if not row.errors:
                await _guarded(
                    session, row, lambda row=row, dest=dest, target=target: writer.publish(row, dest, target)
                )
        await writer.warn_blockers(rows)
        images = await writer.images()
        failed = any(r.errors for r in rows)
        summary = _summary(rows)
        if failed or not apply:
            await session.rollback()
            status = "invalid" if failed else "ok" if images else "no_changes"
        elif not images:
            await session.commit()  # source registration only
            status = "no_changes"
        else:
            batch_id = uuid.uuid4()
            await _sql_insert(
                session,
                "curation_batches",
                {
                    "id": batch_id,
                    "file_name": file_name[:255],
                    "file_sha256": digest,
                    "actor": actor,
                    "row_count": len(rows),
                    "summary": summary,
                },
            )
            for seq, image in enumerate(images):
                await _sql_insert(session, "curation_changes", {"batch_id": batch_id, "seq": seq, **image})
            recovery = {
                "batch_id": str(batch_id),
                "state": "prepared",
                "database": await _scalar(session, "SELECT current_database()"),
                "file_name": file_name,
                "file_sha256": digest,
                "actor": actor,
                "written_at": utcnow(),
                "changes": images,
            }
            assert recovery_dir is not None
            _write_private(recovery_dir / f"{batch_id}.json", recovery)
            await session.commit()
            status = "applied"
    except BaseException:
        await session.rollback()
        raise
    if recovery and recovery_dir:
        try:
            _write_private(recovery_dir / f"{batch_id}.json", {**recovery, "state": "committed"})
        except OSError:  # committed all the same; the database batch is authoritative
            rows[0].warnings.append("the batch is committed but its recovery file still says prepared")
    return {
        "command": "apply" if apply else "dry_run",
        "status": status,
        "batch_id": str(batch_id) if batch_id else None,
        "recovery_file": str(recovery_dir / f"{batch_id}.json") if recovery and recovery_dir else None,
        "file_sha256": digest,
        "summary": summary,
        "rows": [r.report() for r in rows],
    }


# --- Verification: reads the stored data and compares it with the file; shares no write logic ---------------------


def _moment(value: Any) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


async def _verify_row(session: AsyncSession, row: Row, sources: dict[str, tuple[uuid.UUID, str]]) -> list[str]:
    v = row.values
    if row.op == Operation.CREATE_NEW:
        found = await session.scalars(
            text(
                "SELECT d.id FROM destinations d JOIN data_sources s ON s.id = d.source_id "
                "WHERE s.key = :k AND d.source_ref = :r"
            ),
            {"k": v["editorial_source_key"], "r": v["editorial_source_ref"]},
        )
        ids = list(found)
        if not ids:
            raise RowError("destination_not_found", "the new record is not stored")
        dest = ids[0]
    else:
        dest = await _resolve(session, row)
    row.destination_id = dest
    d = await _snapshot(session, "destinations", dest)
    p = await _snapshot(session, "destination_publication", dest) or {}
    protected = set(d["editorial_fields"])
    bad: list[str] = []

    def expect(ok: bool, what: str) -> None:
        if not ok:
            bad.append(what)

    def source_is(ident: str | None, key: str) -> bool:
        return ident is not None and ident == str(sources.get(key, (None, None))[0])

    photo = None
    if "photo_source_key" in v and "photo_source_ref" in v:
        photo = await _scalar(
            session,
            "SELECT to_jsonb(p) FROM destination_photos p JOIN data_sources s ON s.id = p.source_id "
            "WHERE p.destination_id = :d AND s.key = :k AND p.source_ref = :r",
            d=dest,
            k=v["photo_source_key"],
            r=v["photo_source_ref"],
        )
    if row.op == Operation.CLEAR:
        empty = {
            "description": ("description", "description"),
            "opening_hours_json": ("opening_hours", "opening_hours"),
            "locality_display": ("locality", "locality"),
            "alt_names_add": ("alt_names", "alt_names"),
        }
        for cell, (column, name) in empty.items():
            if cell in row.clears:
                expect(d[column] is None and name in protected, cell)
        for cell, column in PUBLICATION_DB.items():
            if cell in row.clears:
                expect(p.get(column) is None, cell)
        if "photo_url" in row.clears:
            expect(photo is None and "photos" in protected, "photo_url")
        return bad

    new = row.op == Operation.CREATE_NEW
    if "display_name" in v:
        expect(d["name"] == v["display_name"] and "name" in protected, "display_name")
    category = v.get("category_override") or (v.get("category") if new else None)
    if category:
        expect(d["category"] == category and "category" in protected, "category")
    if "lat" in v:
        distance = await _scalar(
            session,
            "SELECT ST_Distance(location, CAST(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) AS geography)) "
            "FROM destinations WHERE id = :i",
            lat=v["lat"],
            lon=v["lon"],
            i=dest,
        )
        expect(distance <= SAME_POINT_M, "lat/lon")
    for cell, column in (("admin_region", "admin_region"), ("timezone", "timezone"), ("locality_display", "locality"),
                         ("geofence_radius_m", "geofence_radius_m")):  # fmt: skip
        if cell in v:
            expect(d[column] == v[cell], cell)
    if "alt_names_add" in v:
        expect(set(v["alt_names_add"]) <= set(d["alt_names"] or []) and "alt_names" in protected, "alt_names_add")
    if v.get("crowd_contribution_eligible") is False:
        expect(d["crowd_contribution_eligible"] is False, "crowd_contribution_eligible")
    if "description" in v:
        expect(d["description"] == v["description"] and "description" in protected, "description")
        expect(source_is(d["description_source_id"], v["description_source_key"]), "description_source_key")
    if "opening_hours_json" in v:
        expect(d["opening_hours"] == v["opening_hours_json"] and "opening_hours" in protected, "opening_hours_json")
        expect(source_is(d["hours_source_id"], EDITORIAL_HOURS_SOURCE), "hours_source_key")
        expect(_moment(d["hours_verified_at"]) == v["hours_verified_at"], "hours_verified_at")
    for cell, column in PUBLICATION_DB.items():
        if cell in v:
            stored = _moment(p.get(column)) if cell.endswith("_at") else p.get(column)
            expect(stored == v[cell], cell)
    status = v.get("publication_status")
    if status in ("draft", "in_review") and p.get("status") not in (None, status):
        row.warnings.append(f"the record is {p['status']}, the file says {status}")
    elif status:
        expect(p.get("status") == status, "publication_status")
    for other in [*v.get("duplicate_ids_to_review", []), *filter(None, [v.get("parent_destination_id")])]:
        a, b = sorted((dest, other))
        state = await _scalar(
            session,
            "SELECT state FROM destination_duplicate_reviews WHERE destination_a = :a AND destination_b = :b",
            a=a,
            b=b,
        )
        parent = other == v.get("parent_destination_id")
        expect(state == "parent_child" if parent else state is not None, f"review of pair with {other}")
    if PHOTO & set(row.cells):
        expect(photo is not None and "photos" in protected, "photo")
        for cell, column in PHOTO_DB.items():
            if photo and cell in v:
                expect(photo[column] == v[cell], cell)
    return bad


async def verify(session: AsyncSession, data: bytes) -> dict[str, Any]:
    """Compare the stored data with every filled cell of the file, in a read-only transaction."""
    rows = parse(data)
    mismatches = 0
    try:
        await _begin(session, read_only=True)
        sources = await _sources(session)
        out = []
        for row in rows:
            bad: list[str] = []
            if not row.errors:
                try:
                    bad = await _verify_row(session, row, sources)
                except RowError as exc:
                    row.error(exc.code, str(exc))
            mismatches += len(bad) + len(row.errors)
            out.append(
                {
                    "line": row.line,
                    "import_key": row.import_key,
                    "destination_id": str(row.destination_id) if row.destination_id else None,
                    "mismatches": bad,
                    "warnings": row.warnings,
                    "errors": row.errors,
                }
            )
    finally:
        await session.rollback()
    return {
        "command": "verify",
        "status": "mismatch" if mismatches else "ok",
        "summary": {"rows": len(rows), "mismatches": mismatches},
        "rows": out,
    }


# --- Rollback ------------------------------------------------------------------------------------------------------


async def _restore(session: AsyncSession, change: Any, created: set[uuid.UUID], actor: str) -> list[str]:
    """Undo one recorded change. Returns the columns that were changed again since (then the caller rolls back)."""
    table, key, pre, post = change.table_name, change.row_key, change.pre_image, change.post_image
    column = TABLES[table][0]
    current = await _snapshot(session, table, key, lock=True)
    if post.get("_deleted"):
        if current is not None:
            return [] if current == pre else ["row"]
        await _sql_insert(session, table, pre)
        return []
    if pre is None:  # created by the batch
        if table == "destinations":
            # Kept, not deleted: other data may refer to it by now. Inactive without a source reason stays inactive.
            owned = {"status", "editorial_fields"}
            for name in post["editorial_fields"]:
                owned |= set(editorial.FIELD_COLUMNS[name])
            if current is None:
                return ["row"]
            if changed := sorted(c for c in owned if current[c] != post[c]):
                return changed
            # A refresh has since linked an OSM object: deactivating now would also hide that catalogue venue.
            linked = "SELECT 1 FROM destination_osm_refs WHERE destination_id = :k LIMIT 1"
            if await _scalar(session, linked, k=key):
                return ["osm_link"]
            if current["status"] != "inactive":
                await _sql_update(session, table, key, {"status": "inactive"})
            return []
        if current is None:
            return []
        if changed := sorted(c for c in post if current[c] != post[c]):
            return changed
        if table == "destination_publication" and key in created:
            await _sql_update(session, table, key, {"status": "unpublished", "unpublished_at": utcnow()})
        else:
            await session.execute(text(f"DELETE FROM {table} WHERE {column} = :k"), {"k": key})  # noqa: S608
        return []
    if current is None:
        return ["row"]
    values = {c: pre[c] for c in pre if pre[c] != post[c]}
    if "editorial_fields" in values:
        # Keep protections added since; remove only the ones this batch added.
        added = set(post["editorial_fields"]) - set(pre["editorial_fields"])
        removed = set(pre["editorial_fields"]) - set(post["editorial_fields"])
        values["editorial_fields"] = sorted((set(current["editorial_fields"]) - added) | removed)
    if changed := sorted(c for c in values if c != "editorial_fields" and current[c] not in (pre[c], post[c])):
        return changed
    if table == "destination_publication" and values.get("status") == "published" and current["status"] != "published":
        session.expire_all()
        try:
            await publication.set_status(session, key, PublicationStatus.PUBLISHED, actor)
        except PublicationError as exc:
            return [f"status ({'; '.join(b.code for b in exc.blockers)})"]
        # `set_status` stamps new times and this actor; a rollback puts the recorded publication back.
        values |= {c: pre[c] for c in ("published_at", "unpublished_at", "status_changed_by")}
    if values:
        await _sql_update(session, table, key, values)
    return []


async def rollback(session: AsyncSession, batch_id: uuid.UUID, *, actor: str, dry_run: bool = False) -> dict[str, Any]:
    """Restore the pre-images of one batch, all or nothing."""
    if not actor.strip() or len(actor) > 120:
        raise CurationError("actor_required", "rollback needs an actor (a role or initials, at most 120 characters)")
    conflicts: list[dict[str, Any]] = []
    try:
        await _begin(session)
        batch = (
            await session.execute(
                text(
                    "SELECT status, applied_at, summary ->> 'kind' AS kind FROM curation_batches "
                    "WHERE id = :i FOR UPDATE"
                ),
                {"i": batch_id},
            )
        ).one_or_none()
        if batch is None:
            raise CurationError(
                "unknown_batch",
                "no such batch in this database; an import interrupted before its commit changed nothing",
            )
        if batch.status != "applied":
            raise CurationError("already_rolled_back", "this batch was already rolled back")
        changes = (
            await session.execute(
                text(
                    "SELECT table_name, row_key, pre_image, post_image FROM curation_changes WHERE batch_id = :i "
                    "ORDER BY seq DESC"
                ),
                {"i": batch_id},
            )
        ).all()
        created = {c.row_key for c in changes if c.table_name == "destinations" and c.pre_image is None}

        # Destinations last: their photos and publication records are undone first. One the batch deactivated goes
        # first instead, because publishing it again needs it active.
        def order(change: Any) -> int:
            if change.table_name != "destinations":
                return 1
            before = (change.pre_image or {}).get("status")
            return 0 if (before, change.post_image.get("status")) == ("active", "inactive") else 2

        # A person's decision on a pair that a classification import queued is theirs: the rollback keeps it.
        decided: set[uuid.UUID] = set()
        if batch.kind == "classification":
            queued = [c.row_key for c in changes if c.table_name == "destination_duplicate_reviews"]
            sql = (
                "SELECT id FROM destination_duplicate_reviews WHERE id = ANY(:k) AND reviewed_at IS NOT NULL FOR UPDATE"
            )
            decided = set((await session.scalars(text(sql), {"k": queued})).all())

        for change in sorted(changes, key=order):
            if change.row_key in decided:
                continue
            if columns := await _restore(session, change, created, actor):
                conflicts.append({"table": change.table_name, "row_key": str(change.row_key), "columns": columns})
        if not conflicts:
            # A refresh since the import skipped the protected fields but stored its content hash: clear the hash so
            # the next refresh writes the source values again.
            await session.execute(
                text(
                    "UPDATE destinations d SET content_hash = NULL FROM curation_changes c WHERE c.batch_id = :i "
                    "AND c.table_name = 'destinations' AND c.row_key = d.id AND d.osm_type IS NOT NULL "
                    "AND d.last_synced_at > :t AND c.pre_image -> 'editorial_fields' "
                    "IS DISTINCT FROM c.post_image -> 'editorial_fields'"
                ),
                {"i": batch_id, "t": batch.applied_at},
            )
            await session.execute(
                text("UPDATE curation_batches SET status = 'rolled_back', rolled_back_at = now() WHERE id = :i"),
                {"i": batch_id},
            )
        if conflicts or dry_run:
            await session.rollback()
        else:
            await session.commit()
    except BaseException:
        await session.rollback()
        raise
    return {
        "command": "rollback",
        "status": "conflict" if conflicts else "ok" if dry_run else "rolled_back",
        "batch_id": str(batch_id),
        "dry_run": dry_run,
        "changes": len(changes),
        "conflicts": conflicts,
        "decisions_kept": len(decided),
    }
