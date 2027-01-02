"""Scratch databases and real pg_dump / pg_restore for the backup and restore tests."""

from __future__ import annotations

import os
import subprocess
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.db import dispose_engine
from tests.conftest import TEST_DB
from tests.test_batch1_migrations import Scratch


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
