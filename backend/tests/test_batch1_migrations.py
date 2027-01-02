"""Migrations 0014-0017 on real databases: fresh and populated upgrades, the FINDING-7010 re-run of 0016,
interrupted-migration recovery, rollback to 0013 and re-upgrade, and the shared trigger counters of 0015.

Each migration scenario runs Alembic against its own scratch database on the test server (needs CREATEDB, and the
rights to create the postgis and pg_trgm extensions), so the suite's database is never downgraded or stamped."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import uuid
from collections.abc import AsyncIterator

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import make_url, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.errors import ApiError
from app.core.ratelimit import Limit, enforce_persistent, hit_persistent
from app.domains.crowds.besttime import read
from tests.besttime.test_week_hours import SHAPES
from tests.conftest import BACKEND, TEST_DB

VENUES = 4500  # more than two backfill batches of 2,000
GIST = "ix_destinations_name_trgm_gist"
B_GRANTED, B_WITHDRAWN = uuid.UUID(int=1), uuid.UUID(int=2)
SHAPE_NAMES = sorted(SHAPES)
# Columns (and one table) added after 0013, left out when comparing pre-existing data.
ADDED_COLUMNS = {"user_consents": "generation", "besttime_venues": "week_hours", "destinations": "editorial_fields"}
TABLES = {
    "users": "id",
    "user_consents": "user_id, purpose",
    "data_sources": "key",
    "destinations": "id",
    "footprints": "id",
    "wishlist_items": "user_id, destination_id",
    "besttime_venues": "venue_id",
    "besttime_venue_mappings": "destination_id",
}


class Scratch:
    def __init__(self, name: str) -> None:
        self.url = make_url(TEST_DB).set(database=name).render_as_string(hide_password=False)
        self.engine = create_async_engine(self.url, poolclass=NullPool)

    def alembic(self, *args: str, ok: bool = True) -> str:
        r = subprocess.run(  # noqa: S603
            [sys.executable, "-m", "alembic", *args],
            cwd=BACKEND,
            env={**os.environ, "ROVA_DATABASE_URL": self.url},
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert (r.returncode == 0) is ok, f"alembic {' '.join(args)}\n{r.stdout}\n{r.stderr}"
        return r.stdout + r.stderr

    async def sql(self, *statements: str, params: dict | list[dict] | None = None) -> list:
        """Run the statements in one transaction and return the rows of the last one."""
        async with self.engine.begin() as conn:
            for s in statements:
                result = await conn.execute(text(s), params)
            return list(result) if result.returns_rows else []

    async def scalar(self, statement: str):  # noqa: ANN201
        return (await self.sql(statement))[0][0]

    async def version(self) -> str:
        return await self.scalar("select version_num from alembic_version")


@pytest.fixture
async def db() -> AsyncIterator[Scratch]:
    name = f"rova_mig_{uuid.uuid4().hex[:12]}"
    admin = create_async_engine(TEST_DB, poolclass=NullPool, isolation_level="AUTOCOMMIT")
    async with admin.connect() as conn:
        await conn.execute(text(f"CREATE DATABASE {name}"))
    scratch = Scratch(name)
    try:
        yield scratch
    finally:
        await scratch.engine.dispose()
        async with admin.connect() as conn:
            await conn.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        await admin.dispose()


async def populate(db: Scratch) -> None:
    """Synthetic rows in the 0013 schema: consents, destinations, user records and cached typical weeks."""
    await db.sql("insert into users (id) values (:id)", params=[{"id": B_GRANTED}, {"id": B_WITHDRAWN}])
    await db.sql(
        "insert into user_consents (user_id, purpose, granted, policy_version, age_confirmed) "
        "values (:u, :p, :g, 'v1', :a)",
        params=[
            {"u": B_GRANTED, "p": "location", "g": True, "a": True},
            {"u": B_GRANTED, "p": "community_sharing", "g": False, "a": None},
            {"u": B_WITHDRAWN, "p": "location", "g": False, "a": None},
            {"u": B_WITHDRAWN, "p": "crowd_alerts", "g": True, "a": None},
        ],
    )
    await db.sql(
        "insert into data_sources (id, key, name, kind, license_name, attribution_text) "
        "values (gen_random_uuid(), 'synthetic', 'Synthetic', 'destinations', 'none', 'synthetic')"
    )
    await db.sql(
        "insert into destinations (id, name, category, location, country_code, status, source_id, source_ref) "
        "select gen_random_uuid(), 'Synthetic Lake ' || n, (select min(code) from destination_categories), "
        "ST_MakePoint(77 + n * 0.001, 12)::geography, 'IN', case when n % 10 = 0 then 'inactive' else 'active' end, "
        "(select id from data_sources where key = 'synthetic'), 'ref-' || n from generate_series(1, 200) n"
    )
    await db.sql(
        "insert into footprints (id, user_id, destination_id, visited_at, location_verified) "  # noqa: S608
        f"select gen_random_uuid(), '{B_GRANTED}', id, now(), false from destinations where source_ref like 'ref-1%'"
    )
    await db.sql(
        "insert into wishlist_items (user_id, destination_id) "  # noqa: S608
        f"select '{B_WITHDRAWN}', id from destinations where source_ref like 'ref-2%'"
    )
    await db.sql(
        "insert into besttime_venues (venue_id, timezone, forecast_status, week, week_fetched_at) "
        "values (:id, 'Asia/Kolkata', 'ok', cast(:week as jsonb), now())",
        params=[{"id": f"ven_{n:05d}", "week": json.dumps(week_of(n))} for n in range(VENUES)]
        + [{"id": "ven_no_week", "week": None}],
    )
    await db.sql(
        "insert into besttime_venue_mappings (destination_id, state, besttime_venue_id) "
        "select id, 'matched', 'ven_00000' from destinations where source_ref = 'ref-1'"
    )


def week_of(n: int) -> dict:
    return SHAPES[SHAPE_NAMES[n % len(SHAPE_NAMES)]]


async def snapshot(db: Scratch) -> dict[str, list]:
    return {
        table: [
            r[0]
            for r in await db.sql(
                f"select (to_jsonb(t) - '{ADDED_COLUMNS.get(table, '')}')::text from {table} t order by {order}"  # noqa: S608
            )
        ]
        for table, order in TABLES.items()
    }


async def assert_week_hours(db: Scratch) -> None:
    """Every row's derived array matches the Python reading of its JSON, which stays authoritative."""
    rows = await db.sql("select venue_id, week, week_hours from besttime_venues")
    assert len(rows) == VENUES + 1
    wrong = [venue_id for venue_id, week, hours in rows if hours != read.week_hours_from_json(week)]
    assert not wrong, wrong[:5]


