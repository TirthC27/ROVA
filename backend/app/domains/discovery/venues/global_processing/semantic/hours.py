"""Spec 23: opening hours and operational status. Source hours are never treated as verified, missing hours are
neither closed nor always open, and raw values stay as they are."""

from __future__ import annotations

import re
import zoneinfo
from functools import lru_cache

from app.domains.discovery.osm_ingestion import parse_opening_hours
from app.domains.discovery.venues.global_processing.assessment import Action, Assessment, Confidence, Dimension
from app.domains.discovery.venues.global_processing.records import InputRecord
from app.domains.discovery.venues.global_processing.semantic.common import finding

_TIME = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$|^24:00$")
_CLOCK = re.compile(r"(\d{1,2}):(\d{2})")
_COMMENT = re.compile(r'"[^"]*"')
_SEASON = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|week|easter|summer|winter)\b", re.I)
_HOLIDAY = re.compile(r"\b(?:PH|SH)\b")
# Tokens of the OSM opening_hours syntax. A value made only of these is valid but beyond the parser.
# One digit per repetition: `\d+` inside the outer `+` backtracks exponentially on a value that does not match.
_TOKENS = re.compile(
    r"(?:\b(?:mo|tu|we|th|fr|sa|su|ph|sh|off|closed|open|sunrise|sunset|dawn|dusk|week|easter|jan|feb|mar|apr|may|jun"
    r"|jul|aug|sep|oct|nov|dec)\b|\d|[\s,;:\-+/()\[\]|.°–—])+",
    re.I,
)


@lru_cache(maxsize=1024)
def _zone_ok(name: str) -> bool:
    try:
        zoneinfo.ZoneInfo(name)
    except (ValueError, zoneinfo.ZoneInfoNotFoundError):
        return False
    return True


def interval_problems(hours: list[dict]) -> list[str]:
    """Invalid entries of the structured hours. close < open is an overnight interval, which is valid."""
    problems: set[str] = set()
    days: dict[int, list[tuple[str, str]]] = {}
    for entry in hours:
        day, start, end = entry.get("day"), entry.get("open"), entry.get("close")
        if not isinstance(day, int) or not 0 <= day <= 6:
            problems.add("invalid_day")
        elif not (isinstance(start, str) and isinstance(end, str) and _TIME.match(start) and _TIME.match(end)):
            problems.add("invalid_time")
        elif start == end or start == "24:00":
            problems.add("empty_interval")
        else:
            days.setdefault(day, []).append((start, end if end > start else "99:99"))  # overnight runs past midnight
    for intervals in days.values():
        intervals.sort()
        if any(b[0] < a[1] for a, b in zip(intervals, intervals[1:], strict=False)):
            problems.add("overlapping_intervals")
    return sorted(problems)


def _raw_state(raw: str) -> str:
    text = raw.strip()
    low = text.casefold()
    if "permanently closed" in low:
        return "permanent_closure_reported"
    if "temporarily" in low or "renovation" in low:
        return "temporary_closure_reported"
    if low.strip('"') in ("closed", "off"):
        return "closure_reported"
    bare = _COMMENT.sub("", text).strip()
    if any(int(h) > 48 or int(m) > 59 for h, m in _CLOCK.findall(bare)):
        return "malformed"
    if bare == "24/7":
        return "source_24_7_unverified"
    if bare and not _TOKENS.fullmatch(bare):
        return "malformed"
    if _SEASON.search(bare):
        return "seasonal_unverified"
    return "source_unverified" if parse_opening_hours(bare) else "source_unverified_unparsed"


def assess(r: InputRecord, lifecycle: str | None) -> tuple[str, list[Assessment]]:
    """`lifecycle` is a lifecycle rule id found in the name (semantic.access), which conflicts with published hours."""
    raw, structured = r.opening_hours_raw, r.opening_hours
    source = "destinations.opening_hours_raw" if raw else "destinations.opening_hours"
    problems = interval_problems(structured) if structured else []
    evidence: list[str] = []
    if raw:
        state = _raw_state(raw)
        if _HOLIDAY.search(raw):
            evidence.append("holiday_rules")
    elif structured:
        state = "source_unverified"
    else:
        state = "missing"
    if problems:
        state, evidence = "malformed", evidence + problems
    verified = r.hours_verified_at is not None and (raw or structured)
    from_source_import = (r.hours_source_key or "").startswith("osm")
    if verified and not from_source_import and state in ("source_unverified", "source_unverified_unparsed"):
        state = "verified"

    confidence, action = Confidence.MEDIUM, Action.NONE
    if state == "missing":
        confidence, action = Confidence.INSUFFICIENT, Action.ENRICH
    elif state == "malformed":
        action = Action.ENRICH
    elif state.endswith("_reported"):
        action = Action.REVIEW
    elif state == "verified":
        confidence = Confidence.HIGH
    conflicting = (lifecycle,) if lifecycle and state != "missing" else ()
    found = [
        finding(r, Dimension.OPERATIONAL, state, f"hours.{state}", source, ";".join(evidence), confidence, action,
                conflicting),
    ]  # fmt: skip
    if r.hours_verified_at is not None and (from_source_import or not (raw or structured)):
        found.append(
            finding(r, Dimension.OPERATIONAL, "invalid_verification_timestamp", "hours.verification_timestamp",
                    "destinations.hours_verified_at", "source_import_is_not_verification", Confidence.HIGH,
                    Action.REVIEW),
        )  # fmt: skip
    if (raw or structured) and (not r.timezone or not _zone_ok(r.timezone)):
        found.append(
            finding(r, Dimension.OPERATIONAL, "timezone_missing_or_invalid", "hours.timezone",
                    "destinations.timezone", "", Confidence.HIGH, Action.ENRICH),
        )  # fmt: skip
    return state, found
