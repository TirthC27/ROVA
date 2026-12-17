"""Durable Postgres job queue. Workers claim with FOR UPDATE SKIP LOCKED; retries use exponential backoff;
jobs exceeding max_attempts become `dead` for operator review. Dedupe keys make enqueueing idempotent."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_sessionmaker, utcnow
from app.core.models import Job

log = logging.getLogger("rova.jobs")
Handler = Callable[[AsyncSession, dict[str, Any]], Awaitable[None]]
HANDLERS: dict[str, Handler] = {}
LOCK_TIMEOUT = timedelta(minutes=10)


def handler(kind: str) -> Callable[[Handler], Handler]:
    def deco(fn: Handler) -> Handler:
        HANDLERS[kind] = fn
        return fn

    return deco


async def enqueue(
    session: AsyncSession,
    kind: str,
    payload: dict[str, Any] | None = None,
    dedupe_key: str | None = None,
    run_at: datetime | None = None,
    max_attempts: int = 8,
) -> None:
    stmt = insert(Job).values(
        kind=kind, payload=payload or {}, dedupe_key=dedupe_key, run_at=run_at or utcnow(), max_attempts=max_attempts
    )
    await session.execute(stmt.on_conflict_do_nothing(index_elements=["dedupe_key"]) if dedupe_key else stmt)


async def claim(worker_id: str, kinds: list[str] | None = None) -> Job | None:
    async with get_sessionmaker()() as s:
        now = utcnow()
        q = select(Job).where(
            ((Job.status == "queued") & (Job.run_at <= now))
            | ((Job.status == "running") & (Job.locked_at < now - LOCK_TIMEOUT))  # crashed worker recovery
        )
        if kinds:
            q = q.where(Job.kind.in_(kinds))
        job = await s.scalar(q.order_by(Job.run_at).limit(1).with_for_update(skip_locked=True))
        if job is None:
            return None
        job.status, job.locked_at, job.locked_by, job.attempts = "running", now, worker_id, job.attempts + 1
        await s.commit()
        return job


async def run_one(worker_id: str, kinds: list[str] | None = None) -> bool:
    job = await claim(worker_id, kinds)
    if job is None:
        return False
    fn = HANDLERS.get(job.kind)
    sm = get_sessionmaker()
    try:
        if fn is None:
            raise RuntimeError(f"no handler for job kind {job.kind}")
        async with sm() as s:
            await fn(s, job.payload)
            await s.commit()
        async with sm() as s:
            await s.execute(
                update(Job).where(Job.id == job.id).values(status="succeeded", finished_at=utcnow(), last_error=None)
            )
            await s.commit()
        log.info("job_succeeded", extra={"job": job.kind, "job_id": str(job.id)})
    except Exception as exc:  # noqa: BLE001 - every failure is recorded and retried
        dead = job.attempts >= job.max_attempts
        delay = timedelta(seconds=min(3600, 15 * 2 ** (job.attempts - 1)))
        async with sm() as s:
            await s.execute(
                update(Job)
                .where(Job.id == job.id)
                .values(
                    status="dead" if dead else "queued",
                    run_at=utcnow() + delay,
                    locked_at=None,
                    locked_by=None,
                    last_error=f"{type(exc).__name__}: {exc}"[:2000],
                    finished_at=utcnow() if dead else None,
                )
            )
            await s.commit()
        log.warning("job_failed", extra={"job": job.kind, "job_id": str(job.id)}, exc_info=True)
    return True


async def queue_depth(session: AsyncSession) -> dict[str, int]:
    rows = (await session.execute(text("select status, count(*) from jobs group by status"))).all()
    return {r[0]: int(r[1]) for r in rows}
