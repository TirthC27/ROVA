"""Idempotency for retried mutations (`Idempotency-Key` header).

Contract: the first request with a key executes; a retry with the same key and identical body returns
the stored response; the same key with a different body returns 422 `idempotency_key_reused`; a retry
while the first is still running returns 409 `idempotency_in_progress`. Keys are retained 48 h.
The key row is inserted in its own transaction so concurrent duplicates collide on the unique index.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_sessionmaker
from app.core.errors import ApiError
from app.core.models import IdempotencyKey
from app.core.security import sha256

IDEMPOTENCY_HEADER = "Idempotency-Key"


async def run_idempotent(
    request: Request,
    session: AsyncSession,
    scope: str,
    key: str | None,
    body: BaseModel | dict | None,
    handler: Callable[[], Awaitable[tuple[int, Any]]],
) -> JSONResponse:
    """Execute `handler` (which must commit `session`) at most once per (scope, key)."""
    if key is None:
        status, payload = await handler()
        return JSONResponse(jsonable_encoder(payload), status_code=status)
    if not (8 <= len(key) <= 128) or not key.isascii():
        raise ApiError(400, "invalid_idempotency_key", "Idempotency-Key must be 8-128 ASCII characters.")
    raw = body.model_dump(mode="json") if isinstance(body, BaseModel) else (body or {})
    req_hash = sha256(json.dumps({"m": request.method, "p": request.url.path, "b": raw}, sort_keys=True))

    # The key row needs its own committed transaction. If the request session still holds a connection from the
    # authentication read, end that read first, so this request never holds two pooled connections at once (two per
    # request can starve the pool under a burst). Pending ORM changes are left alone.
    if session.in_transaction() and not (session.new or session.dirty or session.deleted):
        await session.commit()
    sm = get_sessionmaker()
    async with sm() as s2:
        res = await s2.execute(
            insert(IdempotencyKey)
            .values(scope=scope, key=key, method=request.method, path=request.url.path, request_hash=req_hash)
            .on_conflict_do_nothing(index_elements=["scope", "key"])
            .returning(IdempotencyKey.id)
        )
        new_id = res.scalar_one_or_none()
        await s2.commit()
        if new_id is None:
            existing = await s2.scalar(
                select(IdempotencyKey).where(IdempotencyKey.scope == scope, IdempotencyKey.key == key)
            )
            assert existing is not None
            if existing.request_hash != req_hash:
                raise ApiError(
                    422, "idempotency_key_reused", "This Idempotency-Key was already used with a different request."
                )
            if existing.status_code is None:
                raise ApiError(409, "idempotency_in_progress", "The original request is still being processed.")
            return JSONResponse(
                existing.response_body, status_code=existing.status_code, headers={"Idempotent-Replayed": "true"}
            )

    try:
        status, payload = await handler()
    except ApiError as exc:
        # Client errors are final and replayable; server/dependency errors release the key for retry.
        async with sm() as s3:
            if exc.status < 500 and exc.status != 429:
                body_json = {
                    "code": exc.code,
                    "message": exc.message,
                    "request_id": getattr(request.state, "request_id", ""),
                    "field_errors": [f.model_dump() for f in exc.field_errors] if exc.field_errors else None,
                }
                await s3.execute(
                    update(IdempotencyKey)
                    .where(IdempotencyKey.id == new_id)
                    .values(status_code=exc.status, response_body=body_json)
                )
            else:
                await s3.execute(delete(IdempotencyKey).where(IdempotencyKey.id == new_id))
            await s3.commit()
        raise
    except Exception:
        async with sm() as s3:
            await s3.execute(delete(IdempotencyKey).where(IdempotencyKey.id == new_id))
            await s3.commit()
        raise
    encoded = jsonable_encoder(payload)
    async with sm() as s3:
        await s3.execute(
            update(IdempotencyKey).where(IdempotencyKey.id == new_id).values(status_code=status, response_body=encoded)
        )
        await s3.commit()
    return JSONResponse(encoded, status_code=status)
