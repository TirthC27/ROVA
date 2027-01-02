"""Authentication / authorization dependencies.

Access levels (documented in docs/backend/AUTHENTICATION.md):
  public      - no token required (optional token personalises results)
  user        - valid ROVA access token for an active, non-revoked session
  plus        - user + server-side verified active Plus entitlement
  admin       - user + 'admin' (or 'reviewer' where stated) role
  service     - X-Service-Key header with a scoped service API key (ingestion/internal)
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import String, func, literal, select, update
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session, utcnow
from app.core.errors import forbidden, plus_required, unauthorized
from app.core.models import ServiceApiKey
from app.core.security import decode_access_token, sha256
from app.domains.users.lifecycle import access_error
from app.domains.users.models import AuthSession, User, UserRole

bearer = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    description="ROVA access token from POST /api/v1/auth/google or /auth/refresh",
)

service_key_header = APIKeyHeader(
    name="X-Service-Key",
    auto_error=False,
    scheme_name="ServiceKey",
    description="Scoped service API key for ingestion endpoints",
)

DB = Annotated[AsyncSession, Depends(get_session)]


@dataclass
class Principal:
    user_id: uuid.UUID
    session_id: uuid.UUID
    roles: set[str] = field(default_factory=set)


async def _principal_from_token(session: AsyncSession, token: str) -> Principal:
    claims = decode_access_token(token)
    try:
        uid, sid = uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
    except ValueError as exc:
        raise unauthorized("invalid_token", "The access token is invalid.") from exc
    # One round trip: session state, account status and roles (an empty array when the user has none).
    roles_q = (
        select(func.coalesce(func.array_agg(UserRole.role), literal([], ARRAY(String))))
        .where(UserRole.user_id == uid)
        .scalar_subquery()
    )
    row = (
        await session.execute(
            select(AuthSession.revoked_at, User.status, roles_q.label("roles"))
            .join(User, User.id == AuthSession.user_id)
            .where(AuthSession.id == sid, AuthSession.user_id == uid)
        )
    ).first()
    if row is None or row.revoked_at is not None:
        raise unauthorized("session_revoked", "This session has ended. Please sign in again.")
    if (error := access_error(row.status)) is not None:
        raise error
    return Principal(user_id=uid, session_id=sid, roles=set(row.roles or ()))


async def current_user(
    request: Request,
    session: DB,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Principal:
    if creds is None or creds.scheme.lower() != "bearer":
        raise unauthorized()
    p = await _principal_from_token(session, creds.credentials)
    request.state.user_id = p.user_id
    return p


async def optional_user(
    session: DB,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Principal | None:
    if creds is None:
        return None
    return await _principal_from_token(session, creds.credentials)


CurrentUser = Annotated[Principal, Depends(current_user)]
OptionalUser = Annotated[Principal | None, Depends(optional_user)]
# `openapi_extra` for OptionalUser routes: FastAPI appends the empty requirement, so the token reads as optional.
OPTIONAL_AUTH_OPENAPI: dict = {"security": [{}]}


async def plus_user(p: CurrentUser, session: DB) -> Principal:
    from app.domains.billing.service import has_active_plus

    if not await has_active_plus(session, p.user_id):
        raise plus_required()
    return p


PlusUser = Annotated[Principal, Depends(plus_user)]


async def admin_user(p: CurrentUser) -> Principal:
    if "admin" not in p.roles:
        raise forbidden("admin_required", "Administrator role required.")
    return p


async def reviewer_user(p: CurrentUser) -> Principal:
    if not p.roles & {"admin", "reviewer"}:
        raise forbidden("reviewer_required", "Reviewer role required.")
    return p


AdminUser = Annotated[Principal, Depends(admin_user)]
ReviewerUser = Annotated[Principal, Depends(reviewer_user)]


@dataclass
class ServiceCaller:
    key_id: uuid.UUID
    name: str
    scopes: list[str]
    data_source_id: uuid.UUID | None


def service_scope(scope: str):  # noqa: ANN201
    async def dep(session: DB, x_service_key: Annotated[str | None, Depends(service_key_header)]) -> ServiceCaller:
        if not x_service_key:
            raise unauthorized("service_key_required", "A service key is required.")
        key = await session.scalar(
            select(ServiceApiKey).where(
                ServiceApiKey.key_hash == sha256(x_service_key), ServiceApiKey.revoked_at.is_(None)
            )
        )
        if key is None:
            raise unauthorized("invalid_service_key", "The service key is invalid.")
        if scope not in key.scopes:
            raise forbidden("scope_required", f"Service key lacks scope '{scope}'.")
        await session.execute(update(ServiceApiKey).where(ServiceApiKey.id == key.id).values(last_used_at=utcnow()))
        return ServiceCaller(key.id, key.name, list(key.scopes), key.data_source_id)

    return dep
