"""Sprint 4.5 Stage H: defensive checks against the isolated `sprint4_5_harness.py` server only.

  scripts/with_local_pg.sh .venv/bin/python scripts/sprint4_5_security.py --out <dir outside git>

Probes use synthetic accounts. Results hold statuses, error codes and counts; never tokens, headers or settings.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import re
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
import jwt

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sprint4_5_journeys as journeys  # noqa: E402
from sprint4_5_harness import BACKEND, DEFAULT_WORKDIR, Harness  # noqa: E402
from sprint4_5_journeys import ANCHORS, API, Run, drive  # noqa: E402

# Distinctive values that must never appear in the server log.
MARK_LAT, MARK_LON = "18.93987654", "72.83554321"
NIL = "00000000-0000-4000-8000-000000000000"
# Public by design with optional sign-in; the OpenAPI document still lists BearerAuth on them without `{}`.
OPTIONAL_AUTH = {
    ("GET", "/api/v1/explore"),
    ("GET", f"/api/v1/destinations/{NIL}"),
    ("GET", "/api/v1/local-awareness"),
    ("GET", "/api/v1/crowds/conditions"),
    ("GET", "/api/v1/crowds/typical-week"),
    ("GET", "/api/v1/quiet-nearby"),
    ("GET", "/api/v1/footprints/community"),
    ("GET", f"/api/v1/media/{NIL}"),
    ("POST", "/api/v1/support"),
    ("GET", "/api/v1/plans"),
}


def operations() -> list[tuple[str, str, bool]]:
    """(method, path with placeholders filled, needs a credential) from the served application."""
    sys.path.insert(0, str(BACKEND))
    from app.main import app

    out = []
    for path, item in app.openapi()["paths"].items():
        for method, op in item.items():
            security = op.get("security") or []
            required = bool(security) and {} not in security
            filled = re.sub(r"\{(\w+)\}", lambda m: "low" if m.group(1) == "kind" else NIL, path)
            out.append((method.upper(), filled, required))
    return out


def cursor(data: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).decode().rstrip("=")


async def auth(x: Run) -> None:
    ops = operations()
    protected = [(m, p) for m, p, required in ops if required and (m, p) not in OPTIONAL_AUTH]
    for label, headers in (("no token", {}), ("garbage token", {"Authorization": "Bearer abc.def.ghi"})):
        wrong = []
        for i, (method, path) in enumerate(protected):
            if i % 20 == 0:
                await x.test("reset")
            r = await x.call(method, path, headers=headers, json={} if method in ("POST", "PUT", "PATCH") else None)
            if r.status_code != 401:
                wrong.append(f"{method} {path} -> {r.status_code}")
        x.check(f"{len(protected)} protected operations refuse {label}", not wrong, wrong)
    await x.test("reset")
    u = await x.sign_in("h-user")
    admin = [(m, p) for m, p, _ in ops if "/internal/admin" in p]
    wrong = []
    for method, path in admin:
        r = await x.call(method, path, u, json={} if method in ("POST", "PUT", "PATCH") else None)
        if r.status_code not in (403, 422):
            wrong.append(f"{method} {path} -> {r.status_code}")
        if r.status_code == 422 and method == "GET":
            wrong.append(f"{method} {path} -> 422 before authorization")
    x.check(f"{len(admin)} admin operations refuse a normal account", not wrong, wrong)
    for headers in ({}, {"X-Service-Key": "not-a-key"}):
        r = await x.call("POST", f"{API}/ingest/crowd-readings", headers=headers, json={"readings": []})
        x.check("crowd ingestion refuses without a valid service key", r.status_code in (401, 422), r.status_code)

    # Forged and expired access tokens.
    claims = jwt.decode(u["headers"]["Authorization"].split()[1], options={"verify_signature": False})
    forged = {
        "alg none": jwt.encode(claims, None, algorithm="none"),
        "other key": jwt.encode(claims, "k" * 40, algorithm="HS256"),
        "other subject": u["headers"]["Authorization"].split()[1][:-3] + "AAA",
    }
    for label, token in forged.items():
        r = await x.call("GET", f"{API}/me", headers={"Authorization": f"Bearer {token}"})
        x.check(f"forged token ({label}) refused", r.status_code == 401, r.status_code)
    previous = (await x.test("settings", access_token_ttl_seconds=1))["previous"]
    short = await x.sign_in("h-expiry")
    await asyncio.sleep(2.2)
    r = await x.call("GET", f"{API}/me", short)
    x.check("expired access token refused", r.status_code == 401 and r.json()["code"] == "token_expired", r.status_code)
    await x.test("settings", **previous)
    s = await x.sign_in("h-session")
    r1 = await x.call("POST", f"{API}/auth/refresh", json={"refresh_token": s["refresh"]})
    r2 = await x.call("POST", f"{API}/auth/refresh", json={"refresh_token": s["refresh"]})
    x.check("refresh token reuse refused", r1.status_code == 200 and r2.status_code == 401, r2.status_code)
    r = await x.call("GET", f"{API}/me", s)
    x.check("refresh reuse revokes the session", r.status_code == 401, r.status_code)
    out = await x.sign_in("h-logout")
    await x.call("POST", f"{API}/auth/logout", out)
    r = await x.call("GET", f"{API}/me", out)
    x.check("logout revokes the access token", r.status_code == 401, r.status_code)


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


async def access(x: Run) -> None:
    a, b = await x.sign_in("h-a"), await x.sign_in("h-b")
    venue = (await x.crowd_venues(1))[0]
    await x.authorize(a)
    await x.call("PUT", f"{API}/me/consents/crowd_alerts", a, json={"granted": True, "policy_version": "t"})
    alert = await x.call("POST", f"{API}/crowd-alerts", a, json={"destination_id": venue["id"], "trigger_level": "low"})
    foot = await x.call(
        "POST",
        f"{API}/footprints",
        a,
        json={
            "destination_id": venue["id"],
            "current_lat": venue["lat"],
            "current_lon": venue["lon"],
            "accuracy_m": 10,
            "observed_at": datetime.now(UTC).isoformat(),
        },
    )
    await x.call("PUT", f"{API}/wishlist/{venue['id']}", a)
    x.check("fixtures for cross-account checks", alert.status_code < 300 and foot.status_code < 300,
            [alert.status_code, foot.status_code, foot.text[:200]])  # fmt: skip
    r = await x.call("DELETE", f"{API}/crowd-alerts/{alert.json()['id']}", b)
    x.check("B cannot delete A's alert", r.status_code == 404, r.status_code)
    fid = foot.json().get("id") or foot.json().get("footprint", {}).get("id")
    r = await x.call("PATCH", f"{API}/footprints/{fid}", b, json={"review": "x"})
    x.check("B cannot edit A's footprint", r.status_code in (403, 404), r.status_code)
    r = await x.call("DELETE", f"{API}/footprints/{fid}", b)
    x.check("B cannot delete A's footprint", r.status_code in (403, 404), r.status_code)
    for path in ("/wishlist", "/footprints", "/crowd-alerts", "/notifications", "/me/export"):
        r = await x.call("GET", f"{API}{path}", b)
        leaked = [k for k in (a["id"], alert.json()["id"], fid) if k in r.text]
        x.check(f"B's {path} shows nothing of A's", r.status_code == 200 and not leaked, [r.status_code, leaked])

    lat, lon = ANCHORS["mumbai"]
    for path in (
        f"{API}/explore/hidden-gems?lat={lat}&lon={lon}",
        f"{API}/crowds/predictions?destination_id={venue['id']}",
        f"{API}/maps/terrain/manifest?region_id={NIL}",
    ):
        r = await x.call("GET", path, b)
        x.check(f"Free account refused {path.split('?')[0]}", r.status_code == 403, r.status_code)
        r = await x.call("GET", path + "&plan=plus&plus=true", b, headers={"X-Plan": "plus"})
        x.check(f"client-claimed plan ignored {path.split('?')[0]}", r.status_code == 403, r.status_code)

    # Sensitive fields in responses.
    bodies = ""
    for path in (f"{API}/me", f"{API}/me/export", f"{API}/destinations/{venue['id']}",
                 f"{API}/me/location-authorization"):  # fmt: skip
        bodies += (await x.call("GET", path, a)).text
    keys = set(re.findall(r'"([a-z_]+)":', bodies))
    bad = sorted(
        k for k in keys if re.search(r"hash|secret|token|password|google_sub|^sub$|private_key|contributor_id", k)
    )
    x.check("no secret or identifier-hash fields in responses", not bad, bad)

    # Public community reporting.
    r = await x.call(
        "POST",
        f"{API}/crowds/observations",
        a,
        json={
            "observations": [{"lat": lat, "lon": lon, "accuracy_m": 10, "observed_at": datetime.now(UTC).isoformat()}]
        },
    )
    x.check("coordinate observations disabled by default", r.status_code == 503, r.status_code)
    r = await x.community(venue["id"])
    x.check("community presence display disabled by default", r.get("reason") == "display_disabled", r)


async def inputs(x: Run) -> None:
    u = await x.sign_in("h-input")
    venue = (await x.crowd_venues(1))[0]
    lat, lon = ANCHORS["mumbai"]
    probes: list[tuple[str, str, str, dict]] = [
        ("tampered fetch value", "GET", f"/crowds/conditions?destination_id={venue['id']}&fetch=DEMAND", {}),
        ("demand with bbox", "GET", "/crowds/conditions?bbox=72.8,18.9,72.9,19.0&fetch=demand", {}),
        (
            "demand for two venues",
            "GET",
            f"/crowds/conditions?destination_id={venue['id']}&destination_id={NIL}&fetch=demand",
            {},
        ),
        (
            "101 destination ids",
            "GET",
            "/crowds/conditions?" + "&".join(f"destination_id={uuid.uuid4()}" for _ in range(101)),
            {},
        ),
        ("non-uuid venue", "GET", "/destinations/1%27%20OR%201=1--", {}),
        ("unknown venue", "GET", f"/destinations/{NIL}", {}),
        ("unknown venue demand", "GET", f"/crowds/conditions?destination_id={NIL}&fetch=demand", {}),
        ("SQL text in search", "GET", "/search?q=%27%3B%20DROP%20TABLE%20users%3B--", {}),
        ("SQL text in category", "GET", f"/destinations?lat={lat}&lon={lon}&category=%27%20OR%201=1--", {}),
        ("SQL text in bbox", "GET", "/crowds/heatmap?bbox=1,1,2,2;select", {}),
        ("SQL text in cell", "GET", "/geofences?cell=g1:1:1%27--", {}),
        ("oversized query", "GET", "/search?q=" + "a" * 5000, {}),
        ("radius out of range", "GET", f"/destinations?lat={lat}&lon={lon}&radius_m=999999999", {}),
        ("NaN latitude", "GET", f"/quiet-nearby?lat=nan&lon={lon}", {}),
        (
            "broken JSON",
            "POST",
            "/crowds/presence",
            {"content": b"{not json", "headers": {"Content-Type": "application/json"}},
        ),
        ("wrong types", "POST", "/crowds/presence", {"json": {"venue_id": 5, "event_id": []}}),
        (
            "tampered destinations cursor",
            "GET",
            f"/destinations?lat={lat}&lon={lon}&cursor=" + cursor({"d": "x", "id": "y"}),
            {},
        ),
        ("tampered search cursor", "GET", "/search?q=fort&cursor=" + cursor({"o": "x"}), {}),
        ("tampered footprints cursor", "GET", "/footprints?cursor=" + cursor({"t": "x", "id": "y"}), {}),
        ("tampered regions cursor", "GET", "/maps/regions?cursor=" + cursor({"n": 1, "id": "y"}), {}),
        ("negative search cursor", "GET", "/search?q=fort&cursor=" + cursor({"o": -5}), {}),
        ("NUL byte in search with a position", "GET", f"/search?q=ab%00cd&lat={MARK_LAT}&lon={MARK_LON}", {}),
        ("coordinates in explore", "GET", f"/explore?lat={MARK_LAT}&lon={MARK_LON}", {}),
        ("coordinates in quiet nearby", "GET", f"/quiet-nearby?lat={MARK_LAT}&lon={MARK_LON}&fetch=demand", {}),
        ("coordinates failing validation", "GET", f"/destinations?lat={MARK_LAT}&lon={MARK_LON}&radius_m=1", {}),
    ]
    statuses = {}
    for label, method, path, kw in probes:
        try:
            await x.test("reset")
        except httpx.HTTPError:  # uvicorn drops the kept-alive connection after an unhandled error
            await x.test("reset")
        try:
            r = await x.call(method, API + path, u, **kw)
            statuses[label] = r.status_code
        except Exception as exc:  # noqa: BLE001
            statuses[label] = type(exc).__name__
    try:
        await x.test("reset")
    except httpx.HTTPError:
        await x.test("reset")
    x.note("status per input probe", statuses)
    server_errors = {k: v for k, v in statuses.items() if not isinstance(v, int) or v >= 500}
    x.check("no input probe causes a server error", not server_errors, server_errors)
    x.check("tables intact after injection probes", await x.db.fetchval("select count(*) from users") >= 1)
    x.check("probes made no provider call", await x.provider_calls() == 0, await x.provider_calls())

    # Oversized request bodies.
    sizes = {}
    for mb in (1, 20):
        body = b'{"venue_id":"' + b"a" * (mb * 1024 * 1024) + b'"}'
        for label, user in (("anonymous", None), ("signed in", u)):
            started = time.perf_counter()
            try:
                r = await x.call("POST", f"{API}/crowds/presence", user, content=body,
                                 headers={"Content-Type": "application/json"})  # fmt: skip
                got = {"status": r.status_code, "response_bytes": len(r.content)}
            except httpx.HTTPError as exc:  # the server answered and closed before the body was sent
                got = {"status": type(exc).__name__, "response_bytes": 0}
            sizes[f"{mb} MB {label}"] = {**got, "seconds": round(time.perf_counter() - started, 2)}
    x.note("oversized bodies (status, response size, time)", sizes)
    x.check(
        "oversized bodies are rejected without a server error",
        not [v for v in sizes.values() if isinstance(v["status"], int) and v["status"] >= 500],
    )
    x.check("oversized bodies are refused by size (413)", all(v["status"] == 413 for v in sizes.values()), sizes)


async def limits(x: Run) -> None:
    async def until_429(n: int, call) -> int | None:  # noqa: ANN001
        for i in range(1, n + 1):
            if (await call(i)).status_code == 429:
                return i
        return None

    await x.test("reset")
    u = await x.adult("h-limit")
    venue = (await x.venues("mumbai"))[0]
    first = await until_429(35, lambda i: x.call("POST", f"{API}/crowds/presence", u, json=x.event(venue)))
    x.check("presence limited to 30 per account per hour", first == 31, first)
    first = await until_429(125, lambda i: x.call("GET", f"{API}/crowds/presence?destination_id={venue['venue_id']}"))
    x.check("presence reads limited to 120 per IP per hour", first == 121, first)
    await x.test("reset")
    login = lambda i, h=None: x.call("POST", f"{API}/auth/google", json={"id_token": "x" * 20}, headers=h or {})  # noqa: E731
    first = await until_429(100, login)
    x.check("sign-in is rate limited per IP", first is not None, first)
    x.note("sign-in attempts before 429", first)
    spoofed = await until_429(100, lambda i: login(i, {"X-Forwarded-For": f"203.0.113.{i}"}))
    x.note("with a different X-Forwarded-For per request (loopback is a trusted proxy): first 429", spoofed)

    # DEF-03 authenticated check (Sprint 4.5). A signed-in user asks for paid demand. No proxy is trusted
    # (FORWARDED_ALLOW_IPS=""), so X-Forwarded-For must not change the address the per-IP limit counts against.
    x.h.stop()
    x.h.start(extra={"FORWARDED_ALLOW_IPS": ""})
    venues = await x.crowd_venues(6)
    previous = (await x.test("settings", besttime_ip_hourly_triggers=2))["previous"]
    got = [await x.conditions(v["id"], "demand", user=u) for v in venues[:4]]
    plain = sum(c["source"] == "besttime" for c in got)
    await x.clean()
    spoofed_items = []
    for i, v in enumerate(venues[:4]):
        r = await x.call(
            "GET",
            f"{API}/crowds/conditions?destination_id={v['id']}&fetch=demand",
            u,
            headers={"X-Forwarded-For": f"198.51.100.{i}"},
        )
        spoofed_items.append(r.json()["items"][0])
    spoof = sum(c["source"] == "besttime" for c in spoofed_items)
    x.note("signed-in paid retrievals of 4 venues, per-IP limit 2", {"same address": plain, "spoofed header": spoof})
    x.check(
        "per-IP paid-trigger limit cannot be bypassed with X-Forwarded-For",
        spoof <= plain and plain <= 2,
        [plain, spoof],
    )
    await x.clean()
    # The global budget must hold regardless of addresses.
    await x.test("settings", besttime_forecast_daily_limit=3)
    for i, v in enumerate(venues):
        await x.call(
            "GET",
            f"{API}/crowds/conditions?destination_id={v['id']}&fetch=demand",
            u,
            headers={"X-Forwarded-For": f"192.0.2.{i}"},
        )
    x.check("global daily budget holds with spoofed addresses", await x.credits() <= 3, await x.credits())
    await x.test("settings", besttime_forecast_daily_limit=50, **previous)
    x.h.stop()
    x.h.start()


async def log_review(x: Run) -> None:
    text = x.h.log.read_text(errors="replace")
    counts = {
        "coordinate markers": text.count(MARK_LAT) + text.count(MARK_LON),
        "query strings in access paths": len(re.findall(r'"path": "[^"]*\?', text)),
        "bearer tokens or JWTs": len(re.findall(r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}", text)),
        "synthetic secrets": text.count("sprint45-synthetic-"),
        "mock provider keys": len(re.findall(r"(pri_a{32}|pub_b{32})", text)),
        "tracebacks": text.count("Traceback"),
        "lines": text.count("\n"),
    }
    x.note("server log counts", counts)
    x.check("no coordinates in the server log", counts["coordinate markers"] == 0, counts)
    x.check("no query strings in access lines", counts["query strings in access paths"] == 0)
    x.check(
        "no tokens or secrets in the server log",
        not (counts["bearer tokens or JWTs"] or counts["synthetic secrets"] or counts["mock provider keys"]),
        counts,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_WORKDIR)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    h = Harness(args.out, port=8769, provider_port=8770)
    h.stop()
    h.reset_db()
    h.log.unlink(missing_ok=True)
    h.start()
    x = Run(h)
    probes = {"H-auth": auth, "H-access": access, "H-input": inputs, "H-limits": limits, "H-logs": log_review}
    journeys.LIVE.update(probes)
    try:
        asyncio.run(drive(x, list(probes), True))
    finally:
        h.stop()
    failed = [c for c in x.checks if not c["ok"]]
    report = {
        "run_at": datetime.now(UTC).isoformat(),
        "passed": len(x.checks) - len(failed),
        "failed": len(failed),
        "checks": x.checks,
        "notes": x.notes,
    }
    (args.out / "security.json").write_text(json.dumps(report, indent=1, default=str))
    print(f"passed={report['passed']} failed={report['failed']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
