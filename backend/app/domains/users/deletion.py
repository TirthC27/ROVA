"""Account deletion: immediate deactivation, a 30-day recovery period, then permanent cleanup.

    active --request--> pending_deletion --restore before the deadline--> active (or suspended, as before)
                        pending_deletion --deadline reached--> deleting --> row removed

The state is `users.status`; `account_deletions` holds the deadline. Restoration (recovery.py) and cleanup both
lock the user row and recheck the state, so exactly one of them wins. Cleanup is one periodic job over the due
rows, so there is no per-account job to cancel when an account is restored.

Backup restore: `account_deletions` is a table in the same database, so restoring an older backup rewinds it too.
Cleanup therefore also writes one entry per account (random id and timestamps only) to
`ROVA_LOCAL_STORAGE_DIR/deletion-ledger/` before it removes anything. Restore the database without rolling that
directory back, then replay it before starting the API (the `account_cleanup` job also replays it on every run):

    python -m app.domains.users.deletion reconcile

`ROVA_DELETION_LEDGER_MIRROR_DIR` adds a second copy, written at the same time, for a location outside the server.
`python -m app.ops.backup` copies the ledger off the host and replays every copy on restore.
An exported copy also works: `ledger > ledger.jsonl`, then `reconcile ledger.jsonl [more sources...]`.
Runbook: docs/backend/DISASTER_RECOVERY.md.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
import tempfile
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import Uuid, delete, exists, func, literal, select, update
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import audit, jobs, metrics
from app.core.config import get_settings
from app.core.db import dispose_engine, get_sessionmaker, utcnow
from app.core.errors import not_found
from app.core.models import AccountDeletion
from app.core.storage import local_path
from app.domains.media.service import remove_file
from app.domains.users import location, service
from app.domains.users.lifecycle import DELETING, DELETION_STATES, PENDING_DELETION
from app.domains.users.models import LOCATION_PURPOSE, AuthSession, User, UserConsent
from app.ops import status as ops_status
from app.ops import storage as independent_storage

RECOVERY_PERIOD = timedelta(days=30)
CLEANUP_BATCH = 50  # accounts per run, one transaction each
LEDGER_DIR = "deletion-ledger"  # under the storage directory, outside the database and its backups
# Written by the backup tooling into a ledger directory. Without it an empty directory (a new disk, a mount that is
# not there) cannot be told apart from a ledger with no entries, so a restore treats the copy as missing.
LEDGER_MARKER = ".initialised"

log = logging.getLogger("rova.accounts")


async def is_leaving(session: AsyncSession, user_id: uuid.UUID) -> bool:
    """True while the account is scheduled for deletion: its content is hidden from others."""
    return await session.scalar(select(User.status).where(User.id == user_id)) in DELETION_STATES


async def request_deletion(
    session: AsyncSession, user_id: uuid.UUID, request_id: str | None, *, requested_at: datetime | None = None
) -> AccountDeletion:
    """Deactivate the account and set its recovery deadline. The caller commits. Repeating it returns the first
    request unchanged, so the deadline never moves without a restoration in between."""
    from app.domains.notifications.models import PushToken

    # Same lock order as presence ingestion: the account's advisory lock, then rows. NO KEY UPDATE does not block
    # the key-share locks that inserts referencing the user take.
    await location.lock_presence_account(session, user_id)
    status = await session.scalar(select(User.status).where(User.id == user_id).with_for_update(key_share=True))
    if status is None:
        raise not_found("user")
    if status in DELETION_STATES:
        existing = await session.get(AccountDeletion, user_id, populate_existing=True)
        if existing is not None:
            return existing
    now = requested_at or utcnow()
    values = {
        "requested_at": now,
        "deadline_at": now + RECOVERY_PERIOD,
        "previous_status": "suspended" if status == "suspended" else "active",
        "completed_at": None,
        "attempts": 0,
        "last_error": None,
    }
    await session.execute(
        insert(AccountDeletion)
        .values(user_id=user_id, **values)
        .on_conflict_do_update(index_elements=["user_id"], set_=values)
    )
    await session.execute(update(User).where(User.id == user_id).values(status=PENDING_DELETION))
    await session.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now, revoke_reason="account_deletion")
    )
    await session.execute(
        update(PushToken)
        .where(PushToken.user_id == user_id, PushToken.invalidated_at.is_(None))
        .values(invalidated_at=now)
    )
    # Withdraw location authorization: restoring the account must not resume contribution by itself, and moving
    # the consent generation retires events queued before the request. Purges presence and raw observations.
    granted_version = await session.scalar(
        select(UserConsent.policy_version).where(
            UserConsent.user_id == user_id, UserConsent.purpose == LOCATION_PURPOSE, UserConsent.granted
        )
    )
    if granted_version is not None:
        await location.set_authorization(session, user_id, False, granted_version, request_id)
    else:
        await location.purge_presence(session, user_id)
        await location.purge_retained_observations(session, user_id)
    audit.record(
        session,
        actor_type="user",
        actor_id=user_id,
        action="account.deletion_requested",
        target_type="user",
        target_id=user_id,
        request_id=request_id,
    )
    record = await session.get(AccountDeletion, user_id, populate_existing=True)
    assert record is not None
    return record


async def cleanup_due(session: AsyncSession, limit: int = CLEANUP_BATCH) -> tuple[int, int]:
    """Permanently delete accounts whose deadline has been reached. Commits per account; a failure leaves that
    account for a later run and does not stop the others. Returns (deleted, failed)."""
    now = utcnow()
    due = (
        await session.scalars(
            select(AccountDeletion.user_id)
            .where(AccountDeletion.completed_at.is_(None), AccountDeletion.deadline_at <= now)
            .where(exists().where(User.id == AccountDeletion.user_id, User.status.in_(DELETION_STATES)))
            .order_by(AccountDeletion.attempts, AccountDeletion.deadline_at)  # failing rows must not starve others
            .limit(limit)
        )
    ).all()
    await session.commit()
    deleted = failed = 0
    for user_id in due:
        try:
            # Point of no return. The row lock orders this against a restoration, and the conditions are checked
            # again after waiting for it.
            claimed = await session.execute(
                update(User)
                .where(User.id == user_id, User.status.in_(DELETION_STATES))
                .where(
                    exists().where(
                        AccountDeletion.user_id == user_id,
                        AccountDeletion.completed_at.is_(None),
                        AccountDeletion.deadline_at <= now,
                    )
                )
                .values(status=DELETING)
            )
            await session.commit()
            if not claimed.rowcount:
                continue
            # The claim cannot be undone, and nothing is removed until the entry is on disk.
            record = await session.get(AccountDeletion, user_id, populate_existing=True)
            assert record is not None
            await asyncio.to_thread(preserve, _entry(record, now))
            await service.delete_account(session, user_id, None)
            deleted += 1
        except Exception as exc:  # noqa: BLE001 - recorded and retried; no account data in the log
            await session.rollback()
            failed += 1
            await session.execute(
                update(AccountDeletion)
                .where(AccountDeletion.user_id == user_id)
                .values(attempts=AccountDeletion.attempts + 1, last_error=type(exc).__name__[:80])
            )
            await session.commit()
            log.error("account_cleanup_failed", extra={"job": "account_cleanup", "error_code": type(exc).__name__})
    if due:
        log.info(
            "account_cleanup", extra={"job": "account_cleanup", "error_code": f"deleted={deleted} failed={failed}"}
        )
    return deleted, failed


@jobs.handler("account_cleanup")
async def account_cleanup(session: AsyncSession, _: dict[str, Any]) -> None:
    # Catches accounts that a database restore brought back, if the operator has not run `reconcile`.
    read = await asyncio.to_thread(read_own_ledger)
    report_ledger(read)
    await reconcile(session, read.entries)
    _deleted, failed = await cleanup_due(session)
    if failed:
        raise RuntimeError(f"account cleanup failed for {failed} account(s)")


@jobs.handler("media_file_delete")
async def media_file_delete(_: AsyncSession, payload: dict[str, Any]) -> None:
    failed = [key for key in payload["keys"] if not remove_file(key)]
    if failed:  # the queue retries with backoff, then marks the job dead for an operator
        raise RuntimeError(f"{len(failed)} photo file(s) could not be removed")


def _entry(record: AccountDeletion, completed_at: datetime | None) -> dict[str, Any]:
    return {
        "user_id": str(record.user_id),
        "requested_at": record.requested_at.isoformat(),
        "deadline_at": record.deadline_at.isoformat(),
        "completed_at": completed_at.isoformat() if completed_at else None,
    }


def ledger_dirs() -> list[Path]:
    """The ledger directories this process writes: the primary one and the mirror, when configured."""
    mirror = get_settings().deletion_ledger_mirror_dir
    return [local_path(LEDGER_DIR), *([Path(mirror)] if mirror else [])]


def preserve(entry: dict[str, Any]) -> None:
    """Durably write one ledger entry outside the database, to every configured directory. Raises if any of them
    cannot be written, including a mirror that fails its independent-storage identity check (review NB-2): an empty
    local directory where the mount should be must never silently receive the copy."""
    independent_storage.require("mirror", get_settings())
    for directory in ledger_dirs():
        write_entry(directory, entry)


def read_own_ledger() -> LedgerRead:
    """The ledger copies this process can see. A mirror that fails its identity check is not read and counts as a
    missing source, so monitoring reports it."""
    s = get_settings()
    mirror = s.deletion_ledger_mirror_dir
    if mirror and not independent_storage.mirror_state(s).usable:
        read = read_ledger([d for d in ledger_dirs() if d != Path(mirror)])
        return LedgerRead(read.entries, read.corrupt, [*read.missing_dirs, mirror])
    return read_ledger(ledger_dirs())


def write_entry(directory: Path, entry: dict[str, Any]) -> bool:
    """Durably write one entry into `directory`. The first readable entry for an account is kept; a damaged one is
    replaced. Returns True if a file was written."""
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{entry['user_id']}.json"
    if target.exists() and _read_entry_file(target) is not None:
        return False
    with tempfile.NamedTemporaryFile("w", dir=directory, suffix=".tmp", delete=False, encoding="utf-8") as tmp:
        tmp.write(json.dumps(entry) + "\n")
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, target)
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return True


def _parse_entry(raw: str) -> dict[str, Any] | None:
    try:
        entry = json.loads(raw)
        if str(uuid.UUID(entry["user_id"])) != entry["user_id"]:
            return None
        for key in ("requested_at", "deadline_at"):
            datetime.fromisoformat(entry[key])
        if entry["completed_at"] is not None:
            datetime.fromisoformat(entry["completed_at"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return {key: entry[key] for key in ("user_id", "requested_at", "deadline_at", "completed_at")}


def _read_entry_file(path: Path) -> dict[str, Any] | None:
    try:
        entry = _parse_entry(path.read_text("utf-8"))
    except (OSError, UnicodeDecodeError):
        return None
    return entry if entry and entry["user_id"] == path.stem else None


@dataclass(frozen=True)
class LedgerRead:
    entries: list[dict[str, Any]]
    corrupt: list[str]  # damaged files and lines; a file is named by its account id
    missing_dirs: list[str]  # sources that do not exist

    @property
    def unrecovered(self) -> list[str]:
        """Damaged items for which no source holds a readable completed entry."""
        done = {e["user_id"] for e in self.entries if e["completed_at"]}
        return [c for c in self.corrupt if Path(c).stem not in done]


def read_ledger(sources: Iterable[Path]) -> LedgerRead:
    """Merge ledger directories and JSON-lines exports. The first valid entry for an account wins, except that a
    completed one replaces a pending one."""
    entries: dict[str, dict[str, Any]] = {}
    corrupt: list[str] = []
    missing: list[str] = []

    def add(entry: dict[str, Any] | None, label: str) -> None:
        if entry is None:
            corrupt.append(label)
            return
        kept = entries.get(entry["user_id"])
        if kept is None or (kept["completed_at"] is None and entry["completed_at"]):
            entries[entry["user_id"]] = entry

    for source in sources:
        if source.is_dir():
            for path in sorted(source.glob("*.json")):
                add(_read_entry_file(path), str(path))
        elif source.is_file():
            try:
                lines = source.read_text("utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                corrupt.append(str(source))
                continue
            for number, line in enumerate(lines, 1):
                if line.strip():
                    add(_parse_entry(line), f"{source}:{number}")
        else:
            missing.append(str(source))
    return LedgerRead([entries[k] for k in sorted(entries)], corrupt, missing)


def report_ledger(read: LedgerRead) -> None:
    """Log damage (counts only) and record the result for monitoring."""
    if read.corrupt:
        metrics.registry.inc("deletion_ledger_corrupt")
        counts = f"corrupt={len(read.corrupt)} unrecovered={len(read.unrecovered)}"
        log.error("deletion_ledger_corrupt", extra={"job": "account_cleanup", "error_code": counts})
    try:
        ops_status.write_ledger_status(
            get_settings(),
            ok=not read.unrecovered,
            entries=len(read.entries),
            corrupt=len(read.corrupt),
            missing_sources=len(read.missing_dirs),
            checked_at=utcnow(),
        )
    except OSError as exc:  # monitoring only; cleanup itself fails loudly if the ledger cannot be written
        log.warning("ledger_status_unwritable", extra={"error_code": type(exc).__name__})


def preserved_entries() -> list[dict[str, Any]]:
    return read_own_ledger().entries


async def ledger(session: AsyncSession) -> list[dict[str, Any]]:
    rows = await session.scalars(select(AccountDeletion).order_by(AccountDeletion.requested_at))
    return [_entry(r, r.completed_at) for r in rows]


async def reconcile(session: AsyncSession, entries: list[dict[str, Any]]) -> int:
    """After a backup restore: schedule again every account that a ledger shows as permanently deleted.
    Pending entries are ignored, because the account may have been restored since the export. An account already
    being cleaned up is left alone. Commits; returns the number of accounts scheduled. Cleanup then deletes them."""
    completed = {uuid.UUID(e["user_id"]): e for e in entries if e.get("completed_at")}
    ids = literal(list(completed), ARRAY(Uuid))  # one parameter, however long the ledger is
    back = (await session.scalars(select(User.id).where(User.id == func.any(ids), User.status != DELETING))).all()
    await session.commit()
    for user_id in back:
        # A stale row from the backup would otherwise keep its own dates.
        await session.execute(delete(AccountDeletion).where(AccountDeletion.user_id == user_id))
        await session.execute(
            update(User).where(User.id == user_id, User.status.in_(DELETION_STATES)).values(status="active")
        )
        requested_at = datetime.fromisoformat(completed[user_id]["requested_at"])
        await request_deletion(session, user_id, None, requested_at=requested_at)
        await session.commit()
    return len(back)


async def _main(command: str, paths: list[str]) -> None:
    import app.models  # noqa: F401  (registers every table for the ORM)

    try:
        async with get_sessionmaker()() as session:
            if command == "ledger":
                for entry in await ledger(session):
                    sys.stdout.write(json.dumps(entry) + "\n")
                return
            if paths:
                sources = [Path(p) for p in paths]
            elif local_path(LEDGER_DIR).is_dir():
                sources = None
            else:  # never report success against a missing or wrongly configured storage directory
                raise SystemExit(f"no preserved ledger at {local_path(LEDGER_DIR)}")
            if sources is None:
                read = await asyncio.to_thread(read_own_ledger)
            else:
                read = await asyncio.to_thread(read_ledger, sources)
            # Every readable entry is applied even if something else is wrong: replaying only ever removes access.
            sys.stdout.write(f"scheduled={await reconcile(session, read.entries)}\n")
            if read.missing_dirs or read.unrecovered:
                raise SystemExit(
                    f"incomplete ledger: missing_sources={len(read.missing_dirs)} corrupt={len(read.unrecovered)}"
                )
    finally:
        await dispose_engine()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("ledger", "reconcile"))
    ap.add_argument("sources", nargs="*", help="ledger directories or JSON-lines exports")
    args = ap.parse_args()
    asyncio.run(_main(args.command, args.sources))