async def generations(db: Scratch) -> dict[tuple[uuid.UUID, str], int]:
    rows = await db.sql("select user_id, purpose, generation from user_consents")
    return {(u, p): g for u, p, g in rows}


EXPECTED_GENERATIONS = {
    (B_GRANTED, "location"): 1,
    (B_GRANTED, "community_sharing"): 1,
    (B_WITHDRAWN, "location"): 2,  # withdrawn when 0014 ran: its queued events can never count again
    (B_WITHDRAWN, "crowd_alerts"): 1,
}


async def objects_0016(db: Scratch) -> dict[str, int]:
    return {
        "column": await db.scalar(
            "select count(*) from information_schema.columns "
            "where table_name = 'besttime_venues' and column_name = 'week_hours'"
        ),
        "trigger": await db.scalar(
            "select count(*) from pg_trigger where tgrelid = 'besttime_venues'::regclass and not tgisinternal"
        ),
        "functions": await db.scalar(
            "select count(*) from pg_proc where proname in ('besttime_week_hours', 'besttime_venues_week_hours')"
        ),
    }


ONCE = {"column": 1, "trigger": 1, "functions": 2}
# Batch 2 (0018-0021) and the regional destination chain (rd01-rd05) both continue from 0017; mrg01 joins them.
HEAD = "mrg01"


