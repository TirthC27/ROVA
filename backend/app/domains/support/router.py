from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse
from pydantic import EmailStr, Field

from app.core.config import get_settings
from app.core.deps import DB, OPTIONAL_AUTH_OPENAPI, OptionalUser
from app.core.errors import ErrorResponse
from app.core.idempotency import run_idempotent
from app.core.ratelimit import Limit, by_ip, client_ip, enforce
from app.core.schemas import ApiModel
from app.domains.support.models import SupportRequest

router = APIRouter(prefix="/support", tags=["support"])
E = {422: {"model": ErrorResponse}, 429: {"model": ErrorResponse}}


class ContactInfo(ApiModel):
    support_email: str | None = Field(description="Owner-configured; null until configured.")
    travel_agency_email: str | None = Field(
        description="Travel agencies contact ROVA by email (no registration portal). Null until configured."
    )
    help_topics: list[str]


class SupportCreate(ApiModel):
    category: Literal["account", "billing", "maps", "crowds", "content", "privacy", "creator", "other"]
    subject: str = Field(min_length=3, max_length=120)
    message: str = Field(min_length=10, max_length=4000)
    contact_email: EmailStr | None = Field(default=None, description="Required when not signed in.")
    app_version: str | None = Field(default=None, max_length=40)


class SupportCreated(ApiModel):
    id: uuid.UUID
    status: Literal["open"]
    created_at: datetime


@router.get("/contact", response_model=ContactInfo, operation_id="getSupportContact")
async def contact() -> ContactInfo:
    s = get_settings()
    return ContactInfo(
        support_email=s.support_email,
        travel_agency_email=s.travel_agency_contact_email,
        help_topics=["account", "billing", "maps", "crowds", "content", "privacy", "creator"],
    )


@router.post(
    "",
    status_code=201,
    response_model=SupportCreated,
    responses=E,
    operation_id="createSupportRequest",
    openapi_extra=OPTIONAL_AUTH_OPENAPI,
    dependencies=[Depends(by_ip(Limit("support_ip", 10, 3600)))],
)
async def create(
    body: SupportCreate,
    session: DB,
    p: OptionalUser,
    request: Request,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> JSONResponse:
    async def handler() -> tuple[int, SupportCreated]:
        from app.core.errors import ApiError, FieldError

        if p is None and body.contact_email is None:
            raise ApiError(
                422,
                "validation_failed",
                "contact_email is required when not signed in.",
                [FieldError(field="contact_email", code="missing", message="required")],
            )
        if p:
            await enforce(Limit("support_user", 5, 3600), str(p.user_id))
        req = SupportRequest(
            user_id=p.user_id if p else None,
            category=body.category,
            subject=body.subject,
            message=body.message,
            contact_email=body.contact_email,
            app_version=body.app_version,
        )
        session.add(req)
        await session.flush()
        out = SupportCreated(id=req.id, status="open", created_at=req.created_at)
        await session.commit()
        return 201, out

    scope = str(p.user_id) if p else f"ip:{client_ip(request)}"
    return await run_idempotent(request, session, scope, idempotency_key, body, handler)
