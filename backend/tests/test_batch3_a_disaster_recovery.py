"""Brief section 6 recovery scenarios, with real pg_dump / pg_restore on disposable databases and synthetic accounts.

The layout mirrors the deployment: a storage directory (primary), and an off-host location holding the backups and
the deletion ledger mirror."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import pytest

from app.core import recovery
from app.core.config import get_settings
from app.core.db import dispose_engine, get_sessionmaker
from app.domains.users import deletion
from app.ops import backup, status
from tests import factories as f
from tests.backup_helpers import Databases, databases, pg  # noqa: F401  (fixture)
from tests.conftest import BACKEND, authorize_location, google_token, sign_in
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


@pytest.fixture
def layout(databases, monkeypatch, tmp_path) -> Path:  # noqa: F811
    offsite = tmp_path / "offsite"
    (offsite / "backups").mkdir(parents=True)
    for name, value in {
        "backup_dir": str(tmp_path / "backups"),
        "backup_offsite_dir": str(offsite / "backups"),
        "deletion_ledger_mirror_dir": str(offsite / "ledger-mirror"),
        "backup_min_free_disk_percent": 5,
        "media_auto_approve": True,
    }.items():
        monkeypatch.setattr(get_settings(), name, value)
    recovery.reset_cache()
    yield tmp_path
    recovery.reset_cache()


class World:
    leaver: dict
    stays: dict
    leaver_photo: str
    stays_photo: str


async def populate(client) -> World:  # noqa: ANN001
    w = World()
    w.leaver, w.stays = await author(client, "leaver"), await author(client, "stays")
    async with get_sessionmaker()() as s:
        destination = await f.destination(s, "Cola", *COLA)
    for who in ("leaver", "stays"):
        user = getattr(w, who)
        await authorize_location(client, user)
        photo, url = await upload(client, user)
        await footprint(client, user, destination, photo)
        setattr(w, f"{who}_photo", url)
    return w


async def delete_permanently(client, user: dict) -> None:  # noqa: ANN001
    await request_deletion(client, user, days_ago=31)
    assert await cleanup() == (1, 0)


async def empty_database(databases: Databases) -> None:  # noqa: F811
    await databases.use(await databases.create())


def lose_primary_filesystem(root: Path) -> None:
    shutil.rmtree(root / "storage")
    shutil.rmtree(root / "backups")


def restricted() -> str | None:
    state = status.read_recovery_state(get_settings())
    return state["reason"] if state["restricted"] else None


async def assert_deleted_for_good(client, w: World) -> None:  # noqa: ANN001
    """Reconciled accounts cannot be used, and the next cleanup removes them."""
    uid = w.leaver["user"]["id"]
    recovery.reset_cache()  # the gate re-reads the marker at most every few seconds
    async with get_sessionmaker()() as s:
        assert await status_of(s, w.leaver) in ("pending_deletion", None)
    r = await client.post("/api/v1/auth/google", json={"id_token": google_token("leaver")})
    assert r.status_code in (403, 422)  # pending deletion, or no such account any more
    await cleanup()
    async with get_sessionmaker()() as s:
        assert await count(s, "users", "id = :i", i=uid) == 0
        assert await count(s, "footprints", "user_id = :i", i=uid) == 0
        assert await status_of(s, w.stays) == "active"


async def test_fresh_install_from_backup(client, databases, layout):  # noqa: F811
    w = await populate(client)
    taken = await backup.create()
    assert status.read_backup_status(get_settings())["status"] == "ok"
    offsite = Path(get_settings().backup_offsite_dir) / taken.name
    lose_primary_filesystem(layout)
    await empty_database(databases)  # nothing: no schema, no files

    assert await backup.restore(offsite) == 0
    assert restricted() is None
    recovery.reset_cache()
    assert (await client.get("/readyz")).json()["status"] == "ready"
    async with get_sessionmaker()() as s:
        assert await status_of(s, w.stays) == "active" and await status_of(s, w.leaver) == "active"
        assert await count(s, "footprints") == 2
        [(postgis,)] = await f.raw(s, "select count(*) from destinations where ST_Y(location::geometry) is not null")
        assert postgis == 1


async def test_older_database_restore_replays_ledger(client, databases, layout):  # noqa: F811
    w = await populate(client)
    taken = await backup.create()
    await delete_permanently(client, w.leaver)

    assert await backup.restore(taken) == 1  # over the live database, which is newer than the backup
    assert restricted() is None
    await assert_deleted_for_good(client, w)


async def test_recovery_after_primary_filesystem_loss_uses_offsite_copy(client, databases, layout):  # noqa: F811
    w = await populate(client)
    taken = await backup.create()
    await delete_permanently(client, w.leaver)  # after the backup: only the mirror knows
    offsite = Path(get_settings().backup_offsite_dir) / taken.name
    lose_primary_filesystem(layout)
    await empty_database(databases)

    assert await backup.restore(offsite) == 1
    assert restricted() is None
    assert [e["user_id"] for e in deletion.read_ledger([deletion.ledger_dirs()[0]]).entries] == [w.leaver["user"]["id"]]
    await assert_deleted_for_good(client, w)


async def test_missing_ledger_keeps_restricted_mode(client, databases, layout):  # noqa: F811
    w = await populate(client)
    taken = await backup.create()
    await delete_permanently(client, w.leaver)
    saved = layout / "kept-elsewhere.jsonl"
    saved.write_text("".join(json.dumps(e) + "\n" for e in deletion.preserved_entries()))
    shutil.copytree(taken, layout / "artifact")
    shutil.rmtree(layout / "offsite")
    lose_primary_filesystem(layout)
    (layout / "offsite" / "backups").mkdir(parents=True)  # a new, empty mount
    await empty_database(databases)

    for _ in range(2):  # the cleanup run in between must not make the empty ledger look complete
        with pytest.raises(backup.BackupError) as error:
            await backup.restore(layout / "artifact")
        assert error.value.code == "ledger_missing" and restricted() == "ledger_missing"
        await cleanup()
    recovery.reset_cache()
    assert (await client.get("/readyz")).json() == {"status": "recovery_restricted"}
    assert (await client.get("/api/v1/auth/policies")).status_code == 503
    with pytest.raises(backup.BackupError, match="recovery_restricted"):
        await backup.create()
    with pytest.raises(backup.BackupError, match="recovery_restricted"):
        await backup.ledger_sync()
    with pytest.raises(backup.BackupError, match="ledger_missing"):
        await backup.reconcile_backup(layout / "artifact", ledger=[layout / "not-there"])

    # A surviving export turns up.
    assert await backup.reconcile_backup(layout / "artifact", ledger=[saved]) >= 0
    assert restricted() is None
    await assert_deleted_for_good(client, w)


async def test_stale_ledger_copy_keeps_restricted_mode(client, databases, layout):  # noqa: F811
    w = await populate(client)
    old = layout / "old-mirror"
    await backup.create()
    shutil.copytree(get_settings().deletion_ledger_mirror_dir, old)  # a copy from before the deletion
    await delete_permanently(client, w.leaver)
    taken = await backup.create()  # this backup knows about the deletion
    shutil.copytree(taken, layout / "artifact")
    shutil.rmtree(layout / "offsite")
    lose_primary_filesystem(layout)
    shutil.copytree(old, get_settings().deletion_ledger_mirror_dir)
    await empty_database(databases)

    with pytest.raises(backup.BackupError, match="ledger_missing"):
        await backup.restore(layout / "artifact")
    assert restricted() == "ledger_missing"


async def test_corrupted_ledger_entry_falls_back_to_mirror_or_stays_restricted(client, databases, layout):  # noqa: F811
    w = await populate(client)
    taken = await backup.create()
    await delete_permanently(client, w.leaver)
    name = f"{w.leaver['user']['id']}.json"
    primary, mirror = (d / name for d in deletion.ledger_dirs())
    good = mirror.read_text()
    primary.write_text("{damaged")

    assert await backup.restore(taken) == 1  # the mirror covers the damaged primary
    assert restricted() is None and deletion.read_ledger([primary.parent]).corrupt == []

    for path in (primary, mirror, Path(get_settings().backup_offsite_dir) / deletion.LEDGER_DIR / name):
        path.write_text("{damaged")
    with pytest.raises(backup.BackupError, match="ledger_corrupt"):
        await backup.restore(taken)
    assert restricted() == "ledger_corrupt"
    assert status.read_ledger_status(get_settings())["ok"] is False

    mirror.write_text(good)  # repaired by the operator
    await backup.reconcile_backup(taken)
    assert restricted() is None
    await assert_deleted_for_good(client, w)


def blocking_prefix(root: Path) -> str:
    """A pg command prefix whose database restore hangs, to interrupt a restore while it is running."""
    script = root / "slow-pg.sh"
    script.write_text(
        '#!/bin/sh\ncase "$*" in\n  *--list*) exec "$@";;\n'
        f'  pg_restore*) touch "{root}/restoring"; exec sleep 600;;\nesac\nexec "$@"\n'
    )
    script.chmod(0o755)
    return str(script)


async def test_interrupted_restore_rolls_back_and_stays_restricted(client, databases, layout):  # noqa: F811
    w = await populate(client)
    taken = await backup.create()
    await delete_permanently(client, w.leaver)
    await dispose_engine()

    # 1. The restore process is killed while the database restore is running.
    s = get_settings()
    env = {
        **os.environ,
        "ROVA_DATABASE_URL": s.database_url,
        "ROVA_LOCAL_STORAGE_DIR": s.local_storage_dir,
        "ROVA_BACKUP_DIR": s.backup_dir,
        "ROVA_BACKUP_PG_COMMAND_PREFIX": blocking_prefix(layout),
    }
    process = subprocess.Popen(  # noqa: S603, ASYNC220
        [sys.executable, "-m", "app.ops.backup", "restore", str(taken)],
        cwd=BACKEND,
        env=env,
        start_new_session=True,
    )
    for _ in range(600):
        if (layout / "restoring").exists() or process.poll() is not None:
            break
        await asyncio.sleep(0.1)
    assert (layout / "restoring").exists() and process.poll() is None
    os.killpg(process.pid, signal.SIGKILL)
    process.wait()
    assert restricted() == "restore_in_progress"
    with pytest.raises(backup.BackupError, match="restore_incomplete"):
        await backup.reconcile_backup(taken)

    # 2. The database restore fails part-way: a newer object depends on a table being replaced.
    async with get_sessionmaker()() as session:
        await f.raw(session, "create table newer_than_backup (user_id uuid references users(id))")
        await session.commit()
    await dispose_engine()
    with pytest.raises(backup.BackupError, match="pg_restore_failed"):
        await backup.restore(taken)
    assert restricted() == "restore_failed"
    async with get_sessionmaker()() as session:  # one transaction: nothing of the old backup was applied
        assert await status_of(session, w.leaver) is None
        assert await count(session, "footprints") == 1
        await f.raw(session, "drop table newer_than_backup")
        await session.commit()

    assert await backup.restore(taken) == 1
    assert restricted() is None
    await assert_deleted_for_good(client, w)


async def test_repeated_restore_is_idempotent(client, databases, layout):  # noqa: F811
    w = await populate(client)
    taken = await backup.create()
    await delete_permanently(client, w.leaver)
    assert [await backup.restore(taken), await backup.restore(taken)] == [1, 1]
    async with get_sessionmaker()() as s:
        assert await count(s, "users") == 2 and await count(s, "account_deletions") == 1
    await assert_deleted_for_good(client, w)
    assert len(deletion.preserved_entries()) == 1


async def test_media_associations_recovered_and_deleted_accounts_media_not_served(client, databases, layout):  # noqa: F811
    w = await populate(client)
    original = (await client.get(w.stays_photo, headers=w.stays["headers"])).content
    taken = await backup.create()
    await delete_permanently(client, w.leaver)
    offsite = Path(get_settings().backup_offsite_dir) / taken.name
    lose_primary_filesystem(layout)
    await empty_database(databases)
    await backup.restore(offsite)
    recovery.reset_cache()

    r = await client.get(w.stays_photo, headers=w.stays["headers"])
    assert r.status_code == 200 and r.content == original and original
    r = await client.get(w.leaver_photo, headers=w.stays["headers"])
    assert r.status_code in (403, 404)  # before the cleanup has even run
    async with get_sessionmaker()() as s:
        keys = await f.raw(
            s, "select storage_key from media_uploads where owner_user_id = :i", i=w.leaver["user"]["id"]
        )
    await assert_deleted_for_good(client, w)
    from app.core import jobs

    while await jobs.run_one("test", ["media_file_delete"]):
        pass
    storage = Path(get_settings().local_storage_dir)
    assert keys and not any((storage / k).exists() for (k,) in keys)


async def test_previously_deleted_accounts_never_reactivate(client, databases, layout):  # noqa: F811
    w = await populate(client)
    taken = await backup.create()
    await delete_permanently(client, w.leaver)
    await backup.restore(taken)
    recovery.reset_cache()
    assert (await client.get("/api/v1/me", headers=w.leaver["headers"])).status_code in (401, 403)
    r = await restore(client, "leaver")
    assert (r.status_code, r.json()["code"]) == (403, "account_recovery_expired")
    await assert_deleted_for_good(client, w)
    again = await sign_in(client, "leaver")
    assert again["user"]["id"] != w.leaver["user"]["id"]
    # The skip-media path reconciles too.
    await backup.restore(taken, skip_media=True)
    async with get_sessionmaker()() as s:
        assert await status_of(s, w.leaver) == "pending_deletion"


async def test_db_and_ledger_from_different_points_in_time(client, databases, layout):  # noqa: F811
    first = await backup.create()  # before any account exists
    w = await populate(client)
    second = await backup.create()
    await delete_permanently(client, w.leaver)  # the ledger is newer than both backups

    assert await backup.restore(first) == 0  # the ledger names an account this database never had
    assert restricted() is None
    async with get_sessionmaker()() as s:
        assert await count(s, "users") == 0
    assert await backup.restore(second) == 1
    await cleanup()
    async with get_sessionmaker()() as s:
        assert await status_of(s, w.leaver) is None
    third = await backup.create()
    assert await backup.restore(third) == 0  # database newer than the deletion
    await assert_deleted_for_good(client, w)


async def test_backup_integrity_verification_detects_tampering(client, databases, layout):  # noqa: F811
    await populate(client)
    taken = await backup.create()
    assert backup.verify(taken)["backup_id"] == taken.name
    for name in backup.ARTIFACTS:
        copy = layout / f"tampered-{name}"
        shutil.copytree(taken, copy)
        with (copy / name).open("ab") as handle:
            handle.write(b"x")
        with pytest.raises(backup.BackupError, match="integrity"):
            backup.verify(copy)
    (taken / "db.dump").unlink()
    with pytest.raises(backup.BackupError, match="integrity"):
        await backup.restore(taken)
    assert restricted() == "restore_failed"


async def test_secrets_never_in_backup_artifacts(client, databases, layout, monkeypatch):  # noqa: F811
    await populate(client)
    secrets = {
        "ROVA_JWT_SIGNING_KEY": "synthetic-jwt-secret-" + "q" * 30,
        "ROVA_BESTTIME_API_KEY_PRIVATE": "synthetic-provider-secret-1234567890",
        "ROVA_POSTGRES_PASSWORD": "synthetic-db-password-abcdef",
    }
    for key, value in secrets.items():
        monkeypatch.setenv(key, value)
    taken = await backup.create()
    refs = json.loads((taken / "config-refs.json").read_text())
    assert set(secrets) <= set(refs["configured_env_names"])
    assert refs["contract_version"] and refs["migration_head"]
    plain = [(taken / n).read_bytes() for n in ("config-refs.json", "ledger.jsonl", "manifest.json")]
    with tarfile.open(taken / "media.tar") as tar:
        names = tar.getnames()
        plain += [tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()]
    assert not any(n.split("/")[0] in ("ops", deletion.LEDGER_DIR) for n in names)
    sql = layout / "dump.sql"
    pg("pg_restore", get_settings().database_url, "-f", str(sql), str(taken / "db.dump"))
    plain.append(sql.read_bytes())
    for value in secrets.values():
        assert not any(value.encode() in blob for blob in plain)


async def test_retention_keeps_the_newest_backup_and_every_ledger_copy(client, databases, layout, monkeypatch):  # noqa: F811
    w = await populate(client)
    await delete_permanently(client, w.leaver)
    old, new = await backup.create(), await backup.create()
    from datetime import UTC, datetime, timedelta

    assert backup.prune(datetime.now(UTC) + timedelta(days=100)) == 2  # the old one, locally and off the host
    assert not old.exists() and new.exists()
    for directory in [*deletion.ledger_dirs(), Path(get_settings().backup_offsite_dir) / deletion.LEDGER_DIR]:
        assert len(deletion.read_ledger([directory]).entries) == 1


async def test_backup_refuses_on_a_full_disk_and_records_the_failure(databases, layout, monkeypatch):  # noqa: F811
    monkeypatch.setattr(backup.shutil, "disk_usage", lambda _: shutil._ntuple_diskusage(100, 99, 1))
    with pytest.raises(backup.BackupError, match="low_disk"):
        await backup.create()
    result = status.read_backup_status(get_settings())
    assert (result["status"], result["error_code"]) == ("failed", "low_disk")


async def test_restore_duration_is_measured_and_labelled_synthetic(client, databases, layout):  # noqa: F811
    await populate(client)
    before = get_settings().database_url
    started = time.monotonic()
    result = await backup.drill()
    assert result["fixture"] == "synthetic"
    assert 0 < result["restore_seconds"] <= time.monotonic() - started
    assert get_settings().database_url == before and restricted() is None
    print(f"SYNTHETIC drill: {result}")  # noqa: T201  (recorded in docs/backend/DISASTER_RECOVERY.md)
