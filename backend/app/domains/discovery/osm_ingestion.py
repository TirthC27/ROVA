"""OpenStreetMap (ODbL 1.0) source definition and the strict `opening_hours` subset parser.

The OSM venue importer itself is the country pipeline in `app/domains/discovery/venues/` (one pipeline for every
region and country). The earlier Goa-only two-pass extractor that lived here was replaced by it in Sprint 1;
`scripts/region_data.py import-osm` now delegates to the pipeline.

Opening hours are imported only when the OSM value parses with the strict subset parser below; otherwise
hours stay `unknown` (the raw OSM value is kept separately as unverified text).
"""

from __future__ import annotations

import re
from typing import Any

OSM_SOURCE = dict(
    key="osm-destinations",
    name="OpenStreetMap",
    kind="destinations",
    license_name="ODbL 1.0",
    license_url="https://opendatacommons.org/licenses/odbl/1-0/",
    attribution_text="© OpenStreetMap contributors",
    terms_url="https://www.openstreetmap.org/copyright",
)


# --- opening_hours (strict subset) -------------------------------------------------------------
DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
_TIME = r"([01]\d|2[0-4]):([0-5]\d)"
_RULE = re.compile(
    rf"^((?:Mo|Tu|We|Th|Fr|Sa|Su)(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?(?:,(?:Mo|Tu|We|Th|Fr|Sa|Su)"
    rf"(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?)*)\s+(off|{_TIME}-{_TIME}(?:,{_TIME}-{_TIME})*)$"
)


def _expand_days(spec: str) -> list[int]:
    out: list[int] = []
    for part in spec.split(","):
        if "-" in part:
            a, b = (DAYS.index(x) for x in part.split("-"))
            out += list(range(a, b + 1)) if a <= b else list(range(a, 7)) + list(range(0, b + 1))
        else:
            out.append(DAYS.index(part))
    return out


def parse_opening_hours(value: str | None) -> list[dict[str, Any]] | None:
    """Supports '24/7', 'Mo-Su 09:00-17:30', 'Tu-Su 10:00-13:00,14:00-17:00; Mo off'. Anything else -> None."""
    if not value:
        return None
    v = value.strip()
    if v == "24/7":
        return [{"day": d, "open": "00:00", "close": "23:59"} for d in range(7)]
    week: dict[int, list[tuple[str, str]] | None] = {}
    for rule in [r.strip() for r in v.split(";") if r.strip()]:
        if re.match(rf"^{_TIME}-{_TIME}(?:,{_TIME}-{_TIME})*$", rule):
            rule = f"Mo-Su {rule}"  # a bare time range applies to every day (OSM opening_hours spec)
        m = _RULE.match(rule)
        if not m:
            return None
        days, times = m.group(1), m.group(2)
        for d in _expand_days(days):
            if times == "off":
                week[d] = None
            else:
                ranges = []
                for tr in times.split(","):
                    o, c = tr.split("-")
                    if o >= "24:00" or c > "24:00":  # not a time of day, e.g. 24:30
                        return None
                    c = "23:59" if c == "24:00" else c
                    if c == o:
                        return None
                    ranges.append((o, c))
                week[d] = ranges
    out = [{"day": d, "open": o, "close": c} for d in sorted(week) if week[d] for o, c in week[d]]  # type: ignore[union-attr]
    return out or None
