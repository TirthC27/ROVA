"""Fixed-window rate limiting.

Uses Redis when ROVA_REDIS_URL is configured (shared across API instances); otherwise a bounded
in-process store, which is correct only for a single API process (documented in ADR-006).
"""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import ApiError


@dataclass(frozen=True)
class Limit:
    name: str
    max_requests: int
    window_seconds: int


class _MemoryStore:
    def __init__(self, max_keys: int = 50_000) -> None:
        self._d: OrderedDict[str, tuple[int, float]] = OrderedDict()
        self._max = max_keys

    async def hit(self, key: str, window: int) -> int:
        now = time.monotonic()
        count, reset = self._d.get(key, (0, now + window))
        if now >= reset:
            count, reset = 0, now + window
        count += 1
        self._d[key] = (count, reset)
        self._d.move_to_end(key)
        while len(self._d) > self._max:
            self._d.popitem(last=False)
        return count

    def clear(self) -> None:
        self._d.clear()


class _RedisStore:
    def __init__(self, url: str) -> None:
        import redis.asyncio as redis

        self._r = redis.from_url(url)

    async def hit(self, key: str, window: int) -> int:
        bucket = int(time.time() // window)
        k = f"rl:{key}:{bucket}"
        async with self._r.pipeline(transaction=True) as p:
            p.incr(k)
            p.expire(k, window + 5)
            count, _ = await p.execute()
        return int(count)


_store: _MemoryStore | _RedisStore | None = None


def get_store() -> _MemoryStore | _RedisStore:
    global _store
    if _store is None:
        url = get_settings().redis_url
        _store = _RedisStore(url) if url else _MemoryStore()
    return _store


def reset_memory_store() -> None:
    if isinstance(_store, _MemoryStore):
        _store.clear()


def client_ip(request: Request) -> str:
    # The connection address. uvicorn replaces it with the X-Forwarded-For client only for peers listed in
    # FORWARDED_ALLOW_IPS (Dockerfile: none by default), so never read forwarded headers here.
    return request.client.host if request.client else "unknown"


async def enforce(limit: Limit, subject: str) -> None:
    if not get_settings().rate_limit_enabled:
        return
    count = await get_store().hit(f"{limit.name}:{subject}", limit.window_seconds)
    if count > limit.max_requests:
        raise ApiError(
            429,
            "rate_limited",
            "Too many requests. Please retry later.",
            headers={"Retry-After": str(limit.window_seconds)},
        )


def by_ip(limit: Limit) -> Callable:
    async def dep(request: Request) -> None:
        await enforce(limit, client_ip(request))

    return dep
