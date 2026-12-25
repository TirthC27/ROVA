"""User photo processing.

Every upload is decoded and **re-encoded** (JPEG q85) from pixels only, so EXIF, XMP, IPTC, GPS, maker notes,
ICC and thumbnails are all dropped. Orientation is applied before re-encoding. Limits: 10 MB input, formats
JPEG/PNG/WebP (sniffed from content, not filename), max 40 MP decoded, longest side scaled to 2048 px.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import uuid
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import ApiError, not_found
from app.core.models import MediaUpload
from app.core.storage import local_path

Image.MAX_IMAGE_PIXELS = 40_000_000  # decompression-bomb guard (Pillow raises above 2x this; we check below)
ALLOWED = {"JPEG", "PNG", "WEBP"}


def process_image(raw: bytes) -> tuple[bytes, int, int]:
    s = get_settings()
    if len(raw) > s.media_max_bytes:
        raise ApiError(413, "file_too_large", f"Photos must be at most {s.media_max_bytes // (1024 * 1024)} MB.")
    try:
        # Only the accepted decoders run: other formats (e.g. TIFF, JPEG 2000) are never parsed.
        with Image.open(io.BytesIO(raw), formats=sorted(ALLOWED)) as probe:
            fmt = probe.format
            w, h = probe.size
            probe.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ApiError(415, "unsupported_media_type", "Upload a JPEG, PNG or WebP photo.") from exc
    if fmt not in ALLOWED:
        raise ApiError(415, "unsupported_media_type", "Upload a JPEG, PNG or WebP photo.")
    if w * h > Image.MAX_IMAGE_PIXELS or min(w, h) < 64:
        raise ApiError(422, "invalid_dimensions", "Photo dimensions are out of range.")
    # Decode with the format the probe identified only: an unrestricted open would sniff the bytes again and
    # could pick another decoder for a polyglot file (docs/backend/SECURITY_EXCEPTIONS.md).
    with Image.open(io.BytesIO(raw), formats=[fmt]) as img:
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
        img.thumbnail((s.media_max_dimension, s.media_max_dimension))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=85, optimize=True)  # no exif=/icc_profile= => none written
        return out.getvalue(), img.width, img.height


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


async def store_upload(session: AsyncSession, owner: uuid.UUID, purpose: str, raw: bytes) -> MediaUpload:
    s = get_settings()
    today = await session.scalar(
        select(func.count()).where(
            MediaUpload.owner_user_id == owner, MediaUpload.created_at > func.now() - func.make_interval(0, 0, 0, 1)
        )
    )
    if (today or 0) >= s.media_daily_limit:
        raise ApiError(429, "rate_limited", "Daily photo upload limit reached.", headers={"Retry-After": "3600"})
    data, w, h = await asyncio.to_thread(process_image, raw)
    mid = uuid.uuid4()
    key = f"media/{utcnow():%Y/%m}/{mid}.jpg"
    path = local_path(key)
    await asyncio.to_thread(_write, Path(path), data)
    m = MediaUpload(
        id=mid,
        owner_user_id=owner,
        purpose=purpose,
        storage_key=key,
        content_type="image/jpeg",
        width=w,
        height=h,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        status="approved" if s.media_auto_approve else "pending_review",
    )
    session.add(m)
    await session.flush()
    return m


async def claim_for(
    session: AsyncSession, upload_id: uuid.UUID | None, owner: uuid.UUID, purpose: str
) -> uuid.UUID | None:
    """Validate that a referenced upload belongs to the caller, matches the purpose and is usable."""
    if upload_id is None:
        return None
    m = await session.get(MediaUpload, upload_id)
    if m is None or m.owner_user_id != owner:
        raise not_found("photo")
    if m.purpose != purpose:
        raise ApiError(422, "photo_purpose_mismatch", "This photo was uploaded for a different purpose.")
    if m.status in ("rejected", "removed"):
        raise ApiError(422, "photo_unavailable", "This photo was rejected by moderation.")
    return m.id


def photo_url(m: MediaUpload | None, viewer: uuid.UUID | None) -> str | None:
    """Approved photos are public; pending ones are visible only to their owner."""
    if m is None or m.status in ("rejected", "removed"):
        return None
    if m.status == "approved" or viewer == m.owner_user_id:
        return f"{get_settings().api_base_url.rstrip('/')}/api/v1/media/{m.id}"
    return None


async def uploads_by_id(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, MediaUpload]:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {m.id: m for m in (await session.scalars(select(MediaUpload).where(MediaUpload.id.in_(ids)))).all()}


async def hide_for_review(session: AsyncSession, upload_id: uuid.UUID | None) -> None:
    if upload_id is None:
        return
    m = await session.get(MediaUpload, upload_id)
    if m is not None and m.status == "approved":
        m.status = "pending_review"
