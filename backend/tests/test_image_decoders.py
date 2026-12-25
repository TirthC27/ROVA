"""Pillow may only run the decoders ROVA accepts (JPEG/PNG/WebP for uploads, JPEG for photo books).

Other formats such as TIFF can carry signed 32-bit images (CVE-2026-137940 class of issues) and must be rejected
before any pixel data is decoded. See docs/backend/SECURITY_EXCEPTIONS.md."""

from __future__ import annotations

import base64
import io

import pytest
from PIL import Image

from app.core.errors import ApiError
from app.domains.creators.catalogue import check_pages
from app.domains.media.service import process_image


def _image_bytes(fmt: str, mode: str = "RGB") -> bytes:
    buf = io.BytesIO()
    Image.new(mode, (64, 64)).save(buf, format=fmt)
    return buf.getvalue()


@pytest.mark.parametrize("fmt,mode", [("TIFF", "I"), ("BMP", "RGB"), ("GIF", "P")])
def test_upload_rejects_formats_outside_the_allow_list(fmt, mode):
    with pytest.raises(ApiError) as e:
        process_image(_image_bytes(fmt, mode))
    assert e.value.status == 415


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_upload_accepts_allowed_formats(fmt):
    data, w, h = process_image(_image_bytes(fmt))
    assert (w, h) == (64, 64) and data[:2] == b"\xff\xd8"  # re-encoded as JPEG


def test_photo_book_accepts_only_jpeg():
    check_pages([[base64.b64encode(_image_bytes("JPEG")).decode()]])
    with pytest.raises(ApiError):
        check_pages([[base64.b64encode(_image_bytes("TIFF", "I")).decode()]])
