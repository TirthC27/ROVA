"""Spec 32-06 and 33: summaries computed from the published master dataset, so they reconcile with it. Reports hold
counts only: no names, coordinates or identifiers."""

from __future__ import annotations

import csv
import json
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import pyarrow.parquet as pq

from app.domains.discovery.venues.global_processing import writers
from app.domains.discovery.venues.global_processing.assessment import Dimension
from app.domains.discovery.venues.global_processing.precedence import Outcome

REPORTS = "06_REPORTS"
_COLUMNS = (
    "original_destination_id original_category original_status country_code admin_region in_bengaluru_city "
    "original_description photo_count provider_venue_id proposed_category secondary_types tourism_relevance "
    "visitor_suitability access_restriction residential_class classification_confidence boundary_class "
    "geofence_state geo_issues duplicate_group_id crowd_readiness content_state hours_state processing_status "
    "secondary_flags"
).split() + [f"dim_{d}" for d in Dimension]
# Overlapping analytical flags: a record can carry several, so they do not add up to the record count.
_FLAGS = (
    "potential_tourist_attraction natural_attraction heritage religious commercial public_commercial "
    "tourism_discovery residential_candidate confirmed_access_restriction duplicate_candidate "
    "in_duplicate_group geographic_issue actionable_geographic_issue missing_boundary usable_boundary "
    "geofence_candidate category_review insufficient_classification_evidence missing_description missing_photo "
    "missing_description_and_photo provider_mapping"
).split()
_COUNTS = ["original", "active", "inactive", *(o.value for o in Outcome), *_FLAGS]


def rows(directory: Path, columns: list[str] = _COLUMNS) -> Iterator[dict]:
    master = pq.ParquetFile(writers.final_path(directory, "master"))
    for batch in master.iter_batches(20_000, columns=columns):
        yield from batch.to_pylist()


def flags(r: dict) -> list[str]:
    types = {r["proposed_category"], *(r["secondary_types"] or ())}
    relevant = r["tourism_relevance"] in ("primary", "possible")
    visitable = r["visitor_suitability"] in ("public_visitor", "likely_visitor")
    commercial = bool(types & {"commercial", "shopping", "food_beverage"})
    bounded = r["boundary_class"] in ("mapped", "associated")
    actionable = r["dim_geographic_quality"] in ("issues", "invalid")
    checks = {
        "potential_tourist_attraction": "tourist_attraction" in types or r["tourism_relevance"] == "primary",
        "natural_attraction": bool(types & {"natural_attraction", "beach_waterfront"}),
        "heritage": "heritage_historical" in types,
        "religious": "religious" in types,
        "commercial": commercial,
        "public_commercial": commercial and visitable,
        "tourism_discovery": relevant and r["processing_status"] == Outcome.ELIGIBLE.value,
        "residential_candidate": "residential_candidate" in types,
        "confirmed_access_restriction": r["access_restriction"] == "restricted",
        "duplicate_candidate": r["dim_duplicate_risk"] in ("likely_duplicate", "possible_duplicate"),
        "in_duplicate_group": r["duplicate_group_id"] is not None,
        "geographic_issue": bool(r["geo_issues"]),
        "actionable_geographic_issue": actionable,
        "missing_boundary": not bounded,
        "usable_boundary": r["geofence_state"] == "boundary_candidate",
        "geofence_candidate": r["geofence_state"] in ("boundary_candidate", "estimated_radius"),
        "category_review": any(f.startswith("category.") for f in r["secondary_flags"] or ()),
        "insufficient_classification_evidence": r["classification_confidence"] == "INSUFFICIENT_EVIDENCE"
        or r["proposed_category"] in (None, "unknown"),
        "missing_description": not r["original_description"],
        "missing_photo": not r["photo_count"],
        "missing_description_and_photo": not r["original_description"] and not r["photo_count"],
        "provider_mapping": r["provider_venue_id"] is not None,
    }
    return [name for name in _FLAGS if checks[name]]


def _shortlist(path: Path | None) -> set[str]:
    if path is None:
        return set()
    with open(path, newline="", encoding="utf-8") as fh:
        return {r["catalogue_id"] for r in csv.DictReader(fh) if r.get("catalogue_id", "").count("-") == 4}


