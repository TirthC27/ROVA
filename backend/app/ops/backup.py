"""Backups and restores of the single-VM deployment.

python -m app.ops.backup create                      # database, media, deletion ledger; copied off the host
python -m app.ops.backup verify <backup>
python -m app.ops.backup restore <backup>            # leaves restricted recovery mode only if reconciliation completes
python -m app.ops.backup reconcile <backup>          # repeat the ledger step once a missing/damaged copy is supplied
python -m app.ops.backup ledger-sync | prune | drill

Runs on the host with pg_dump/pg_restore reached through ROVA_BACKUP_PG_COMMAND_PREFIX. No secret is written into a
backup. Runbook: docs/backend/DISASTER_RECOVERY.md.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import fcntl
import hashlib
import json
import logging
import os
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import IO, Any

from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings, get_settings
from app.core.db import dispose_engine, get_sessionmaker
from app.domains.users import deletion
from app.ops import status, storage

BACKEND = Path(__file__).resolve().parents[2]
ARTIFACTS = ("db.dump", "media.tar", "ledger.jsonl", "config-refs.json")
MANIFEST = "manifest.json"
NOT_MEDIA = (deletion.LEDGER_DIR, "ops")  # in the storage directory, but never rolled back by a restore
PG_TIMEOUT_SECONDS = 1500

log = logging.getLogger("rova.backup")


class BackupError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


# --- Helpers ----------------------------------------------------------------------------------------


def _pg(tool: str, *args: str, stdin: IO[bytes] | None = None, stdout: IO[bytes] | None = None) -> None:
    s = get_settings()
    url = make_url(s.database_url)
    cmd = [*shlex.split(s.backup_pg_command_prefix), tool, *args]
    if "--list" not in args:
        host = s.backup_pg_host or url.host or "localhost"
        cmd += ["-h", host, "-p", str(url.port or 5432), "-U", url.username or "rova"]
        cmd += ["-d", url.database or "rova"]
    # The password travels in the environment, never on the command line.
    env = {**os.environ, "PGPASSWORD": url.password or ""}
    r = subprocess.run(  # noqa: S603
        cmd,
        env=env,
        stdin=stdin or subprocess.DEVNULL,
        stdout=stdout or subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=PG_TIMEOUT_SECONDS,
    )
    if r.returncode != 0:
        # The first error line only: later lines can quote row data.
        first = next(iter(r.stderr.decode(errors="replace").splitlines()), "")
        raise BackupError(f"{tool}_failed", first[:300])


def _hand_over(*paths: Path) -> None:
    """Run as root on the host, files would be unreadable to the application user. Give them to the owner of the
    storage directory."""
    if os.geteuid() != 0:
        return
    owner = Path(get_settings().local_storage_dir).stat()
    for path in paths:
        if not path.exists():
            continue
        for item in [path, *(path.rglob("*") if path.is_dir() else [])]:
            os.chown(item, owner.st_uid, owner.st_gid, follow_symlinks=False)


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _offsite_ledger(s: Settings) -> Path | None:
    return Path(s.backup_offsite_dir) / deletion.LEDGER_DIR if s.backup_offsite_dir else None


def _all_ledger_dirs(s: Settings) -> list[Path]:
    """Every ledger copy that may be read or written. A mirror or off-site location that fails its identity check
    (an empty local directory where the mount should be, the wrong storage, a disconnected mount) is left out, so it
    can neither count as a surviving copy nor receive entries meant for independent storage (review NB-2)."""
    offsite = _offsite_ledger(s)
    dirs = deletion.ledger_dirs()
    if s.deletion_ledger_mirror_dir and not storage.mirror_state(s).usable:
        dirs = [d for d in dirs if d != Path(s.deletion_ledger_mirror_dir)]
    if offsite and storage.offsite_state(s).usable:
        dirs.append(offsite)
    return dirs


def _check_independent_storage(s: Settings) -> None:
    """Record the state of both independent locations for monitoring, then refuse to continue if either is
    configured and unusable. Never creates or repairs a location."""
    mirror, offsite = storage.mirror_state(s), storage.offsite_state(s)
    status.write_storage_status(s, mirror=mirror.code, offsite=offsite.code, checked_at=datetime.now(UTC))
    _hand_over(status.storage_status_path(s))
    for which, state in (("mirror", mirror), ("offsite", offsite)):
        if state.code != "not_configured" and not state.usable:
            raise BackupError(f"{which}_storage_{state.code}", f"independent {which} storage failed its identity check")


def _write_back(entries: list[dict[str, Any]]) -> None:
    """Bring every ledger copy up to date with the completed deletions and mark it as a usable copy. Entries are
    only ever added; ledger copies are never pruned."""
    s = get_settings()
    for directory in _all_ledger_dirs(s):
        directory.mkdir(parents=True, exist_ok=True)
        for entry in entries:
            if entry["completed_at"]:
                deletion.write_entry(directory, entry)
        (directory / deletion.LEDGER_MARKER).touch()
        _hand_over(directory)


@contextlib.contextmanager
def _exclusive() -> Iterator[None]:
    ops = status.recovery_marker_path(get_settings()).parent
    ops.mkdir(parents=True, exist_ok=True)
    _hand_over(ops)
    with (ops / "backup.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BackupError("busy", "another backup or restore is running") from exc
        yield


def _require_unrestricted() -> None:
    # A backup of an unreconciled database must not look like a good one, and marking ledger directories during a
    # recovery would make a lost ledger look present.
    if status.read_recovery_state(get_settings())["restricted"]:
        raise BackupError("recovery_restricted", "finish the recovery first")


async def _database_state() -> tuple[str, list[dict[str, Any]]]:
    import app.models  # noqa: F401  (registers every table for the ORM)

    async with get_sessionmaker()() as session:
        head = await session.scalar(text("select version_num from alembic_version"))
        return str(head), await deletion.ledger(session)


# --- Create / verify / prune ------------------------------------------------------------------------


def _write_media(target: Path) -> None:
    storage = Path(get_settings().local_storage_dir)

    def keep(info: tarfile.TarInfo) -> tarfile.TarInfo | None:
        parts = Path(info.name).parts
        if (parts and parts[0] in NOT_MEDIA) or info.name.endswith(".tmp") or not (info.isfile() or info.isdir()):
            return None
        return info

    with tarfile.open(target, "w") as tar:
        if storage.is_dir():
            for child in sorted(storage.iterdir()):
                tar.add(child, arcname=child.name, filter=keep)


def _config_refs(head: str) -> dict[str, Any]:
    from app.main import CONTRACT_VERSION

    s = get_settings()
    return {
        "contract_version": CONTRACT_VERSION,
        "migration_head": head,
        "mode": s.mode,
        "environment": s.environment,
        "storage_backend": s.storage_backend,
        # Names only. Values (and so every secret) are kept by the operator outside the backups.
        "configured_env_names": sorted(k for k, v in os.environ.items() if k.startswith("ROVA_") and v),
    }


async def create() -> Path:
    s = get_settings()
    if not s.backup_dir:
        raise BackupError("not_configured", "set ROVA_BACKUP_DIR")
    started = datetime.now(UTC)
    backup_id = f"{started:%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}"
    root = Path(s.backup_dir)
    root.mkdir(parents=True, exist_ok=True)  # noqa: ASYNC240  (one-shot command line)
    offsite_copied = False
    work = root / f".{backup_id}.tmp"
    try:
        with _exclusive():
            _require_unrestricted()
            usage = shutil.disk_usage(root)
            if usage.free * 100 < usage.total * s.backup_min_free_disk_percent:
                raise BackupError("low_disk", f"less than {s.backup_min_free_disk_percent}% free in ROVA_BACKUP_DIR")
            _check_independent_storage(s)
            offsite = Path(s.backup_offsite_dir) if s.backup_offsite_dir else None
            if offsite and not offsite.is_dir():
                raise BackupError("offsite_unavailable", "ROVA_BACKUP_OFFSITE_DIR is not a directory (not mounted?)")
            work.mkdir()
            with (work / "db.dump").open("wb") as f:
                await asyncio.to_thread(_pg, "pg_dump", "-Fc", stdout=f)
            # After the dump, so every file a dumped row refers to is still present or was deleted on purpose.
            await asyncio.to_thread(_write_media, work / "media.tar")
            head, rows = await _database_state()
            with tempfile.TemporaryDirectory() as tmp:
                export = Path(tmp) / "db-ledger.jsonl"
                export.write_text("".join(json.dumps(e) + "\n" for e in rows), "utf-8")
                sources = [d for d in _all_ledger_dirs(s) if d.is_dir()]
                ledger = deletion.read_ledger([*sources, export])
            deletion.report_ledger(ledger)
            (work / "ledger.jsonl").write_text("".join(json.dumps(e) + "\n" for e in ledger.entries), "utf-8")
            (work / "config-refs.json").write_text(json.dumps(_config_refs(head), indent=2), "utf-8")
            manifest = {
                "backup_id": backup_id,
                "created_at": started.isoformat(),
                "files": {n: {"sha256": _sha256(work / n), "size": (work / n).stat().st_size} for n in ARTIFACTS},
            }
            (work / MANIFEST).write_text(json.dumps(manifest, indent=2), "utf-8")
            final = root / backup_id
            work.rename(final)
            # The ledger first: it matters even if copying the (much larger) backup fails.
            _write_back(ledger.entries)
            if offsite:
                staging = offsite / f".{backup_id}.tmp"
                try:
                    await asyncio.to_thread(shutil.copytree, final, staging)
                    _check_files(staging)
                    staging.rename(offsite / backup_id)
                finally:
                    shutil.rmtree(staging, ignore_errors=True)  # nothing left there once renamed
                offsite_copied = True
            prune()
    except BaseException as exc:
        shutil.rmtree(work, ignore_errors=True)
        code = exc.code if isinstance(exc, BackupError) else type(exc).__name__
        if code != "busy":
            _record(s, "failed", None, started, offsite_copied, code)
        raise
    _record(s, "ok", backup_id, started, offsite_copied, None)
    return final


def _record(
    s: Settings, result: Any, backup_id: str | None, started: datetime, offsite: bool, code: str | None
) -> None:
    status.write_backup_status(
        s,
        status=result,
        backup_id=backup_id,
        started_at=started,
        finished_at=datetime.now(UTC),
        offsite_copied=offsite,
        error_code=code,
    )
    path = status.backup_status_path(s)
    if path is not None:
        _hand_over(path)


def _check_files(backup: Path) -> dict[str, Any]:
    try:
        manifest = json.loads((backup / MANIFEST).read_text("utf-8"))
        files = manifest["files"]
        for name in ARTIFACTS:
            path = backup / name
            if path.stat().st_size != files[name]["size"] or _sha256(path) != files[name]["sha256"]:
                raise BackupError("integrity", f"{name} does not match the manifest")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise BackupError("integrity", f"unreadable backup ({type(exc).__name__})") from exc
    return manifest


def verify(backup: Path) -> dict[str, Any]:
    """Hashes and sizes of every artifact, and a readable database archive."""
    manifest = _check_files(backup)
    with (backup / "db.dump").open("rb") as f:
        _pg("pg_restore", "--list", stdin=f)
    return manifest


def prune(now: datetime | None = None) -> int:
    """Remove database/media backups older than the retention period, keeping the newest one in each location.
    Deletion ledger copies are never removed."""
    s = get_settings()
    cutoff = (now or datetime.now(UTC)) - timedelta(days=s.backup_retention_days)
    removed = 0
    for location in (s.backup_dir, s.backup_offsite_dir):
        if not location or not Path(location).is_dir():
            continue
        found: list[tuple[datetime, Path]] = []
        for path in Path(location).iterdir():
            try:
                manifest = json.loads((path / MANIFEST).read_text("utf-8"))
                found.append((datetime.fromisoformat(manifest["created_at"]), path))
            except (OSError, ValueError, KeyError, TypeError):
                continue  # not a backup directory: never touched
        for created, path in sorted(found)[:-1]:
            if created < cutoff and not path.name.startswith("."):
                shutil.rmtree(path)
                removed += 1
    return removed


async def ledger_sync() -> int:
    """Copy new ledger entries to every location, between backups."""
    with _exclusive():
        _require_unrestricted()
        s = get_settings()
        _check_independent_storage(s)
        if s.backup_offsite_dir and not os.path.isdir(s.backup_offsite_dir):  # noqa: ASYNC240
            raise BackupError("offsite_unavailable", "ROVA_BACKUP_OFFSITE_DIR is not a directory (not mounted?)")
        ledger = deletion.read_ledger([d for d in _all_ledger_dirs(s) if d.is_dir()])
        deletion.report_ledger(ledger)
        _write_back(ledger.entries)
        if ledger.unrecovered:
            raise BackupError("ledger_corrupt", f"{len(ledger.unrecovered)} damaged entries with no good copy")
        return len(ledger.entries)


# --- Restore ----------------------------------------------------------------------------------------


def _set_marker(reason: str, detail: dict[str, Any] | None = None) -> None:
    s = get_settings()
    status.write_recovery_marker(s, reason, detail or {})
    _hand_over(status.recovery_marker_path(s).parent)


def _restore_media(archive: Path) -> None:
    storage = Path(get_settings().local_storage_dir)
    storage.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as tar:
        members = [m for m in tar.getmembers() if Path(m.name).parts[0] not in NOT_MEDIA]
        tar.extractall(storage, members=members, filter="data")
    _hand_over(*{storage / Path(m.name).parts[0] for m in members})


def _upgrade_schema() -> None:
    env = {**os.environ, "ROVA_DATABASE_URL": get_settings().database_url}
    r = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        timeout=PG_TIMEOUT_SECONDS,
    )
    if r.returncode != 0:
        raise BackupError("migration_failed", "alembic upgrade head failed; run it by hand to see why")


async def _apply_ledger(backup: Path, extra: Sequence[Path]) -> int:
    """Merge every ledger copy, reconcile, and leave restricted mode only if the ledger is complete and undamaged.
    Returns the number of accounts scheduled for deletion again."""
    import app.models  # noqa: F401  (registers every table for the ORM)

    s = get_settings()
    mirror, offsite = storage.mirror_state(s), storage.offsite_state(s)
    status.write_storage_status(s, mirror=mirror.code, offsite=offsite.code, checked_at=datetime.now(UTC))
    _hand_over(status.storage_status_path(s))
    directories = _all_ledger_dirs(s)  # an unusable location counts as a lost copy: restricted mode decides
    # Copies that outlive the database backup. An unmarked directory is read, but does not prove anything.
    independent = [d for d in directories if (d / deletion.LEDGER_MARKER).is_file()]
    absent = [p for p in extra if not p.exists()]
    independent += [p for p in extra if p.exists()]
    exported = backup / "ledger.jsonl"
    union = deletion.read_ledger([*[d for d in directories if d.is_dir()], *extra, exported])
    async with get_sessionmaker()() as session:
        # Always, even with an incomplete ledger: replaying only removes access.
        scheduled = await deletion.reconcile(session, union.entries)
    held = {e["user_id"] for e in deletion.read_ledger(independent).entries if e["completed_at"]}
    damaged = set(union.unrecovered)
    # A surviving copy that does not even hold the deletions this backup knows about is older than the backup.
    behind = {e["user_id"] for e in deletion.read_ledger([exported]).entries if e["completed_at"]} - held
    behind -= {Path(c).stem for c in deletion.read_ledger(independent).corrupt}
    deletion.report_ledger(union)
    # A configured independent location that is disconnected, unidentified or local may hold deletions no other
    # copy has: never lift the restriction while one is in that state (review NB-2).
    unusable = [st.code for st in (mirror, offsite) if st.code != "not_configured" and not st.usable]
    detail = {
        "scheduled": scheduled,
        "corrupt": len(damaged),
        "behind_backup": len(behind),
        "unusable_storage": len(unusable),
    }
    if damaged:
        _set_marker("ledger_corrupt", detail)
        raise BackupError("ledger_corrupt", f"{len(damaged)} damaged ledger entries with no good copy")
    if not independent or absent or behind or unusable:
        _set_marker("ledger_missing", detail)
        raise BackupError(
            "ledger_missing",
            "no complete deletion ledger copy; the service stays restricted (pass another copy with --ledger)",
        )
    _write_back(union.entries)
    status.clear_recovery_marker(s)
    return scheduled


async def restore(backup: Path, *, ledger: Sequence[Path] = (), skip_media: bool = False) -> int:
    """Restore a backup into ROVA_DATABASE_URL. Stop the API and worker first. Returns the number of accounts
    scheduled for deletion again."""
    with _exclusive():
        _set_marker("restore_in_progress")  # before anything changes
        try:
            verify(backup)
            await dispose_engine()
            with (backup / "db.dump").open("rb") as f:
                # One transaction: an interrupted or failed restore leaves the database as it was.
                args = ("--clean", "--if-exists", "--single-transaction", "--exit-on-error")
                await asyncio.to_thread(_pg, "pg_restore", *args, stdin=f)
            await asyncio.to_thread(_upgrade_schema)
            if not skip_media:
                await asyncio.to_thread(_restore_media, backup / "media.tar")
            return await _apply_ledger(backup, ledger)
        except BackupError as exc:
            if not exc.code.startswith("ledger_"):
                _set_marker("restore_failed")
            raise
        except Exception:
            _set_marker("restore_failed")
            raise


async def reconcile_backup(backup: Path, *, ledger: Sequence[Path] = ()) -> int:
    """Repeat only the ledger step, after the database restore itself succeeded."""
    with _exclusive():
        reason = status.read_recovery_state(get_settings())["reason"]
        if reason in ("restore_in_progress", "restore_failed", "marker_unreadable"):
            raise BackupError("restore_incomplete", "the database restore did not finish; run `restore` again")
        _check_files(backup)
        return await _apply_ledger(backup, ledger)


# --- Drill ------------------------------------------------------------------------------------------


async def drill() -> dict[str, Any]:
    """Back up, then restore into a scratch database and storage directory, and time both. Not for production."""
    s = get_settings()
    if s.is_production:
        raise BackupError("refused", "drill runs only on synthetic data, never in production")
    t0 = time.monotonic()
    backup = await create()
    t1 = time.monotonic()
    original = (s.database_url, s.local_storage_dir, s.deletion_ledger_mirror_dir, s.backup_offsite_dir)
    url = make_url(s.database_url)
    scratch = f"rova_drill_{uuid.uuid4().hex[:12]}"
    admin = create_async_engine(url, poolclass=NullPool, isolation_level="AUTOCOMMIT")
    try:
        async with admin.connect() as conn:
            await conn.execute(text(f"CREATE DATABASE {scratch}"))
        await dispose_engine()
        with tempfile.TemporaryDirectory() as tmp:  # noqa: ASYNC240
            s.database_url = url.set(database=scratch).render_as_string(hide_password=False)
            s.local_storage_dir = os.path.join(tmp, "storage")
            s.deletion_ledger_mirror_dir = s.backup_offsite_dir = None
            t2 = time.monotonic()
            await restore(backup, ledger=[backup / "ledger.jsonl"])
            t3 = time.monotonic()
    finally:
        await dispose_engine()
        s.database_url, s.local_storage_dir, s.deletion_ledger_mirror_dir, s.backup_offsite_dir = original
        async with admin.connect() as conn:
            await conn.execute(text(f"DROP DATABASE IF EXISTS {scratch} WITH (FORCE)"))
        await admin.dispose()
    return {
        "fixture": "synthetic",
        "backup_seconds": round(t1 - t0, 2),
        "restore_seconds": round(t3 - t2, 2),
        "database_dump_bytes": (backup / "db.dump").stat().st_size,
        "media_bytes": (backup / "media.tar").stat().st_size,
    }


# --- Command line -----------------------------------------------------------------------------------


def _resolve(name: str) -> Path:
    """A backup directory, or a backup id looked up locally and then off the host."""
    s = get_settings()
    candidates = [Path(name), *(Path(d) / name for d in (s.backup_dir, s.backup_offsite_dir) if d)]
    for path in candidates:
        if (path / MANIFEST).is_file():
            return path
    raise BackupError("not_found", f"no backup at {name}")


async def _run(args: argparse.Namespace) -> None:
    out = sys.stdout.write
    extra = [Path(p) for p in getattr(args, "ledger", None) or []]
    try:
        if args.command == "create":
            out(f"backup={await create()}\n")
        elif args.command == "verify":
            out(f"ok={verify(_resolve(args.backup))['backup_id']}\n")
        elif args.command == "restore":
            n = await restore(_resolve(args.backup), ledger=extra, skip_media=args.skip_media)
            out(f"restored scheduled={n}\n")
        elif args.command == "reconcile":
            out(f"scheduled={await reconcile_backup(_resolve(args.backup), ledger=extra)}\n")
        elif args.command == "prune":
            out(f"removed={prune()}\n")
        elif args.command == "ledger-sync":
            out(f"entries={await ledger_sync()}\n")
        else:
            out(json.dumps(await drill()) + "\n")
    finally:
        await dispose_engine()


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.ops.backup")
    sub = ap.add_subparsers(dest="command", required=True)
    for name in ("create", "prune", "ledger-sync", "drill"):
        sub.add_parser(name)
    for name in ("verify", "restore", "reconcile"):
        p = sub.add_parser(name)
        p.add_argument("backup", help="backup directory or id")
        if name != "verify":
            p.add_argument("--ledger", action="append", help="extra ledger copy (directory or JSON lines)")
        if name == "restore":
            p.add_argument("--skip-media", action="store_true")
    args = ap.parse_args(argv)
    os.umask(0o077)  # backups hold personal data
    try:
        asyncio.run(_run(args))
    except BackupError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
