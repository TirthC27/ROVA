"""Request body limits (Sprint 4.5 E-03): JSON routes are bounded, legitimate photo uploads are not."""

from __future__ import annotations

from app.core.bodylimit import limit_for


def test_limit_for_media_and_json_routes():
    assert limit_for("/api/v1/media", "POST", 1000, 5000) == 5000 + 64 * 1024
    assert limit_for("/api/v1/media/", "POST", 1000, 5000) == 5000 + 64 * 1024
    assert limit_for("/api/v1/crowds/presence", "POST", 1000, 5000) == 1000
    assert limit_for("/api/v1/media", "GET", 1000, 5000) == 1000


async def test_oversized_json_body_is_refused_before_parsing(client):
    big = b"{" + b'"x":"' + b"a" * (2 * 1024 * 1024) + b'"}'
    r = await client.post("/api/v1/crowds/presence", content=big, headers={"content-type": "application/json"})
    assert r.status_code == 413, r.text
    assert r.json()["code"] == "payload_too_large"


async def test_oversized_streamed_body_is_refused(client):
    async def chunks():
        for _ in range(40):
            yield b"a" * (64 * 1024)  # 2.5 MB without Content-Length

    r = await client.post("/api/v1/crowds/presence", content=chunks(), headers={"content-type": "application/json"})
    assert r.status_code == 413, r.text


async def test_media_upload_under_its_limit_is_not_refused_for_size(client):
    payload = b"\xff\xd8" + b"0" * (2 * 1024 * 1024)  # 2 MB: above the JSON limit, far below the media limit
    r = await client.post(
        "/api/v1/media", files={"file": ("p.jpg", payload, "image/jpeg")}, data={"purpose": "footprint"}
    )
    assert r.status_code != 413, r.text  # anonymous: refused for authentication or content, never for size