def _table(head: str, groups: dict[str, Counter], keys: list[str]) -> list[str]:
    names = sorted(groups)
    out = [f"| {head} | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    out += [f"| {k} | " + " | ".join(str(groups[n][k]) for n in names) + " |" for k in keys]
    return out


def write(directory: Path, manifest: dict, launch_shortlist: Path | None = None) -> dict:
    """Write the spec 32-06 statistics and summary; returns the global counts."""
    directory = Path(directory)
    launch = _shortlist(launch_shortlist)
    countries: dict[str, Counter] = {}
    categories: dict[str, Counter] = {}
    focus = {name: Counter() for name in ("global", "india", "maharashtra", "bengaluru", "launch_candidates")}
    classes: Counter = Counter()
    for r in rows(directory):
        counted = ["original", "active" if r["original_status"] == "active" else "inactive", r["processing_status"]]
        counted += flags(r)
        crowd = f"crowd:{r['crowd_readiness']}"
        member = {
            "global": True,
            "india": r["country_code"] == "IN",
            "maharashtra": r["country_code"] == "IN" and r["admin_region"] == "Maharashtra",
            "bengaluru": bool(r["in_bengaluru_city"]),
            "launch_candidates": r["original_destination_id"] in launch,
        }
        targets = [focus[name] for name, inside in member.items() if inside]
        targets.append(countries.setdefault(r["country_code"], Counter()))
        targets.append(categories.setdefault(r["original_category"], Counter()))
        for counter in targets:
            counter.update(counted)
            counter[crowd] += 1
        classes.update((f"dim_{d}", str(r[f"dim_{d}"])) for d in Dimension)
        for column in (
            "proposed_category tourism_relevance visitor_suitability access_restriction residential_class "
            "classification_confidence boundary_class geofence_state content_state hours_state crowd_readiness"
        ).split():
            classes[(column, str(r[column]))] += 1
        classes.update(("secondary_flag", f) for f in r["secondary_flags"] or ())
        classes.update(("geo_issue", i) for i in r["geo_issues"] or ())

    crowd_keys = sorted(k for k in focus["global"] if k.startswith("crowd:"))
    keys = [*_COUNTS, *crowd_keys]
    for name, groups, column in (
        ("COUNTRY_STATISTICS", countries, "country_code"),
        ("CATEGORY_STATISTICS", categories, "original_category"),
    ):
        writers.write_csv(
            directory / REPORTS / f"{name}.csv",
            [column, *keys],
            ({column: g} | {k: groups[g][k] for k in keys} for g in sorted(groups)),
        )
    writers.write_csv(
        directory / REPORTS / "CLASSIFICATION_STATISTICS.csv",
        ["field", "value", "records"],
        ({"field": f, "value": v, "records": n} for (f, v), n in sorted(classes.items())),
    )

    total = focus["global"]
    outcomes = sum(total[o.value] for o in Outcome)
    lines = [
        "# Global venue processing summary",
        "",
        f"- Run `{manifest['run_id']}`, input snapshot `{manifest['snapshot_id']}`, rules "
        f"`{manifest['rule_version']}`, code `{manifest['code_version']}`.",
        f"- Complete: {str(manifest['complete']).upper()}. Master rows {total['original']} of "
        f"{manifest['expected_records']} expected; records with an unavailable dimension "
        f"{manifest['unavailable_records']}; failed records {len(manifest['failed_records'])}.",
        f"- Processing outcomes are mutually exclusive and add up to {outcomes}. Every other row is an "
        "overlapping flag and does not add up.",
        "- Classifications are rule-based and unverified. Restrictions are confirmed only by an existing manual "
        "decision. ELIGIBLE is not publication approval.",
        "",
        "## Processing outcomes and flags",
        "",
        *_table("count", focus, keys),
        "",
        "## Countries",
        "",
        *_table("count", countries, keys),
        "",
        "## Original categories",
        "",
        "| category | records | " + " | ".join(o.value for o in Outcome) + " |",
        "|---|---|" + "---|" * len(Outcome),
        *(
            f"| {c} | {n['original']} | " + " | ".join(str(n[o.value]) for o in Outcome) + " |"
            for c, n in sorted(categories.items(), key=lambda kv: (-kv[1]["original"], kv[0]))
        ),
        "",
    ]
    if launch:
        lines.insert(-1, f"Provisional launch candidates: {len(launch)} listed identifiers, "
                         f"{focus['launch_candidates']['original']} found in this run.")  # fmt: skip
    writers.write_text(directory / REPORTS / "GLOBAL_PROCESSING_SUMMARY.md", "\n".join(lines))
    writers.write_text(directory / REPORTS / "summary_counts.json", json.dumps(focus, sort_keys=True, indent=1))
    return dict(total)
