#!/usr/bin/env python3
"""Benchmark `GET /api/v1/geofences` with the production query and serializer.

Read-only. Run from backend/ against a database holding the venue catalogue (ROVA_DATABASE_URL):

  scripts/with_local_pg.sh uv run python scripts/geofencing_measure/bench_cell_query.py --out /tmp/after.json

`--app-dir` points at the backend/ directory of another checkout to measure that code instead.
Modes (`--modes`, default all):
  db    imports CELL_SQL, the fingerprint query and the serializer from the app: timings, bytes, EXPLAIN, indexes
  http  starts one uvicorn worker: latency, bytes on the wire and CPU for 200 (identity, gzip) and 304
  cold  restarts PostgreSQL, evicts its files from the OS page cache and starts a new API process per cell.
        Needs a local cluster this user may restart ($ROVA_RUNTIME, as in scripts/with_local_pg.sh).
"""

from __future__ import annotations

import argparse
import asyncio
import gzip
import json
import math
import os
import platform
import secrets
import socket
import subprocess
import sys
import time
from functools import partial
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
RUNTIME = Path(os.environ.get("ROVA_RUNTIME", "/projects/sandbox/.runtime"))
PGDATA = Path(os.environ.get("ROVA_PGDATA", RUNTIME / "pgdata"))
PG_PORT = os.environ.get("ROVA_PG_PORT", "55432")

CELLS = {
    "goa": "g1:1055:2537",
    "mumbai": "g1:1089:2528",
    "mumbai_2": "g1:1091:2528",
    "densest": "g1:1388:1823",
    "melbourne": "g1:521:3249",
    "berlin": "g1:1425:1934",
    "rural_france": "g1:1370:1816",
}
VARIANTS = ("identity", "gzip", "304")


def pct(values: list[float]) -> dict:
    s = sorted(values)

    def at(p: float) -> float:
        return round(s[max(0, math.ceil(p / 100 * len(s)) - 1)], 2)

    return {"n": len(s), "p50": at(50), "p95": at(95), "p99": at(99), "max": round(s[-1], 2)}


def server_env() -> dict[str, str]:
    """The API environment for a measurement: no rate limits, no BestTime, a throwaway signing key."""
    return {
        **os.environ,
        "ROVA_ENVIRONMENT": "development",
        "ROVA_JWT_SIGNING_KEY": secrets.token_hex(32),
        "ROVA_RATE_LIMIT_ENABLED": "false",
        "ROVA_BESTTIME_ENABLED": "false",
        "ROVA_LOG_LEVEL": "WARNING",
    }


class Server:
    """One uvicorn worker running the app in `app_dir`."""

    def __init__(self, app_dir: Path):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.app_dir = app_dir

    def __enter__(self) -> Server:
        import httpx

        cmd = [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(self.port), "--workers", "1"]
        cmd += ["--no-access-log", "--log-level", "warning"]
        self.process = subprocess.Popen(cmd, cwd=self.app_dir, env=server_env())  # noqa: S603
        for _ in range(200):
            try:
                if httpx.get(self.url + "/healthz", timeout=1).status_code == 200:
                    return self
            except httpx.HTTPError:
                time.sleep(0.1)
        self.__exit__()
        raise SystemExit("API server did not start")

    def __exit__(self, *_: object) -> None:
        self.process.terminate()
        self.process.wait(timeout=30)


# ---- CPU accounting (Linux /proc) -------------------------------------------------------------


def _stat(pid: int | str) -> list[str] | None:
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    except OSError:
        return None


def cpu_seconds(api_pid: int) -> tuple[float, float]:
    """(API process, PostgreSQL) CPU seconds so far. Exited PostgreSQL workers count through the postmaster."""
    hz = os.sysconf("SC_CLK_TCK")
    api = _stat(api_pid)
    postmaster = (PGDATA / "postmaster.pid").read_text().split()[0]
    main = _stat(postmaster)
    ticks = sum(int(main[i]) for i in (11, 12, 13, 14)) if main else 0
    for entry in os.listdir("/proc"):
        if entry.isdigit() and (st := _stat(entry)) and st[1] == postmaster:
            ticks += int(st[11]) + int(st[12])
    return (int(api[11]) + int(api[12])) / hz, ticks / hz


# ---- HTTP -------------------------------------------------------------------------------------


async def fetch(client, cell: str, headers: dict) -> tuple[int, int, int, dict]:
    """(status, body bytes on the wire, header bytes, headers). The body is not decompressed."""
    async with client.stream("GET", "/api/v1/geofences", params={"cell": cell}, headers=headers) as r:
        body = 0
        async for chunk in r.aiter_raw():
            body += len(chunk)
        head = len(f"HTTP/1.1 {r.status_code} {r.reason_phrase}\r\n\r\n")
        head += sum(len(k) + len(v) + 4 for k, v in r.headers.raw)
        return r.status_code, body, head, dict(r.headers)


