"""Backup restore against the deletion ledger (Batch 2 follow-up). A real `pg_dump` taken before a deletion request
is restored into an empty database after the account was permanently deleted. Both databases are scratch databases;
all accounts are synthetic. The recovery period is passed with the controllable clock."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core import jobs
from app.core.config import get_settings
from app.core.db import dispose_engine, get_sessionmaker
from app.domains.users import deletion
from tests import factories as f
from tests.conftest import BACKEND, TEST_DB, authorize_location, google_token, sign_in
from tests.test_batch1_migrations import Scratch
from tests.test_batch2_deletion import (
    COLA,
    author,
    cleanup,
    count,
    footprint,
    request_deletion,
    restore,
    status_of,
    upload,
)


def pg(tool: str, database: str, *args: str) -> None:
    url = make_url(database)
    env = {**os.environ, "PGPASSWORD": url.password or ""}
    cmd = [tool, "-h", url.host, "-p", str(url.port), "-U", url.username, *args]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=300)  # noqa: S603
    assert r.returncode == 0, f"{tool}: {r.stderr}"


class Databases:
    """A live database the application is pointed at, and restores of older backups of it."""

    def __init__(self, admin, monkeypatch, tmp_path: Path) -> None:  # noqa: ANN001
        self.admin, self.monkeypatch, self.tmp_path = admin, monkeypatch, tmp_path
        self.created: list[Scratch] = []

    async def create(self) -> Scratch:
        name = f"rova_restore_{uuid.uuid4().hex[:12]}"
        async with self.admin.connect() as conn:
            await conn.execute(text(f"CREATE DATABASE {name}"))
        self.created.append(Scratch(name))
        return self.created[-1]

    async def use(self, db: Scratch) -> None:
        await dispose_engine()
        self.monkeypatch.setattr(get_settings(), "database_url", db.url)

    def backup(self) -> Path:
        dump = self.tmp_path / "before-deletion.dump"
        pg("pg_dump", self.created[-1].url, "-Fc", "-f", str(dump), make_url(self.created[-1].url).database)
        return dump

    async def restore_backup(self, dump: Path) -> None:
        db = await self.create()
        pg("pg_restore", db.url, "--exit-on-error", "-d", make_url(db.url).database, str(dump))
        await self.use(db)


@pytest.fixture
async def databases(monkeypatch, tmp_path) -> AsyncIterator[Databases]:
    # A storage directory of its own: it holds the ledger, and is not part of the database backup.
    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path / "storage"))
    admin = create_async_engine(TEST_DB, poolclass=NullPool, isolation_level="AUTOCOMMIT")
    dbs = Databases(admin, monkeypatch, tmp_path)
    live = await dbs.create()
    live.alembic("upgrade", "head")
    await dbs.use(live)
    try:
        yield dbs
    finally:
        await dispose_engine()
        async with admin.connect() as conn:
            for db in dbs.created:
                await db.engine.dispose()
                await conn.execute(text(f"DROP DATABASE IF EXISTS {db.url.rsplit('/', 1)[1]} WITH (FORCE)"))
        await admin.dispose()


async def run_cleanup_job() -> None:
    async with get_sessionmaker()() as s:
        await jobs.enqueue(s, "account_cleanup")
        await s.commit()
    assert await jobs.run_one("test", ["account_cleanup"]) is True
    async with get_sessionmaker()() as s:
        [(status,)] = await f.raw(s, "select status from jobs where kind = 'account_cleanup'")
    assert status == "succeeded"


async def reconcile_command() -> str:
    """The operator's command, in its own process."""
    env = {
        **os.environ,
        "ROVA_DATABASE_URL": get_settings().database_url,
        "ROVA_LOCAL_STORAGE_DIR": get_settings().local_storage_dir,
    }
    r = await asyncio.to_thread(
        subprocess.run,
        [sys.executable, "-m", "app.domains.users.deletion", "reconcile"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


async def delete_after_backup(client, databases: Databases) -> tuple[Path, dict, dict]:
    """Create accounts, back up, then delete one permanently."""
    leaver, stays = await author(client, "leaver"), await author(client, "stays")
    await authorize_location(client, leaver)
    async with get_sessionmaker()() as s:
        d = await f.destination(s, "Cola", *COLA)
    photo, _ = await upload(client, leaver)
    await footprint(client, leaver, d, photo)
    dump = databases.backup()
    await request_deletion(client, leaver, days_ago=31)  # the recovery period ended a day ago
    assert await cleanup() == (1, 0)
    async with get_sessionmaker()() as s:
        assert await status_of(s, leaver) is None
    return dump, leaver, stays


@pytest.mark.parametrize("replayed_by", ["reconcile command", "cleanup job"])
async def test_a_restored_backup_does_not_revive_a_deleted_account(client, databases, replayed_by):
    dump, leaver, stays = await delete_after_backup(client, databases)
    uid = leaver["user"]["id"]

    await databases.restore_backup(dump)
    async with get_sessionmaker()() as s:
        # The database alone has forgotten the deletion: the account is active and its ledger row is gone.
        assert await status_of(s, leaver) == "active"
        assert await count(s, "account_deletions") == 0
    [entry] = deletion.preserved_entries()  # the copy outside the database survived
    assert set(entry) == {"user_id", "requested_at", "deadline_at", "completed_at"}
    assert entry["user_id"] == uid and entry["completed_at"]

    if replayed_by == "reconcile command":
        assert await reconcile_command() == "scheduled=1"
        async with get_sessionmaker()() as s:
            assert await status_of(s, leaver) == "pending_deletion"
        r = await client.post("/api/v1/auth/google", json={"id_token": google_token("leaver")})
        assert (r.status_code, r.json()["code"]) == (403, "account_pending_deletion")
        assert (await client.get("/api/v1/me", headers=leaver["headers"])).status_code in (401, 403)
        r = await restore(client, "leaver")
        assert (r.status_code, r.json()["code"]) == (403, "account_recovery_expired")
    await run_cleanup_job()

    async with get_sessionmaker()() as s:
        assert await status_of(s, leaver) is None
        for table, column in (("auth_identities", "user_id"), ("footprints", "user_id"), ("user_consents", "user_id")):
            assert await count(s, table, f"{column} = :i", i=uid) == 0, table
        assert await count(s, "account_deletions", "user_id = :i and completed_at is not null", i=uid) == 1
        assert await status_of(s, stays) == "active"
    assert deletion.preserved_entries() == [entry]
    assert await reconcile_command() == "scheduled=0"
    again = await sign_in(client, "leaver")
    assert again["is_new_user"] is True and again["user"]["id"] != uid


async def test_nothing_is_removed_until_the_ledger_entry_is_written(client, session, monkeypatch, tmp_path):
    (tmp_path / "file").write_text("")  # a storage "directory" that cannot be written to
    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path / "file"))
    u = await sign_in(client, "unwritable")
    await request_deletion(client, u, days_ago=31)
    assert await cleanup() == (0, 1)
    assert await status_of(session, u) == "deleting"  # no access, and retried
    r = await restore(client, "unwritable")
    assert (r.status_code, r.json()["code"]) == (403, "account_recovery_expired")

    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path / "storage"))
    assert await cleanup() == (1, 0)
    assert await status_of(session, u) is None
    assert [e["user_id"] for e in deletion.preserved_entries()] == [u["user"]["id"]]


def test_reconcile_command_fails_without_a_preserved_ledger(tmp_path):
    env = {**os.environ, "ROVA_LOCAL_STORAGE_DIR": str(tmp_path)}
    r = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "app.domains.users.deletion", "reconcile"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode != 0 and "no preserved ledger" in r.stderr