async def assert_head(db: Scratch) -> None:
    assert await db.version() == HEAD
    assert await objects_0016(db) == ONCE
    assert await db.scalar(f"select indisvalid from pg_index where indexrelid = '{GIST}'::regclass")  # noqa: S608
    assert await db.scalar("select count(*) from pg_extension where extname in ('postgis', 'pg_trgm')") == 2
    assert await db.scalar("select count(*) from pg_constraint where not convalidated") == 0
    assert await db.scalar("select count(*) from pg_index where not indisvalid") == 0
    db.alembic("check")  # the schema matches the models


def test_migration_graph_is_two_linear_chains_joined_at_mrg01():
    config = Config()
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    script = ScriptDirectory.from_config(config)
    assert script.get_heads() == [HEAD]
    assert script.get_revision(HEAD).down_revision == ("0021", "rd05")
    chain = [(r.revision, r.down_revision) for r in script.iterate_revisions("0021", "0013")]
    numbers = range(21, 13, -1)
    assert chain == [(f"{n:04d}", f"{n - 1:04d}") for n in numbers]
    chain = [(r.revision, r.down_revision) for r in script.iterate_revisions("rd05", "0017")]
    assert chain == [("rd05", "rd04"), ("rd04", "rd03"), ("rd03", "rd02"), ("rd02", "rd01"), ("rd01", "0017")]


async def test_fresh_database_upgrades_to_head(db):
    db.alembic("upgrade", "head")
    await assert_head(db)


async def test_populated_0013_upgrades_to_head_and_rolls_back_and_upgrades_again(db):
    db.alembic("upgrade", "0013")
    await populate(db)
    before = await snapshot(db)

    db.alembic("upgrade", "head")
    await assert_head(db)
    assert await snapshot(db) == before
    assert await generations(db) == EXPECTED_GENERATIONS
    await assert_week_hours(db)
    # Name search is answered by the new index.
    knn = "select name from destinations order by (lower(name::text) || ' ') <-> 'lake 7' limit 5"
    plan = await db.sql("set local enable_seqscan = off", f"explain {knn}")
    assert GIST in "\n".join(r[0] for r in plan)
    assert len(await db.sql(knn)) == 5

    # Foreign keys and unique constraints still hold.
    for bad in (
        f"insert into wishlist_items (user_id, destination_id) values ('{B_GRANTED}', gen_random_uuid())",  # noqa: S608
        "insert into wishlist_items select * from wishlist_items limit 1",
        "insert into besttime_venue_mappings (destination_id, state, besttime_venue_id) "
        "select id, 'matched', 'ven_missing' from destinations where source_ref = 'ref-2'",
    ):
        with pytest.raises(DBAPIError):
            await db.sql(bad)

    db.alembic("downgrade", "0013")
    assert await db.version() == "0013"
    assert await objects_0016(db) == {"column": 0, "trigger": 0, "functions": 0}
    assert await db.scalar("select to_regclass('trigger_counters')") is None
    assert await db.scalar(f"select to_regclass('{GIST}')") is None  # noqa: S608
    assert await snapshot(db) == before

    db.alembic("upgrade", "head")
    await assert_head(db)
    assert await snapshot(db) == before
    await assert_week_hours(db)
    assert await generations(db) == EXPECTED_GENERATIONS


async def test_0016_reruns_over_its_own_objects(db):
    """FINDING-7010: the DDL committed and the backfill ran partly, but the revision was never recorded."""
    db.alembic("upgrade", "0013")
    await populate(db)
    db.alembic("upgrade", "0016")
    assert await objects_0016(db) == ONCE
    await assert_week_hours(db)
    # A partly filled column (the trigger would refill it, so it is off while emptying).
    await db.sql(
        "alter table besttime_venues disable trigger besttime_venues_week_hours",
        "update besttime_venues set week_hours = null where venue_id >= 'ven_01000'",
        "alter table besttime_venues enable trigger besttime_venues_week_hours",
    )
    before = await snapshot(db)

    db.alembic("stamp", "0015")  # disposable database only: never a substitute for running a migration
    assert await objects_0016(db) == ONCE
    db.alembic("upgrade", "0016")

    assert await db.version() == "0016"
    assert await objects_0016(db) == ONCE
    await assert_week_hours(db)
    assert await snapshot(db) == before

    db.alembic("upgrade", "head")
    await assert_head(db)
    assert await snapshot(db) == before


