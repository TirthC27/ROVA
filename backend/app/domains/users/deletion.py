"""Account deletion: immediate deactivation, a 30-day recovery period, then permanent cleanup.

    active --request--> pending_deletion --restore before the deadline--> active (or suspended, as before)
                        pending_deletion --deadline reached--> deleting --> row removed

The state is `users.status`; `account_deletions` holds the deadline. Restoration (recovery.py) and cleanup both
lock the user row and recheck the state, so exactly one of them wins. Cleanup is one periodic job over the due
rows, so there is no per-account job to cancel when an account is restored.

Backup restore: a restored database still holds requests made before the backup, and cleanup resumes them.
Deletions requested after the backup are not in it. Export the ledger off the database regularly and replay it:

    python -m app.domains.users.deletion ledger > ledger.jsonl
    python -m app.domains.users.deletion reconcile ledger.jsonl
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import delete, exists, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import audit, jobs
from app.core.db import dispose_engine, get_sessionmaker, utcnow
from app.core.errors import not_found
from app.core.models import AccountDeletion
from app.domains.media.service import remove_file
from app.domains.users import location, service
from app.domains.users.lifecycle import DELETING, DELETION_STATES, PENDING_DELETION
from app.domains.users.models import LOCATION_PURPOSE, AuthSession, User, UserConsent

RECOVERY_PERIOD = timedelta(days=30)
CLEANUP_BATCH = 50  # accounts per run, one transaction each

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
    _deleted, failed = await cleanup_due(session)
    if failed:
        raise RuntimeError(f"account cleanup failed for {failed} account(s)")


@jobs.handler("media_file_delete")
async def media_file_delete(_: AsyncSession, payload: dict[str, Any]) -> None:
    failed = [key for key in payload["keys"] if not remove_file(key)]
    if failed:  # the queue retries with backoff, then marks the job dead for an operator
        raise RuntimeError(f"{len(failed)} photo file(s) could not be removed")


async def ledger(session: AsyncSession) -> list[dict[str, Any]]:
    rows = await session.scalars(select(AccountDeletion).order_by(AccountDeletion.requested_at))
    return [
        {
            "user_id": str(r.user_id),
            "requested_at": r.requested_at.isoformat(),
            "deadline_at": r.deadline_at.isoformat(),
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in rows
    ]


async def reconcile(session: AsyncSession, entries: list[dict[str, Any]]) -> int:
    """After a backup restore: schedule again every account that an exported ledger shows as permanently deleted.
    Pending entries are ignored, because the account may have been restored since the export. Commits; returns the
    number of accounts scheduled. Cleanup then deletes them."""
    count = 0
    for entry in entries:
        user_id = uuid.UUID(entry["user_id"])
        if not entry.get("completed_at") or await session.get(User, user_id) is None:
            continue
        # A stale row from the backup would otherwise keep its own dates.
        await session.execute(delete(AccountDeletion).where(AccountDeletion.user_id == user_id))
        await session.execute(
            update(User).where(User.id == user_id, User.status.in_(DELETION_STATES)).values(status="active")
        )
        await request_deletion(session, user_id, None, requested_at=datetime.fromisoformat(entry["requested_at"]))
        await session.commit()
        count += 1
    return count


async def _main(command: str, path: str | None) -> None:
    import app.models  # noqa: F401  (registers every table for the ORM)

    try:
        async with get_sessionmaker()() as session:
            if command == "ledger":
                for entry in await ledger(session):
                    sys.stdout.write(json.dumps(entry) + "\n")
            else:
                assert path, "reconcile needs the ledger file"
                lines = await asyncio.to_thread(Path(path).read_text, "utf-8")
                entries = [json.loads(line) for line in lines.splitlines() if line.strip()]
                sys.stdout.write(f"scheduled={await reconcile(session, entries)}\n")
    finally:
        await dispose_engine()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("ledger", "reconcile"))
    ap.add_argument("file", nargs="?")
    args = ap.parse_args()
    asyncio.run(_main(args.command, args.file))
