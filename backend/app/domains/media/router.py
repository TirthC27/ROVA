from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import Field

from app.core.config import get_settings
from app.core.deps import DB, OPTIONAL_AUTH_OPENAPI, CurrentUser, OptionalUser
from app.core.errors import ApiError, ErrorResponse, not_found
from app.core.models import MediaUpload
from app.core.schemas import ApiModel
from app.core.storage import local_path
from app.domains.media import service

router = APIRouter(prefix="/media", tags=["media"])
E = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    413: {"model": ErrorResponse},
    415: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
}


class MediaOut(ApiModel):
    id: uuid.UUID
    purpose: Literal["footprint", "local_awareness"]
    status: Literal["pending_review", "approved", "rejected", "removed"] = Field(
        description="Others see the photo only once approved; the uploader always sees it while pending."
    )
    url: str | None
    width: int
    height: int
    size_bytes: int
    created_at: datetime


@router.post(
    "",
    status_code=201,
    response_model=MediaOut,
    responses=E,
    operation_id="uploadPhoto",
    summary="Upload a photo (multipart) for a footprint or Local Awareness tip",
)
async def upload(
    p: CurrentUser,
    session: DB,
    file: Annotated[UploadFile, File(description="JPEG, PNG or WebP")],
    purpose: Annotated[Literal["footprint", "local_awareness"], Form()],
) -> MediaOut:
    """The image is re-encoded server-side, removing all EXIF/GPS metadata. Max 10 MB, 20 uploads/day. Attach the
    returned `id` as `photo_upload_id` when creating the footprint or tip."""
    raw = await file.read(get_settings().media_max_bytes + 1)
    m = await service.store_upload(session, p.user_id, purpose, raw)
    await session.commit()
    return MediaOut(
        id=m.id,
        purpose=m.purpose,
        status=m.status,
        url=service.photo_url(m, p.user_id),
        width=m.width,
        height=m.height,
        size_bytes=m.size_bytes,
        created_at=m.created_at,
    )


@router.get(
    "/{media_id}",
    responses={200: {"content": {"image/jpeg": {}}}, **E},
    response_class=FileResponse,
    operation_id="getPhoto",
    openapi_extra=OPTIONAL_AUTH_OPENAPI,
    summary="Photo bytes (approved: public; pending: uploader only)",
)
async def get_photo(media_id: uuid.UUID, session: DB, p: OptionalUser) -> FileResponse:
    m = await session.get(MediaUpload, media_id)
    if m is None or service.photo_url(m, p.user_id if p else None) is None:
        raise not_found("photo")
    path = local_path(m.storage_key)
    if not path.is_file():
        raise ApiError(404, "not_found", "Photo file missing.")
    cache = "public, max-age=86400" if m.status == "approved" else "private, no-store"
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": cache})
