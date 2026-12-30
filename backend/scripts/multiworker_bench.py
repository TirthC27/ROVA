"""Crowd benchmark with the load generator outside the API server. Mock provider, no BestTime request of any kind.

This process generates the load and samples resources; the API runs as `uvicorn bench_server:app --workers N` in
separate processes. Same scratch-database rules, venue selection and request mix as `crowd_benchmark.py`.

Per worker count:
1. Empty the BestTime tables and warm the shared cache through the API (provider delay 0, not timed).
2. Mix 70 % cached crowd state, 20 % cache-only Quiet Nearby, 10 % demand on warmed venues, at 1, 10, 50 and 100
   concurrent clients, on concentrated (20 venues) and dispersed traffic.
3. Empty-cache Quiet Nearby (paid path, 300 ms per provider call). 1 client: the cache is emptied before every
   request. 10 / 50 / 100 clients: emptied once, then distinct origins are requested concurrently (cold burst).
4. 100 identical concurrent demands on one cold venue, then 50 identical Quiet Nearby demands on one cold origin.

Usage (from backend/, after `createdb -T rova rova_bench`):
  ROVA_BENCH_DATABASE_URL=<scratch url> python scripts/multiworker_bench.py --workers 1 2 4 --out <file.json>
  ... --app-dir <other checkout>/backend   to serve an older commit with the same harness

Start early in a clock hour: a run waits for the next hour when fewer than 8 minutes are left.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import random
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from collections import Counter
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

import asyncpg
import httpx

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import crowd_benchmark as cb  # noqa: E402

TICK = os.sysconf("SC_CLK_TCK")
CONDITIONS, QUIET = "/api/v1/crowds/conditions", "/api/v1/quiet-nearby"
FAILURES: Counter[str] = Counter()  # HTTP status or transport error of every failed request
AUTH: dict[str, str] = {}  # paid demand needs a signed-in caller; filled by sign_in()


def pg_dsn(url: str) -> str:
    return url.replace("+asyncpg", "")


# --- Server ----------------------------------------------------------------------------------------------------------


class Server:
    def __init__(self, proc: subprocess.Popen, base: str, events: Path, log: Path) -> None:
        self.proc, self.base, self.events, self.log = proc, base, events, log

    def pids(self) -> list[int]:
        parents: dict[int, int] = {}
        for d in Path("/proc").glob("[0-9]*"):
            try:
                parents[int(d.name)] = int((d / "stat").read_text().rsplit(")", 1)[1].split()[1])
            except OSError:
                continue
        tree = [self.proc.pid]
        for p in tree:
            tree.extend(c for c, pp in parents.items() if pp == p)
        return tree

    def usage(self) -> tuple[float, float]:
        """(CPU seconds, summed RSS in MiB) of the server process tree."""
        cpu = rss = 0.0
        for pid in self.pids():
            try:
                f = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
            except OSError:
                continue
            cpu += (int(f[11]) + int(f[12])) / TICK
            rss += int(f[21]) * os.sysconf("SC_PAGE_SIZE") / 2**20
        return cpu, rss

    def read_events(self) -> list[dict]:
        return [json.loads(x) for x in self.events.read_text().splitlines()]


@asynccontextmanager
async def server(workers: int, app_dir: Path, limits: dict[str, int] | None = None):  # noqa: ANN201
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    tmp = Path(tempfile.mkdtemp(prefix="rova-bench-"))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("BENCH_", "ROVA_BESTTIME_"))}
    env |= {
        "BENCH_APP_DIR": str(app_dir),
        "BENCH_DB_URL": os.environ[cb.TARGET_ENV],
        "BENCH_EVENTS": str(tmp / "events.jsonl"),
        **{f"BENCH_LIMIT_{k.upper()}": str(v) for k, v in (limits or {}).items()},
    }
    (tmp / "events.jsonl").touch()
    cmd = [sys.executable, "-m", "uvicorn", "--app-dir", str(SCRIPTS), "bench_server:app", "--host", "127.0.0.1"]
    cmd += ["--port", str(port), "--workers", str(workers), "--no-access-log", "--log-level", "warning"]
    with open(tmp / "server.log", "w") as log:  # noqa: ASYNC230 - nothing else runs yet
        proc = subprocess.Popen(cmd, cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)  # noqa: ASYNC220
    srv = Server(proc, f"http://127.0.0.1:{port}", tmp / "events.jsonl", tmp / "server.log")
    try:
        seen: set[str] = set()
        deadline = time.monotonic() + 90
        while len(seen) < workers:
            if proc.poll() is not None or time.monotonic() > deadline:
                raise SystemExit(f"server did not start, see {srv.log}")
            try:
                async with httpx.AsyncClient(base_url=srv.base, timeout=5) as c:  # new connection: any worker
                    r = await c.get("/healthz")
                    seen.add(r.headers["x-bench-pid"])
            except httpx.HTTPError:
                await asyncio.sleep(0.2)
        yield srv
    finally:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(30)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)


def client(srv: Server, clients: int) -> httpx.AsyncClient:
    limits = httpx.Limits(max_connections=clients, max_keepalive_connections=clients)
    return httpx.AsyncClient(base_url=srv.base, timeout=300, limits=limits, verify=False)  # noqa: S501 - HTTP, loopback


async def get(c: httpx.AsyncClient, url: str, params: dict, *, delay_ms: float = 300, rid: str = "") -> tuple:
    """(response or None, seconds, SQL statements, worker pid)."""
    t0 = time.perf_counter()
    try:
        r = await c.get(url, params=params, headers={**AUTH, "x-bench-delay-ms": str(delay_ms), "x-bench-id": rid})
    except httpx.HTTPError as exc:
        FAILURES[type(exc).__name__] += 1
        return None, time.perf_counter() - t0, 0, ""
    took = time.perf_counter() - t0
    if r.status_code != 200:
        FAILURES[str(r.status_code)] += 1
    return r, took, int(r.headers.get("x-bench-queries", 0)), r.headers.get("x-bench-pid", "")


def ok(r: httpx.Response | None) -> bool:
    return r is not None and r.status_code == 200


# --- Sampling ---------------------------------------------------------------------------------------------------------


@asynccontextmanager
async def measured(srv: Server, out: dict):  # noqa: ANN201
    """CPU, memory and database connections of the server, PostgreSQL and this load generator."""
    conn = await asyncpg.connect(pg_dsn(os.environ[cb.TARGET_ENV]))
    peak = {"rss": 0.0, "total": 0, "active": 0, "idle_tx": 0}
    conns: list[int] = []
    done = asyncio.Event()

    async def sample() -> None:
        while not done.is_set():
            row = await conn.fetchrow(
                "select count(*) t, count(*) filter (where state='active') a, "
                "count(*) filter (where state='idle in transaction') i from pg_stat_activity "
                "where datname = current_database() and application_name = 'rova-api'"
            )
            conns.append(row["t"])
            peak.update(total=max(peak["total"], row["t"]), active=max(peak["active"], row["a"]))
            peak.update(idle_tx=max(peak["idle_tx"], row["i"]), rss=max(peak["rss"], srv.usage()[1]))
            await asyncio.sleep(0.25)

    cpu0, pg0, load0, t0 = srv.usage()[0], cb.postgres_usage(), time.process_time(), time.perf_counter()
    task = asyncio.create_task(sample())
    try:
        yield
    finally:
        wall = time.perf_counter() - t0
        done.set()
        await task
        await conn.close()
        cpu1, rss = srv.usage()
        pg1 = cb.postgres_usage()
        out["resources"] = {
            "wall_s": round(wall, 1),
            "server_cpu_pct": round(100 * (cpu1 - cpu0) / wall),
            "postgres_cpu_pct": round(100 * max(0.0, pg1["cpu_seconds"] - pg0["cpu_seconds"]) / wall),
            "loadgen_cpu_pct": round(100 * (time.process_time() - load0) / wall),
            "server_rss_peak_mb": round(max(peak["rss"], rss)),
            "postgres_rss_sum_mb": pg1["rss_sum_mb_includes_shared"],
            "db_connections_peak": peak["total"],
            "db_connections_avg": round(sum(conns) / len(conns), 1) if conns else None,
            "db_active_peak": peak["active"],
            "db_idle_in_tx_peak": peak["idle_tx"],
        }


async def ledger() -> dict:
    conn = await asyncpg.connect(pg_dsn(os.environ[cb.TARGET_ENV]))
    try:
        u = await conn.fetchrow(
            "select count(*) n, coalesce(sum(coalesce(charged_credits, reserved_credits)), 0) c from besttime_usage"
        )
        k = await conn.fetchrow(
            "select coalesce(sum(cache_hits),0) h, coalesce(sum(cache_misses),0) m, coalesce(sum(deduplicated),0) d, "
            "coalesce(sum(blocked_budget),0) b from besttime_counters"
        )
    finally:
        await conn.close()
    return {"calls": u["n"], "credits": int(u["c"]), "cache_hits": int(k["h"]), "cache_misses": int(k["m"]),
            "deduplicated": int(k["d"]), "blocked_budget": int(k["b"])}  # fmt: skip


def delta(a: dict, b: dict) -> dict:
    return {k: b[k] - a[k] for k in a}


# --- Venues -----------------------------------------------------------------------------------------------------------


async def venues(seed: int) -> dict:
    """Same selection as crowd_benchmark.py; cold origins are interleaved across countries."""
    rng = random.Random(seed)
    picked = await cb.pick_venues(100)
    by_country: dict[str, list[uuid.UUID]] = {}
    for cc, i in picked:
        by_country.setdefault(cc, []).append(i)
    ids = [i for _, i in picked]
    rng.shuffle(ids)
    eligible = await cb.callable_venues(ids)
    warm, cold = ids[: int(len(ids) * 0.6)], ids[int(len(ids) * 0.6) :]
    warm_set = set(warm)
    hot = [i for i in by_country[cb.HOT_COUNTRY] if i in warm_set and i in eligible][:20]
    cold = [i for i in cold if i in eligible]
    queues = [[i for i in cold if i in set(v)] for v in by_country.values()]
    interleaved = [q[n] for n in range(max(map(len, queues))) for q in queues if n < len(q)]
    from app.core.db import dispose_engine

    await dispose_engine()
    return {"warm": [str(i) for i in warm], "hot": [str(i) for i in hot], "cold": [str(i) for i in interleaved],
            "seeded": len(ids), "callable": len(eligible)}  # fmt: skip


async def reset() -> None:
    conn = await asyncpg.connect(pg_dsn(os.environ[cb.TARGET_ENV]))
    try:
        names = await conn.fetch(
            "select tablename from pg_tables where schemaname='public' and tablename like 'besttime%'"
        )
        await conn.execute(f"TRUNCATE {', '.join(r['tablename'] for r in names)} RESTART IDENTITY CASCADE")
    finally:
        await conn.close()


async def wait_for_hour(minutes: int) -> None:
    now = datetime.now(UTC)
    left = 3600 - now.minute * 60 - now.second
    if left < minutes * 60:
        print(f"waiting {left}s for the next clock hour", flush=True)
        await asyncio.sleep(left + 2)


async def sign_in() -> None:
    """One synthetic account on the scratch database for the whole run (its per-account limit is raised)."""
    from app.core.db import get_sessionmaker
    from app.core.security import issue_access_token
    from app.domains.users.models import AuthSession, User

    async with get_sessionmaker()() as session:
        user = User(display_name="bench")
        session.add(user)
        await session.flush()
        login = AuthSession(user_id=user.id)
        session.add(login)
        await session.commit()
    AUTH["Authorization"] = f"Bearer {issue_access_token(user.id, login.id)[0]}"


async def settle() -> None:
    """Wait for provider calls that outlived their response, so that the ledger is final."""
    conn = await asyncpg.connect(pg_dsn(os.environ[cb.TARGET_ENV]))
    try:
        while await conn.fetchval("select count(*) from besttime_usage where status = 'reserved'"):  # noqa: ASYNC110
            await asyncio.sleep(0.5)
        await asyncio.sleep(2)  # tasks that sent nothing release their markers
    finally:
        await conn.close()


# --- Phases -----------------------------------------------------------------------------------------------------------


async def warm(srv: Server, ids: list[str]) -> dict:
    sem = asyncio.Semaphore(8)
    async with client(srv, 8) as c:

        async def one(i: str) -> bool:
            async with sem:
                r, *_ = await get(c, CONDITIONS, {"destination_id": i, "fetch": "demand"}, delay_ms=0)
                return ok(r)

        done = await asyncio.gather(*(one(i) for i in ids))
    return {"venues": len(ids), "errors": done.count(False), **await ledger()}


async def mixed(srv: Server, pool: list[str], clients: int, seed: int) -> dict:
    kinds = ("conditions_cache", "quiet_nearby_cache", "demand_warm")
    lat: dict[str, list[float]] = {k: [] for k in kinds}
    q: dict[str, list[int]] = {k: [] for k in kinds}
    pids: dict[str, int] = {}
    errors = 0
    per_client = max(20, 1000 // clients)
    out: dict = {}
    before = await ledger()

    # One connection pool per virtual user: a shared httpx pool costs CPU in proportion to its size and made the
    # load generator the bottleneck at 100 clients.
    users = [client(srv, 1) for _ in range(clients)]
    FAILURES.clear()

    async def loop(c: httpx.AsyncClient, n: int) -> None:
        nonlocal errors
        lr = random.Random(seed * 1000 + n)
        for _ in range(per_client):
            did, roll = lr.choice(pool), lr.random()
            if roll < 0.70:
                kind, url, params = "conditions_cache", CONDITIONS, {"destination_id": did}
            elif roll < 0.90:
                kind, url, params = "quiet_nearby_cache", QUIET, {"destination_id": did, "fetch": "cache"}
            else:
                kind, url, params = "demand_warm", CONDITIONS, {"destination_id": did, "fetch": "demand"}
            r, took, n_q, pid = await get(c, url, params)
            errors += not ok(r)
            lat[kind].append(took)
            q[kind].append(n_q)
            pids[pid] = pids.get(pid, 0) + 1

    async with measured(srv, out):
        t0 = time.perf_counter()
        await asyncio.gather(*(loop(c, n) for n, c in enumerate(users)))
        wall = time.perf_counter() - t0
    for c in users:
        await c.aclose()
    total = sum(map(len, lat.values()))
    return out | {
        "requests": total,
        "errors": errors,
        "failures": dict(FAILURES),
        "throughput_rps": round(total / wall, 1),
        "latency": {k: cb.summary(v) for k, v in lat.items()},
        "db_queries_avg": {k: round(sum(v) / len(v), 1) for k, v in q.items() if v},
        "db_queries_max": {k: max(v) for k, v in q.items() if v},
        "requests_per_worker": sorted(pids.values(), reverse=True),
        **delta(before, await ledger()),
    }


async def empty_cache(srv: Server, cold: list[str], clients: int, delay_ms: float = 300) -> dict:
    n = {1: 20, 10: 50}.get(clients, 100)
    results: list[tuple] = []
    out: dict = {}
    await reset()
    totals = dict.fromkeys(await ledger(), 0)
    queue = list(enumerate(cold[:n]))
    usage_by_request: dict[str, int] = {}
    ev0 = len(srv.read_events())

    async def request(c: httpx.AsyncClient, k: int, did: str) -> None:
        rid = f"cold-{clients}-{k}"
        results.append(await get(c, QUIET, {"destination_id": did, "fetch": "demand"}, delay_ms=delay_ms, rid=rid))

    async def credits_by_request() -> None:
        conn = await asyncpg.connect(pg_dsn(os.environ[cb.TARGET_ENV]))
        rows = await conn.fetch("select id, coalesce(charged_credits, reserved_credits) c from besttime_usage")
        await conn.close()
        cost = {r["id"]: r["c"] for r in rows}
        for e in srv.read_events()[ev0:]:
            if e.get("usage_id") in cost and e["request"].startswith(f"cold-{clients}-"):
                usage_by_request[e["request"]] = usage_by_request.get(e["request"], 0) + cost.pop(e["usage_id"])

    async with client(srv, clients) as c, measured(srv, out):
        wall = 0.0
        if clients == 1:
            for k, did in queue:
                await reset()
                t0 = time.perf_counter()
                await request(c, k, did)
                wall += time.perf_counter() - t0
                await settle()
                for key, v in (await ledger()).items():
                    totals[key] += v
                await credits_by_request()
                ev0 = len(srv.read_events())
        else:

            async def loop() -> None:
                while queue:
                    await request(c, *queue.pop(0))

            t0 = time.perf_counter()
            await asyncio.gather(*(loop() for _ in range(clients)))
            wall = time.perf_counter() - t0
            await settle()
            totals = await ledger()
            await credits_by_request()
    good = [x for x in results if ok(x[0])]
    nq = [x[2] for x in good]
    return out | {
        "requests": len(results),
        "errors": len(results) - len(good),
        "throughput_rps": round(len(results) / wall, 2),
        "latency": cb.summary([x[1] for x in results]),
        "db_queries_avg": round(sum(nq) / len(nq), 1) if nq else None,
        "db_queries_max": max(nq, default=None),
        "with_verified_alternative": sum(x[0].json()["availability"] == "available" for x in good),
        "requests_that_paid": len(usage_by_request),
        "credits_per_request_max": max(usage_by_request.values(), default=0),
        **totals,
    }


async def dedup(srv: Server, target: str, origin: str) -> dict:
    out = {}
    for name, url, did, n in (("same_venue_100", CONDITIONS, target, 100), ("same_origin_qn_50", QUIET, origin, 50)):
        await reset()
        async with client(srv, n) as c:
            rs = await asyncio.gather(*(get(c, url, {"destination_id": did, "fetch": "demand"}) for _ in range(n)))
        out[name] = {
            "requests": n,
            "errors": sum(not ok(x[0]) for x in rs),
            "workers_used": len({x[3] for x in rs}),
            **await ledger(),
        }
    return out


async def run(args: argparse.Namespace) -> dict:
    v = await venues(args.seed)
    await sign_in()
    result: dict = {
        "started_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "app_commit": subprocess.run(
            ["git", "-C", str(args.app_dir), "rev-parse", "HEAD"], capture_output=True, text=True
        ).stdout.strip(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "logical_cpus": os.cpu_count(),
        "venues": {k: (x if isinstance(x, int) else len(x)) for k, x in v.items()},
        "seed": args.seed,
        "runs": {},
    }
    for w in args.workers:
        await wait_for_hour(8)
        r: dict = {}
        async with server(w, args.app_dir) as srv:
            await reset()
            r["warm"] = await warm(srv, v["warm"])
            pools = () if args.only_empty_cache else (("concentrated", v["hot"]), ("dispersed", v["warm"]))
            for label, pool in pools:
                for n in args.clients:
                    r[f"mixed_{label}_{n}"] = await mixed(srv, pool, n, args.seed)
                    print(f"workers={w} mixed {label} clients={n} done", flush=True)
            for n in args.clients:
                r[f"empty_cache_qn_{n}"] = await empty_cache(srv, v["cold"], n, args.provider_delay_ms)
                print(f"workers={w} empty-cache clients={n} done", flush=True)
            await settle()
            r["dedup"] = await dedup(srv, v["cold"][-1], v["cold"][-2])
            log = srv.log.read_text()
            r["server_log"] = {"tracebacks": log.count("Traceback"), "path": str(srv.log)}
        result["runs"][str(w)] = r
        Path(args.out).write_text(json.dumps(result, indent=1))
    result["finished_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    return result


def setup() -> None:
    if not os.environ.get(cb.TARGET_ENV):
        raise SystemExit(f"set {cb.TARGET_ENV} (never pass URLs on the command line)")
    cb.check_target(os.environ[cb.TARGET_ENV])
    cb.bootstrap_env(os.environ[cb.TARGET_ENV])
    import tests.conftest  # noqa: F401  (venue selection imports the app)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4])
    ap.add_argument("--clients", type=int, nargs="+", default=list(cb.CONCURRENCY))
    ap.add_argument("--app-dir", type=Path, default=cb.BACKEND)
    ap.add_argument("--seed", type=int, default=20261226)
    ap.add_argument("--only-empty-cache", action="store_true", help="skip the mixed-traffic phases")
    ap.add_argument("--provider-delay-ms", type=float, default=300, help="mock provider latency, empty-cache phases")
    args = ap.parse_args()
    args.app_dir = args.app_dir.resolve()
    setup()
    result = asyncio.run(run(args))
    Path(args.out).write_text(json.dumps(result, indent=1))
    # Guard: the empty-cache phases exist to exercise the paid path against the mock. Zero provider calls means the
    # requests never reached it (for example a missing sign-in), so the run is not a valid measurement.
    silent = [
        f"{w}/{phase}"
        for w, r in result["runs"].items()
        for phase, v in r.items()
        if phase.startswith("empty_cache") and isinstance(v, dict) and not v.get("calls")
    ]
    if silent:
        print(f"INVALID RUN: no provider call in {silent}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
