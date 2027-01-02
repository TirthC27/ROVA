"""Process-local cache of small, rarely changing reference tables (destination categories, data sources).

Both tables hold tens of rows and were read up to three times per request. Each API process keeps one immutable
snapshot per table and reloads it when it is older than ROVA_REFERENCE_CACHE_SECONDS (default 60 s; 0 disables
caching), when a lookup misses (a source inserted by another process or an ingestion run), or when an admin write in
this process calls `invalidate()`. Other processes see an admin change within the TTL. An id miss always reloads (ids
come from foreign keys, so the row exists). A key miss reloads at most once per MISS_RELOAD_SECONDS, so a key that
does not exist cannot turn every request into a reload.

Snapshots are plain frozen dataclasses, never ORM objects, so they cannot be attached to, expired by or flushed through
a request's session. Memory: a few kilobytes per process. Concurrent first loads are coalesced with an asyncio lock.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings

MISS_RELOAD_SECONDS = 5.0


@dataclass(frozen=True, slots=True)
class CategoryRef:
    code: str
    label: str
    theme: str | None
    similarity_group: str


@dataclass(frozen=True, slots=True)
class DataSourceRef:
    id: uuid.UUID
    key: str
    name: str
    kind: str
    license_name: str
    license_url: str | None
    attribution_text: str
    terms_url: str | None
    active: bool
    is_simulated: bool


@dataclass(frozen=True, slots=True)
class _Snapshot:
    categories: dict[str, CategoryRef]
    sources_by_id: dict[uuid.UUID, DataSourceRef]
    sources_by_key: dict[str, DataSourceRef]
    loaded_at: float


class _RefCache:
    def __init__(self) -> None:
        self._snap: _Snapshot | None = None
        self._lock = asyncio.Lock()
        self._last_miss_reload = 0.0
        self.loads = 0  # observability: reloads in this process
        self.hits = 0
        self.misses = 0

    def invalidate(self) -> None:
        self._snap = None

    async def _load(self, session: AsyncSession) -> _Snapshot:
        from app.core.models import DataSource
        from app.domains.discovery.models import DestinationCategory

        cats = (await session.scalars(select(DestinationCategory))).all()
        srcs = (await session.scalars(select(DataSource))).all()
        refs = [
            DataSourceRef(
                s.id,
                s.key,
                s.name,
                s.kind,
                s.license_name,
                s.license_url,
                s.attribution_text,
                s.terms_url,
                s.active,
                s.is_simulated,
            )
            for s in srcs
        ]
        self.loads += 1
        return _Snapshot(
            {c.code: CategoryRef(c.code, c.label, c.theme, c.similarity_group) for c in cats},
            {r.id: r for r in refs},
            {r.key: r for r in refs},
            time.monotonic(),
        )

    @staticmethod
    def _fresh(snap: _Snapshot | None, ttl: float) -> bool:
        return snap is not None and ttl > 0 and time.monotonic() - snap.loaded_at < ttl

    async def snapshot(self, session: AsyncSession, *, refresh: bool = False) -> _Snapshot:
        ttl = get_settings().reference_cache_seconds
        if not refresh and self._fresh(self._snap, ttl):
            self.hits += 1
            return self._snap  # type: ignore[return-value]
        asked = time.monotonic()
        async with self._lock:
            snap = self._snap
            # Another coroutine loaded while this one waited for the lock: use its snapshot.
            if snap is not None and snap.loaded_at >= asked and ttl > 0:
                return snap
            if not refresh and self._fresh(snap, ttl):
                return snap  # type: ignore[return-value]
            self.misses += 1
            snap = await self._load(session)
            self._snap = snap if ttl > 0 else None
            return snap

    async def _after_miss(self, session: AsyncSession) -> _Snapshot | None:
        now = time.monotonic()
        if now - self._last_miss_reload < MISS_RELOAD_SECONDS:
            return None
        self._last_miss_reload = now
        return await self.snapshot(session, refresh=True)

    async def categories(self, session: AsyncSession) -> dict[str, CategoryRef]:
        return (await self.snapshot(session)).categories

    async def sources(self, session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, DataSourceRef]:
        snap = await self.snapshot(session)
        if not ids <= snap.sources_by_id.keys():
            # Ids come from foreign keys, so a miss always means this snapshot is older than the row: reload now.
            snap = await self.snapshot(session, refresh=True)
        return {i: snap.sources_by_id[i] for i in ids if i in snap.sources_by_id}

    async def source_by_key(self, session: AsyncSession, key: str) -> DataSourceRef | None:
        snap = await self.snapshot(session)
        ref = snap.sources_by_key.get(key)
        if ref is None:
            snap = await self._after_miss(session) or snap
            ref = snap.sources_by_key.get(key)
        return ref

    def reset(self) -> None:
        """Tests: forget everything, including the miss throttle."""
        self._snap = None
        self._last_miss_reload = 0.0

    def stats(self) -> dict[str, Any]:
        return {"loads": self.loads, "hits": self.hits, "misses": self.misses}


cache = _RefCache()
