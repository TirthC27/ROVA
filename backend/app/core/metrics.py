"""Minimal in-process metrics, emitted as one structured log line per interval (no metrics server, no new service).

Why logs: each API process has its own memory, so a scraped endpoint would only show the worker that answered. One
`metrics` JSON line per process per interval (default 60 s) can be summed or filtered by any log tool
(`docs/backend/OBSERVABILITY.md`). Database-wide state (connections, slow statements, queue, provider credits) comes
from `GET /internal/admin/metrics`, which reads PostgreSQL and is the same from every process.

Cardinality is bounded: route templates (about 115), HTTP method and status class. No user ids, coordinates or query
strings. Histograms use fixed millisecond buckets; percentiles are bucket upper bounds (conservative).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import resource
import time
from collections import defaultdict
from typing import Any

log = logging.getLogger("rova.metrics")

BUCKETS_MS = (5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 30000)


class Histogram:
    __slots__ = ("counts", "total", "sum_ms")

    def __init__(self) -> None:
        self.counts = [0] * (len(BUCKETS_MS) + 1)
        self.total = 0
        self.sum_ms = 0.0

    def observe(self, ms: float) -> None:
        i = 0
        while i < len(BUCKETS_MS) and ms > BUCKETS_MS[i]:
            i += 1
        self.counts[i] += 1
        self.total += 1
        self.sum_ms += ms

    def quantile(self, q: float) -> float | None:
        if not self.total:
            return None
        rank = q * self.total
        seen = 0
        for i, c in enumerate(self.counts):
            seen += c
            if seen >= rank:
                return float(BUCKETS_MS[i]) if i < len(BUCKETS_MS) else float("inf")
        return float("inf")

    def summary(self) -> dict[str, Any]:
        return {
            "n": self.total,
            "mean_ms": round(self.sum_ms / self.total, 1) if self.total else None,
            "p50_ms": self.quantile(0.5),
            "p95_ms": self.quantile(0.95),
            "p99_ms": self.quantile(0.99),
        }


class Registry:
    def __init__(self) -> None:
        self.reset()
        self._cpu0 = time.process_time()
        self._t0 = time.monotonic()

    def reset(self) -> None:
        self.requests: dict[tuple[str, str], Histogram] = defaultdict(Histogram)
        self.statuses: dict[str, int] = defaultdict(int)
        self.counters: dict[str, int] = defaultdict(int)
        self.pool_wait = Histogram()
        self.db_statements = Histogram()
        self.provider_calls = Histogram()
        self.slow_statements = 0

    def request(self, method: str, route: str, status: int, ms: float) -> None:
        self.requests[(method, route)].observe(ms)
        self.statuses[f"{status // 100}xx"] += 1
        if status == 503:
            self.counters["http_503"] += 1

    def inc(self, name: str, n: int = 1) -> None:
        self.counters[name] += n

    def snapshot(self, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        cpu, now = time.process_time(), time.monotonic()
        all_requests = Histogram()
        for h in self.requests.values():
            for i, c in enumerate(h.counts):
                all_requests.counts[i] += c
            all_requests.total += h.total
            all_requests.sum_ms += h.sum_ms
        out = {
            "pid": os.getpid(),
            "interval_s": round(now - self._t0, 1),
            "cpu_s": round(cpu - self._cpu0, 3),
            "rss_mb": round(_rss_mb(), 1),
            "requests": all_requests.summary(),
            "statuses": dict(self.statuses),
            "routes": {
                f"{m} {r}": h.summary() for (m, r), h in sorted(self.requests.items(), key=lambda kv: -kv[1].total)[:40]
            },
            "counters": dict(self.counters),
            "pool_wait": self.pool_wait.summary(),
            "db_statements": self.db_statements.summary(),
            "provider_calls": self.provider_calls.summary(),
            "slow_statements": self.slow_statements,
        }
        if all_requests.total:
            out["cpu_ms_per_request"] = round((cpu - self._cpu0) * 1000 / all_requests.total, 2)
        if extra:
            out.update(extra)
        return out

    def rollover(self, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        snap = self.snapshot(extra)
        self.reset()
        self._cpu0, self._t0 = time.process_time(), time.monotonic()
        return snap


def _rss_mb() -> float:
    try:
        with open("/proc/self/status") as f:  # noqa: PTH123 - Linux only, cheap
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024
    except OSError:
        pass
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


registry = Registry()


def process_gauges() -> dict[str, Any]:
    """Point-in-time values of this process: pool, reference cache, provider slots and background provider work."""
    out: dict[str, Any] = {}
    with contextlib.suppress(Exception):
        from app.core import db

        if db._engine is not None:  # noqa: SLF001 - read-only gauges
            pool = db._engine.sync_engine.pool  # noqa: SLF001
            out["pool"] = {"size": pool.size(), "checked_out": pool.checkedout(), "overflow": pool.overflow()}
    with contextlib.suppress(Exception):
        from app.core import refcache

        out["reference_cache"] = refcache.cache.stats()
    with contextlib.suppress(Exception):
        from app.domains.crowds.besttime import service as bt

        sem = bt._sem  # noqa: SLF001
        if sem is not None:
            from app.core.config import get_settings

            out["provider_in_flight_local"] = get_settings().besttime_max_concurrency - sem._value  # noqa: SLF001
    with contextlib.suppress(Exception):
        from app.domains.crowds import router as crowds_router

        out["provider_late_tasks"] = len(crowds_router._late)  # noqa: SLF001
    return out


async def emit_forever(interval_s: float) -> None:
    """Background task (API lifespan): one `metrics` log line per interval, then reset the interval counters."""
    while True:
        await asyncio.sleep(interval_s)
        try:
            log.info("metrics", extra={"metrics": registry.rollover(process_gauges())})
        except Exception:  # noqa: BLE001 - metrics must never break the API
            log.exception("metrics_emit_failed")
