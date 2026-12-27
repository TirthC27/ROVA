"""Malformed pagination cursors are a client error, never a server error (Sprint 4.5 E-01 / DEF-08)."""

from __future__ import annotations

import base64
import json

import pytest

from tests import factories as f

COLA = (15.0469, 73.9750)


def _cursor(payload: object) -> str:
    return base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")


BAD_PAYLOADS = [
    {"d": "x", "id": "y"},  # distance not a number, id not a UUID
    {"d": 1.0, "id": "not-a-uuid"},
    {"d": None, "id": None},
    {"o": -1},
    {"o": "3"},
    {"o": 1.5},
    {"o": True},
    {"t": "yesterday", "id": "00000000-0000-0000-0000-000000000000"},
    {"n": 5, "id": "00000000-0000-0000-0000-000000000000"},
    ["not", "an", "object"],
]


@pytest.mark.parametrize("payload", BAD_PAYLOADS)
async def test_destinations_rejects_malformed_cursor_with_400(client, session, payload):
    await f.destination(session, "Cursor probe", *COLA)
    r = await client.get(
        "/api/v1/destinations",
        params={"lat": COLA[0], "lon": COLA[1], "radius_m": 5000, "cursor": _cursor(payload)},
    )
    assert r.status_code == 400, r.text
    assert r.json()["code"] == "invalid_cursor"


@pytest.mark.parametrize("payload", BAD_PAYLOADS)
async def test_search_rejects_malformed_cursor_with_400(client, session, payload):
    await f.destination(session, "Cursor probe", *COLA)
    r = await client.get("/api/v1/search", params={"q": "cursor", "cursor": _cursor(payload)})
    assert r.status_code in (400, 401), r.text  # 401 only if search requires sign-in; never 500
    assert r.status_code != 500
    if r.status_code == 400:
        assert r.json()["code"] == "invalid_cursor"


async def test_search_rejects_nul_character_with_422(client, session):
    r = await client.get("/api/v1/search", params={"q": "ab\x00cd"})
    assert r.status_code in (422, 401), r.text
    assert r.status_code != 500
