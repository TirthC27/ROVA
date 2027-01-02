"""Validate the Sprint 3 geofencing test fixtures without a database.

Checks, all standard library only:
  * geometry: labels, reasons, geometry containment, dwell confirmation and monitoring circles recomputed from the
    polygons and compared with each expectation;
  * presence timelines: the contract 0.9.0 ingestion rules (section 5) replayed as a reference model and compared
    with each step's expectations;
  * regional scenarios: cell identifiers recomputed with the contract formula, neighbourhood sizes, cell counts;
  * workload: section 23 arithmetic;
  * privacy: presence event payloads carry only contract fields (no coordinates, no device identifiers);
  * mirror: the Android copies under android/core/location/src/test/resources/geofencing are byte-identical.

Usage:
  python3 backend/scripts/geofencing_measure/check_fixtures.py [--mirror PATH]
Exit status 0 when every check passes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parents[1] / "tests" / "fixtures" / "geofencing"

FAILURES: list[str] = []
CHECKS = 0


def check(cond: bool, message: str) -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILURES.append(message)


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


# ------------------------------------------------------------------ geometry


def project_factory(doc: dict):
    p = doc["projection"]
    lat0, lon0 = p["origin_lat"], p["origin_lon"]
    m_lat, m_lon = p["metres_per_deg_lat"], p["metres_per_deg_lon"]

    def proj(lon: float, lat: float) -> tuple[float, float]:
        return ((lon - lon0) * m_lon, (lat - lat0) * m_lat)

    return proj


def polygons_of(geometry: dict | None, proj) -> list[list[list[tuple[float, float]]]]:
    """Return a list of polygons; each polygon is a list of rings (outer first) in local metres."""
    if geometry is None:
        return []
    if geometry["type"] == "Polygon":
        raw = [geometry["coordinates"]]
    elif geometry["type"] == "MultiPolygon":
        raw = geometry["coordinates"]
    else:
        raise ValueError("unsupported geometry type " + str(geometry["type"]))
    out = []
    for poly in raw:
        rings = []
        for ring in poly:
            check(len(ring) >= 4 and ring[0] == ring[-1], "ring must be closed with at least 4 positions")
            rings.append([proj(lon, lat) for lon, lat in ring[:-1]])
        out.append(rings)
    return out


def point_in_ring(pt: tuple[float, float], ring: list[tuple[float, float]]) -> bool:
    x, y = pt
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def in_outer_minus_holes(pt, poly) -> bool:
    if not point_in_ring(pt, poly[0]):
        return False
    return not any(point_in_ring(pt, hole) for hole in poly[1:])


def contains(polys, pt) -> bool:
    return any(in_outer_minus_holes(pt, poly) for poly in polys)


def in_some_hole(polys, pt) -> bool:
    return any(point_in_ring(pt, hole) for poly in polys for hole in poly[1:])


def seg_dist(p, a, b) -> float:
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    if dx == dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def edge_distance(polys, pt) -> float:
    best = float("inf")
    for poly in polys:
        for ring in poly:
            for i in range(len(ring)):
                best = min(best, seg_dist(pt, ring[i - 1], ring[i]))
    return best


def area_m2(polys) -> float:
    total = 0.0
    for poly in polys:
        for k, ring in enumerate(poly):
            s = 0.0
            for i in range(len(ring)):
                x1, y1 = ring[i - 1]
                x2, y2 = ring[i]
                s += x1 * y2 - x2 * y1
            a = abs(s) / 2.0
            total += -a if k > 0 else a
    return total


def centre_and_radius(polys) -> tuple[tuple[float, float], float]:
    # Mean of all outer-ring vertices as centre, radius = farthest vertex + 50 m, at least 100 m.
    # The contract uses ST_Centroid; the check only needs the circle to cover every vertex.
    verts = [v for poly in polys for ring in poly[:1] for v in ring]
    cx = sum(v[0] for v in verts) / len(verts)
    cy = sum(v[1] for v in verts) / len(verts)
    far = max(math.hypot(v[0] - cx, v[1] - cy) for v in verts)
    return (cx, cy), max(100.0, math.ceil(far) + 50.0)


def check_geometry(doc: dict) -> None:
    proj = project_factory(doc)
    rules = doc["rules"]
    for case in doc["cases"]:
        venues = {v["key"]: v for v in case["venues"]}
        cand = venues[case["candidate_venue_key"]]
        polys_by_key = {k: polygons_of(v["geometry"], proj) for k, v in venues.items()}
        cand_polys = polys_by_key[cand["key"]]
        cid = case["id"]
        labels = []
        for fx, exp in zip(case["fixes"], case["expect"]["per_fix"], strict=True):
            pt = proj(fx["lon"], fx["lat"])
            geom_inside = contains(cand_polys, pt)
            label, reason = None, None
            if fx["age_s"] > rules["fix_max_age_s"]:
                label, reason = "stale", "stale_fix"
            elif fx["mock"]:
                label, reason = "uncertain", "mock_location"
            elif fx["speed_mps"] is not None and fx["speed_mps"] > rules["fix_max_speed_mps"]:
                label, reason = "uncertain", "speed_above_limit"
            elif fx["accuracy_m"] > rules["fix_max_accuracy_m"]:
                label, reason = "uncertain", "accuracy_limit"
            elif not cand["expected_eligible"]:
                label, reason = "ineligible", cand["expected_reason"]
            elif not cand_polys:
                label, reason = "outside", "point_only_never_eligible"
            elif not geom_inside:
                label = "outside"
                reason = "in_hole" if in_some_hole(cand_polys, pt) else "outside_polygon"
            else:
                containing = [
                    (area_m2(polys_by_key[v["key"]]), v["key"])
                    for v in venues.values()
                    if v["expected_eligible"] and polys_by_key[v["key"]] and contains(polys_by_key[v["key"]], pt)
                ]
                containing.sort()
                if len(containing) > 1 and containing[1][0] < rules["overlap_margin_factor"] * containing[0][0]:
                    label, reason = "uncertain", "overlap_ambiguous"
                elif containing and containing[0][1] != cand["key"]:
                    label, reason = "outside", "resolved_to_other_venue"
                elif edge_distance(cand_polys, pt) < fx["accuracy_m"]:
                    label, reason = "uncertain", "edge_margin"
                else:
                    label, reason = "inside", "in_polygon"
            labels.append((label, reason, geom_inside))
            check(label == exp["label"], f"{cid}: label {label} != expected {exp['label']} at t={fx['t_s']}")
            check(reason == exp["reason"], f"{cid}: reason {reason} != expected {exp['reason']} at t={fx['t_s']}")
            check(
                geom_inside == exp["geometry_inside"],
                f"{cid}: geometry_inside {geom_inside} != expected {exp['geometry_inside']} at t={fx['t_s']}",
            )
            if "in_monitoring_circle" in exp and cand_polys:
                centre, radius = centre_and_radius(cand_polys)
                inside_circle = math.hypot(pt[0] - centre[0], pt[1] - centre[1]) <= radius
                check(inside_circle == exp["in_monitoring_circle"], f"{cid}: monitoring circle membership mismatch")

        # Dwell confirmation: two inside fixes for the candidate at least dwell_min apart.
        inside_times = [
            (fx["t_s"], fx["accuracy_m"])
            for fx, (lab, _, _) in zip(case["fixes"], labels, strict=True)
            if lab == "inside"
        ]
        confirmed_band = None
        confirmed = False
        for i, (t1, _) in enumerate(inside_times):
            for t2, acc2 in inside_times[i + 1 :]:
                if t2 - t1 >= rules["dwell_min_s"]:
                    confirmed = True
                    confirmed_band = "high" if acc2 <= 20 else "medium"
        exp = case["expect"]
        check(confirmed == exp["confirmed"], f"{cid}: confirmed {confirmed} != expected {exp['confirmed']}")
        check(exp["contributes"] == exp["confirmed"], f"{cid}: contributes must equal confirmed")
        check(
            exp["accuracy_band"] == confirmed_band, f"{cid}: accuracy_band {confirmed_band} != {exp['accuracy_band']}"
        )
        expected_venue = venues[exp["confirmed_venue_key"]]["key"] if exp["confirmed_venue_key"] else None
        check((cand["key"] if confirmed else None) == expected_venue, f"{cid}: confirmed venue mismatch")
        for v in case["venues"]:
            if v["boundary_type"] == "none":
                check(v["geometry"] is None, f"{cid}: point-only venue must have no geometry")
            if v["geometry"] is not None:
                for poly in polygons_of(v["geometry"], proj):
                    check(area_m2([poly]) > 0, f"{cid}: polygon area must be positive")
        if cid.startswith("G09"):
            areas = {v["key"]: area_m2(polygons_of(v["geometry"], proj)) for v in case["venues"]}
            check(
                areas["beach"] * rules["overlap_margin_factor"] < areas["park"], "G09 must have a unique smallest venue"
            )
        if cid.startswith("G10"):
            areas = sorted(area_m2(polygons_of(v["geometry"], proj)) for v in case["venues"])
            check(areas[1] < rules["overlap_margin_factor"] * areas[0], "G10 must have no unique smallest venue")


# ------------------------------------------------------------------ presence replay (contract 0.9.0 section 5)

CONFIRMED_PRESENCE_LIMITS = {"expiry": 2700, "stale_limit": 1800 + 300, "min_interval": 600, "max_future": 120}


class Server:
    def __init__(self, venues: dict):
        self.venues = venues
        self.consent: dict[str, bool] = {}
        self.records: dict[str, dict] = {}
        self.events: dict[str, set] = {}

    def ingest(self, contributor: str, now: int, ev: dict) -> str:
        if not self.consent.get(contributor, False):
            return "http_403:location_authorization_required"
        window = ev["observation_window_s"]
        if window % 300 != 0 or window > now + CONFIRMED_PRESENCE_LIMITS["max_future"]:
            return "http_422:observation_time_invalid"
        venue = self.venues[ev["venue"]]
        if not venue["eligible"]:
            return "http_422:venue_not_eligible"
        if ev["boundary_version"] == "@stale":
            return "http_409:boundary_version_mismatch"
        new = min(now, window)
        if new <= now - CONFIRMED_PRESENCE_LIMITS["stale_limit"]:
            return "stale"
        seen = self.events.setdefault(contributor, set())
        if ev["event_id"] in seen:
            return "duplicate"
        seen.add(ev["event_id"])
        row = self.records.get(contributor)
        if row and row["venue"] != ev["venue"] and row["window"] >= window:
            return "superseded"
        if row and row["venue"] == ev["venue"] and new - row["conf"] < CONFIRMED_PRESENCE_LIMITS["min_interval"]:
            return "too_soon"
        self.records[contributor] = {
            "venue": ev["venue"],
            "window": window,
            "conf": new,
            "exp": new + CONFIRMED_PRESENCE_LIMITS["expiry"],
        }
        return "accepted"

    def distinct(self, venue: str, now: int) -> int:
        return sum(1 for r in self.records.values() if r["venue"] == venue and r["exp"] > now)

    def expires_for(self, venue: str, contributor: str = "A"):
        row = self.records.get(contributor)
        return row["exp"] if row and row["venue"] == venue else None


def check_presence(doc: dict) -> None:
    states = set(doc["parameters"]["state_names"])
    allowed_event_keys = {
        "event_id",
        "event_type",
        "venue",
        "boundary_version",
        "observation_window_s",
        "accuracy_band",
    }
    base_venues = {k: v for k, v in doc["venues"].items()}
    for case in doc["cases"]:
        cid = case["id"]
        server = Server(base_venues)
        for contributor, cfg in case["contributors"].items():
            server.consent[contributor] = cfg["consent_granted"]
        last_t = -1
        for step in case["steps"]:
            t = step["t_s"]
            check(t >= last_t, f"{cid}: steps must be in time order (t={t})")
            last_t = t
            exp = step.get("expect", {})
            for name in ("local_state",):
                if name in exp:
                    check(exp[name] in states, f"{cid}: unknown local state {exp[name]}")
            action = step["action"]
            if action in ("send", "flush"):
                ev = step["event"]
                check(
                    set(ev) <= allowed_event_keys,
                    f"{cid}: event payload carries non-contract keys {set(ev) - allowed_event_keys}",
                )
                check(ev["event_type"] in ("confirmed_presence", "presence_heartbeat"), f"{cid}: bad event_type")
                status = server.ingest("A", t, ev)
                if "server_status" in exp:
                    check(
                        status == exp["server_status"], f"{cid}@{t}: server {status} != expected {exp['server_status']}"
                    )
                if "distinct_contributors" in exp:
                    check(
                        server.distinct(ev["venue"], t) == exp["distinct_contributors"],
                        f"{cid}@{t}: distinct at venue {server.distinct(ev['venue'], t)} "
                        f"!= {exp['distinct_contributors']}",
                    )
                if "expires_at_s" in exp:
                    check(
                        server.expires_for(ev["venue"]) == exp["expires_at_s"],
                        f"{cid}@{t}: expires_at {server.expires_for(ev['venue'])} != {exp['expires_at_s']}",
                    )
            elif action == "consent":
                server.consent[step["contributor"]] = step["granted"]
                if not step["granted"]:
                    server.records.pop(step["contributor"], None)
                    server.events.pop(step["contributor"], None)
                if "distinct_contributors" in exp:
                    total = sum(server.distinct(v, t) for v in base_venues)
                    check(total == exp["distinct_contributors"], f"{cid}@{t}: consent withdrawal left {total} visible")
            elif action == "observe":
                got = server.distinct(step["venue"], t)
                check(
                    got == exp["distinct_contributors"], f"{cid}@{t}: observe {got} != {exp['distinct_contributors']}"
                )
                if "presence_rows" in exp:
                    rows = 1 if "A" in server.records else 0
                    check(rows == exp["presence_rows"], f"{cid}@{t}: presence rows {rows} != {exp['presence_rows']}")
            elif action == "queue":
                ev = step["event"]
                check(set(ev) <= allowed_event_keys, f"{cid}: queued payload carries non-contract keys")
            elif action in ("fix", "network", "permission", "restart", "job", "refetch", "drop"):
                pass
            else:
                check(False, f"{cid}: unknown action {action}")
            if "server_status" in exp and action not in ("send", "flush"):
                check(False, f"{cid}: server_status expected on non-send step {action}")
        # privacy: no fixture-level coordinates in server payloads
        for step in case["steps"]:
            if "event" in step:
                check(
                    not ({"lat", "lon", "accuracy_m", "device_id"} & set(step["event"])),
                    f"{cid}: payload has coordinate or device key",
                )


# ------------------------------------------------------------------ regional


def cell_of(lat: float, lon: float) -> str:
    return f"g1:{math.floor((lat + 90) * 10)}:{math.floor((lon + 180) * 10)}"


def requested_cells(lat: float, lon: float, radius_m: float = 7500.0) -> set[str]:
    """Contract §2: every cell that intersects a circle of regional radius + 2500 m around the position."""
    out = set()
    for a in range(math.floor((lat + 90) * 10) - 2, math.floor((lat + 90) * 10) + 3):
        for b in range(math.floor((lon + 180) * 10) - 2, math.floor((lon + 180) * 10) + 3):
            south, west = a / 10 - 90, b / 10 - 180
            y, x = min(max(lat, south), south + 0.1), min(max(lon, west), west + 0.1)
            h = (
                math.sin(math.radians(y - lat) / 2) ** 2
                + math.cos(math.radians(lat)) * math.cos(math.radians(y)) * math.sin(math.radians(x - lon) / 2) ** 2
            )
            if 2 * 6_371_008.8 * math.asin(math.sqrt(h)) <= radius_m:
                out.add(f"g1:{a}:{b}")
    return out


def neighbourhood(c: str) -> set[str]:
    _, a, b = c.split(":")
    a, b = int(a), int(b)
    return {f"g1:{a + da}:{b + db}" for da in (-1, 0, 1) for db in (-1, 0, 1)}


def check_regional(doc: dict) -> None:
    catalogue = doc["cell_catalogue"]
    goa9 = neighbourhood("g1:1055:2537")
    check(sum(catalogue[c]["venue_count"] for c in goa9) == 163, "Goa 9-cell total must equal 163 (contract §2)")
    names = doc["named_venue_ids"]
    for sc in doc["scenarios"]:
        sid = sc["id"]
        for ev in sc["events"]:
            if ev["type"] == "location_fix":
                check(
                    cell_of(ev["lat"], ev["lon"]) == ev["cell"], f"{sid}: cell {ev['cell']} does not match its position"
                )
        for c in sc["initial"]["cached_cells"]["cells"]:
            check(c in catalogue or c.startswith("g1:"), f"{sid}: malformed cached cell")
        exp = sc["expect"]
        for key in ("named_registered_at_end", "named_absent_at_end"):
            for n in exp.get(key, []):
                check(n in names, f"{sid}: unknown named venue {n}")
        fixes = [e for e in sc["events"] if e["type"] == "location_fix"]
        if sid in (
            "R03_mumbai_to_goa_without_opening_rova",
            "R05_download_required_after_exit",
            "R06_no_network",
            "R07_repeated_exit_callbacks",
            "R08_late_callback",
        ):
            have, needed = set(sc["initial"]["cached_cells"]["cells"]), 0
            for fix in fixes:
                missing = requested_cells(fix["lat"], fix["lon"]) - have
                needed, have = needed + len(missing), have | missing
            if sid == "R06_no_network":
                check(exp["coverage_unavailable_cells"] == needed, f"{sid}: uncached cells are {needed}")
            else:
                check(exp["cell_requests_total"] == needed, f"{sid}: uncached cells to request are {needed}")
        if sid == "R08_late_callback":
            check(
                neighbourhood(fixes[-1]["cell"]).isdisjoint(neighbourhood("g1:1055:2537")),
                "R08: requested cells must not be the stale position's cells",
            )
        if "download_cycles" in exp and exp["download_cycles"] == 0:
            check(exp.get("cell_requests_total", 0) == 0, f"{sid}: zero cycles means zero requests")
        if sc["network"] == "down":
            check(exp.get("cell_requests_total") == 0, f"{sid}: no network means no request")
        if sc["authorization"] == "revoked":
            check(exp.get("regional_registered") is False, f"{sid}: withdrawal removes the regional geofence")
    rules = doc["rules"]
    check(rules["regional_radius_m"] == 5000 and rules["venue_cap"] == 80, "regional constants")


# ------------------------------------------------------------------ workload


def check_workload(doc: dict) -> None:
    base = doc["variants"]["baseline"]
    spec = doc["illustrative_monthly_submissions_spec"]
    per_visit = base["submissions_per_visit"]
    check(
        per_visit == int(base["avg_visit_hours"] * 3600 // base["heartbeat_seconds"]),
        "submissions per visit must equal visit length / heartbeat interval (2 h / 30 min = 4)",
    )
    for users in doc["user_targets"]:
        expected = users * base["visits_per_user_per_month"] * per_visit * base["participating_share"]
        check(expected == spec[str(users)], f"workload {users}: {expected} != spec {spec[str(users)]}")
    for name in ("baseline", "high_travel", "concentrated_regional", "internationally_dispersed", "frequent_intercity"):
        check(name in doc["variants"], f"missing workload variant {name}")
    goa9 = neighbourhood("g1:1055:2537")
    check(
        set(doc["variants"]["concentrated_regional"]["distribution"]["cells"]) == goa9,
        "concentrated variant must be the Goa 3x3 neighbourhood",
    )
    check(
        len(doc["variants"]["internationally_dispersed"]["distribution"]["cells"]) == 14,
        "dispersed variant must cover the 14 selected countries",
    )
    prices = doc["prices_usd_month"]
    for key, val in prices.items():
        if isinstance(val, dict) and "low" in val and val["low"] is not None and val["high"] is not None:
            check(val["low"] <= val["high"], f"price range {key} inverted")


# ------------------------------------------------------------------ main


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mirror",
        type=Path,
        default=None,
        help="directory that must hold byte-identical copies of the fixture JSON files",
    )
    args = parser.parse_args()

    names = ["venue_geometry.json", "presence_heartbeat.json", "regional_switching.json", "workload.json"]
    docs = {n: load(n) for n in names}
    for n, d in docs.items():
        check(d.get("schema_version") == "1", f"{n}: schema_version must be 1")
        check(d.get("synthetic") is True or n == "workload.json", f"{n}: must be marked synthetic")
    check_geometry(docs["venue_geometry.json"])
    check_presence(docs["presence_heartbeat.json"])
    check_regional(docs["regional_switching.json"])
    check_workload(docs["workload.json"])

    if args.mirror is not None:
        for n in names:
            mine = hashlib.sha256((FIXTURES / n).read_bytes()).hexdigest()
            other = args.mirror / n
            check(
                other.exists() and hashlib.sha256(other.read_bytes()).hexdigest() == mine,
                f"mirror copy of {n} missing or different",
            )

    summary = {"checks": CHECKS, "failures": len(FAILURES)}
    print(json.dumps(summary))
    for f in FAILURES:
        print("FAIL:", f, file=sys.stderr)
    return 0 if not FAILURES else 1


if __name__ == "__main__":
    sys.exit(main())
