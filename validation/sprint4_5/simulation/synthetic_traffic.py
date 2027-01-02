#!/usr/bin/env python3
"""Sprint 4.5 Stage I: reproducible synthetic traffic for 100 active users (spec section 14).

Synthetic accounts, synthetic events, mocked providers. The script never talks to BestTime. Stdlib only.

Subcommands:
  plan     Build a deterministic schedule for profile A or B over 7 or 30 simulated days. No network.
  run      Replay a plan over HTTP against a running API. The base URL is configurable.
  cleanup  Delete the synthetic accounts through the existing account-deletion route (POST /me/delete).

Inputs that come from other steps:
  --venues   Ranked venue list (most popular first) produced by agent C2 from the real catalogue. Each entry needs
             id, lat, lon, country (ISO 3166-1 alpha-2) and timezone (IANA). Optional: region, besttime_supported.
  --accounts Synthetic account tokens created by the harness (agent A2). Kept outside the repository, never printed.

Clock: the planner uses a controlled clock (CLOCK_BASE plus simulated seconds). The replay does not wait for real
days. Presence observation_window must be recent, so the replay stamps it with real UTC time at send time.

Safety guards: `run` requires `--provider-mode mock` and a loopback base URL unless `--allow-non-local` is given.
Tokens and raw response bodies are never written to the output files.
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import random
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
API = "/api/v1"
CLOCK_BASE = datetime(2026, 12, 1, tzinfo=UTC)
UUID_NS = uuid.UUID("5a3c0e7e-4f0b-5d59-9c1e-4e2a7d9b0f11")  # fixed namespace: deterministic synthetic event ids
LOCAL_HOURS = list(range(8, 20))
PRESENCE_MIN_DWELL_S = 240
HEARTBEAT_S = 1800
COUNTRIES_14 = ["IN", "US", "GB", "CA", "AU", "AE", "SG", "MY", "PH", "FR", "DE", "NL", "ES", "IT"]
LOOPBACK = {"127.0.0.1", "localhost", "::1"}


# --- helpers -----------------------------------------------------------------------------------------------------------


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def zipf_cumulative(n: int, s: float) -> list[float]:
    total, cum = 0.0, []
    for rank in range(1, n + 1):
        total += 1.0 / rank**s
        cum.append(total)
    return cum


def zipf_index(rng: random.Random, cum: list[float]) -> int:
    return min(bisect.bisect_left(cum, rng.random() * cum[-1]), len(cum) - 1)


def stochastic_round(rng: random.Random, value: float) -> int:
    base = math.floor(value)
    return base + (1 if rng.random() < value - base else 0)


def cell_id(lat: float, lon: float) -> str:
    return f"g1:{math.floor((lat + 90) * 10)}:{math.floor((lon + 180) * 10)}"


def neighbour_cells(lat: float, lon: float) -> list[str]:
    row, col = math.floor((lat + 90) * 10), math.floor((lon + 180) * 10)
    return [f"g1:{row + dr}:{col + dc}" for dr in (-1, 0, 1) for dc in (-1, 0, 1)]


def local_to_sim_seconds(day: int, hour: int, minute: int, tz: str) -> float:
    """Simulated UTC seconds for a local wall-clock time on simulated day `day` (DST handled by zoneinfo)."""
    local_day = (CLOCK_BASE + timedelta(days=day)).date()
    local = datetime(local_day.year, local_day.month, local_day.day, hour, minute, tzinfo=ZoneInfo(tz))
    return (local.astimezone(UTC) - CLOCK_BASE).total_seconds()


def _json(payload: bytes) -> dict:
    try:
        body = json.loads(payload)
    except (ValueError, TypeError):
        return {}
    return body if isinstance(body, dict) else {}


def sim_iso(seconds: float) -> str:
    return (CLOCK_BASE + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- planning ----------------------------------------------------------------------------------------------------------


def load_venues(path: Path) -> list[dict]:
    venues = load_json(path)["venues"]
    for v in venues:
        for key in ("id", "lat", "lon", "country", "timezone"):
            if key not in v:
                raise SystemExit(f"venue entry without '{key}' in {path.name}")
    return venues


def build_pools(profile: dict, venues: list[dict]) -> tuple[dict, dict]:
    """Return (pool per key, zipf cumulative per key). Key is a region for A and a country for B."""
    geo = profile["geography"]
    pools: dict[str, list[dict]] = {}
    if geo["mode"] == "concentrated":
        regions = list(dict.fromkeys(v["region"] for v in venues if v.get("region")))[: geo["regions_top_k"]]
        if len(regions) < geo["regions_top_k"]:
            raise SystemExit(f"venue file has {len(regions)} regions, profile needs {geo['regions_top_k']}")
        shared = [v for v in venues if v.get("region") in regions][: geo["venue_pool"]]
        for region in regions:
            pools[region] = shared  # one shared pool gives the overlapping destinations of Profile A
        cums = {region: zipf_cumulative(len(shared), geo["zipf_s"]) for region in regions}
        return pools, cums
    cums = {}
    missing = []
    for country in geo["countries"]:
        rows = [v for v in venues if v["country"] == country]
        if not rows:
            missing.append(country)
            continue
        pools[country] = rows
        cums[country] = zipf_cumulative(len(rows), geo["zipf_s"])
    if missing:
        raise SystemExit(f"venue file has no venues for countries: {', '.join(missing)}")
    return pools, cums


def plan_user(
    cfg: dict, profile_key: str, days: int, seed: str, index: int, pools: dict, cums: dict, venues_key: list[str]
) -> dict:
    profile = cfg["profiles"][profile_key]
    models = cfg["reused_models"]
    bt, geo_model = models["besttime_demand"], models["geofence_presence"]
    month = days / cfg["common"]["days_per_month"]
    keys = venues_key
    key = keys[index % len(keys)]
    pool, cum = pools[key], cums[key]
    rng = random.Random(f"{seed}|{profile_key}|{days}|user|{index}")
    label = f"syn-{profile_key[0]}-{index + 1:03d}"
    support_fallback = profile["provider_support"]["supported_share_fallback"]
    visits_n = stochastic_round(rng, profile["geofence"]["visits_per_user_per_month"] * month)
    avg_visit_s = profile["geofence"]["avg_visit_hours"] * 3600
    cache_hit = profile["geofence"]["cache_hit_rate"]
    refresh_per_month = (
        geo_model["regional_recentres_per_user_per_month"] + geo_model["intercity_trips_per_user_per_month"]
    )
    refresh_p = min(1.0, refresh_per_month / max(geo_model["visits_per_user_per_month"], 1))
    crowd_user = rng.random() < bt["crowd_share"]

    events: list[dict] = []
    visits = []
    for _ in range(visits_n):
        v = pool[zipf_index(rng, cum)]
        day = rng.randrange(days)
        hour = rng.choice(LOCAL_HOURS)
        start = local_to_sim_seconds(day, hour, rng.randrange(60), v["timezone"])
        visit_s = avg_visit_s * rng.uniform(0.5, 1.5)
        visits.append((start, visit_s, v))

    for start, visit_s, v in visits:
        lat = v["lat"] + rng.uniform(-0.005, 0.005)
        lon = v["lon"] + rng.uniform(-0.005, 0.005)
        events.append(
            _ev(
                start,
                "nearby_search",
                "GET",
                f"{API}/destinations",
                {"lat": round(lat, 6), "lon": round(lon, 6), "radius_m": 10000},
                None,
                label,
                v["id"],
            )
        )
        events.append(
            _ev(start + 5, "destination_detail", "GET", f"{API}/destinations/{v['id']}", None, None, label, v["id"])
        )
        if rng.random() < refresh_p:
            for cell in neighbour_cells(v["lat"], v["lon"]):
                events.append(_geo(start + 10, cell, rng.random() < cache_hit, label, v["id"]))
        else:
            events.append(_geo(start + 10, cell_id(v["lat"], v["lon"]), rng.random() < cache_hit, label, v["id"]))
        submissions = 1 + max(0, math.floor(visit_s / HEARTBEAT_S) - 1)
        for k in range(submissions):
            kind = "presence_confirmed" if k == 0 else "presence_heartbeat"
            at = start + PRESENCE_MIN_DWELL_S if k == 0 else start + PRESENCE_MIN_DWELL_S + k * HEARTBEAT_S
            events.append(_presence(at, kind, v, label, index))

    lookups = (
        stochastic_round(rng, bt["lookups_per_user_per_month"] * profile["demand"]["lookups_mult"] * month)
        if crowd_user
        else 0
    )
    week_share = profile["demand"]["week_share"]
    # Requests without a visit (no visits in the period) use a venue from the user's pool at a random time.
    for _ in range(lookups):
        start, v = _anchor(rng, visits, pool, cum)
        at = start + rng.uniform(60, 1800)
        supported = v["besttime_supported"] if "besttime_supported" in v else rng.random() < support_fallback
        # The app sends fetch=demand only when the user opens one destination (Android CrowdRepositories), so every
        # planned crowd lookup is such an open. The server decides whether the provider is called (cache first).
        if rng.random() < week_share:
            events.append(
                _ev(
                    at,
                    "typical_week",
                    "GET",
                    f"{API}/crowds/typical-week",
                    {"destination_id": v["id"], "fetch": "demand"},
                    None,
                    label,
                    v["id"],
                    supported=supported,
                )
            )
        else:
            events.append(
                _ev(
                    at,
                    "crowd_conditions",
                    "GET",
                    f"{API}/crowds/conditions",
                    {"destination_id": v["id"], "fetch": "demand"},
                    None,
                    label,
                    v["id"],
                    supported=supported,
                )
            )

    qn = stochastic_round(rng, profile["demand"]["quiet_nearby_per_user_per_month"] * month)
    for _ in range(qn):
        start, v = _anchor(rng, visits, pool, cum)
        events.append(
            _ev(
                start + rng.uniform(60, 1800),
                "quiet_nearby_cache",
                "GET",
                f"{API}/quiet-nearby",
                {"destination_id": v["id"]},
                None,
                label,
                v["id"],
            )
        )

    events.sort(key=lambda e: (e["t"], e["kind"], json.dumps(e["params"] or {}, sort_keys=True)))
    # A device can revalidate a cell only after it fetched that cell once. Revalidation therefore needs an earlier
    # request for the same cell by the same user, and then happens with the profile's cache-hit probability.
    seen_cells: set[str] = set()
    for e in events:
        if e["kind"] == "geofence_cell":
            cell = e["params"]["cell"]
            e["revalidate"] = cell in seen_cells and rng.random() < cache_hit
            seen_cells.add(cell)
    for n, e in enumerate(events):
        e["seq"] = n
    return {
        "label": label,
        "home_key": key,
        "events": events,
        "visits": len(visits),
        "crowd_user": crowd_user,
        "lookups": lookups,
        "quiet_nearby": qn,
    }


def _anchor(rng: random.Random, visits: list, pool: list[dict], cum: list[float]) -> tuple[float, dict]:
    if visits:
        start, _, v = visits[rng.randrange(len(visits))]
        return start, v
    return 0.0, pool[zipf_index(rng, cum)]


def _ev(t, kind, method, path, params, body, label, venue, supported=None) -> dict:
    return {
        "t": round(t, 3),
        "kind": kind,
        "method": method,
        "path": path,
        "params": params,
        "body": body,
        "user": label,
        "venue_id": str(venue),
        "supported": supported,
        "revalidate": False,
        "fill": [],
    }


def _geo(t, cell, revalidate, label, venue) -> dict:
    e = _ev(t, "geofence_cell", "GET", f"{API}/geofences", {"cell": cell}, None, label, venue)
    e["revalidate"] = revalidate
    return e


def _presence(t, kind, venue: dict, label: str, index: int) -> dict:
    event_type = "confirmed_presence" if kind == "presence_confirmed" else "presence_heartbeat"
    body = {
        "venue_id": str(venue["id"]),
        "event_id": str(uuid.uuid5(UUID_NS, f"{label}|{t}|{venue['id']}")),
        "event_type": event_type,
        "accuracy_band": "high",
        "boundary_version": None,
        "observation_window": None,
    }
    e = _ev(t, kind, "POST", f"{API}/crowds/presence", None, body, label, venue["id"])
    e["fill"] = ["boundary_version", "observation_window"]
    return e


def build_plan(profile_key: str, days: int, seed: str, venues: list[dict], cfg: dict) -> dict:
    profile = cfg["profiles"][profile_key]
    pools, cums = build_pools(profile, venues)
    if profile["geography"]["mode"] == "concentrated":
        keys = list(pools.keys())
    else:
        keys = profile["geography"]["countries"]
    users = [plan_user(cfg, profile_key, days, seed, i, pools, cums, keys) for i in range(profile["users"])]
    country_of = {str(v["id"]): v["country"] for v in venues}
    for u in users:
        if profile["geography"]["mode"] == "dispersed":
            u["country"] = u["home_key"]  # the user's own country; every venue of the user is in it
        else:
            first = next(e for e in u["events"] if e["venue_id"] in country_of)
            u["country"] = country_of[first["venue_id"]]
        del u["home_key"]
    summary = summarise(users, profile_key, days, seed)
    return {
        "schema": "rova-sprint4-5-synthetic-plan/1",
        "profile": profile_key,
        "days": days,
        "seed": seed,
        "clock_base_utc": CLOCK_BASE.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": summary,
        "users": users,
    }


def summarise(users: list[dict], profile_key: str, days: int, seed: str) -> dict:
    kinds = Counter(e["kind"] for u in users for e in u["events"])
    presence = [e for u in users for e in u["events"] if e["kind"].startswith("presence")]
    lookups = [e for u in users for e in u["events"] if e["kind"] in ("crowd_conditions", "typical_week")]
    return {
        "active_users": len(users),
        "users_by_country": dict(Counter(u["country"] for u in users)),
        "events_by_kind": dict(sorted(kinds.items())),
        "events_total": sum(kinds.values()),
        "visits_total": sum(u["visits"] for u in users),
        "crowd_users": sum(1 for u in users if u["crowd_user"]),
        "crowd_lookups_total": len(lookups),
        "lookups_unsupported_venue": sum(1 for e in lookups if e["supported"] is False),
        "distinct_venues": len({e["venue_id"] for u in users for e in u["events"]}),
        "presence_submissions": len(presence),
        "heartbeats": sum(1 for e in presence if e["kind"] == "presence_heartbeat"),
        "users_with_presence": sum(1 for u in users if any(e["kind"].startswith("presence") for e in u["events"])),
        "profile": profile_key,
        "days": days,
        "seed": seed,
    }


# --- replay ------------------------------------------------------------------------------------------------------------


def _percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)], 2)


def _error_code(payload: bytes) -> str | None:
    try:
        body = json.loads(payload)
    except (ValueError, TypeError):
        return None
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict) and isinstance(err.get("code"), str):
            return err["code"]
        if isinstance(body.get("code"), str):
            return body["code"]
    return None


def send(base: str, method: str, path: str, params, body, token: str | None, extra: dict | None = None):
    url = base + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    headers.update(extra or {})
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - base URL is loopback-checked by run
            status, payload, hdrs = resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as exc:
        status, payload, hdrs = exc.code, exc.read(), exc.headers
    except (urllib.error.URLError, TimeoutError, OSError):
        status, payload, hdrs = 0, b"", {}
    return status, payload, hdrs, (time.perf_counter() - started) * 1000


def numeric_delta(before, after, prefix: str = "") -> dict[str, float]:
    """Numeric leaves that changed between two JSON documents. Only paths and numbers are kept."""
    out: dict[str, float] = {}
    if isinstance(before, dict) and isinstance(after, dict):
        for k in set(before) | set(after):
            out.update(numeric_delta(before.get(k), after.get(k), f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(before, (int, float)) and isinstance(after, (int, float)) and not isinstance(before, bool):
        if after != before:
            out[prefix] = round(after - before, 6)
    elif isinstance(after, (int, float)) and not isinstance(after, bool) and before is None:
        out[prefix] = after
    return out


def fetch_usage(base: str, admin_token: str | None):
    if not admin_token:
        return None
    status, payload, _, _ = send(base, "GET", f"{API}/internal/admin/besttime/usage", None, None, admin_token)
    return json.loads(payload) if status == 200 else {"_status": status}


def db_delta(before_path: str | None, after_path: str | None) -> dict | None:
    if not (before_path and after_path):
        return None
    before, after = load_json(Path(before_path)), load_json(Path(after_path))
    return {t: after.get(t, 0) - before.get(t, 0) for t in sorted(set(before) | set(after))}


def check_target(base: str, provider_mode: str, allow_non_local: bool) -> None:
    if provider_mode != "mock":
        raise SystemExit("refused: --provider-mode must be 'mock' (zero BestTime requests)")
    host = urllib.parse.urlsplit(base).hostname or ""
    if host not in LOOPBACK and not allow_non_local:
        raise SystemExit("refused: base URL is not loopback; pass --allow-non-local only for a disposable test API")


def _synthetic_address(label: str) -> str:
    """A stable documentation-range style source per synthetic user (RFC 5737 is not used: the proxy trusts any value)."""
    import hashlib

    h = hashlib.sha256(label.encode()).digest()
    return f"10.{h[0]}.{h[1]}.{max(1, h[2])}"


def set_clock(base: str, when: datetime) -> None:
    """Move the harness server clock (test process only) to `when`."""
    offset = int(round((when - datetime.now(UTC)).total_seconds()))
    status, _, _, _ = send(base, "POST", "/__test__/clock", None, {"offset_seconds": offset}, None)
    if status != 200:
        raise SystemExit(f"clock control failed: {status}")


def run_replay(plan: dict, accounts: dict[str, str], base: str, args) -> dict:
    spread_sources = bool(getattr(args, "spread_sources", False))
    simulated = bool(getattr(args, "simulated_clock", False))
    sim: dict = {"now": None}  # simulated instant of the event being sent (simulated-clock mode only)
    boundary: dict[str, str] = {}
    etags: dict[tuple[str, str], str] = {}
    lock = threading.Lock()
    records: list[dict] = []
    contributors: set[str] = set()

    def run_user(user: dict) -> None:
        token = accounts[user["label"]]
        for e in user["events"]:
            body = dict(e["body"]) if e["body"] is not None else None
            if e["kind"].startswith("presence"):
                with lock:
                    bv = boundary.get(e["venue_id"])
                if bv is None:
                    with lock:
                        records.append({"kind": e["kind"], "status": "skipped_no_boundary", "ms": 0.0, "bytes": 0})
                    continue
                body["boundary_version"] = bv
                body["observation_window"] = _floor_300((sim["now"] or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ"))
            extra = {}
            cell = e["params"].get("cell") if e["params"] and e["kind"] == "geofence_cell" else None
            if cell and e["revalidate"] and (user["label"], cell) in etags:
                extra["If-None-Match"] = etags[(user["label"], cell)]
            if spread_sources:
                extra = {**extra, "X-Forwarded-For": _synthetic_address(user["label"])}
            status, payload, hdrs, ms = send(base, e["method"], e["path"], e["params"], body, token, extra)
            if cell and status == 200:
                with lock:
                    if hdrs.get("ETag"):
                        etags[(user["label"], cell)] = hdrs.get("ETag")
                    for item in _json(payload).get("venues", []):
                        if isinstance(item, dict) and "venue_id" in item and "boundary_version" in item:
                            boundary[str(item["venue_id"])] = item["boundary_version"]
            rec = {
                "kind": e["kind"],
                "status": status,
                "ms": ms,
                "bytes": len(payload),
                "error_code": _error_code(payload) if status >= 400 else None,
            }
            if e["kind"] == "quiet_nearby_cache" and status == 200:
                data = _json(payload)
                rec["availability"] = data.get("availability")
                rec["alternatives"] = len(data.get("alternatives", []))
                rec["origin_crowd_known"] = data.get("origin_crowd") is not None
                # Sprint 4.5 DEF-06: the object is always present; usable means it carries a current level.
                origin = data.get("origin_crowd") or {}
                rec["origin_crowd_usable"] = (
                    origin.get("status") in ("observed", "estimated") and origin.get("level") is not None
                )
            if e["kind"] in ("crowd_conditions", "typical_week") and status == 200:
                data = _json(payload)
                items = [i for i in data.get("items", []) if isinstance(i, dict)]
                rec["sources"] = [i.get("source") for i in items]
                rec["statuses"] = [i.get("status") for i in items]
                rec["reasons"] = [str(i.get("reason")) for i in items if i.get("status") == "unavailable"]
                fr = data.get("freshness") or {}
                rec["freshness"] = ["as_of_known" if fr.get("as_of") else "as_of_unknown"]
            if e["kind"].startswith("presence") and status == 200:
                rec["presence_status"] = _json(payload).get("status")
                if rec["presence_status"] == "accepted":
                    with lock:
                        contributors.add(user["label"])
            with lock:
                records.append(rec)

    if not simulated:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(run_user, plan["users"]))
    else:
        # Sprint 4.5 simulated clock: every event runs at its own planned instant, in global time order, so the
        # daily and monthly BestTime windows, live freshness, cooldowns and presence expiry see simulated time.
        base_dt = datetime.fromisoformat(plan["clock_base_utc"].replace("Z", "+00:00"))
        ordered = sorted(
            ((float(e["t"]), u["label"], e) for u in plan["users"] for e in u["events"]), key=lambda x: x[0]
        )
        current = None
        for t, label, e in ordered:
            when = base_dt + timedelta(seconds=t)
            if current != when:
                set_clock(base, when)
                current = when
            sim["now"] = when
            run_user({"label": label, "events": [e]})
        sim["now"] = None
        set_clock(base, datetime.now(UTC))  # back to real time before the caller's next step
    return {"records": records, "contributors": sorted(contributors)}


def _floor_300(iso: str) -> str:
    t = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    return t.replace(minute=t.minute - t.minute % 5, second=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def aggregate(records: list[dict], contributors: list[str]) -> dict:
    by_kind: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        by_kind[r["kind"]].append(r)
    per_kind = {}
    for kind, rows in sorted(by_kind.items()):
        ok = [r for r in rows if isinstance(r.get("status"), int) and 200 <= r["status"] < 300]
        lat = [r["ms"] for r in rows if isinstance(r.get("status"), int) and r["status"] > 0]
        per_kind[kind] = {
            "count": len(rows),
            "status_histogram": dict(Counter(str(r["status"]) for r in rows)),
            "success_rate": round(len(ok) / len(rows), 4) if rows else None,
            "p50_ms": _percentile(lat, 50),
            "p95_ms": _percentile(lat, 95),
            "p99_ms": _percentile(lat, 99),
            "mean_response_bytes": round(sum(r.get("bytes", 0) for r in rows) / len(rows), 1) if rows else None,
            "error_codes": dict(Counter(r["error_code"] for r in rows if r.get("error_code"))),
        }
    qn = [r for r in by_kind.get("quiet_nearby_cache", []) if r.get("status") == 200]
    cond = by_kind.get("crowd_conditions", []) + by_kind.get("typical_week", [])
    src = Counter(str(s) for r in cond for s in r.get("sources", []) if r.get("status") == 200)
    status_mix = Counter(str(s) for r in cond for s in r.get("statuses", []) if r.get("status") == 200)
    reason_mix = Counter(s for r in cond for s in r.get("reasons", []) if r.get("status") == 200)
    fresh = Counter(f for r in cond for f in r.get("freshness", []) if r.get("status") == 200 and f)
    presence_status = Counter(
        str(r.get("presence_status") or f"http_{r.get('status')}") for r in records if r["kind"].startswith("presence")
    )
    cells = by_kind.get("geofence_cell", [])
    qn_success = sum(1 for r in qn if r.get("availability") == "available" and r.get("alternatives", 0) > 0)
    qn_availability = dict(Counter(str(r.get("availability")) for r in qn))
    qn_alternatives = [r.get("alternatives", 0) for r in qn]
    return {
        "application_requests": len(records),
        "destination_detail_requests": len(by_kind.get("destination_detail", [])),
        "nearby_searches": len(by_kind.get("nearby_search", [])),
        "quiet_nearby_requests": len(by_kind.get("quiet_nearby_cache", [])),
        "quiet_nearby_recommendation_success_rate": round(qn_success / len(qn), 4) if qn else None,
        "quiet_nearby_fallback_rate": round(sum(1 for r in qn if r.get("availability") != "available") / len(qn), 4)
        if qn
        else None,
        "quiet_nearby_availability_histogram": qn_availability,
        "quiet_nearby_mean_alternatives": round(sum(qn_alternatives) / len(qn_alternatives), 2) if qn else None,
        "quiet_nearby_origin_crowd_known_share": round(sum(1 for r in qn if r.get("origin_crowd_known")) / len(qn), 4)
        if qn
        else None,
        "quiet_nearby_origin_usable_evidence_share": round(
            sum(1 for r in qn if r.get("origin_crowd_usable")) / len(qn), 4
        )
        if qn
        else None,
        "geofence_cell_requests": len(cells),
        "geofence_cell_304": sum(1 for r in cells if r.get("status") == 304),
        "geofence_cell_http_cache_hit_rate": round(sum(1 for r in cells if r.get("status") == 304) / len(cells), 4)
        if cells
        else None,
        "presence_submissions_sent": sum(1 for r in records if r["kind"].startswith("presence")),
        "presence_skipped_no_boundary": sum(1 for r in records if r.get("status") == "skipped_no_boundary"),
        "presence_status_histogram": dict(presence_status),
        "heartbeats_sent": sum(1 for r in records if r["kind"] == "presence_heartbeat"),
        "unique_contributors": len(contributors),
        "crowd_source_histogram": dict(src),
        "crowd_status_histogram": dict(status_mix),
        "crowd_unavailable_reason_histogram": dict(reason_mix),
        "crowd_freshness_histogram": dict(fresh),
        "rate_limited_429": sum(1 for r in records if r.get("status") == 429),
        "per_kind": per_kind,
    }


def cmd_plan(args) -> int:
    cfg = load_json(HERE / "profiles.json")
    venues = load_venues(Path(args.venues))
    plan = build_plan(args.profile, args.days, args.seed, venues, cfg)
    Path(args.out).write_text(json.dumps(plan, separators=(",", ":")), encoding="utf-8")
    print(json.dumps(plan["summary"], sort_keys=True))
    return 0


def cmd_run(args) -> int:
    plan = load_json(Path(args.plan))
    if args.dry_run:
        counts = Counter(e["kind"] for u in plan["users"] for e in u["events"])
        print(json.dumps({"dry_run": True, "requests_planned": sum(counts.values()), "by_kind": dict(counts)}))
        return 0
    check_target(args.base_url, args.provider_mode, args.allow_non_local)
    if not args.out:
        raise SystemExit("--out is required for a replay")
    raw = load_json(Path(args.accounts))
    accounts = {a["label"]: a["token"] for a in raw}
    missing = [u["label"] for u in plan["users"] if u["label"] not in accounts]
    if missing:
        raise SystemExit(f"accounts file lacks {len(missing)} plan labels")
    base = args.base_url.rstrip("/")
    admin_token = Path(args.admin_token_file).read_text(encoding="utf-8").strip() if args.admin_token_file else None
    usage_before = fetch_usage(base, admin_token)
    started = time.time()
    result = run_replay(plan, accounts, base, args)
    wall = round(time.time() - started, 2)
    usage_after = fetch_usage(base, admin_token)
    metrics = aggregate(result["records"], result["contributors"])
    metrics.update(
        {
            "contributor_labels": result["contributors"],
            "profile": plan["profile"],
            "days": plan["days"],
            "seed": plan["seed"],
            "plan_summary": plan["summary"],
            "wall_seconds": wall,
            "workers": args.workers,
            "provider_mode": args.provider_mode,
            "base_url_host": urllib.parse.urlsplit(base).hostname,
            "provider_usage_delta": numeric_delta(usage_before, usage_after) if usage_before is not None else None,
            "db_write_delta": db_delta(args.db_snapshot_before, args.db_snapshot_after),
            "limitations": [
                "compressed replay: hour-based rate limits and time-based cache TTLs are not reproduced",
                "provider_usage_delta is the mock provider ledger only when the API runs with the mock provider",
            ],
        }
    )
    Path(args.out).write_text(json.dumps(metrics, indent=1, sort_keys=True), encoding="utf-8")
    print(json.dumps({"requests": metrics["application_requests"], "wall_seconds": wall, "out": str(args.out)}))
    return 0


def cmd_cleanup(args) -> int:
    check_target(args.base_url, "mock", args.allow_non_local)
    base = args.base_url.rstrip("/")
    accounts = load_json(Path(args.accounts))
    statuses: Counter[str] = Counter()
    per_label = {}
    for a in accounts:
        status, _, _, _ = send(base, "POST", f"{API}/me/delete", None, {"confirm": "DELETE"}, a["token"])
        per_label[a["label"]] = status
        statuses[str(status)] += 1
    Path(args.out).write_text(
        json.dumps({"deleted_status": dict(statuses), "per_label": per_label}, indent=1), encoding="utf-8"
    )
    print(json.dumps({"accounts": len(accounts), "status": dict(statuses), "out": str(args.out)}))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("plan")
    p.add_argument("--profile", choices=["A_concentrated", "B_dispersed"], required=True)
    p.add_argument("--days", type=int, choices=[7, 30], required=True)
    p.add_argument("--seed", default="20261227")
    p.add_argument("--venues", required=True, help="ranked venue JSON from the catalogue selection (agent C2)")
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_plan)

    r = sub.add_parser("run")
    r.add_argument("--plan", required=True)
    r.add_argument("--base-url", default="http://127.0.0.1:8000")
    r.add_argument("--accounts", help="JSON list of {label, token}; keep outside the repository")
    r.add_argument("--admin-token-file", default=None, help="optional file holding an admin token for the usage report")
    r.add_argument("--provider-mode", default="", help="must be 'mock'")
    r.add_argument("--allow-non-local", action="store_true")
    r.add_argument("--workers", type=int, default=4)
    r.add_argument(
        "--simulated-clock",
        action="store_true",
        help="sequential replay on a controlled harness clock (Sprint 4.5 clock fix); harness server only",
    )
    r.add_argument(
        "--spread-sources",
        action="store_true",
        help="send each synthetic user from its own X-Forwarded-For address (needs a trusted loopback proxy, E-06)",
    )
    r.add_argument("--db-snapshot-before")
    r.add_argument("--db-snapshot-after")
    r.add_argument("--out", help="metrics JSON, outside the repository (required unless --dry-run)")
    r.add_argument("--dry-run", action="store_true", help="count planned requests without any network call")
    r.set_defaults(fn=cmd_run)

    c = sub.add_parser("cleanup")
    c.add_argument("--base-url", default="http://127.0.0.1:8000")
    c.add_argument("--accounts", required=True)
    c.add_argument("--allow-non-local", action="store_true")
    c.add_argument("--out", required=True)
    c.set_defaults(fn=cmd_cleanup)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