async def test_0016_resumes_a_backfill_that_failed_part_way(db):
    db.alembic("upgrade", "0013")
    await populate(db)
    db.alembic("upgrade", "0015")
    before = await snapshot(db)
    # Make the second batch of the real backfill fail.
    await db.sql(
        "create function interrupt() returns trigger language plpgsql as "
        "$$ begin raise exception 'interrupted backfill'; end $$"
    )
    await db.sql(
        "create trigger zz_interrupt before update on besttime_venues for each row "
        "when (new.venue_id = 'ven_02500') execute function interrupt()"
    )

    assert "interrupted backfill" in db.alembic("upgrade", "0016", ok=False)
    assert await db.version() == "0015"
    assert await objects_0016(db) == {**ONCE, "trigger": 2}
    filled = "select count(*) from besttime_venues where week_hours is not null"
    first_batch = sum(read.week_hours_from_json(week_of(n)) is not None for n in range(2000))
    assert await db.scalar(filled) == first_batch  # the first batch stayed committed
    written = "select venue_id, xmin::text from besttime_venues where week_hours is not null and venue_id < 'ven_02000'"
    first_writes = await db.sql(written)

    await db.sql("drop trigger zz_interrupt on besttime_venues", "drop function interrupt()")
    db.alembic("upgrade", "head")
    await assert_head(db)
    await assert_week_hours(db)
    assert await snapshot(db) == before
    assert sorted(await db.sql(written)) == sorted(first_writes)  # filled rows were not rewritten


async def test_0017_replaces_the_invalid_index_of_an_interrupted_build(db):
    db.alembic("upgrade", "0016")
    writer = create_async_engine(db.url, poolclass=NullPool)
    builder = create_async_engine(db.url, poolclass=NullPool, isolation_level="AUTOCOMMIT")
    try:
        async with writer.connect() as w:
            await w.execute(text("update destinations set name = name"))  # holds the concurrent build back
            async with builder.connect() as b:
                await b.execute(text("set lock_timeout = '500ms'"))
                with pytest.raises(DBAPIError):
                    await b.execute(
                        text(
                            f"create index concurrently {GIST} on destinations "
                            "using gist ((lower((name)::text) || ' ') gist_trgm_ops (siglen = 32))"
                        )
                    )
            await w.rollback()
    finally:
        await writer.dispose()
        await builder.dispose()
    assert await db.scalar(f"select indisvalid from pg_index where indexrelid = '{GIST}'::regclass") is False  # noqa: S608

    db.alembic("upgrade", "head")
    await assert_head(db)


async def test_trigger_counters_are_shared_by_concurrent_workers_and_enforce_the_limit():
    """0015: separate engines stand for separate API processes."""
    limit = Limit("migration-test", 20, 3600)
    workers = [create_async_engine(TEST_DB, poolclass=NullPool) for _ in range(3)]

    async def hit(i: int) -> int:
        async with AsyncSession(workers[i % len(workers)]) as s:
            return (await hit_persistent(s, [(limit, "subject")]))[0]

    try:
        counts = await asyncio.gather(*(hit(i) for i in range(limit.max_requests)))
        assert sorted(counts) == list(range(1, limit.max_requests + 1))  # no lost updates
        async with AsyncSession(workers[0]) as s:
            with pytest.raises(ApiError) as refused:
                await enforce_persistent(s, [(limit, "subject")])
        assert refused.value.status == 429
    finally:
        for engine in workers:
            await engine.dispose()