async def load(server: Server, cell: str, variant: str, concurrency: int, requests: int) -> dict:
    import httpx

    limits = httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency)
    async with httpx.AsyncClient(base_url=server.url, timeout=120, limits=limits) as client:
        headers = {"Accept-Encoding": "identity" if variant == "identity" else "gzip"}
        etag = (await fetch(client, cell, headers))[3]["etag"]
        if variant == "304":
            headers["If-None-Match"] = etag
        expected = 304 if variant == "304" else 200
        times: list[float] = []
        sizes: set[tuple[int, int]] = set()
        remaining = iter(range(requests))

        async def worker() -> None:
            for _ in remaining:
                start = time.perf_counter()
                status, body, head, _h = await fetch(client, cell, headers)
                times.append((time.perf_counter() - start) * 1000)
                if status != expected:
                    raise SystemExit(f"{cell} {variant}: HTTP {status}, expected {expected}")
                sizes.add((body, head))

        cpu0, wall = cpu_seconds(server.process.pid), time.perf_counter()
        await asyncio.gather(*(worker() for _ in range(concurrency)))
        wall = time.perf_counter() - wall
        cpu1 = cpu_seconds(server.process.pid)
    body, head = max(sizes)
    return {
        "latency_ms": pct(times),
        "req_per_s": round(requests / wall, 1),
        "body_wire_bytes": body,
        "header_bytes": head,
        "api_cpu_ms_per_request": round((cpu1[0] - cpu0[0]) * 1000 / requests, 2),
        "pg_cpu_ms_per_request": round((cpu1[1] - cpu0[1]) * 1000 / requests, 2),
    }


async def http_mode(app_dir: Path, cells: dict[str, str], levels: list[int]) -> dict:
    out: dict = {}
    with Server(app_dir) as server:
        for name, cell in cells.items():
            for variant in VARIANTS:
                for c in levels:
                    result = await load(server, cell, variant, c, 100 if c == 1 else 200)
                    out.setdefault(name, {}).setdefault(variant, {})[str(c)] = result
                    print(f"http {name} {variant} c={c} p50={result['latency_ms']['p50']}", file=sys.stderr)
    return out


# ---- Database and serialization ---------------------------------------------------------------


async def db_mode(cells: dict[str, str], repeat: int) -> dict:
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from app.domains.discovery import geofences as g

    fingerprint = getattr(g, "FINGERPRINT_SQL", None)  # absent before the response cache existed
    engine = create_async_engine(
        os.environ["ROVA_DATABASE_URL"], connect_args={"server_settings": {"default_transaction_read_only": "on"}}
    )
    async with AsyncSession(engine) as session:

        async def rows(sql: str) -> list:
            return [tuple(r) for r in (await session.execute(text(sql))).all()]

        async def timed(call, n: int) -> dict:
            values = []
            for i in range(n + 3):
                start = time.perf_counter()
                await call()
                if i >= 3:
                    values.append((time.perf_counter() - start) * 1000)
            return pct(values)

        settings = "shared_buffers work_mem effective_cache_size max_connections max_parallel_workers_per_gather jit"
        config = {
            "server_version": (await rows("select version()"))[0][0],
            "postgis": (await rows("select postgis_full_version()"))[0][0],
            "settings": {k: (await rows(f"show {k}"))[0][0] for k in settings.split()},
            "active_venues": (await rows("select count(*) from destinations where status = 'active'"))[0][0],
            "database_bytes": (await rows("select pg_database_size(current_database())"))[0][0],
            "indexes": [
                {"name": n, "bytes": b, "definition": d}
                for n, b, d in await rows(
                    "select indexname, pg_relation_size(quote_ident(indexname)::regclass), indexdef "
                    "from pg_indexes where tablename = 'destinations' order by 1"
                )
            ],
        }
        result: dict = {"config": config, "cells": {}}
        for name, cell in cells.items():
            params = g.cell_params(cell)
            response = await g.cell_response(session, cell)
            body = response.model_dump_json().encode()
            queries = {"cell_sql": (g.CELL_SQL, params)}
            if fingerprint is not None:
                queries["fingerprint_sql"] = (fingerprint, {**params, "source_key": g.OSM_SOURCE["key"]})
            entry: dict = {
                "cell": cell,
                "venues": len(response.venues),
                "truncated": response.truncated,
                "body_bytes": len(body),
                "gzip6_bytes": len(gzip.compress(body, 6, mtime=0)),
                "build_response_ms": await timed(partial(g.cell_response, session, cell), repeat),
            }
            start = time.perf_counter()
            for _ in range(repeat):
                response.model_dump_json()
            entry["model_dump_json_ms"] = round((time.perf_counter() - start) * 1000 / repeat, 3)
            start = time.perf_counter()
            for _ in range(repeat):
                gzip.compress(body, 6, mtime=0)
            entry["gzip_ms"] = round((time.perf_counter() - start) * 1000 / repeat, 3)
            for label, (sql, values) in queries.items():
                entry[label + "_ms"] = await timed(partial(session.execute, sql, values), repeat)
                plan = await session.execute(text("EXPLAIN (ANALYZE, BUFFERS) " + sql.text), values)
                entry[label + "_plan"] = [r[0] for r in plan.all()]
            result["cells"][name] = entry
            print(f"db {name} venues={entry['venues']} cell_sql p50={entry['cell_sql_ms']['p50']}", file=sys.stderr)
    await engine.dispose()
    return result


