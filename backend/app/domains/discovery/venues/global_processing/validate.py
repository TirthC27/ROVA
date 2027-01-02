"""Spec 31: deterministic assertions over the whole output, and a reproducible stratified sample for human-readable
review. The sample holds names and coordinates: it stays in the private output directory, and records with
residential evidence appear by identifier only."""

from __future__ import annotations

import hashlib
import heapq
import json
import unicodedata
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

from app.domains.discovery.venues.global_processing import reports, verify, writers
from app.domains.discovery.venues.global_processing.precedence import Outcome

SEED = "rova-quality-sample-1"
PER_STRATUM = 3
_COLUMNS = (
    "original_destination_id original_name original_category original_subcategory original_status original_lat "
    "original_lon country_code original_visitor_suitability proposed_display_name normalised_name name_scripts "
    "proposed_category secondary_types classification_confidence tourism_relevance visitor_suitability "
    "access_restriction residential_class boundary_class geofence_state geo_issues duplicate_group_id "
    "crowd_readiness processing_status secondary_flags dim_duplicate_risk"
).split()
_PRIVATE = ("suspected_private_residence", "unknown_accessibility", "confirmed_restricted")
_HIDDEN = ("original_name", "original_lat", "original_lon", "proposed_display_name", "normalised_name")


def _letters(value: str) -> Counter:
    return Counter(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def _violations(r: dict) -> list[str]:
    out = []
    status, outcome = r["original_status"], r["processing_status"]
    eligible = outcome == Outcome.ELIGIBLE.value
    if status != "active" and outcome != Outcome.PRESERVED_INACTIVE.value:
        out.append("inactive_reactivated")
    if r["original_visitor_suitability"] in ("private_residence", "not_visitor") and outcome not in (
        Outcome.RESTRICTED.value,
        Outcome.INVALID.value,
        Outcome.PRESERVED_INACTIVE.value,
    ):
        out.append("manual_decision_overridden")
    if r["access_restriction"] == "restricted" and not r["original_visitor_suitability"]:
        out.append("restriction_without_manual_decision")
    if eligible and r["residential_class"] == "suspected_private_residence":
        out.append("eligible_suspected_residence")
    if eligible and r["access_restriction"] in ("suspected_restricted", "restricted"):
        out.append("eligible_restricted_access")
    if eligible and r["dim_duplicate_risk"] == "likely_duplicate":
        out.append("eligible_likely_duplicate")
    proposed = r["proposed_display_name"]
    if proposed is not None and _letters(proposed) - _letters(r["original_name"] or ""):
        out.append("display_name_adds_characters")
    if any(c.isalnum() for c in r["original_name"] or "") and not r["normalised_name"]:
        out.append("name_lost_in_matching_key")
    if r["crowd_readiness"] == "first_party_signal_candidate" and r["original_category"] == "religious_site":
        out.append("sensitive_site_offered_for_presence")
    return out


def _strata(r: dict) -> list[str]:
    types = {r["proposed_category"], *(r["secondary_types"] or ())}
    outcome = r["processing_status"]
    checks = {
        "eligible": outcome == Outcome.ELIGIBLE.value,
        "restricted": outcome == Outcome.RESTRICTED.value,
        "review": outcome == Outcome.NEEDS_REVIEW.value,
        "invalid": outcome == Outcome.INVALID.value,
        "duplicate": outcome == Outcome.DUPLICATE_CANDIDATE.value,
        "residential": "residential_candidate" in types or r["residential_class"] is not None,
        "uncertain_geography": r["geofence_state"] == "not_assessable" or bool(r["geo_issues"]),
        "commercial": bool(types & {"commercial", "shopping", "food_beverage"}),
        "attraction": r["tourism_relevance"] == "primary",
        "sensitive": r["original_category"] == "religious_site",
        "low_confidence": r["classification_confidence"] in ("LOW", "INSUFFICIENT_EVIDENCE"),
        "non_latin": bool(set(r["name_scripts"] or ()) - {"latin"}),
    }
    return [name for name, hit in checks.items() if hit]


def _chains(directory: Path) -> dict[str, int]:
    """Group members must be pairwise candidates (no A~B~C chaining); parent-child links must have no cycle."""
    pairs = set()
    path = writers.final_path(directory, "duplicate_candidates")
    for batch in pq.ParquetFile(path).iter_batches(writers.BATCH):
        for r in batch.to_pylist():
            pairs.add(frozenset((r["first_destination_id"], r["second_destination_id"])))
    unlinked = 0
    for batch in pq.ParquetFile(writers.final_path(directory, "duplicate_groups")).iter_batches(writers.BATCH):
        for members in batch["member_ids"].to_pylist():
            unlinked += any(frozenset((a, b)) not in pairs for i, a in enumerate(members) for b in members[i + 1 :])
    parent: dict[str, str] = {}
    for batch in pq.ParquetFile(writers.final_path(directory, "parent_child")).iter_batches(writers.BATCH):
        for r in batch.to_pylist():
            parent[r["child_destination_id"]] = r["parent_destination_id"]
    cyclic, safe = 0, set()
    for start in parent:
        node, seen = start, set()
        while node in parent and node not in safe and node not in seen:
            seen.add(node)
            node = parent[node]
        if node in seen:
            cyclic += 1
        else:
            safe |= seen
    return {"group_members_not_pairwise_candidates": unlinked, "parent_child_cycles": cyclic}


async def run(database_url: str, directory: Path) -> dict:
    """Writes 06_REPORTS/QUALITY_VALIDATION_RESULTS.json and quality_sample.jsonl; returns the results."""
    directory = Path(directory)
    checks = await verify.verify(database_url, directory)
    violations: Counter = Counter()
    sizes: Counter = Counter()
    picked: dict[tuple[str, str], list] = {}  # (country, stratum) -> max-heap of the smallest hashes
    for r in reports.rows(directory, _COLUMNS):
        violations.update(_violations(r))
        rank = int(hashlib.sha256(f"{SEED}:{r['original_destination_id']}".encode()).hexdigest()[:15], 16)
        for stratum in _strata(r):
            sizes[stratum] += 1
            heap = picked.setdefault((r["country_code"], stratum), [])
            item = (-rank, r["original_destination_id"], r)
            if len(heap) < PER_STRATUM:
                heapq.heappush(heap, item)
            elif item > heap[0]:
                heapq.heapreplace(heap, item)
    violations.update(_chains(directory))

    sample: dict[str, dict] = {}
    for (_, stratum), heap in sorted(picked.items()):
        for _, rid, r in sorted(heap, reverse=True):
            row = sample.get(rid)
            if row is None:
                private = r["residential_class"] in _PRIVATE
                row = sample[rid] = {k: v for k, v in r.items() if not (private and k in _HIDDEN)} | {"strata": []}
            row["strata"].append(stratum)
    writers.write_text(
        directory / reports.REPORTS / "quality_sample.jsonl",
        "".join(json.dumps(sample[k], ensure_ascii=False, sort_keys=True) + "\n" for k in sorted(sample)),
    )
    results = {
        "sample_seed": SEED,
        "sample_records": len(sample),
        "stratum_sizes": dict(sorted(sizes.items())),
        "assertion_violations": {k: v for k, v in sorted(violations.items()) if v},
        "acceptance_checks": checks,
        "passed": not +violations and all(c["passed"] for c in checks.values()),
        "accuracy": "Not measured: there are no verified labels for this catalogue.",
    }
    writers.write_json(directory / reports.REPORTS / "QUALITY_VALIDATION_RESULTS.json", results)
    return results
