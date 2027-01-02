"""Spec 19 and 20: turn the measured geometry facts of one destination into issues, boundary class and geofence
readiness. Pure: no I/O. Evidence holds distances, codes and counts only."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.domains.discovery.venues.config import rules
from app.domains.discovery.venues.geo_validation import COASTAL_TOLERANCE_M, coordinate_problems, is_sensitive
from app.domains.discovery.venues.global_processing.results import GeoIssue
from app.domains.discovery.venues.global_processing.spatial.rules import spatial_rules


def _decimals_at_most(value: float, places: int) -> bool:
    return abs(value - round(value, places)) < 1e-9


def geography_issues(f: Mapping[str, Any]) -> tuple[list[GeoIssue], str | None]:
    """(issues, proposed coordinate correction). The correction is a named operation; nothing is changed."""
    cfg = spatial_rules()["geography"]
    out: list[GeoIssue] = []
    correction = None

    def add(code: str, evidence: str = "", confidence: str = "MEDIUM", action: str = "review") -> None:
        out.append(GeoIssue(issue_code=code, evidence=evidence, confidence=confidence, action=action))

    lat, lon = f["lat"], f["lon"]
    if lat is None or lon is None:
        add("coordinates_missing", confidence="HIGH", action="invalidate")
        return out, None
    if problems := coordinate_problems(lat, lon):
        add(problems[0].code, confidence="HIGH", action="invalidate")
        return out, "swap_lat_lon" if problems[0].code == "coordinates_swapped" else None
    places = cfg["low_precision_decimals"]
    if _decimals_at_most(lat, places) and _decimals_at_most(lon, places):
        add("low_precision_coordinates", f"decimals<={places}", "LOW", "none")

    # Country: mapped polygons only. A country without a country polygon is covered by its states, which may not
    # cover everything, so "outside all of them" alone is not a finding worth a review there.
    if not f["claimed_mapped"]:
        add("country_unverified", "no mapped boundary for the claimed country", "INSUFFICIENT_EVIDENCE", "none")
    elif not f["near_claimed"]:
        tolerance = f"tolerance_m={COASTAL_TOLERANCE_M}"
        full = f["claimed_country_polygon"]
        if f["swapped_in_claimed"]:
            add("coordinates_swapped", "inside the claimed country only with axes swapped", "HIGH")
            correction = "swap_lat_lon"
        elif f["other_country"]:
            add("country_mismatch", f"inside={f['other_country']};{tolerance}", "HIGH" if full else "MEDIUM")
        elif full:
            add("outside_claimed_country", tolerance)
        else:
            add("outside_mapped_regions", tolerance, "LOW", "none")
    if f["region_mapped"] and not f["in_region"]:
        add("outside_admin_region", f"tolerance_m={COASTAL_TOLERANCE_M}", "LOW")
    if f["place_state"] == "unassigned":
        add("place_unassigned", "destinations.place_id", "INSUFFICIENT_EVIDENCE", "none")
    elif f["place_state"] == "country_mismatch":
        add("place_country_mismatch", "places.country_code", "HIGH")
    elif f["place_state"] == "outside":
        add("outside_assigned_place", f"tolerance_m={COASTAL_TOLERANCE_M}", "LOW", "none")

    if f["geometry_type"] is not None:
        if f["empty"]:
            add("boundary_empty", confidence="HIGH")
        elif not f["valid"]:
            add("boundary_invalid", f["invalid_reason"] or "", "HIGH")
        limit = rules().cross_source_radius_m
        # Distance, not containment: a point in the notch of a concave polygon or off a beach is not wrong.
        if f["offset_m"] is not None and f["offset_m"] > limit:
            add("point_outside_boundary", f"distance_m={f['offset_m']:.0f};limit_m={limit:.0f}")
        if f["x_span"] is not None and f["x_span"] > 180:
            add("geometry_spans_antimeridian", "longitude span above 180 degrees", "LOW")
        area = f["area_m2"]
        if area is not None:
            known = rules().categories.get(f["category"])
            max_km2 = getattr(known, "max_boundary_km2", None)
            if area <= 0 or area > float(cfg["max_area_m2"]):
                add("impossible_area", f"area_m2={area:.0f}", "HIGH")
            elif max_km2 and area > max_km2 * 1e6:
                add("boundary_suspiciously_large", f"area_km2={area / 1e6:.1f};category_max_km2={max_km2}")
            elif area < cfg["small_area_m2"]:
                add("boundary_suspiciously_small", f"area_m2={area:.1f}", "LOW", "none")
    if f["dup_geometry_n"] > 1:
        add("duplicate_geometry", f"destinations={f['dup_geometry_n']}", "LOW")
    if f["dup_point_n"] > 1:
        add("duplicate_point", f"destinations={f['dup_point_n']}", "LOW", "none")
    return out, correction


def boundary_class(f: Mapping[str, Any]) -> str:
    if f["lat"] is None or f["lon"] is None:
        return "missing"
    if f["geometry_type"] is None:
        return "point_only"
    return "associated" if f["boundary_type"] == "associated" else "mapped"


def geofence(f: Mapping[str, Any], issues: list[GeoIssue]) -> tuple[str, bool, int | None, dict[str, str], str]:
    """(state, estimated, suggested radius, use -> suitability, reason). No universal radius: only compact
    point-only types get an estimate; `destinations.geofence_radius_m` (a column default) is not evidence."""
    cfg = spatial_rules()["geofence"]
    category = f["category"]
    sensitive = is_sensitive(category, f["subcategory"]) or not f["crowd_contribution_eligible"]
    radius = None
    if any(i.action == "invalidate" for i in issues):
        state, reason = "not_assessable", "invalid_coordinates"
    elif f["geometry_type"] is not None:
        bad = {"boundary_invalid", "boundary_empty", "point_outside_boundary", "impossible_area",
               "boundary_suspiciously_large", "geometry_spans_antimeridian", "duplicate_geometry"}  # fmt: skip
        if bad & {i.issue_code for i in issues} or set(cfg["untrusted_flags"]) & set(f["boundary_flags"]):
            state, reason = "review_required", "untrusted_geometry"
        elif category in cfg["boundary_not_perimeter"]:
            state, reason = "review_required", "polygon_is_not_a_visitor_perimeter"
        else:
            state, reason = "boundary_candidate", "mapped_polygon_unverified_as_perimeter"
    elif category in cfg["estimated_radius_m"]:
        radius = cfg["estimated_radius_m"][category]
        state, reason = "estimated_radius", "compact_type_estimate"
    else:
        state, reason = "review_required", "no_trustworthy_radius_assumption"

    located = "unsuitable" if state == "not_assessable" else "suitable"
    detect = {"boundary_candidate": "candidate", "estimated_radius": "estimated", "not_assessable": "unsuitable"}.get(
        state, "review_required"
    )
    uses = {"nearby_discovery": located, "distance": located, "entry": detect, "exit": detect}
    uses["presence"] = uses["crowd_aggregation"] = "restricted" if sensitive else detect
    return state, radius is not None, radius, uses, reason
