"""Sprint 4.5 Stage K: failure injection against `sprint4_5_harness.py`. Disposable database, mock BestTime.

The API reaches PostgreSQL through a loopback TCP proxy, so an outage is simulated without touching the cluster.
Run from backend/:

  scripts/with_local_pg.sh .venv/bin/python scripts/sprint4_5_failures.py --out <dir outside git> [K1 ... K10]

Checks state what spec section 16 requires; a failed check is a finding, not a harness error. Results hold statuses,
codes, counts and durations only.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import asyncpg
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sprint4_5_harness import DEFAULT_WORKDIR, PG_HOST, PG_PORT, Harness  # noqa: E402
from sprint4_5_journeys import API, CATALOGUE_TABLES, Run  # noqa: E402

PROXY_PORT = 8771


class TcpProxy:
    """Loopback proxy in front of PostgreSQL. `down` cuts and refuses connections; `stall` stops forwarding."""

    def __init__(self) -> None:
        self.mode = "up"
        self.open: set[socket.socket] = set()
        self.server = socket.create_server((PG_HOST, PROXY_PORT))
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self) -> None:
        while True:
            try:
                client, _ = self.server.accept()
            except OSError:
                return
            if self.mode == "down":
                client.close()
                continue
            upstream = socket.create_connection((PG_HOST, PG_PORT))
            self.open |= {client, upstream}
            for a, b in ((client, upstream), (upstream, client)):
                threading.Thread(target=self._pipe, args=(a, b), daemon=True).start()

    def _pipe(self, src: socket.socket, dst: socket.socket) -> None:
        try:
            while data := src.recv(65536):
                while self.mode == "stall":
                    time.sleep(0.05)
                dst.sendall(data)
        except OSError:
            pass
        for s in (src, dst):
            self._drop(s)

    def _drop(self, s: socket.socket) -> None:
        self.open.discard(s)
        try:
            s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        s.close()

    def set(self, mode: str) -> None:
        self.mode = mode
        if mode == "down":
            for s in list(self.open):
                self._drop(s)


def raw_request(port: int, method: str, path: str, headers: dict, body: bytes = b"", send: int | None = None) -> bytes:
    """Request head and body bytes; `send` truncates the body to model an upload cut short."""
    head = f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\n"
    head += f"Content-Length: {len(body)}\r\n" + "".join(f"{k}: {v}\r\n" for k, v in headers.items())
    return (head + "\r\n").encode() + (body if send is None else body[:send])


async def abandon(x: Run, data: bytes, after_s: float = 0.2, read: int = 0) -> bytes:
    """Send, optionally read a little, then drop the connection."""
    reader, writer = await asyncio.open_connection(PG_HOST, x.h.port)
    writer.write(data)
    await writer.drain()
    got = await reader.read(read) if read else b""
    await asyncio.sleep(after_s)
    writer.transport.abort()
    return got


async def ledger(x: Run) -> dict[str, int]:
    rows = await x.db.fetch("select status, count(*) n from besttime_usage group by status")
    return {r["status"]: r["n"] for r in rows}


async def duplicates(x: Run) -> int:
    return await x.db.fetchval(
        "select count(*) from (select contributor_hash from venue_presence group by 1 having count(*) > 1) d"
    )


async def timed(x: Run, method: str, path: str, user: dict | None = None, **kw: Any) -> dict:
    t0 = time.monotonic()
    try:
        r = await x.call(method, path, user, **kw)
    except httpx.HTTPError as exc:
        return {"status": type(exc).__name__, "code": None, "seconds": round(time.monotonic() - t0, 1)}
    try:
        code = r.json().get("code") if r.status_code >= 400 else None
    except ValueError:
        code = "not_json"
    return {"status": r.status_code, "code": code, "seconds": round(time.monotonic() - t0, 1)}


def kill_and_restart(x: Run) -> None:
    """SIGKILL the API process only, then start a new one; the mock provider keeps running."""
    api_pid, *rest = json.loads(x.h.state.read_text())["pids"]
    os.killpg(api_pid, signal.SIGKILL)
    os.waitpid(api_pid, 0)
    x.h.state.unlink()
    x.h.start(extra=x.extra)
    state = json.loads(x.h.state.read_text())
    state["pids"] += rest
    x.h.state.write_text(json.dumps(state))


# --- Scenarios ------------------------------------------------------------------------------------------------------


async def k1_restart(x: Run) -> None:
    u = await x.adult("k1")
    venues = await x.venues("mumbai")
    event = x.event(venues[0])
    x.check("presence accepted before restart", await x.present(u, event) == "accepted")
    target = (await x.crowd_venues())[0]
    await x.provider(delay=2.0, clear_calls=True)
    path = f"{API}/crowds/conditions?destination_id={target['id']}&fetch=demand"
    task = asyncio.create_task(timed(x, "GET", path, u))
    for _ in range(100):
        if await x.provider_calls():
            break
        await asyncio.sleep(0.05)
    kill_and_restart(x)
    lost = await task
    x.check("request in flight fails as a transport error, not a partial answer", isinstance(lost["status"], str), lost)
    x.check("open reservation survives and still counts", await ledger(x) == {"reserved": 1}, await ledger(x))
    held = await x.credits()
    await x.provider(delay=0.02)
    # The harness's 3 s provider timeout gives the marker 11 s; production's 40 s gives 85 s. Keep it live.
    await x.db.execute("update besttime_inflight set expires_at = now() + interval '85 seconds'")
    again = [await x.conditions(target["id"], "demand", u) for _ in range(3)]
    x.check(
        "retries while the dead process holds the marker never call the provider",
        await x.provider_calls() == 1 and await x.credits() == held,
        {"calls": await x.provider_calls(), "credits": await x.credits()},
    )
    x.check(
        "venue shown as unavailable, not quiet",
        all(c["status"] == "unavailable" and c["level"] is None for c in again),
        [(c["status"], c.get("reason")) for c in again],
    )
    x.check("same event after restart is a duplicate", await x.present(u, event) == "duplicate")
    x.check("one presence record", (await x.rows(u))[0] == 1 and await duplicates(x) == 0)
    # Expire the dead process's marker instead of waiting for it.
    await x.db.execute("update besttime_inflight set expires_at = now() - interval '1 second'")
    still = await x.conditions(target["id"], "demand", u)
    x.check(
        "venue stays held after the marker expires",
        still["status"] == "unavailable" and await x.provider_calls() == 1 and await x.credits() == held,
        {"reason": still.get("reason"), "calls": await x.provider_calls()},
    )
    # The operator's recovery step; a row can be resolved once it is 10 minutes old, so age it instead of waiting.
    await x.db.execute("update besttime_usage set created_at = created_at - interval '11 minutes'")
    row_id = await x.db.fetchval("select id from besttime_usage where status = 'reserved'")
    done = subprocess.run(
        [sys.executable, "scripts/besttime_reconcile.py", "resolve", str(row_id), "--credits", str(held)],
        env=x.h.env(),
        capture_output=True,
    )
    x.check("the open reservation is reconciled", done.returncode == 0, done.returncode)
    recovered = await x.conditions(target["id"], "demand", u)
    x.check("venue recovers once reconciled", recovered["source"] == "besttime", recovered.get("reason"))
    x.check("recovery costs one forecast and at most one live call", await x.provider_calls() <= 3)
    x.note("ledger after recovery", {"status": await ledger(x), "credits": await x.credits()})


async def k2_database(x: Run) -> None:
    u = await x.adult("k2")
    venues = await x.venues("mumbai")
    warm, cold = await x.crowd_venues(2)
    await x.conditions(warm["id"], "demand", u)
    await x.present(u, x.event(venues[0]))
    calls, spent = await x.provider_calls(), await x.credits()
    probes = {
        "healthz": ("GET", "/healthz", None, {}),
        "readyz": ("GET", "/readyz", None, {}),
        "destination": ("GET", f"{API}/destinations/{warm['id']}", u, {}),
        "cached_crowd": ("GET", f"{API}/crowds/conditions?destination_id={warm['id']}", u, {}),
        "demand": ("GET", f"{API}/crowds/conditions?destination_id={cold['id']}&fetch=demand", u, {}),
        "presence": ("POST", f"{API}/crowds/presence", u, {"json": x.event(venues[1])}),
        "withdrawal": (
            "PUT",
            f"{API}/me/location-authorization",
            u,
            {"json": {"granted": False, "disclosure_version": "sprint45-location-v1"}},
        ),
    }
    x.proxy.set("down")
    down = {k: await timed(x, m, p, user, **kw) for k, (m, p, user, kw) in probes.items()}
    x.note("responses with PostgreSQL unreachable", down)
    x.check("liveness stays up", down["healthz"]["status"] == 200, down["healthz"])
    x.check("readiness reports not ready", down["readyz"]["status"] == 503, down["readyz"])
    api = [v for k, v in down.items() if k not in ("healthz", "readyz")]
    x.check("no request claims success", all(v["status"] != 200 for v in api), down)
    x.check("errors use the JSON envelope with a code", all(v["code"] not in (None, "not_json") for v in api), down)
    x.check("no provider call while down", await x.provider_calls() == calls, await x.provider_calls() - calls)
    x.proxy.set("up")
    x.proxy.set("down")
    async with httpx.AsyncClient(base_url=x.h.url, timeout=30) as pooled:
        first = await pooled.get(f"{API}/destinations/{warm['id']}", headers=u["headers"])
        try:
            second = str((await pooled.get("/healthz")).status_code)
        except httpx.HTTPError as exc:
            second = type(exc).__name__
    x.proxy.set("up")
    x.check(
        "a kept-alive connection still works after a 500",
        second == "200",
        {"first": first.status_code, "connection_header": first.headers.get("connection"), "next": second},
    )
    x.check("nothing changed during the outage", await x.rows(u) == (1, 1) and await x.credits() == spent)
    up = {k: await timed(x, m, p, user, **kw) for k, (m, p, user, kw) in probes.items() if k != "presence"}
    x.check("first request after recovery succeeds", all(v["status"] == 200 for v in up.values()), up)
    x.check("retried withdrawal deleted everything", await x.rows(u) == (0, 0), await x.rows(u))

    # A database that accepts connections and never answers.
    x.proxy.set("stall")
    path = f"{API}/destinations/{warm['id']}"
    task = asyncio.create_task(timed(x, "GET", path, u))
    ready = await timed(x, "GET", "/healthz")
    await asyncio.sleep(20)
    still_waiting = not task.done()
    x.proxy.set("up")
    stalled = await task
    x.note("stalled database", {"waiting_after_20s": still_waiting, "request": stalled, "healthz": ready})
    x.check("a stalled database request is bounded by a server timeout under 20 s", not still_waiting, stalled)
    after = await timed(x, "GET", path, u)
    x.check("service recovers after the stall", after["status"] == 200, after)

    await x.db.execute(
        "select pg_terminate_backend(pid) from pg_stat_activity where datname = current_database() "
        "and application_name = 'rova-api'"
    )
    after = await timed(x, "GET", path, u)
    x.check("terminated pool connections are replaced transparently", after["status"] == 200, after)


async def k3_provider(x: Run) -> None:
    venues = await x.crowd_venues(12, "pune")
    u = await x.sign_in("k3")
    cold = iter(venues)
    for mode in ("timeout", "rate_limited", "server_error", "malformed", "unavailable"):
        await x.test("reset")
        await x.provider(forecast=mode, live=mode, clear_calls=True)
        venue, before = next(cold), await x.credits()
        got = await asyncio.gather(*(x.conditions(venue["id"], "demand", u) for _ in range(20)))
        got += [await x.conditions(venue["id"], "demand", u) for _ in range(10)]
        calls, used = await x.provider_calls(), await x.credits() - before
        x.note(
            f"{mode}: 30 demands", {"calls": calls, "credits": used, "reasons": sorted({str(c["reason"]) for c in got})}
        )
        x.check(f"{mode}: 30 demands make at most 1 provider call", calls <= 1, calls)
        x.check(f"{mode}: at most 2 credits reserved or charged", used <= 2, used)
        x.check(
            f"{mode}: never a crowd level, always a reason",
            all(c["status"] == "unavailable" and c["level"] is None and c["reason"] for c in got),
            sorted({c["status"] for c in got}),
        )
    await x.test("reset")
    await x.provider(forecast="ok", live="ok", clear_calls=True)
    ok = await x.conditions(next(cold)["id"], "demand", u)
    x.check("another venue retrieves after recovery", ok["source"] == "besttime", ok.get("reason"))
    x.check("no reservation left open", "reserved" not in await ledger(x), await ledger(x))


async def k4_interrupted(x: Run) -> None:
    u = await x.adult("k4")
    venue = (await x.crowd_venues())[0]
    await x.provider(delay=1.5, clear_calls=True)
    path = f"{API}/crowds/conditions?destination_id={venue['id']}&fetch=demand"
    await abandon(x, raw_request(x.h.port, "GET", path, u["headers"]), after_s=0.5)
    await asyncio.sleep(4)
    await x.provider(delay=0.02)
    calls, spent = await x.provider_calls(), await x.credits()
    status = await ledger(x)
    x.check("abandoned paid request leaves no open reservation", "reserved" not in status, status)
    retry = await x.conditions(venue["id"], "demand", u)
    x.note("retry after abandoned request", {"calls_before": calls, "credits_before": spent, "ledger": status})
    x.check("retry is served or explained", retry["source"] == "besttime" or retry["reason"], retry.get("reason"))
    x.check("retry adds no duplicate charge", await x.credits() <= max(spent, 2), await x.credits())
    markers = await x.db.fetchval("select count(*) from besttime_inflight")
    x.check("no in-flight marker left behind", markers == 0, markers)

    venues = await x.venues("mumbai")
    event = x.event(venues[0])
    body = json.dumps(event).encode()
    await abandon(x, raw_request(x.h.port, "POST", f"{API}/crowds/presence", u["headers"], body, send=40))
    await asyncio.sleep(0.5)
    x.check("half-uploaded presence event stores nothing", await x.rows(u) == (0, 0), await x.rows(u))
    await abandon(x, raw_request(x.h.port, "POST", f"{API}/crowds/presence", u["headers"], body), after_s=0)
    await asyncio.sleep(0.5)
    status = await x.present(u, event)
    x.check("retry after a lost response is accepted once", status in ("duplicate", "accepted"), status)
    x.check("one record, one event hash", await x.rows(u) == (1, 1), await x.rows(u))


async def k5_reservation(x: Run) -> None:
    u = await x.sign_in("k5")
    warm, a, b = await x.crowd_venues(3)
    await x.conditions(warm["id"], "demand", u)
    await x.db.execute(
        "create or replace function sprint45_fail() returns trigger language plpgsql as "
        "$$ begin raise exception 'sprint45 injected failure'; end $$"
    )
    try:
        await x.db.execute(
            "create trigger sprint45_no_insert before insert on besttime_usage execute function sprint45_fail()"
        )
        await x.provider(clear_calls=True)
        path = f"{API}/crowds/conditions?fetch=demand&destination_id="
        got = [await timed(x, "GET", path + a["id"], u) for _ in range(5)]
        x.note("demand while the reservation cannot be written", got)
        x.check("failed reservation sends nothing to the provider", await x.provider_calls() == 0)
        x.check(
            "client gets a coded error or an explained unavailable", all(g["status"] == 200 or g["code"] for g in got)
        )
        cached = await x.conditions(warm["id"], "cache", u)
        x.check("cached information unaffected", cached["source"] == "besttime", cached.get("reason"))
        markers = await x.db.fetchval("select count(*) from besttime_inflight")
        x.check("no in-flight marker left behind", markers == 0, markers)
        await x.db.execute("drop trigger sprint45_no_insert on besttime_usage")

        # The call succeeds but its ledger row cannot be closed.
        await x.db.execute(
            "create trigger sprint45_no_update before update on besttime_usage execute function sprint45_fail()"
        )
        await x.test("reset")
        await x.provider(clear_calls=True)
        before = await x.credits()
        got = [await timed(x, "GET", path + b["id"], u) for _ in range(5)]
        calls, used = await x.provider_calls(), await x.credits() - before
        x.note("demand while the ledger row cannot be closed", {"responses": got, "calls": calls, "credits": used})
        open_rows = (await ledger(x)).get("reserved", 0)
        x.check("every call sent is counted against the budget", open_rows == calls and used >= calls, open_rows)
        x.check("5 retries do not repeat the paid call", calls <= 1, {"calls": calls, "credits_reserved": used})
    finally:
        await x.db.execute("drop trigger if exists sprint45_no_insert on besttime_usage")
        await x.db.execute("drop trigger if exists sprint45_no_update on besttime_usage")
        await x.db.execute("drop function if exists sprint45_fail()")
    await x.test("reset")
    ok = await x.conditions(a["id"], "demand", u)
    x.check("recovers once the ledger is writable", ok["source"] == "besttime", ok.get("reason"))


async def k6_expired(x: Run) -> None:
    u = await x.sign_in("k6")
    venue = (await x.crowd_venues())[0]
    first = await x.conditions(venue["id"], "demand", u)
    x.note("fresh reading", {k: first.get(k) for k in ("status", "source", "basis", "level")})
    await x.db.execute(
        "update besttime_venues set live_fetched_at = now() - interval '3 hours', "
        "live_valid_until = now() - interval '2 hours'"
    )
    await x.test("reset")
    await x.provider(clear_calls=True)
    cached = await x.conditions(venue["id"], "cache", u)
    x.note("expired live reading, cache only", {k: cached.get(k) for k in ("status", "basis", "level", "reason")})
    x.check("expired live reading is not presented as observed", cached["status"] != "observed", cached["status"])
    x.check("cache-only read makes no provider call", await x.provider_calls() == 0)
    await x.provider(forecast="server_error", live="server_error", clear_calls=True)
    down = [await x.conditions(venue["id"], "demand", u) for _ in range(6)]
    x.check(
        "expired reading with provider down is not presented as observed", all(c["status"] != "observed" for c in down)
    )
    x.check("at most 1 refresh attempt", await x.provider_calls() <= 1, await x.provider_calls())
    await x.db.execute("update besttime_venues set week_fetched_at = now() - interval '400 days'")
    await x.test("reset")
    old = await x.conditions(venue["id"], "cache", u)
    x.note("400-day-old typical week", {k: old.get(k) for k in ("status", "basis", "level", "reason", "observed_at")})
    x.check("a 400-day-old forecast is not presented as observed", old["status"] != "observed", old["status"])
    await x.test("reset")
    await x.provider(forecast="ok", live="ok", clear_calls=True)
    await x.db.execute("delete from besttime_usage where status <> 'completed' or outcome like 'error%'")
    fresh = await x.conditions(venue["id"], "demand", u)
    x.check("expired entry refreshes when the provider is back", fresh["source"] == "besttime", fresh.get("reason"))
    x.note("refreshed", {"status": fresh["status"], "calls": await x.provider_calls()})


async def k7_download(x: Run) -> None:
    r = await x.cell("mumbai", headers={"Accept-Encoding": "identity"})
    etag, size = r.headers["etag"], len(r.content)
    x.check("full response declares its length", int(r.headers.get("content-length", -1)) == size, size)
    path = str(r.request.url.raw_path.decode())
    errors_before = x.h.log.read_text().count("Traceback")
    for _ in range(20):
        await abandon(x, raw_request(x.h.port, "GET", path, {"Accept-Encoding": "identity"}), after_s=0, read=600)
    await asyncio.sleep(1)
    again = await x.cell("mumbai", headers={"Accept-Encoding": "identity"})
    x.check(
        "20 abandoned downloads: next download is complete", again.content == r.content and again.status_code == 200
    )
    x.check("no server error from abandoned downloads", x.h.log.read_text().count("Traceback") == errors_before)
    wrong = await x.cell("mumbai", headers={"If-None-Match": '"partial"', "Accept-Encoding": "identity"})
    x.check("unknown validator returns the full cell", wrong.status_code == 200 and wrong.headers["etag"] == etag)

    async def cut(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        up_r, up_w = await asyncio.open_connection(PG_HOST, x.h.port)
        up_w.write(await reader.read(65536))
        writer.write(await up_r.readexactly(min(2000, size)))
        await writer.drain()
        writer.transport.abort()
        up_w.transport.abort()

    server = await asyncio.start_server(cut, PG_HOST, 0)
    port = server.sockets[0].getsockname()[1]
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            got = await c.get(f"http://{PG_HOST}:{port}{path}", headers={"Accept-Encoding": "identity"})
        outcome = f"accepted {len(got.content)} bytes"
    except httpx.HTTPError as exc:
        outcome = type(exc).__name__
    server.close()
    x.check("a truncated download is detectable by the client", not outcome.startswith("accepted"), outcome)


async def k8_replay(x: Run) -> None:
    u = await x.adult("k8")
    venues = await x.venues("mumbai")
    event = x.event(venues[0])
    got = await asyncio.gather(*(x.present(u, event) for _ in range(100)))
    got += [await x.present(u, event) for _ in range(5)]
    counts = {s: got.count(s) for s in set(got)}
    x.note("105 replays of one event", counts)
    x.check("exactly one replay accepted", counts.get("accepted") == 1, counts)
    x.check("no server error in replays", not [s for s in counts if s.startswith("5")], counts)
    x.check("one record, one event hash", await x.rows(u) == (1, 1), await x.rows(u))
    kill_and_restart(x)
    status = await x.present(u, event)
    x.check("replay after a restart is refused as duplicate or rate limited", status != "accepted", status)
    x.check("still one record", await x.rows(u) == (1, 1) and await duplicates(x) == 0)


async def k9_offline_withdrawal(x: Run) -> None:
    u = await x.adult("k9")
    venues = await x.venues("mumbai")
    x.check("presence recorded", await x.present(u, x.event(venues[0])) == "accepted")
    queued = [x.event(venues[1], x.window(ago=a)) for a in (600, 0)]
    x.h.stop()
    lost = await timed(
        x, "PUT", f"{API}/me/location-authorization", u, json={"granted": False, "disclosure_version": "x"}
    )
    x.check("withdrawal while the server is unreachable fails visibly", lost["status"] == "ConnectError", lost)
    x.h.start(extra=x.extra)
    await x.provider(reset=True)
    x.check("record still held while withdrawal is pending", await x.rows(u) == (1, 1))
    x.proxy.set("down")
    failed = await x.authorize(u, granted=False)
    x.check("withdrawal during a database outage is not acknowledged", failed.status_code >= 500, failed.status_code)
    x.proxy.set("up")
    done = await x.authorize(u, granted=False)
    x.check("withdrawal succeeds on recovery", done.status_code == 200 and done.json()["status"] == "revoked")
    x.check("records and hashes deleted", await x.rows(u) == (0, 0), await x.rows(u))
    got = [await x.present(u, e) for e in queued]
    x.check("queued events refused after recovery", all(s.startswith("403") for s in got), got)
    x.check("nothing recreated", await x.rows(u) == (0, 0))


async def k10_unstorable(x: Run) -> None:
    """A successful, charged answer that the database cannot store (provider field longer than its column)."""
    u = await x.sign_in("k10")
    venue = (await x.crowd_venues())[0]
    await x.provider(info={"venue_type": "X" * 49}, clear_calls=True)
    path = f"{API}/crowds/conditions?fetch=demand&destination_id={venue['id']}"
    got = [await timed(x, "GET", path, u) for _ in range(5)]
    calls, used = await x.provider_calls(), await x.credits()
    x.note("oversized venue_type, 5 demands", {"responses": got, "calls": calls, "credits": used})
    x.check("the client gets an explained unavailable, not a server error", all(g["status"] == 200 for g in got), got)
    x.check("a paid answer that cannot be stored is not bought again", calls <= 1, {"calls": calls, "credits": used})


SCENARIOS = {
    "K1": k1_restart,
    "K2": k2_database,
    "K3": k3_provider,
    "K4": k4_interrupted,
    "K5": k5_reservation,
    "K6": k6_expired,
    "K7": k7_download,
    "K8": k8_replay,
    "K9": k9_offline_withdrawal,
    "K10": k10_unstorable,
}


async def catalogue_counts(db: asyncpg.Connection) -> dict[str, Any]:
    out = {t: await db.fetchval(f"select count(*) from {t}") for t in sorted(CATALOGUE_TABLES)}  # noqa: S608
    out["venue_id_fingerprint"] = await db.fetchval(
        "select md5(string_agg(id::text, ',' order by id)) from destinations"
    )
    return out


async def run(names: list[str], out: Path) -> int:
    h = Harness(workdir=out)
    proxy = TcpProxy()
    extra = {"ROVA_DATABASE_URL": f"postgresql+asyncpg://rova@{PG_HOST}:{PROXY_PORT}/{h.db}"}
    h.stop()
    h.reset_db()
    h.log.parent.mkdir(parents=True, exist_ok=True)
    h.log.unlink(missing_ok=True)
    x = Run(h)
    x.proxy, x.extra = proxy, extra
    x.db = await asyncpg.connect(h.dsn, server_settings={"search_path": "public,sensitive"})
    before = await catalogue_counts(x.db)
    h.start(extra=extra)
    try:
        # A new connection per request: the server drops a connection after a 500 (checked on its own in K2).
        no_reuse = httpx.Limits(max_keepalive_connections=0)
        async with httpx.AsyncClient(base_url=h.url, timeout=90, limits=no_reuse) as x.http:
            for name in names:
                x.journey = name
                proxy.set("up")
                await x.clean()
                try:
                    await SCENARIOS[name](x)
                except Exception as exc:  # noqa: BLE001 - record and continue with the next scenario
                    x.check("scenario completed", False, f"{type(exc).__name__}: {exc}"[:300])
                x.check("no duplicate active presence records", await duplicates(x) == 0)
            x.journey = "end"
            egress = await x.test("egress")
            x.check("no outbound connection attempted", egress["refused"] == 0, egress)
            x.check("catalogue unchanged", await catalogue_counts(x.db) == before)
    finally:
        proxy.set("up")
        h.stop()
        await x.db.close()
        proxy.server.close()
    failed = [c for c in x.checks if not c["ok"]]
    (out / "failures.json").write_text(
        json.dumps({"scenarios": names, "checks": x.checks, "notes": x.notes, "failed": failed}, indent=1, default=str)
    )
    print(f"{len(x.checks) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_WORKDIR.parent / "k")
    ap.add_argument("scenarios", nargs="*")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    return asyncio.run(run(a.scenarios or list(SCENARIOS), a.out))


if __name__ == "__main__":
    sys.exit(main())
