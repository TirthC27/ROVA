"""User photo processing.

Every upload is decoded and **re-encoded** (JPEG q85) from pixels only, so EXIF, XMP, IPTC, GPS, maker notes,
ICC and thumbnails are all dropped. Orientation is applied before re-encoding. Limits: 10 MB input, formats
JPEG/PNG/WebP (sniffed from content, not filename), max 40 MP decoded, longest side scaled to 2048 px.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import uuid
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import ColumnElement, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.errors import ApiError, not_found
from app.core.models import MediaUpload
from app.core.storage import local_path

Image.MAX_IMAGE_PIXELS = 40_000_000  # decompression-bomb guard (Pillow raises above 2x this; we check below)
ALLOWED = {"JPEG", "PNG", "WEBP"}
log = logging.getLogger("rova.media")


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
    # Share lock: a concurrent `discard` of this photo waits for the new reference, or this claim sees `removed`.
    m = await session.get(MediaUpload, upload_id, with_for_update={"read": True}, populate_existing=True)
    if m is None or m.owner_user_id != owner:
        raise not_found("photo")
    if m.purpose != purpose:
        raise ApiError(422, "photo_purpose_mismatch", "This photo was uploaded for a different purpose.")
    if m.status in ("rejected", "removed"):
        raise ApiError(422, "photo_unavailable", "This photo was rejected by moderation.")
    return m.id


def photo_url(m: MediaUpload | None, viewer: uuid.UUID | None) -> str | None:
    """The URL to put in a response the viewer is already allowed to see. Access to the bytes is decided again,
    at request time, by `servable`."""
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


def _publicly_referenced() -> ColumnElement[bool]:
    """True while a post that other people can see shows the photo: a visible community footprint at an active
    destination, or a published, unexpired tip, whose author currently grants `community_sharing`.
    Correlated to `MediaUpload`. Only the owner can attach an upload, so the owner column narrows the search."""
    from app.domains.discovery.models import Destination, LocalAwarenessReport
    from app.domains.engagement.models import Footprint
    from app.domains.users.lifecycle import DELETION_STATES, user_has_status
    from app.domains.users.models import UserConsent

    consented = exists().where(
        UserConsent.user_id == MediaUpload.owner_user_id,
        UserConsent.purpose == "community_sharing",
        UserConsent.granted,
    )
    footprint = exists().where(
        Footprint.user_id == MediaUpload.owner_user_id,
        Footprint.photo_upload_id == MediaUpload.id,
        Footprint.visibility == "community",
        Footprint.moderation_status == "visible",
        exists().where(Destination.id == Footprint.destination_id, Destination.status == "active"),
    )
    tip = exists().where(
        LocalAwarenessReport.author_user_id == MediaUpload.owner_user_id,
        LocalAwarenessReport.photo_upload_id == MediaUpload.id,
        LocalAwarenessReport.status == "published",
        LocalAwarenessReport.valid_until > func.now(),
    )
    return consented & ~user_has_status(MediaUpload.owner_user_id, *DELETION_STATES) & or_(footprint, tip)


async def servable(session: AsyncSession, media_id: uuid.UUID, viewer: uuid.UUID | None) -> MediaUpload | None:
    """The photo if `viewer` may fetch its bytes now: the owner unless it was rejected or removed; anyone else only
    once approved and while a publicly visible post shows it. One round trip."""
    row = (await session.execute(select(MediaUpload, _publicly_referenced()).where(MediaUpload.id == media_id))).first()
    if row is None:
        return None
    m, public = row
    if m.status in ("rejected", "removed"):
        return None
    if viewer == m.owner_user_id or (m.status == "approved" and public):
        return m
    return None


async def discard(session: AsyncSession, upload_id: uuid.UUID | None, *, post_id: uuid.UUID) -> str | None:
    """A post (`post_id`) is being deleted or its photo detached: mark the photo `removed` so it is no longer served,
    unless another post still uses it. Returns the storage key; call `remove_file` with it after the commit."""
    if upload_id is None:
        return None
    from app.domains.discovery.models import LocalAwarenessReport
    from app.domains.engagement.models import Footprint

    # Lock before looking for other references, so concurrent discards and claims of one photo are serialised.
    m = await session.get(MediaUpload, upload_id, with_for_update=True, populate_existing=True)
    if m is None:
        return None
    # Only the owner can attach an upload (`claim_for`), so every other reference is the owner's own post. Filtering
    # on the owner uses the indexed user columns instead of scanning both tables while the upload row is locked
    # (photo_upload_id has no index; measured in docs/engineering/status/BATCH1_FOLLOWUP.md).
    for model, author in ((Footprint, Footprint.user_id), (LocalAwarenessReport, LocalAwarenessReport.author_user_id)):
        other = await session.scalar(
            select(model.id)
            .where(author == m.owner_user_id, model.photo_upload_id == upload_id, model.id != post_id)
            .limit(1)
        )
        if other is not None:
            return None
    m.status = "removed"
    return m.storage_key


def remove_file(storage_key: str | None) -> bool:
    """Photo files are personal data: delete the file once the row marking it removed (or the deletion of the row)
    has been committed. Safe to repeat. A failure is logged, leaves an unserved file behind and returns False."""
    if not storage_key:
        return True
    try:
        local_path(storage_key).unlink(missing_ok=True)
    except OSError as exc:
        log.warning("media_file_cleanup_failed", extra={"error_code": type(exc).__name__})
        return False
    return True


async def hide_for_review(session: AsyncSession, upload_id: uuid.UUID | None) -> None:
    if upload_id is None:
        return
    m = await session.get(MediaUpload, upload_id)
    if m is not None and m.status == "approved":
        m.status = "pending_review"
