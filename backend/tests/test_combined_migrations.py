"""The combined graph: Batch 2 (0018-0021) and the regional destination chain (rd01-rd05) both continue from 0017 and
join at mrg01. A populated synthetic database reaches the single head from 0017, from 0021 and from rd05, keeps its
accounts, catalogue, consent generations, referral attributions, photo references, places and publication controls,
keeps every foreign key valid, and survives downgrade and re-upgrade. The scratch-database harness is Batch 1's."""

# ruff: noqa: S608 - synthetic literals only
from __future__ import annotations

from tests.test_batch1_migrations import Scratch, db  # noqa: F401  (scratch database fixture)
from tests.test_batch2_migrations import TABLES as BATCH2_TABLES
from tests.test_batch2_migrations import populate as populate_accounts
from tests.test_batch2_migrations import uid

HEAD = "mrg01"
OWNER, FAN, LAKE, PLACE, PHOTO = uid(1), uid(2), uid(10), uid(40), uid(41)
TABLES = {
    **BATCH2_TABLES,
    "places": "id",
    "destination_photos": "id",
    "wishlist_items": "user_id, destination_id",
}
PUBLICATION = {"launch_areas": "code", "destination_publication": "destination_id"}
BATCH2_ROWS = {"account_eligibility": "user_id", "referral_attributions": "id"}


async def populate(d: Scratch) -> None:
    """0017 schema: Batch 2's synthetic accounts plus a place, a licensed photo, a saved place, consent generations."""
    await populate_accounts(d)
    src = "(select id from data_sources where key = 'synthetic')"
    await d.sql(
        "insert into places (id, kind, name, country_code, location, source_id, source_ref) "
        f"values ('{PLACE}', 'town', 'Synthetic Town', 'IN', ST_MakePoint(77.01, 12.01)::geography, {src}, 'p1')",
        f"update destinations set place_id = '{PLACE}' where id = '{LAKE}'",
        "insert into destination_photos (id, destination_id, url, author, license_name, attribution_text, source_id, "
        f"source_ref) values ('{PHOTO}', '{LAKE}', 'https://example.invalid/p.jpg', 'Synthetic', 'CC0', "
        f"'Synthetic', {src}, 'ph1')",
        f"insert into wishlist_items (user_id, destination_id) values ('{FAN}', '{LAKE}')",
        f"update user_consents set generation = 3 where user_id = '{OWNER}'",
    )


async def snapshot(d: Scratch, tables: dict[str, str], like: dict | None = None) -> dict[str, list[dict]]:
    """Every row; with `like`, only the columns that snapshot had (later revisions add some)."""
    out = {}
    for table, order in tables.items():
        rows = await d.sql(f"select to_jsonb(t) from {table} t order by {order}")
        assert rows, table
        out[table] = [r[0] if like is None else {k: r[0][k] for k in like[table][0]} for r in rows]
    return out


async def versions(d: Scratch) -> set[str]:
    return {r[0] for r in await d.sql("select version_num from alembic_version")}


async def foreign_keys(d: Scratch) -> list[str]:
    return [r[0] for r in await d.sql("select conname from pg_constraint where contype = 'f' order by conname")]


async def assert_integrity(d: Scratch) -> None:
    """No NOT VALID constraint or invalid index, and no orphan row behind any single-column foreign key."""
    assert await d.scalar("select count(*) from pg_constraint where not convalidated") == 0
    assert await d.scalar("select count(*) from pg_index where not indisvalid") == 0
    fks = await d.sql(
        "select c.conrelid::regclass::text, a.attname, c.confrelid::regclass::text, b.attname "
        "from pg_constraint c "
        "join pg_attribute a on a.attrelid = c.conrelid and a.attnum = c.conkey[1] "
        "join pg_attribute b on b.attrelid = c.confrelid and b.attnum = c.confkey[1] "
        "where c.contype = 'f' and cardinality(c.conkey) = 1"
    )
    assert fks
    for child, col, parent, ref in fks:
        orphans = await d.scalar(
            f'select count(*) from {child} x where x."{col}" is not null '
            f'and not exists (select 1 from {parent} p where p."{ref}" = x."{col}")'
        )
        assert orphans == 0, f"{child}.{col} -> {parent}.{ref}"


async def assert_head(d: Scratch) -> None:
    assert await versions(d) == {HEAD}
    await assert_integrity(d)
    d.alembic("check")  # the schema matches the models


