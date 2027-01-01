"""Process-local reference-data cache: freshness, invalidation, misses, concurrency and the request path."""

from __future__ import annotations

import asyncio

from sqlalchemy import event as sa_event
from sqlalchemy import insert, update

from app.core import refcache
from app.core.config import get_settings
from app.core.db import get_engine
from app.core.models import DataSource
from tests import factories as f

SRC = {"kind": "photos", "license_name": "CC BY 4.0", "attribution_text": "Test"}


def count_table_reads(statements: list[str], table: str) -> int:
    return sum(f"FROM {table}" in q for q in statements)


async def _record(fn):  # noqa: ANN001, ANN202
    statements: list[str] = []

    def rec(conn, cursor, statement, *args):  # noqa: ANN001, ANN002
        statements.append(statement)

    sa_event.listen(get_engine().sync_engine, "before_cursor_execute", rec)
    try:
        await fn()
    finally:
        sa_event.remove(get_engine().sync_engine, "before_cursor_execute", rec)
    return statements


async def test_categories_are_read_once_per_ttl(session):
    async def twice():
        await refcache.cache.categories(session)
        await refcache.cache.categories(session)

    assert count_table_reads(await _record(twice), "destination_categories") == 1


async def test_new_source_id_is_found_immediately(session):
    await refcache.cache.sources(session, set())  # snapshot without the new row
    sid = (
        await session.execute(insert(DataSource).values(key="t-new", name="New", **SRC).returning(DataSource.id))
    ).scalar()
    await session.commit()
    got = await refcache.cache.sources(session, {sid})
    assert got[sid].name == "New"


async def test_admin_change_is_seen_after_invalidate_and_after_ttl(session, monkeypatch):
    sid = (
        await session.execute(insert(DataSource).values(key="t-edit", name="Old", **SRC).returning(DataSource.id))
    ).scalar()
    await session.commit()
    assert (await refcache.cache.sources(session, {sid}))[sid].name == "Old"
    await session.execute(update(DataSource).where(DataSource.id == sid).values(name="New"))
    await session.commit()
    assert (await refcache.cache.sources(session, {sid}))[sid].name == "Old"  # within the TTL
    refcache.cache.invalidate()
    assert (await refcache.cache.sources(session, {sid}))[sid].name == "New"
    await session.execute(update(DataSource).where(DataSource.id == sid).values(name="Newer"))
    await session.commit()
    monkeypatch.setattr(get_settings(), "reference_cache_seconds", 0.05)
    await asyncio.sleep(0.1)
    assert (await refcache.cache.sources(session, {sid}))[sid].name == "Newer"


async def test_missing_key_does_not_reload_on_every_call(session):
    async def lookups():
        for _ in range(5):
            assert await refcache.cache.source_by_key(session, "does-not-exist") is None

    assert count_table_reads(await _record(lookups), "data_sources") <= 2  # first load + one throttled miss reload


async def test_concurrent_first_loads_are_coalesced():
    from app.core.db import get_sessionmaker

    async def one():
        async with get_sessionmaker()() as s:
            return await refcache.cache.categories(s)

    async def many():
        await asyncio.gather(*(one() for _ in range(20)))

    assert count_table_reads(await _record(many), "destination_categories") == 1


async def test_admin_data_source_upsert_invalidates(client, session):
    from tests.conftest import sign_in

    user = await sign_in(client, "admin-ref")
    await f.make_role(session, user["user"]["id"])
    body = {"key": "t-admin", "name": "Admin Source", "kind": "photos", "license_name": "CC0", "attribution_text": "A"}
    r = await client.post("/api/v1/internal/admin/data-sources", json=body, headers=user["headers"])
    assert r.status_code == 200, r.text
    await refcache.cache.categories(session)
    r = await client.post(
        "/api/v1/internal/admin/data-sources", json={**body, "name": "Renamed"}, headers=user["headers"]
    )
    assert (await refcache.cache.source_by_key(session, "t-admin")).name == "Renamed"
