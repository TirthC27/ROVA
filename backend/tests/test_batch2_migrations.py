"""Batch 2 migration chain 0018-0021 over a populated synthetic 0017 database: upgrade, preserved data, no invented
records, constraints, downgrade and re-upgrade. The scratch-database harness is Batch 1's."""

# ruff: noqa: S608 - synthetic literals only
from __future__ import annotations

import pytest
from sqlalchemy.exc import DBAPIError

from tests.test_batch1_migrations import Scratch, db  # noqa: F401  (scratch database fixture)

HEAD = "mrg01"  # the combined head: Batch 2 (0021) merged with the regional destination chain (rd05)
NEW_TABLES = ("account_eligibility", "policy_records", "account_deletions")
TABLES = {
    "users": "id",
    "auth_identities": "id",
    "auth_sessions": "id",
    "refresh_tokens": "id",
    "user_consents": "user_id, purpose",
    "destinations": "id",
    "media_uploads": "id",
    "footprints": "id",
    "creator_applications": "id",
    "creators": "id",
    "referral_attributions": "id",
}


def uid(n: int) -> str:
    return f"00000000-0000-4000-8000-{n:012d}"


OWNER, FAN, SUSPENDED = uid(1), uid(2), uid(3)


async def populate(d: Scratch) -> None:
    await d.sql(
        "insert into users (id, display_name, status, onboarding_completed_at) values "
        f"('{OWNER}', 'Synthetic Owner', 'active', now()), ('{FAN}', 'Synthetic Fan', 'active', null), "
        f"('{SUSPENDED}', null, 'suspended', null)"
    )
    for statement in (
        "insert into auth_identities (id, user_id, provider, subject) "
        "select gen_random_uuid(), id, 'google', 'synthetic-' || id from users",
        "insert into auth_sessions (id, user_id, device_label) select gen_random_uuid(), id, 'synthetic' from users",
        "insert into refresh_tokens (id, session_id, token_hash, expires_at) "
        "select gen_random_uuid(), id, sha256(id::text::bytea), now() + interval '30 days' from auth_sessions",
        "insert into user_consents (user_id, purpose, granted, policy_version, age_confirmed) values "
        f"('{OWNER}', 'location', true, 'v1', true), ('{FAN}', 'community_sharing', true, 'v1', null)",
        "insert into data_sources (id, key, name, kind, license_name, attribution_text) "
        "values (gen_random_uuid(), 'synthetic', 'Synthetic', 'destinations', 'none', 'synthetic')",
        "insert into destinations (id, name, category, location, country_code, status, source_id, source_ref) "
        f"select '{uid(10)}', 'Synthetic Lake', (select min(code) from destination_categories), "
        "ST_MakePoint(77, 12)::geography, 'IN', 'active', (select id from data_sources where key = 'synthetic'), 'r1'",
        "insert into media_uploads (id, owner_user_id, purpose, storage_key, content_type, width, height, "
        f"size_bytes, sha256) values ('{uid(20)}', '{OWNER}', 'footprint', 'synthetic/p.jpg', 'image/jpeg', 1, 1, 1, "
        "repeat('0', 64))",
        "insert into footprints (id, user_id, destination_id, visited_at, location_verified, photo_upload_id) "
        f"values (gen_random_uuid(), '{OWNER}', '{uid(10)}', now(), false, '{uid(20)}')",
        "insert into creator_applications (id, user_id, full_name, contact_email, instagram_handle, x_handle, "
        f"audience_range, terms_version, status) values ('{uid(30)}', '{OWNER}', 'Synthetic', 'c@example.test', "
        # A handle the Batch 2 rules would refuse stays stored: existing applications are not rewritten.
        "'old..handle', null, 'under_1k', 't', 'approved')",
        f"insert into creators (id, user_id, application_id, referral_code) values ('{uid(31)}', '{OWNER}', "
        f"'{uid(30)}', 'ROVA-SYNTHETIC')",
        "insert into referral_attributions (id, creator_id, referred_user_id) "
        f"values (gen_random_uuid(), '{uid(31)}', '{FAN}')",
    ):
        await d.sql(statement)


async def snapshot(d: Scratch, like: dict[str, list[dict]] | None = None) -> dict[str, list[dict]]:
    """Every row of the tables above; with `like`, only the columns that snapshot had (later revisions add some)."""
    out = {}
    for table, order in TABLES.items():
        rows = await d.sql(f"select to_jsonb(t) from {table} t order by {order}")
        assert rows, table
        out[table] = [r[0] if like is None else {k: r[0][k] for k in like[table][0]} for r in rows]
    return out


async def assert_schema(d: Scratch) -> None:
    assert await d.version() == HEAD
    for table in NEW_TABLES:  # no historical eligibility, Terms acceptance or deletion is manufactured
        assert await d.scalar(f"select count(*) from {table}") == 0, table
    assert await d.scalar("select count(*) from referral_attributions where source is not null") == 0
    assert await d.scalar("select count(*) from pg_constraint where not convalidated") == 0
    assert await d.scalar("select count(*) from pg_index where not indisvalid") == 0
    d.alembic("check")


async def test_fresh_database_reaches_the_batch2_head(db):  # noqa: F811
    db.alembic("upgrade", "head")
    await assert_schema(db)


async def test_populated_0017_upgrades_downgrades_and_upgrades_again(db):  # noqa: F811
    db.alembic("upgrade", "0017")
    await populate(db)
    before = await snapshot(db)

    db.alembic("upgrade", "head")
    await assert_schema(db)
    assert await snapshot(db, before) == before

    for bad in (
        "update users set status = 'closed'",
        "update referral_attributions set source = 'other'",
        f"insert into referral_attributions (id, creator_id, referred_user_id) "
        f"values (gen_random_uuid(), '{uid(31)}', '{FAN}')",
        f"insert into account_eligibility values ('{uid(99)}', now(), 18, 'Asia/Kolkata')",
        "insert into policy_records (user_id, document, version, action, recorded_at, flow, mechanism, policy_url) "
        f"values ('{FAN}', 'privacy', 'v', 'accepted', now(), 'f', 'm', 'u')",
    ):
        with pytest.raises(DBAPIError):
            await db.sql(bad)

    db.alembic("downgrade", "0017")
    assert await db.version() == "0017"
    for table in NEW_TABLES:
        assert await db.scalar(f"select to_regclass('{table}')") is None, table
    assert await snapshot(db, before) == before

    db.alembic("upgrade", "head")
    await assert_schema(db)
    assert await snapshot(db, before) == before