async def add_publication(d: Scratch) -> None:
    """rd05 schema: a launch area and a published, reviewed destination."""
    await d.sql(
        "insert into launch_areas (code, name, country_code, supported) values ('syn-area', 'Synthetic', 'IN', true)",
        "insert into destination_publication (destination_id, status, launch_area_code, visitor_suitability, "
        "reviewed_by, reviewed_at, published_at) "
        f"values ('{LAKE}', 'published', 'syn-area', 'public_visitor', 'synthetic-reviewer', now(), now())",
    )


async def add_batch2_rows(d: Scratch) -> None:
    """0021 schema: an eligibility record and a manual referral source."""
    await d.sql(
        f"insert into account_eligibility values ('{OWNER}', now(), 18, 'Asia/Kolkata')",
        "update referral_attributions set source = 'manual'",
    )


async def test_0017_upgrades_to_the_single_head_and_keeps_data(db):  # noqa: F811
    db.alembic("upgrade", "0017")
    await populate(db)
    before = await snapshot(db, TABLES)

    db.alembic("upgrade", "head")
    await assert_head(db)
    assert await snapshot(db, TABLES, before) == before
    assert await db.scalar(f"select generation from user_consents where user_id = '{OWNER}'") == 3
    assert await db.scalar("select count(*) from destination_publication") == 0  # no publication invented
    assert await db.scalar(f"select place_id::text from destinations where id = '{LAKE}'") == PLACE


async def test_0021_upgrades_to_the_single_head_and_keeps_batch2_rows(db):  # noqa: F811
    db.alembic("upgrade", "0017")
    await populate(db)
    before = await snapshot(db, TABLES)
    db.alembic("upgrade", "0021")
    assert await versions(db) == {"0021"}
    await add_batch2_rows(db)
    batch2 = await snapshot(db, BATCH2_ROWS)

    db.alembic("upgrade", "head")
    await assert_head(db)
    assert await snapshot(db, TABLES, before) == before
    assert await snapshot(db, BATCH2_ROWS) == batch2
    assert await db.scalar("select count(*) from referral_attributions where source = 'manual'") == 1


async def test_rd05_upgrades_to_the_single_head_and_keeps_publication_controls(db):  # noqa: F811
    db.alembic("upgrade", "0017")
    await populate(db)
    before = await snapshot(db, TABLES)
    db.alembic("upgrade", "rd05")
    assert await versions(db) == {"rd05"}
    await add_publication(db)
    published = await snapshot(db, PUBLICATION)

    db.alembic("upgrade", "head")
    await assert_head(db)
    assert await snapshot(db, TABLES, before) == before
    assert await snapshot(db, PUBLICATION) == published
    # Batch 2 invents no eligibility, Terms acceptance, deletion or referral source for existing accounts.
    for table in ("account_eligibility", "policy_records", "account_deletions"):
        assert await db.scalar(f"select count(*) from {table}") == 0, table
    assert await db.scalar("select count(*) from referral_attributions where source is not null") == 0


async def test_downgrade_to_both_heads_and_to_0017_then_upgrade_again(db):  # noqa: F811
    db.alembic("upgrade", "0017")
    await populate(db)
    before = await snapshot(db, TABLES)
    fks_0017 = await foreign_keys(db)
    db.alembic("upgrade", "head")
    await add_publication(db)
    await add_batch2_rows(db)
    published, batch2 = await snapshot(db, PUBLICATION), await snapshot(db, BATCH2_ROWS)
    fks_head = await foreign_keys(db)

    db.alembic("downgrade", "rd05")  # from mrg01 this undoes only the merge: both chains stay applied
    assert await versions(db) == {"0021", "rd05"}
    assert await snapshot(db, PUBLICATION) == published and await snapshot(db, BATCH2_ROWS) == batch2
    db.alembic("upgrade", "head")
    await assert_head(db)
    assert await foreign_keys(db) == fks_head

    db.alembic("downgrade", "0017")
    assert await versions(db) == {"0017"}
    for table in ("account_eligibility", "account_deletions", "destination_publication", "launch_areas"):
        assert await db.scalar(f"select to_regclass('{table}')") is None, table
    assert await snapshot(db, TABLES, before) == before
    assert await foreign_keys(db) == fks_0017
    await assert_integrity(db)

    db.alembic("upgrade", "head")
    await assert_head(db)
    assert await snapshot(db, TABLES, before) == before
    assert await foreign_keys(db) == fks_head
