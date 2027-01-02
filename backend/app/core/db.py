from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime

from sqlalchemy import DateTime, MetaData, event, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.engine import Dialect, ExceptionContext
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import AsyncAdaptedQueuePool

from app.core import metrics
from app.core.config import get_settings

log = logging.getLogger("rova.db")

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


def uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def created_at_col() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


_clock: Callable[[], datetime] | None = None


def utcnow() -> datetime:
    return datetime.now(UTC) if _clock is None else _clock()


def set_clock(clock: Callable[[], datetime] | None) -> None:
    """Test hook: control `utcnow()`. Database `now()` defaults are not affected, so write a timestamp explicitly
    when it will be compared with this clock."""
    global _clock
    _clock = clock


_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def _connect(dialect: Dialect, record: object, cargs: list, cparams: dict) -> object:
    """A failed connect (refused, unreachable, missing database) is not always a DBAPI error. Raise it as
    OperationalError so the API answers with its retryable 503 (Sprint 4.5 E-05)."""
    try:
        return dialect.connect(*cargs, **cparams)
    except Exception as exc:
        metrics.registry.inc("db_connect_errors")
        raise OperationalError(None, None, exc) from exc


def _statement_timeout(context: ExceptionContext) -> None:
    """The asyncpg command timeout is a plain TimeoutError; report it the same way."""
    exc = context.original_exception
    # A connection lost or stalled during a statement (failed connects are counted in _connect).
    if context.statement is not None and (context.is_disconnect or isinstance(exc, TimeoutError)):
        metrics.registry.inc("db_connect_errors")
    if isinstance(exc, TimeoutError) and not context.is_pre_ping:
        raise OperationalError(context.statement, None, exc, hide_parameters=True) from exc


class TimedPool(AsyncAdaptedQueuePool):
    """The default async pool, timing each checkout (wait for a free connection, or connect) for the metrics line."""

    def _do_get(self):  # noqa: ANN202
        t0 = time.perf_counter()
        try:
            return super()._do_get()
        finally:
            metrics.registry.pool_wait.observe((time.perf_counter() - t0) * 1000)


_slow_logged = [0.0, 0]  # window start, lines logged in it


def _before_cursor(conn, cursor, statement, parameters, context, executemany) -> None:  # noqa: ANN001
    conn.info.setdefault("rova_t0", []).append(time.perf_counter())


def _after_cursor(conn, cursor, statement, parameters, context, executemany) -> None:  # noqa: ANN001
    starts = conn.info.get("rova_t0")
    if not starts:
        return
    ms = (time.perf_counter() - starts.pop()) * 1000
    metrics.registry.db_statements.observe(ms)
    threshold = get_settings().slow_query_ms
    if threshold and ms >= threshold:
        metrics.registry.slow_statements += 1
        now = time.monotonic()
        if now - _slow_logged[0] > 60:
            _slow_logged[0], _slow_logged[1] = now, 0
        if _slow_logged[1] < 10:  # at most 10 lines a minute per process; the count above is exact
            _slow_logged[1] += 1
            # Statement text only (parameters are never logged), truncated.
            log.warning("slow_statement", extra={"duration_ms": round(ms, 1), "error_code": statement[:300]})


def get_engine() -> AsyncEngine:
    global _engine, _sessionmaker
    if _engine is None:
        s = get_settings()
        _engine = create_async_engine(
            s.database_url,
            pool_size=s.db_pool_size,
            max_overflow=s.db_max_overflow,
            pool_timeout=s.db_pool_timeout_seconds,
            poolclass=TimedPool,
            pool_pre_ping=True,
            # Bound parameters (which may hold positions or user text) never appear in error logs (E-02).
            hide_parameters=True,
            connect_args={
                "command_timeout": s.db_command_timeout_seconds,
                "server_settings": {
                    "application_name": "rova-api",
                    "timezone": "UTC",
                    "statement_timeout": str(s.db_statement_timeout_ms),
                    "idle_in_transaction_session_timeout": str(s.db_idle_in_transaction_timeout_ms),
                },
            },
        )
        event.listen(_engine.sync_engine, "do_connect", _connect)
        event.listen(_engine.sync_engine, "handle_error", _statement_timeout)
        event.listen(_engine.sync_engine, "before_cursor_execute", _before_cursor)
        event.listen(_engine.sync_engine, "after_cursor_execute", _after_cursor)
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


async def lift_timeouts(executor: AsyncSession | AsyncConnection) -> None:
    """For operator CLI work on the shared engine (timezone backfill, coverage report): statements over the whole
    catalogue legitimately run longer than the API's statement timeout. Session-level, so it lasts for the rest of
    this connection; never call it from a request handler."""
    await executor.execute(text("SET statement_timeout = 0"))
    await executor.execute(text("SET idle_in_transaction_session_timeout = 0"))


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    get_engine()
    assert _sessionmaker is not None
    return _sessionmaker


async def dispose_engine() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine, _sessionmaker = None, None


async def get_session() -> AsyncIterator[AsyncSession]:
    """Request-scoped session. Handlers commit explicitly; anything uncommitted is rolled back."""
    async with get_sessionmaker()() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