# ---- Cold cache -------------------------------------------------------------------------------


def restart_postgres_cold() -> None:
    run_as: list[str] = []
    if os.getuid() == 0:
        run_as = ["setpriv", "--reuid=65534", "env", f"HOME={RUNTIME / 'home'}"]
    pg_ctl = [*run_as, str(RUNTIME / "pg/bin/pg_ctl"), "-D", str(PGDATA), "-w"]
    subprocess.run([*pg_ctl, "-m", "fast", "stop"], check=True, stdout=subprocess.DEVNULL)  # noqa: S603
    os.sync()
    for path in PGDATA.rglob("*"):
        if path.is_file():
            fd = os.open(path, os.O_RDONLY)
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
            os.close(fd)
    subprocess.run(  # noqa: S603
        [*pg_ctl, "-l", str(RUNTIME / "pg.log"), "-o", f"-p {PG_PORT}", "start"], check=True, stdout=subprocess.DEVNULL
    )


async def cold_mode(app_dir: Path, cells: dict[str, str]) -> dict:
    import httpx
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.domains.discovery import geofences as g

    out: dict = {}
    for name, cell in cells.items():
        restart_postgres_cold()
        with Server(app_dir) as server:
            async with httpx.AsyncClient(base_url=server.url, timeout=120) as client:
                times = []
                for _ in range(2):  # first request cold, second warm
                    start = time.perf_counter()
                    await fetch(client, cell, {"Accept-Encoding": "gzip"})
                    times.append(round((time.perf_counter() - start) * 1000, 2))
        restart_postgres_cold()
        engine = create_async_engine(os.environ["ROVA_DATABASE_URL"])
        async with engine.connect() as conn:
            explain = text("EXPLAIN (ANALYZE, BUFFERS) " + g.CELL_SQL.text)
            plan = [r[0] for r in (await conn.execute(explain, g.cell_params(cell))).all()]
        await engine.dispose()
        out[name] = {"first_request_ms": times[0], "second_request_ms": times[1], "cell_sql_cold_plan": plan}
        print(f"cold {name} {times}", file=sys.stderr)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True, help="JSON result file (keep it outside the repository)")
    parser.add_argument("--app-dir", type=Path, default=BACKEND, help="backend/ directory of the code to measure")
    parser.add_argument("--modes", default="cold,db,http")
    parser.add_argument("--cells", default=",".join(CELLS), help="names from: " + ", ".join(CELLS))
    parser.add_argument("--concurrency", default="1,10,50")
    parser.add_argument("--repeat", type=int, default=20, help="timed repetitions in db mode")
    args = parser.parse_args(argv)
    if "ROVA_DATABASE_URL" not in os.environ:
        parser.error("set ROVA_DATABASE_URL (scripts/with_local_pg.sh does)")
    app_dir = args.app_dir.resolve()
    sys.path.insert(0, str(app_dir))
    os.environ.setdefault("ROVA_JWT_SIGNING_KEY", secrets.token_hex(32))
    cells = {name: CELLS[name] for name in args.cells.split(",")}
    levels = [int(c) for c in args.concurrency.split(",")]
    modes = args.modes.split(",")

    result: dict = {
        "app_dir": str(app_dir),
        "host": {
            "cpus": os.cpu_count(),
            "cpu_model": next(
                (line.split(":", 1)[1].strip() for line in open("/proc/cpuinfo") if line.startswith("model name")), ""
            ),
            "memory_gib": round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1),
            "kernel": platform.release(),
            "python": platform.python_version(),
        },
    }
    if "cold" in modes:
        result["cold"] = asyncio.run(cold_mode(app_dir, cells))
    if "db" in modes:
        result["db"] = asyncio.run(db_mode(cells, args.repeat))
    if "http" in modes:
        result["http"] = asyncio.run(http_mode(app_dir, cells, levels))
    Path(args.out).write_text(json.dumps(result, indent=1, default=str) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
